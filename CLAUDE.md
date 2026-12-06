# discord-bot-morshu

A Discord bot that generates Morshu TTS audio and lip-synced video, with voice channel playback and file attachment delivery.
It is derived from [discord-bot-template](https://github.com/Lempki/discord-bot-template).
The shared conventions live in [dev-standards](https://github.com/Lempki/dev-standards), and its README is the rulebook for code, prose, commits, and engineering guidelines.
Read it before changing code. When the repositories are cloned side by side, the local copy is `../dev-standards/README.md`.

## Services

Both services are private repositories, and their Docker images are private packages.

* api-morshu generates the TTS audio and lip-synced video. This bot depends on it.
* api-media resolves YouTube, SoundCloud, and Spotify tracks. Only the optional media cog uses it.

## Commands

* `uv sync` installs the locked dependencies into `.venv`.
* `uv run python bot.py` starts the bot. It reads its settings from `.env`.
* `uv run pytest` runs the tests.
* `uvx pre-commit run --all-files` runs every lint and format hook.

## Layout

* `bot.py` is the entry point. It loads the cogs named in `COGS_TO_LOAD`.
* `cogs/` holds one feature group per module, including `cogs/morshu.py` for this bot's own commands.
* `utils/` holds shared helpers such as the database module and command checks.
* `utils/strings.py` holds the core cogs' messages in every language, and `localization.py` adds this bot's own.
* `docs/` holds the template's shared guides, which `template-check` keeps identical to it. This bot's own commands, settings, and permissions go in the README.

## Template rules

* discord-bot-template's `.template-manifest.toml` lists the core files that this bot keeps identical to it.
* Those files are changed in the template first, then carried over here with `dev-standards template-check --template ../discord-bot-template --apply`.
* Bot-specific behavior belongs in files outside the manifest, such as `localization.py`, `compose.stack.yml`, and `cogs/morshu.py`.
* `config.py` is generic. This bot reads api-morshu with `bot.config.service("morshu")`, which maps to `API_MORSHU_URL` and `API_MORSHU_SECRET`.

## Messages and languages

* A reply to a command never names the member who ran it, because Discord shows that above the reply.
  Name a member only in a message that is not a reply, such as the music panel, and never ping for it.
* Never hard-code user-facing text in a cog. Add a field to `Strings` in `localization.py`, give it text in every language, and send it with `respond()`.
* Pick the language with `self.bot.strings_for(interaction)`. Pass `private=True` for ephemeral admin and moderator replies, which stay on even when `LOCALE=silent`.
* A command that starts work, such as a download or a generation, gets a per-member `app_commands.checks.cooldown`.
  The bot answers a member who is too fast with the private `cooldown` text.
* A command that defers must end with a reply or with `finish(interaction)`, so it never keeps showing "is thinking...".
* A reply sent without `respond()`, such as a file follow-up, must be followed by `mark_replied(interaction)`.
* A command's docstring is its Discord description. Keep it under 100 characters, describe every option, and add the Finnish translation of each text to `BOT_COMMAND_TEXT`.
* Voice goes through `self.bot.voice_presence`, which joins, plays, and leaves idle or empty channels. `cogs/morshu.py` plays generated audio with `bytes_source()`.
* `uv run pytest` fails when a language misses a message or a command translation.
* Group a feature's commands under one `app_commands.Group` named after the feature, such as `/music pause` or `/warnings list`, so each name says what it acts on.
  Only a feature's main entry point, such as `/play`, stays a top-level command, and no action gets a second name.
* Give every feature a `guide_<cog>` text in every language, which opens the feature's page in `/help`.
* Give every command a `help_cmd_<command>` text in every language, such as `help_cmd_music_seek`, which explains it under its own header in `/help`.
  The options need no explanation there, because `/help` lists each option's own description below it.

## Privacy

* `PRIVACY.md` and `TERMS.md` are the public bot's privacy policy and terms, which the Discord Developer Portal links to.
* Never write the texts that members make Morshu say to a log or to the database, because the privacy policy promises that Morshu keeps none. Log a text's length instead.
* Logs name servers only, by name and ID. The privacy policy promises that they hold no member names and no channel names.
* A change to what the bot stores, logs, or sends elsewhere must update `PRIVACY.md` and its effective date in the same change.
