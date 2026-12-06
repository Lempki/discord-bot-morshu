"""This bot's messages and command translations, layered on top of the core ones.

The core cogs' messages live in utils/strings.py in English and Finnish.
This file adds the bot's own messages and may override any core text.
Overrides are how a bot gets its own voice.
Replies follow each user's Discord language.
LOCALE in .env picks the fallback language, and LOCALE=silent mutes public replies.

To add a language, add its Discord locale code to BOT_TEXT and BOT_COMMAND_TEXT.
Examples of codes are "de" and "sv-SE".
Any core text a language leaves out falls back to silence, and a test lists the gaps.
"""

from dataclasses import dataclass
from typing import ClassVar

from utils.i18n import build_locales, merge_command_text
from utils.strings import CoreStrings

__all__ = ["COMMAND_TEXT", "LOCALES", "Strings"]


@dataclass(frozen=True)
class Strings(CoreStrings):
    """The core messages plus this bot's own. Add a field here for every new message."""

    # A beat that is too long always lasts more than the limit of 60 seconds, so never 1 second.
    NO_SINGULAR: ClassVar[frozenset[str]] = CoreStrings.NO_SINGULAR | {"sing_too_long"}

    # Morshu. The placeholders of morshu_too_large are {size} and {limit} in megabytes.
    morshu_generating: str = ""
    morshu_empty: str = ""
    morshu_busy: str = ""
    morshu_too_large: str = ""
    # The decimal separator of a size in morshu_too_large, such as the comma in Finnish.
    decimal_point: str = ""
    morshu_send_failed: str = ""
    # /sing beat. sing_unknown_sound has {token}, and sing_too_long has {seconds} and {limit}.
    sing_unknown_sound: str = ""
    sing_no_sound: str = ""
    sing_too_long: str = ""
    sing_failed: str = ""
    section_morshu: str = ""
    guide_morshu: str = ""
    # The /help explanations of this bot's own commands.
    help_cmd_morshu: str = ""
    help_cmd_generate: str = ""
    help_cmd_sing_beat: str = ""


