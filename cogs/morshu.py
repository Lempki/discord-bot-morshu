"""Morshu speech and beats through api-morshu, sent as a file or played in a voice channel."""

import contextlib
import io
import logging
from typing import TYPE_CHECKING, Any

import aiohttp
import discord
import httpx
from discord import app_commands
from discord.ext import commands

from utils.audio import bytes_source
from utils.checks import guild_of, in_bot_channel
from utils.replies import finish, mark_replied, respond
from utils.request_ids import tag_request

if TYPE_CHECKING:
    from bot import BotApp

log = logging.getLogger(__name__)

_MEGABYTE = 1024 * 1024


def _megabytes(size: int, decimal_point: str) -> str:
    """Returns a size in bytes as megabytes with one decimal, in the language's notation."""
    return f"{size / _MEGABYTE:.1f}".replace(".", decimal_point or ".")


# Discord sometimes closes the connection after it stored an upload, before it answers.
_UPLOAD_ATTEMPTS = 3

# Speech takes the most CPU of anything this bot does.
# So one member may run each speech command this many times within the period.
GENERATE_RATE, GENERATE_PER_SECONDS = 2, 20.0

# api-morshu lets FFmpeg encode a video for up to 120 seconds, so the bot waits a little longer.
SYNTHESIS_TIMEOUT_SECONDS = 130.0

# The caption quotes every track, and four tracks of this length fit one Discord message.
BEAT_TRACK_LENGTH = 200
# api-morshu plays sixteenth notes unless asked otherwise.
DEFAULT_STEPS_PER_BEAT = 4


