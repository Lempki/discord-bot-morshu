"""Tests for /generate, /morshu, and /sing beat: delivering the file, the caption, and failures."""

import json
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import discord
import httpx
import pytest

from bot import BotApp, needs_a_server
from cogs.morshu import (
    BeatRefused,
    MorshuCog,
    _caption,
    _megabytes,
    _place,
    _reply_with_caption,
    _reply_with_file,
    _seconds,
)
from config import Config, ServiceConfig
from localization import LOCALES
from tests.conftest import GUILD_ID, make_interaction
from utils.replies import finish

DISCONNECTED = aiohttp.ServerDisconnectedError("Server disconnected")


def reply_with(*filenames: str) -> MagicMock:
    """A message whose attachments carry the given file names."""
    attachments = []
    for name in filenames:
        attachment = MagicMock()
        attachment.filename = name
        attachments.append(attachment)
    return MagicMock(attachments=attachments)


def interaction_whose_edits(*outcomes: object) -> MagicMock:
    """An interaction whose reply edits succeed or raise in the given order."""
    interaction = make_interaction(deferred=True)
    interaction.edit_original_response = AsyncMock(side_effect=list(outcomes))
    interaction.original_response = AsyncMock(return_value=reply_with())
    return interaction


async def test_file_replaces_the_reply() -> None:
    interaction = interaction_whose_edits(None)

    assert await _reply_with_file(interaction, b"RIFF", "morshu.wav", "> hi")

    kwargs = interaction.edit_original_response.await_args.kwargs
    assert kwargs["content"] == "> hi"
    mentions = kwargs["allowed_mentions"]
    assert not (mentions.everyone or mentions.users or mentions.roles)
    assert [file.filename for file in kwargs["attachments"]] == ["morshu.wav"]
    interaction.followup.send.assert_not_awaited()


async def test_dropped_connection_is_retried() -> None:
    interaction = interaction_whose_edits(DISCONNECTED, None)

    assert await _reply_with_file(interaction, b"RIFF", "morshu.wav", "> hi")
    assert interaction.edit_original_response.await_count == 2


@pytest.mark.parametrize(
    ("stored", "delivered"), [(("morshu.mp4",), True), ((), False)]
)
async def test_discord_decides_after_every_attempt_fails(
    stored: tuple[str, ...], delivered: bool
) -> None:
    interaction = interaction_whose_edits(DISCONNECTED, DISCONNECTED, DISCONNECTED)
    interaction.original_response = AsyncMock(return_value=reply_with(*stored))

    assert (
        await _reply_with_file(interaction, b"mp4", "morshu.mp4", "> hi") is delivered
    )
    assert interaction.edit_original_response.await_count == 3


async def test_unreachable_discord_counts_as_not_delivered() -> None:
    interaction = interaction_whose_edits(DISCONNECTED, DISCONNECTED, DISCONNECTED)
    interaction.original_response = AsyncMock(
        side_effect=discord.HTTPException(
            MagicMock(status=503, reason="Unavailable"), ""
        )
    )

    assert not await _reply_with_file(interaction, b"RIFF", "morshu.wav", "> hi")


@pytest.mark.parametrize(
    ("text", "caption"),
    [
        ("Lamp oil, rope, bombs", "> Lamp oil, rope, bombs"),
        ("||hidden||", r"> \|\|hidden\|\|"),
        ("# huge", r"> \# huge"),
        ("[click](https://x.y)", r"> \[click](https://x.y)"),
        ("@everyone listen", "> @everyone listen"),
    ],
    ids=["plain", "spoiler", "heading", "masked-link", "mention"],
)
def test_caption_shows_the_text_exactly_as_typed(text: str, caption: str) -> None:
    assert _caption(text) == caption


async def test_voice_caption_replaces_the_reply_and_stays() -> None:
    interaction = interaction_whose_edits(None)

    await _reply_with_caption(interaction, "> Lamp oil")
    await finish(interaction)

    kwargs = interaction.edit_original_response.await_args.kwargs
    assert kwargs["content"] == "> Lamp oil"
    mentions = kwargs["allowed_mentions"]
    assert not (mentions.everyone or mentions.users or mentions.roles)
    interaction.delete_original_response.assert_not_awaited()