# This bot's texts per language code. They override core texts that share a field name.
BOT_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "morshu_generating": "Generating...",
        "morshu_empty": "Could not generate speech for that text.",
        "morshu_busy": "Morshu is busy in another voice channel. Try again in a moment.",
        "morshu_too_large": "The result is {size} MB, but files sent here can be at most {limit} MB.",
        "decimal_point": ".",
        "morshu_send_failed": "The file did not reach Discord. Try again.",
        "sing_unknown_sound": 'Morshu never says "{token}". Use words from his lines, such as lamp or bombs, or phonemes in capitals, such as B or K.',
        "sing_no_sound": "That beat has only rests, so there is nothing to play.",
        "sing_too_long": "That beat would last {seconds} seconds, but the limit is {limit} seconds.",
        "sing_failed": "Could not make that beat.",
        "section_morshu": "Morshu",
        "status_idle": "Can I /help you?",
        "mention_reply": "You want it? It's yours, my friend. The guide opens only for you.",
        "help_intro": "Morshu speaks any text in his own voice, in your voice channel or as a file. Each feature has its own page, where every command is explained with its options. Pick a feature from the menu, or turn the pages with the buttons below it.",
        "guide_morshu": "Morshu speaks your text in his own voice, in your voice channel or as a file, and makes beats of his own words and sounds. The text shows in the chat, so everyone sees what Morshu said. Morshu keeps none of your texts: [privacy policy](https://github.com/Lempki/discord-bot-morshu/blob/main/PRIVACY.md) and [terms](https://github.com/Lempki/discord-bot-morshu/blob/main/TERMS.md).",
        "help_cmd_morshu": "Join a voice channel first. Morshu joins it and speaks your text, up to 500 characters, and the text shows in the chat. He speaks only with the sounds of his own lines, so every word comes out his own way. While he speaks in another channel of this server, he asks you to try again in a moment.\nExample: `/morshu text:Lamp oil? Rope? Bombs? You want it?`",
        "help_cmd_generate": "Makes Morshu speak your text, up to 500 characters, and sends it as a WAV audio file or as an MP4 video where his mouth moves with the words. The text shows above the file. A video takes longer to make than audio.\nExample: `/generate format:MP4 video text:Sorry Link, I can't give credit.`",
        "help_cmd_sing_beat": "Makes a beat of Morshu's own words and sounds, and plays it in your voice channel or sends it as a WAV file. Each track is a line of steps separated by spaces, and up to four tracks play at the same time.\n**A step is one of these**\n• a word that Morshu says, such as `lamp`\n• a phoneme in capitals, such as `B` or `K`, which makes a good drum\n• `.`, a rest, which silences the track\n• `-`, a hold, which lets the sound before it play on\n• `|`, a bar line, which only helps you read and takes no step\n• `you#2`, which picks the second time Morshu says you, and `as#2` the second as\n**Words** lamp, oil, rope, bombs, you, want, it, it's, yours, my, friend, as, long, have, enough, rubies, sorry, link, I, can't, give, credit, come, back, when, you're, a, little, mmm, richer. Case and apostrophes do not matter, so its works as it's, and mm or mmmm as mmm.\n**Phonemes** `AA` `AE` `AH` `AO` `AY` `B` `CH` `D` `EH` `ER` `F` `G` `HH` `IH` `IY` `K` `L` `M` `N` `NG` `OW` `OY` `P` `R` `S` `T` `UH` `UW` `V` `W` `Y` `Z`\nA sound plays until the track's next sound or rest, and a shorter track rests until the longest one ends. With the default sixteenth notes, four steps make one beat. Each track holds up to 200 characters, and the whole beat with its loops can last up to 60 seconds. The tracks show in the chat.\nExample: `/sing beat play:In my voice channel track1:lamp - oil - | rope - bombs - track2:B . K . | B B K . bpm:100 loops:4`",
    },
    "fi": {
        "morshu_generating": "Luodaan...",
        "morshu_empty": "Tekstistä ei voitu luoda puhetta.",
        "morshu_busy": "Morshulla on kiire toisella äänikanavalla. Yritä hetken päästä uudelleen.",
        "morshu_too_large": "Tulos on {size} Mt, mutta tänne voi lähettää enintään {limit} Mt:n tiedostoja.",
        "decimal_point": ",",
        "morshu_send_failed": "Tiedosto ei päässyt Discordiin. Yritä uudelleen.",
        "sing_unknown_sound": "Morshu ei koskaan sano ”{token}”. Käytä hänen repliikkiensä sanoja, kuten lamp tai bombs, tai isoilla kirjaimilla kirjoitettuja äänteitä, kuten B tai K.",
        "sing_no_sound": "Biitissä on pelkkiä taukoja, joten siinä ei ole mitään soitettavaa.",
        "sing_too_long": "Biitti kestäisi {seconds} sekuntia, mutta enimmäispituus on {limit} sekuntia.",
        "sing_failed": "Biittiä ei voitu tehdä.",
        "section_morshu": "Morshu",
        "status_idle": "Voinko auttaa? /help",
        "mention_reply": "Haluatko sen? Se on sinun, ystäväni. Ohje aukeaa vain sinulle.",
        "help_intro": "Morshu lausuu minkä tahansa tekstin omalla äänellään, äänikanavallasi tai tiedostona. Jokaisella ominaisuudella on oma sivunsa, jolla jokainen komento vaihtoehtoineen on selitetty. Valitse ominaisuus valikosta tai selaa sivuja sen alla olevilla painikkeilla.",
        "guide_morshu": "Morshu lausuu tekstisi omalla äänellään äänikanavallasi tai tiedostona ja tekee biittejä omista sanoistaan ja äänteistään. Teksti näkyy keskustelussa, joten kaikki näkevät, mitä Morshu sanoi. Morshu ei säilytä tekstejäsi: [tietosuojaseloste](https://github.com/Lempki/discord-bot-morshu/blob/main/PRIVACY.md) ja [käyttöehdot](https://github.com/Lempki/discord-bot-morshu/blob/main/TERMS.md).",
        "help_cmd_morshu": "Liity ensin äänikanavalle. Morshu liittyy sille ja lausuu tekstisi, enintään 500 merkkiä, ja teksti näkyy keskustelussa. Hän puhuu vain omien repliikkiensä äänteillä, joten jokainen sana kuulostaa hänen omaltaan. Jos hän puhuu juuri toisella tämän palvelimen kanavalla, hän pyytää yrittämään hetken päästä uudelleen.\nEsimerkki: `/morshu text:Lamp oil? Rope? Bombs? You want it?`",
        "help_cmd_generate": "Morshu lausuu tekstisi, enintään 500 merkkiä, ja lähettää sen WAV-äänitiedostona tai MP4-videona, jossa hänen suunsa liikkuu sanojen tahdissa. Teksti näkyy tiedoston yläpuolella. Videon tekeminen kestää kauemmin kuin äänen.\nEsimerkki: `/generate format:MP4-video text:Sorry Link, I can't give credit.`",
        "help_cmd_sing_beat": "Tekee biitin Morshun omista sanoista ja äänteistä ja soittaa sen äänikanavallasi tai lähettää sen WAV-tiedostona. Jokainen raita on rivi välilyönnein erotettuja askelia, ja enintään neljä raitaa soi samaan aikaan.\n**Askel on jokin näistä**\n• sana, jonka Morshu sanoo, kuten `lamp`\n• äänne isoilla kirjaimilla, kuten `B` tai `K`, joka sopii rummuksi\n• `.` eli tauko, joka hiljentää raidan\n• `-` eli jatko, joka antaa edellisen äänen soida edelleen\n• `|` eli tahtiviiva, joka vain helpottaa lukemista eikä vie askelta\n• `you#2`, joka valitsee toisen kerran, kun Morshu sanoo you, ja `as#2` toisen as-sanan\n**Sanat** lamp, oil, rope, bombs, you, want, it, it's, yours, my, friend, as, long, have, enough, rubies, sorry, link, I, can't, give, credit, come, back, when, you're, a, little, mmm, richer. Kirjainkoolla ja heittomerkeillä ei ole väliä, joten its toimii kuten it's ja mm tai mmmm kuten mmm.\n**Äänteet** `AA` `AE` `AH` `AO` `AY` `B` `CH` `D` `EH` `ER` `F` `G` `HH` `IH` `IY` `K` `L` `M` `N` `NG` `OW` `OY` `P` `R` `S` `T` `UH` `UW` `V` `W` `Y` `Z`\nÄäni soi raidan seuraavaan ääneen tai taukoon asti, ja lyhyempi raita on hiljaa, kunnes pisin päättyy. Oletuksena askeleet ovat kuudestoistaosanuotteja, jolloin neljä askelta on yksi isku. Raitaan mahtuu 200 merkkiä, ja koko biitti toistoineen voi kestää enintään 60 sekuntia. Raidat näkyvät keskustelussa.\nEsimerkki: `/sing beat play:Äänikanavallani track1:lamp - oil - | rope - bombs - track2:B . K . | B B K . bpm:100 loops:4`",
    },
}