class BeatRefused(Exception):
    """api-morshu refused a beat pattern and said why.

    Attributes:
        reason: api-morshu's name for the problem, such as "unknown_sound".
        token: The unknown word or phoneme, for "unknown_sound".
        seconds: How long the beat would play, for "too_long".
        limit: The longest a beat may play, for "too_long".
    """

    def __init__(
        self, reason: str, token: str = "", seconds: float = 0.0, limit: float = 0.0
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.token = token
        self.seconds = seconds
        self.limit = limit


def _beat_refusal(response: httpx.Response) -> BeatRefused | None:
    """Reads why api-morshu refused a beat, or returns None when the answer is no refusal.

    A refusal is a 422 whose detail is an object with a reason.
    A 422 for an option out of range has a list instead, which the bot's own option ranges prevent.
    """
    if response.status_code != httpx.codes.UNPROCESSABLE_ENTITY:
        return None
    try:
        detail = response.json()["detail"]
        return BeatRefused(
            str(detail["reason"]),
            token=str(detail.get("token", "")),
            seconds=float(detail.get("seconds", 0.0)),
            limit=float(detail.get("limit", 0.0)),
        )
    except ValueError, KeyError, TypeError, AttributeError:
        return None


def _seconds(value: float, decimal_point: str) -> str:
    """Returns a duration with at most one decimal, in the language's notation."""
    text = f"{value:.1f}".removesuffix(".0")
    return text.replace(".", decimal_point or ".")


def _beat_caption(tracks: list[str]) -> str:
    """Quotes every track of a beat on its own line, to show above the file or in the chat."""
    return "\n".join(_caption(track) for track in tracks)


def _place(interaction: discord.Interaction) -> str:
    """Names where a command ran, for the log.

    The privacy policy lets the logs name only servers that installed Morshu.
    A user install can run commands in other servers, which stay unnamed.
    """
    if interaction.is_guild_integration() and interaction.guild is not None:
        return str(interaction.guild)
    return "a DM or a user install"


def _caption(text: str) -> str:
    """Quotes the text that a generated file speaks, to show above the file.

    Moderators and moderation bots can then see what was generated without opening the file.
    Escaping shows the text exactly as typed, so formatting such as spoilers cannot hide words.
    The caption has no wording of its own, so it shows even when LOCALE=silent mutes replies.
    """
    return f"> {discord.utils.escape_markdown(text)}"


async def _reply_with_caption(interaction: discord.Interaction, caption: str) -> None:
    """Replaces the "generating" message with the text that Morshu speaks in voice.

    Speech in a voice channel leaves no trace in the chat otherwise.
    A failed edit only costs the caption, so playback goes ahead and the failure is logged.
    """
    try:
        await interaction.edit_original_response(
            content=caption,
            # The caption repeats user input, which must never ping anyone.
            allowed_mentions=discord.AllowedMentions.none(),
        )
    except (discord.HTTPException, aiohttp.ClientError, TimeoutError) as error:
        log.warning(f"Could not show the text that Morshu speaks: {error}")
        return
    # The caption is the reply, so finish() must never delete it.
    mark_replied(interaction)


async def _show_failure(
    interaction: discord.Interaction, progress: bool, template: str, **values: Any
) -> None:
    """Tells the member that a generation failed, in place of the "generating" message.

    Args:
        interaction: The deferred interaction.
        progress: Whether the "generating" message was posted, which the failure then replaces.
        template: The failure message. An empty one, as under LOCALE=silent, sends nothing.
        **values: The placeholder values.
    """
    if not progress:
        await respond(interaction, template, **values)
        await finish(interaction)
        return
    message = template.format(**values) if template else ""
    with contextlib.suppress(discord.HTTPException):
        if message:
            await interaction.edit_original_response(content=message)
        else:
            await interaction.delete_original_response()


async def _remove_progress(interaction: discord.Interaction, progress: bool) -> None:
    """Deletes the "generating" message before a failure that only the member sees."""
    if progress:
        with contextlib.suppress(discord.HTTPException):
            await interaction.delete_original_response()


async def _reply_has_file(interaction: discord.Interaction, filename: str) -> bool:
    """Asks Discord whether the command's reply holds the file."""
    try:
        reply = await interaction.original_response()
    except discord.HTTPException, aiohttp.ClientError, TimeoutError:
        return False
    return any(attachment.filename == filename for attachment in reply.attachments)


async def _reply_with_file(
    interaction: discord.Interaction, data: bytes, filename: str, caption: str
) -> bool:
    """Puts a file into the command's reply, in place of the "generating" message.

    A dropped connection is retried, because editing the reply again never posts a second file.
    When every attempt fails, Discord is asked whether the file arrived anyway.

    Args:
        interaction: The deferred interaction whose reply receives the file.
        data: The file contents.
        filename: The name the file gets in Discord.
        caption: The text shown above the file.

    Returns:
        Whether the reply holds the file.
    """
    for attempt in range(1, _UPLOAD_ATTEMPTS + 1):
        try:
            await interaction.edit_original_response(
                content=caption,
                # The caption repeats user input, which must never ping anyone.
                allowed_mentions=discord.AllowedMentions.none(),
                attachments=[discord.File(io.BytesIO(data), filename=filename)],
            )
        except (aiohttp.ClientConnectionError, TimeoutError) as error:
            log.warning(
                f"Attempt {attempt} to send {filename} lost the connection: {error}"
            )
            continue
        return True
    return await _reply_has_file(interaction, filename)


class MorshuCog(commands.Cog, name="Morshu"):
    """Morshu text-to-speech as WAV audio, lip-synced MP4 video, or live voice."""

    def __init__(self, bot: BotApp) -> None:
        # Raises ConfigError with the missing variable names, which stops the bot at startup.
        service = bot.config.service("morshu")
        self.bot = bot
        self._http = httpx.AsyncClient(
            base_url=service.url,
            headers={"Authorization": f"Bearer {service.secret}"},
            timeout=SYNTHESIS_TIMEOUT_SECONDS,
            # api-morshu logs the command's request ID, so its lines match the bot's.
            event_hooks={"request": [tag_request]},
        )

    async def cog_unload(self) -> None:
        """Closes the HTTP client of api-morshu."""
        await self._http.aclose()

    async def _synthesize(self, text: str, output: str) -> bytes:
        """Asks api-morshu to speak a text.

        Args:
            text: What Morshu says.
            output: The file type, which is "wav" or "video".

        Returns:
            The generated file. It is empty when the service produced nothing.

        Raises:
            httpx.HTTPError: If the service is unreachable or rejects the request.
        """
        response = await self._http.post(
            "/tts/synthesize", json={"text": text, "format": output}
        )
        response.raise_for_status()
        return response.content

    async def _render_beat(
        self, tracks: list[str], bpm: int, steps_per_beat: int, loops: int
    ) -> bytes:
        """Asks api-morshu to play a beat.

        Args:
            tracks: The tracks, one line of tokens each.
            bpm: The tempo in beats per minute.
            steps_per_beat: How many steps make one beat.
            loops: How many times the pattern plays.

        Returns:
            The WAV file.

        Raises:
            BeatRefused: api-morshu refused the pattern, such as for a word Morshu never says.
            httpx.HTTPError: If the service is unreachable or fails otherwise.
        """
        response = await self._http.post(
            "/music/beat",
            json={
                "tracks": tracks,
                "bpm": bpm,
                "steps_per_beat": steps_per_beat,
                "loops": loops,
            },
        )
        refusal = _beat_refusal(response)
        if refusal is not None:
            raise refusal
        response.raise_for_status()
        return response.content

    async def _send_file(
        self,
        interaction: discord.Interaction,
        progress: bool,
        data: bytes,
        filename: str,
        caption: str,
        summary: str,
    ) -> None:
        """Sends a generated file as the command's reply, or says why it could not.

        Args:
            interaction: The deferred interaction.
            progress: Whether the "generating" message was posted.
            data: The file contents.
            filename: The name the file gets in Discord.
            caption: The text shown above the file.
            summary: What the file is, for the log, such as "wav file of 12 characters".
                It must never quote what the member typed.
        """
        s = self.bot.strings_for(interaction)
        # Discord sends the upload limit of the place the command ran in, server or not.
        limit = interaction.filesize_limit
        if len(data) > limit:
            await _show_failure(
                interaction,
                progress,
                s.morshu_too_large,
                size=_megabytes(len(data), s.decimal_point),
                limit=_megabytes(limit, s.decimal_point),
            )
            return

        if await _reply_with_file(interaction, data, filename, caption):
            # The file is the reply, so finish() must never delete it.
            mark_replied(interaction)
            # The log names no text, so the privacy policy can say that Morshu keeps none.
            log.info(f"Sent a {summary} in {_place(interaction)}.")
            return
        log.warning(f"The {summary} did not reach Discord.")
        await _remove_progress(interaction, progress)
        private = self.bot.strings_for(interaction, private=True)
        await respond(interaction, private.morshu_send_failed, ephemeral=True)
        await finish(interaction)

    async def _voice_target(
        self, interaction: discord.Interaction
    ) -> discord.VoiceChannel | discord.StageChannel | None:
        """Returns the member's voice channel, or answers why Morshu cannot play there.

        Returns:
            The channel, or None after the command has answered and finished.
        """
        s = self.bot.strings_for(interaction)
        member = interaction.user
        if (
            not isinstance(member, discord.Member)
            or member.voice is None
            or member.voice.channel is None
        ):
            await respond(interaction, s.not_in_voice, user=member.display_name)
            await finish(interaction)
            return None
        channel = member.voice.channel
        current = guild_of(interaction).voice_client
        if (
            isinstance(current, discord.VoiceClient)
            and current.channel != channel
            and (current.is_playing() or current.is_paused())
        ):
            # Moving away would cut off what plays there, such as music from the media cog.
            await respond(interaction, s.morshu_busy)
            await finish(interaction)
            return None
        return channel

    async def _play_in_voice(
        self,
        interaction: discord.Interaction,
        channel: discord.VoiceChannel | discord.StageChannel,
        data: bytes,
        caption: str,
        activity: str,
    ) -> None:
        """Joins the channel, shows the caption as the reply, and plays the audio.

        Args:
            interaction: The deferred interaction.
            channel: The member's voice channel.
            data: The audio.
            caption: The text that replaces the "generating" message.
            activity: What plays, for the log, such as "Speaking 12 characters".
                It must never quote what the member typed.
        """
        guild = guild_of(interaction)
        vc = await self.bot.voice_presence.connect(channel)
        if vc.is_playing():
            vc.stop()
        await _reply_with_caption(interaction, caption)
        # Playback lasts longer than the interaction should stay open, so the command ends first.
        await finish(interaction)
        log.info(f"{activity} in {guild}.")
        try:
            await self.bot.voice_presence.play(
                vc, bytes_source(data, self.bot.config.ffmpeg_path)
            )
        except discord.ClientException, OSError:
            # The traceback names no text, so the privacy policy still holds.
            log.exception(f"Playback in {guild} failed.")

    # Not guild_only, because a reply with a file works wherever Discord offers the command.
    # That includes DMs and the servers of a user install.
    @app_commands.command(name="generate")
    @in_bot_channel()
    @app_commands.checks.cooldown(GENERATE_RATE, GENERATE_PER_SECONDS)
    @app_commands.rename(output="format")
    @app_commands.describe(
        output="The file type to create.",
        text="What Morshu says, up to 500 characters.",
    )
    @app_commands.choices(
        output=[
            app_commands.Choice(name="WAV audio", value="wav"),
            app_commands.Choice(name="MP4 video", value="video"),
        ]
    )
    async def generate(
        self,
        interaction: discord.Interaction,
        output: app_commands.Choice[str],
        text: app_commands.Range[str, 1, 500],
    ) -> None:
        """Generate Morshu speech and send it as a file."""
        # Generating speech takes longer than the 3 seconds Discord allows for a reply.
        await interaction.response.defer()
        s = self.bot.strings_for(interaction)
        progress = await respond(interaction, s.morshu_generating)

        try:
            data = await self._synthesize(text, output.value)
        except httpx.HTTPError as error:
            log.warning(f"Synthesis failed: {error}")
            data = b""
        if not data:
            await _show_failure(interaction, progress, s.morshu_empty)
            return

        filename = "morshu.mp4" if output.value == "video" else "morshu.wav"
        await self._send_file(
            interaction,
            progress,
            data,
            filename,
            _caption(text),
            f"{output.value} file of {len(text)} characters",
        )

    @app_commands.command(name="morshu")
    @app_commands.guild_only()
    @in_bot_channel()
    @app_commands.checks.cooldown(GENERATE_RATE, GENERATE_PER_SECONDS)
    @app_commands.describe(text="What Morshu says, up to 500 characters.")
    async def morshu(
        self, interaction: discord.Interaction, text: app_commands.Range[str, 1, 500]
    ) -> None:
        """Join your voice channel and speak as Morshu."""
        await interaction.response.defer()
        s = self.bot.strings_for(interaction)
        channel = await self._voice_target(interaction)
        if channel is None:
            return
        progress = await respond(interaction, s.morshu_generating)

        try:
            data = await self._synthesize(text, "wav")
        except httpx.HTTPError as error:
            log.warning(f"Synthesis failed: {error}")
            data = b""
        if not data:
            await _show_failure(interaction, progress, s.morshu_empty)
            return

        await self._play_in_voice(
            interaction,
            channel,
            data,
            _caption(text),
            f"Speaking {len(text)} characters",
        )

    sing = app_commands.Group(
        name="sing", description="Make music from Morshu's own words and sounds."
    )

    # Not guild_only, because a WAV file works wherever Discord offers the command.
    @sing.command(name="beat")
    @in_bot_channel()
    @app_commands.checks.cooldown(GENERATE_RATE, GENERATE_PER_SECONDS)
    @app_commands.rename(output="play")
    @app_commands.describe(
        output="Where the beat plays.",
        track1="Morshu's words, phonemes in capitals such as B, . to rest, and - to hold.",
        track2="Another track that plays at the same time.",
        track3="Another track that plays at the same time.",
        track4="Another track that plays at the same time.",
        bpm="Beats per minute, from 40 to 240. The default is 120.",
        steps="How long each step lasts. The default is a sixteenth note.",
        loops="How many times the beat plays, from 1 to 16.",
    )
    @app_commands.choices(
        output=[
            app_commands.Choice(name="In my voice channel", value="voice"),
            app_commands.Choice(name="As a WAV file", value="wav"),
        ],
        steps=[
            app_commands.Choice(name="Quarter notes", value=1),
            app_commands.Choice(name="Eighth notes", value=2),
            app_commands.Choice(name="Sixteenth notes", value=4),
        ],
    )
    async def sing_beat(
        self,
        interaction: discord.Interaction,
        output: app_commands.Choice[str],
        track1: app_commands.Range[str, 1, BEAT_TRACK_LENGTH],
        track2: app_commands.Range[str, 1, BEAT_TRACK_LENGTH] | None = None,
        track3: app_commands.Range[str, 1, BEAT_TRACK_LENGTH] | None = None,
        track4: app_commands.Range[str, 1, BEAT_TRACK_LENGTH] | None = None,
        bpm: app_commands.Range[int, 40, 240] = 120,
        steps: app_commands.Choice[int] | None = None,
        loops: app_commands.Range[int, 1, 16] = 1,
    ) -> None:
        """Play a beat of Morshu's words and sounds, one per step."""
        await interaction.response.defer()
        s = self.bot.strings_for(interaction)
        tracks = [track for track in (track1, track2, track3, track4) if track]
        channel = None
        if output.value == "voice":
            channel = await self._voice_target(interaction)
            if channel is None:
                return
        progress = await respond(interaction, s.morshu_generating)

        steps_per_beat = DEFAULT_STEPS_PER_BEAT if steps is None else steps.value
        try:
            data = await self._render_beat(tracks, bpm, steps_per_beat, loops)
        except BeatRefused as refusal:
            await self._show_refusal(interaction, progress, refusal)
            return
        except httpx.HTTPError as error:
            log.warning(f"Beat failed: {error}")
            data = b""
        if not data:
            await _show_failure(interaction, progress, s.sing_failed)
            return

        # The log counts the tracks and their length, so it never quotes a pattern.
        size = (
            f"{len(tracks)} tracks of {sum(len(track) for track in tracks)} characters"
        )
        if channel is not None:
            await self._play_in_voice(
                interaction,
                channel,
                data,
                _beat_caption(tracks),
                f"Playing a beat of {size}",
            )
            return
        await self._send_file(
            interaction,
            progress,
            data,
            "morshu-beat.wav",
            _beat_caption(tracks),
            f"beat of {size}",
        )

    async def _show_refusal(
        self, interaction: discord.Interaction, progress: bool, refusal: BeatRefused
    ) -> None:
        """Tells the member why api-morshu refused the beat, in their language."""
        s = self.bot.strings_for(interaction)
        if refusal.reason == "unknown_sound":
            # The token is what the member typed, so it is shown as typed and can never ping.
            token = discord.utils.escape_markdown(
                discord.utils.escape_mentions(refusal.token)
            )
            await _show_failure(
                interaction, progress, s.sing_unknown_sound, token=token
            )
        elif refusal.reason == "no_sound":
            await _show_failure(interaction, progress, s.sing_no_sound)
        elif refusal.reason == "too_long":
            await _show_failure(
                interaction,
                progress,
                s.sing_too_long,
                seconds=_seconds(refusal.seconds, s.decimal_point),
                limit=_seconds(refusal.limit, s.decimal_point),
            )
        else:
            log.warning(
                f"api-morshu refused a beat for an unknown reason: {refusal.reason}"
            )
            await _show_failure(interaction, progress, s.sing_failed)

    async def cog_load(self) -> None:
        """Logs that the cog is ready."""
        log.info(f"{self.qualified_name} cog loaded.")


async def setup(bot: BotApp) -> None:
    """Adds the cog. discord.py calls this when the extension loads."""
    await bot.add_cog(MorshuCog(bot))