async def test_failed_voice_caption_does_not_stop_the_command() -> None:
    interaction = interaction_whose_edits(DISCONNECTED)

    await _reply_with_caption(interaction, "> Lamp oil")
    await finish(interaction)

    # Without a caption, nothing replied, so the "is thinking..." message is cleaned up.
    interaction.delete_original_response.assert_awaited_once()


EN = LOCALES["en"]


def morshu_cog(data: bytes) -> MorshuCog:
    """The cog in an English bot, with a fake api-morshu that answers data."""
    services = {"morshu": ServiceConfig("http://morshu:8000", "s" * 16)}
    bot = BotApp(Config(discord_token="t", locale="en", services=services))
    cog = MorshuCog(bot)
    cog._synthesize = AsyncMock(return_value=data)  # type: ignore[method-assign]
    return cog


def command_interaction(
    *, filesize_limit: int = 10_000_000, guild_id: int | None = GUILD_ID
) -> MagicMock:
    interaction = make_interaction(guild_id=guild_id)
    interaction.filesize_limit = filesize_limit
    interaction.edit_original_response = AsyncMock()
    return interaction


def test_generate_is_offered_in_user_installs_and_morshu_is_not() -> None:
    cog = morshu_cog(b"")

    assert not needs_a_server(cog.generate)
    assert needs_a_server(cog.morshu)


async def test_generate_sends_the_file_outside_a_server() -> None:
    cog = morshu_cog(b"RIFF")
    interaction = command_interaction(guild_id=None)
    choice = discord.app_commands.Choice(name="wav", value="wav")

    await cog.generate.callback(cog, interaction, choice, "Lamp oil")  # type: ignore[arg-type]

    kwargs = interaction.edit_original_response.await_args.kwargs
    assert [file.filename for file in kwargs["attachments"]] == ["morshu.wav"]


def test_log_names_a_server_that_installed_morshu() -> None:
    interaction = make_interaction()
    interaction.guild.__str__.return_value = "Hyrule"
    interaction.is_guild_integration.return_value = True

    assert _place(interaction) == "Hyrule"


def test_log_names_no_server_of_a_user_install() -> None:
    interaction = make_interaction()
    interaction.guild.__str__.return_value = "Hyrule"
    interaction.is_guild_integration.return_value = False

    assert _place(interaction) == "a DM or a user install"


@pytest.mark.parametrize("output", ["wav", "video"])
async def test_a_failed_generation_replaces_the_generating_message(output: str) -> None:
    cog = morshu_cog(b"")
    interaction = command_interaction()
    choice = discord.app_commands.Choice(name=output, value=output)

    await cog.generate.callback(cog, interaction, choice, "Lamp oil")  # type: ignore[arg-type]

    # The generating message became the failure, so no stale message stays in the channel.
    interaction.followup.send.assert_awaited_once_with(
        EN.morshu_generating, ephemeral=False
    )
    interaction.edit_original_response.assert_awaited_once_with(content=EN.morshu_empty)


async def test_a_file_too_large_replaces_the_generating_message() -> None:
    cog = morshu_cog(b"x" * 2048)
    interaction = command_interaction(filesize_limit=1024)
    choice = discord.app_commands.Choice(name="wav", value="wav")

    await cog.generate.callback(cog, interaction, choice, "Lamp oil")  # type: ignore[arg-type]

    content = interaction.edit_original_response.await_args.kwargs["content"]
    assert content == EN.morshu_too_large.format(size="0.0", limit="0.0")


async def test_a_failed_voice_generation_replaces_the_generating_message() -> None:
    cog = morshu_cog(b"")
    member = MagicMock(spec=discord.Member)
    member.voice = MagicMock(channel=MagicMock(spec=discord.VoiceChannel))
    interaction = command_interaction()
    interaction.user = member

    await cog.morshu.callback(cog, interaction, "Lamp oil")  # type: ignore[arg-type]

    interaction.edit_original_response.assert_awaited_once_with(content=EN.morshu_empty)


async def test_a_file_that_never_arrives_leaves_no_generating_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("cogs.morshu._reply_with_file", AsyncMock(return_value=False))
    cog = morshu_cog(b"RIFF")
    interaction = command_interaction()
    choice = discord.app_commands.Choice(name="wav", value="wav")

    await cog.generate.callback(cog, interaction, choice, "Lamp oil")  # type: ignore[arg-type]

    interaction.delete_original_response.assert_awaited_once()
    last = interaction.followup.send.await_args
    assert last.args == (EN.morshu_send_failed,)
    assert last.kwargs["ephemeral"] is True