# Translations of this bot's own command descriptions, keyed by the English text.
BOT_COMMAND_TEXT: dict[str, dict[str, str]] = {
    "fi": {
        "Generate Morshu speech and send it as a file.": "Luo Morshun puhetta ja lähetä se tiedostona.",
        "The file type to create.": "Luotava tiedostotyyppi.",
        "What Morshu says, up to 500 characters.": "Mitä Morshu sanoo, enintään 500 merkkiä.",
        "WAV audio": "WAV-ääni",
        "MP4 video": "MP4-video",
        "Join your voice channel and speak as Morshu.": "Liity äänikanavallesi ja puhu Morshuna.",
        "Make music from Morshu's own words and sounds.": "Tee musiikkia Morshun omista sanoista ja äänteistä.",
        "Play a beat of Morshu's words and sounds, one per step.": "Soita biitti Morshun sanoista ja äänteistä askel kerrallaan.",
        "Where the beat plays.": "Missä biitti soi.",
        "Morshu's words, phonemes in capitals such as B, . to rest, and - to hold.": "Morshun sanoja ja äänteitä isoilla kirjaimilla, kuten B. Piste on tauko, viiva jatkaa ääntä.",
        "Another track that plays at the same time.": "Toinen raita, joka soi samaan aikaan.",
        "Beats per minute, from 40 to 240. The default is 120.": "Iskuja minuutissa, 40–240. Oletus on 120.",
        "How long each step lasts. The default is a sixteenth note.": "Kuinka pitkä kukin askel on. Oletus on kuudestoistaosanuotti.",
        "How many times the beat plays, from 1 to 16.": "Kuinka monta kertaa biitti soi, 1–16.",
        "In my voice channel": "Äänikanavallani",
        "As a WAV file": "WAV-tiedostona",
        "Quarter notes": "Neljäsosanuotit",
        "Eighth notes": "Kahdeksasosanuotit",
        "Sixteenth notes": "Kuudestoistaosanuotit",
    },
}

LOCALES = build_locales(Strings, BOT_TEXT)
COMMAND_TEXT = merge_command_text(BOT_COMMAND_TEXT)
