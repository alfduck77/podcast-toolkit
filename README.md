# Podcast Toolkit

The shared rules for every podcast, current and future.

| File | What it is for |
| --- | --- |
| [RULES.md](RULES.md) | Rules that apply to every show |
| [pronunciation.json](pronunciation.json) | The one list of word pronunciations |

The rules here always apply. Each show's own repository covers only what makes it different: topics, format, voice, length and schedule. If a show's instructions conflict with a rule here, follow the rule here and correct the show's.

## Changing a rule or pronunciation

Change it here once. Every show uses it in its next episode.

In `pronunciation.json`, `phonemes` holds the exact sounds and `sounds_like` is a plain-English guide. Whole words match in any capitalization. Plurals and possessives need their own entries.

Each show keeps its own copy of the list as a backup. It uses the copy only if this list can't be reached or has an error in it.

## Starting a new show

1. Point the new show to RULES.md and pronunciation.json.
2. In the show's own repository, write its topics, format, voice, length and schedule.