def test_sizes_use_the_languages_decimal_point() -> None:
    assert _megabytes(8_650_000, LOCALES["en"].decimal_point) == "8.2"
    assert _megabytes(8_650_000, LOCALES["fi"].decimal_point) == "8,2"


async def test_morshu_does_not_leave_a_channel_where_something_plays() -> None:
    cog = morshu_cog(b"RIFF")
    member = MagicMock(spec=discord.Member)
    member.voice = MagicMock(channel=MagicMock(spec=discord.VoiceChannel))
    interaction = command_interaction()
    interaction.user = member
    elsewhere = MagicMock(spec=discord.VoiceClient)
    elsewhere.channel = MagicMock(spec=discord.VoiceChannel)
    elsewhere.is_playing.return_value = True
    interaction.guild.voice_client = elsewhere

    await cog.morshu.callback(cog, interaction, "Lamp oil")  # type: ignore[arg-type]

    interaction.followup.send.assert_awaited_once_with(EN.morshu_busy, ephemeral=False)
    cog._synthesize.assert_not_awaited()  # type: ignore[attr-defined]


# The tests below cover /sing beat.

WAV = discord.app_commands.Choice(name="As a WAV file", value="wav")
VOICE = discord.app_commands.Choice(name="In my voice channel", value="voice")


def beat_cog(outcome: bytes | Exception) -> MorshuCog:
    """The cog with a fake api-morshu whose beat answers the file or raises the error."""
    cog = morshu_cog(b"")
    if isinstance(outcome, Exception):
        cog._render_beat = AsyncMock(side_effect=outcome)  # type: ignore[method-assign]
    else:
        cog._render_beat = AsyncMock(return_value=outcome)  # type: ignore[method-assign]
    return cog


def morshu_answering(status: int, **body: object) -> MorshuCog:
    """The cog with its real _render_beat, talking to a fake api-morshu."""
    cog = morshu_cog(b"")
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if status == 200:
            return httpx.Response(200, content=b"RIFF")
        return httpx.Response(status, json=body)

    cog._http = httpx.AsyncClient(
        base_url="http://morshu:8000", transport=httpx.MockTransport(answer)
    )
    cog.requests = requests  # type: ignore[attr-defined]
    return cog


def test_sing_beat_is_offered_in_user_installs() -> None:
    assert not needs_a_server(morshu_cog(b"").sing)


async def test_beat_asks_api_morshu_for_the_pattern() -> None:
    cog = morshu_answering(200)

    assert await cog._render_beat(["lamp - oil -", "B . K ."], 100, 2, 3) == b"RIFF"

    [request] = cog.requests  # type: ignore[attr-defined]
    assert request.url.path == "/music/beat"
    assert json.loads(request.content) == {
        "tracks": ["lamp - oil -", "B . K ."],
        "bpm": 100,
        "steps_per_beat": 2,
        "loops": 3,
    }


async def test_beat_refusal_carries_api_morshus_reason() -> None:
    detail = {"reason": "unknown_sound", "message": "...", "token": "shop"}
    cog = morshu_answering(422, detail=detail)

    with pytest.raises(BeatRefused) as refused:
        await cog._render_beat(["lamp shop"], 120, 4, 1)

    assert (refused.value.reason, refused.value.token) == ("unknown_sound", "shop")


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (422, {"detail": [{"loc": ["body", "bpm"], "msg": "too low"}]}),
        (422, {"detail": "plain text"}),
        (500, {"detail": "Could not synthesize the text."}),
    ],
    ids=["validation-list", "string-detail", "server-error"],
)
async def test_other_failures_are_http_errors(
    status: int, body: dict[str, object]
) -> None:
    cog = morshu_answering(status, **body)

    with pytest.raises(httpx.HTTPStatusError):
        await cog._render_beat(["lamp"], 120, 4, 1)


