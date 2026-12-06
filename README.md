# discord-bot-morshu

A Discord bot that speaks any text in Morshu's voice, in your voice channel or as an audio or video file, and plays beats of his own words and sounds.
It calls api-morshu, a private speech service, and it is built on [discord-bot-template](https://github.com/Lempki/discord-bot-template).

## Quickstart

1. Create an application and its bot in the [Discord Developer Portal](https://discord.com/developers/applications), copy its token, and invite it with the permissions under [Permissions](#permissions), as [Setting up the Discord application](docs/discord-setup.md) explains.
2. Download the newest release, unzip it, and run `setup.bat` on Windows or `./setup.sh` elsewhere. It asks for the token, fills the api-morshu secret, and offers to start the bot with api-morshu. api-morshu's image is private, so the first start asks for a GitHub token that can read it.
3. Type `/morshu` in a server while you are in a voice channel, or `/help` for every command.

From then on, `run.bat` or `./run.sh` starts the bot, and [Running the bot](docs/running.md) lists everything else it does.

## Commands

| Command | What it does |
|---|---|
| `/morshu <text>` | Joins your voice channel and speaks up to 500 characters. The text also shows in the chat exactly as typed, without pinging anyone, so moderators can see what was spoken. While Morshu plays in another voice channel, he answers that he is busy instead of moving. He leaves on his own when he is alone or after 10 minutes of silence. |
| `/generate <format> <text>` | Speaks up to 500 characters into a `WAV audio` or `MP4 video` file, where his mouth moves with the words. The text shows above the file exactly as typed. A file over the upload limit of the server or DM is not sent. |
| `/sing beat <play> <track1> [track2] [track3] [track4] [bpm] [steps] [loops]` | Plays a beat of Morshu's own words and sounds, like a drum machine, in your voice channel or as a WAV file. `/help` lists every word and phoneme and how to write a track. |
| `/help`, `/about` | Shows a paged guide that explains every command, and the bot's version and response time. The Morshu page links to the privacy policy and terms. |

These are the commands of the default cogs, `help` and `morshu`.
`/morshu` works only in servers that added the bot.
`/generate` and `/sing beat` also work in the bot's DMs, and anywhere on Discord for someone who added the bot to their account, where `/sing beat` sends a WAV file.
Each member can run each of `/generate`, `/morshu`, and `/sing beat` twice within 20 seconds, because they take the most CPU of anything the bot does.

The template's other features are optional, and `COGS_TO_LOAD` turns them on:

* `voice` adds `/voice join`, `/voice leave`, and `/voice stop`, which stops a speech that plays.
* `admin` and `moderation` add the [moderation commands and AutoMod](docs/moderation.md). With `admin`, `/admin channel` can limit `/generate`, `/morshu`, `/sing beat`, and the voice and music commands to one bot channel.
* `events` gives new members the role set with `/admin autorole`, welcomes them in the bot channel, and says goodbye with `/admin goodbye`, so load it together with `admin`.
* `media` adds [music](docs/music.md), which needs api-media.

## Permissions

The default cogs need no privileged intent, so leave all of them disabled.
`events` needs the Server Members Intent, as [Privileged intents](docs/discord-setup.md#privileged-intents) explains.

The default cogs need these permissions.

| Permission | Required for |
|---|---|
| View Channels | Reading channel state. |
| Send Messages | Answering a message that only mentions Morshu. Command replies need no permission. |
| Attach Files | Sending the files that `/generate` and `/sing beat` create. |
| Connect | Joining a voice channel for `/morshu` and `/sing beat`. |
| Speak | Playing speech and beats in a voice channel. |
| Read Message History | Optional. Replying to a message that only mentions Morshu. Without it, Morshu answers in the channel instead. |

The `voice` cog needs no further permissions.
The other optional cogs add these.

| Cog | Additional permissions |
|---|---|
| `media` | Embed Links, for the now-playing panel. Set Voice Channel Status is optional, for showing the playing song under the voice channel's name. |
| `admin` | Manage Server, for managing the bot's AutoMod rules with `/admin automod`. |
| `moderation` | Kick Members for `/kick`, Ban Members for `/ban`, Moderate Members for `/timeout`, `/untimeout`, and the `timeout` warning action, and Manage Messages with Read Message History for `/purge`. Embed Links lets the right-click Report to moderators post its embed. The `kick` and `ban` warning actions use the first two. AutoMod escalation also needs Manage Server, because Discord only delivers AutoMod executions to bots that have it. |
| `events` | Manage Roles, for giving new members the auto-role. Ban Members is optional, and tells a ban from a leave, so a banned member gets no goodbye. |

Discord's role settings call Moderate Members **Timeout Members**.

## Configuration

[Configuration](docs/configuration.md) lists every setting the template shares.
These are the ones that are specific to Morshu or have a different default.

| Variable | Default | Description |
|---|---|---|
| `COGS_TO_LOAD` | `help` | Cogs to load at startup. `.env.template` sets `help,morshu`, which is this bot's default set. Use `help,voice,morshu` to add voice channel commands, or add the template's other cogs from the list above. |
| `INSTALL_TO` | `servers` | Where people can install the bot: `servers`, `users`, or `servers,users`. A user install offers `/generate`, `/sing beat`, `/help`, and `/about`. `/morshu` works only in servers that installed the bot, so `users` alone stops the bot at startup, because the `morshu` cog also holds `/morshu`. See [Installing to user accounts](docs/discord-setup.md#installing-to-user-accounts). |
| `API_MORSHU_URL` | Not set | Base URL of the api-morshu service. `.env.template` sets `http://localhost:8002`. Required when the `morshu` cog is loaded, and the bot stops at startup without it. `compose.stack.yml` overrides this inside the stack. |
| `API_MORSHU_SECRET` | Not set | Bearer token for the api-morshu service. It must match `API_SECRET` in the service's configuration, which requires at least 16 characters. The setup script fills it. |
| `DISPLAY_NAME` | `Morshu` | The name that update notices in Discord call the project by. |

## Running with api-morshu

`compose.stack.yml` starts the bot together with api-morshu, which every Morshu command needs.
It passes `API_MORSHU_SECRET` from this folder's `.env` to the service, so the two always agree.
A Git clone builds api-morshu from `../api-morshu` and reads its optional settings from `../api-morshu/.env`.
A downloaded release runs api-morshu's published image with its default settings.

The `media` cog's api-media starts only with the stack's `media` profile, such as `docker compose -f compose.stack.yml --profile media up -d`.
Set `API_MEDIA_SECRET` in `.env` first, because api-media refuses to start without a secret of at least 16 characters.
[Music](docs/music.md#settings) explains api-media's own settings.

The stack's fixed project name keeps the database on its own `bot-data` volume, whatever this folder is called.

## Documentation

* [Setting up the Discord application](docs/discord-setup.md): the token, intents, permissions, and user installs.
* [Running the bot](docs/running.md): setup, the run script, updates, backups, offline alerts, and Docker.
* [Configuration](docs/configuration.md): every setting in `.env`, and how the bot picks a language.
* [Music](docs/music.md) and [Moderation and AutoMod](docs/moderation.md): the template's optional features.
* [Development](docs/development.md): the project's structure, adding a cog, localization, and staying in sync with the template. This bot's own commands live in `cogs/morshu.py`, and their texts in `localization.py`.

## Related services

Both services are private, so a copy of this bot cannot run without access to api-morshu.

| Service | Description |
|---|---|
| api-morshu | Hosts the Morshu speech engine. It turns text into a WAV or video file, and plays beats of Morshu's words and sounds. The source audio and sprite assets live here. |
| api-media | Resolves YouTube, SoundCloud, and Spotify songs, and streams their audio for the optional `media` cog. |

## Privacy and terms

The public Morshu follows its [privacy policy](PRIVACY.md) and [terms of service](TERMS.md).
In short, Morshu keeps none of the texts it speaks, stores nothing about members, and keeps only short technical logs.
Someone who runs their own copy is responsible for their own copy's privacy.

## License

This project is licensed under the [MIT License](LICENSE).
You may use, change, and share it, as long as every copy keeps the copyright notice and the license text.