async def test_beat_sends_a_wav_with_every_track_quoted() -> None:
    cog = beat_cog(b"RIFF")
    interaction = command_interaction()

    await cog.sing_beat.callback(cog, interaction, WAV, "lamp - oil -", "B . K .")  # type: ignore[arg-type]

    kwargs = interaction.edit_original_response.await_args.kwargs
    assert [file.filename for file in kwargs["attachments"]] == ["morshu-beat.wav"]
    assert kwargs["content"] == "> lamp - oil -\n> B . K ."
    cog._render_beat.assert_awaited_once_with(  # type: ignore[attr-defined]
        ["lamp - oil -", "B . K ."], 120, 4, 1
    )


async def test_beat_passes_the_chosen_tempo_steps_and_loops() -> None:
    cog = beat_cog(b"RIFF")
    interaction = command_interaction()
    eighths = discord.app_commands.Choice(name="Eighth notes", value=2)

    await cog.sing_beat.callback(  # type: ignore[call-arg]
        cog, interaction, WAV, "lamp", None, None, "B", 90, eighths, 4
    )

    cog._render_beat.assert_awaited_once_with(["lamp", "B"], 90, 2, 4)  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("token", "shown"),
    [("shop", "shop"), ("@everyone", "@​everyone"), ("**hi**", r"\*\*hi\*\*")],
    ids=["plain", "mention", "markdown"],
)
async def test_an_unknown_word_is_named_without_pinging(token: str, shown: str) -> None:
    cog = beat_cog(BeatRefused("unknown_sound", token=token))
    interaction = command_interaction()

    await cog.sing_beat.callback(cog, interaction, WAV, f"lamp {token}")  # type: ignore[arg-type]

    interaction.edit_original_response.assert_awaited_once_with(
        content=EN.sing_unknown_sound.format(token=shown)
    )


@pytest.mark.parametrize(
    ("refusal", "message"),
    [
        (BeatRefused("no_sound"), EN.sing_no_sound),
        (
            BeatRefused("too_long", seconds=64.5, limit=60.0),
            EN.sing_too_long.format(seconds="64.5", limit="60"),
        ),
        (BeatRefused("something_new"), EN.sing_failed),
        (httpx.ConnectError("down"), EN.sing_failed),
    ],
    ids=["no-sound", "too-long", "unknown-reason", "unreachable"],
)
async def test_a_refused_beat_replaces_the_generating_message(
    refusal: Exception, message: str
) -> None:
    cog = beat_cog(refusal)
    interaction = command_interaction()

    await cog.sing_beat.callback(cog, interaction, WAV, ". . .")  # type: ignore[arg-type]

    interaction.edit_original_response.assert_awaited_once_with(content=message)


def test_beat_lengths_use_the_languages_decimal_point() -> None:
    assert _seconds(64.5, LOCALES["fi"].decimal_point) == "64,5"
    assert _seconds(60.0, LOCALES["fi"].decimal_point) == "60"


async def test_beat_in_voice_needs_the_member_in_a_voice_channel() -> None:
    cog = beat_cog(b"RIFF")
    interaction = command_interaction()

    await cog.sing_beat.callback(cog, interaction, VOICE, "lamp")  # type: ignore[arg-type]

    interaction.followup.send.assert_awaited_once_with(EN.not_in_voice, ephemeral=False)
    cog._render_beat.assert_not_awaited()  # type: ignore[attr-defined]


async def test_beat_in_voice_plays_and_shows_the_tracks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The real audio source starts FFmpeg, which the CI runner does not have.
    source = MagicMock()
    monkeypatch.setattr("cogs.morshu.bytes_source", MagicMock(return_value=source))
    cog = beat_cog(b"RIFF")
    member = MagicMock(spec=discord.Member)
    member.voice = MagicMock(channel=MagicMock(spec=discord.VoiceChannel))
    interaction = command_interaction()
    interaction.user = member
    interaction.guild.voice_client = None
    voice_client = MagicMock(spec=discord.VoiceClient)
    voice_client.is_playing.return_value = False
    cog.bot.voice_presence = MagicMock(
        connect=AsyncMock(return_value=voice_client), play=AsyncMock()
    )

    await cog.sing_beat.callback(cog, interaction, VOICE, "lamp", "B . K .")  # type: ignore[arg-type]

    cog.bot.voice_presence.connect.assert_awaited_once_with(member.voice.channel)
    cog.bot.voice_presence.play.assert_awaited_once_with(voice_client, source)
    interaction.edit_original_response.assert_awaited_once()
    assert interaction.edit_original_response.await_args.kwargs["content"] == (
        "> lamp\n> B . K ."
    )
