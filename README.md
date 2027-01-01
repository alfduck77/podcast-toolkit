# Podcast Toolkit

Everything the podcasts share: the rules, the word list, and the system that records and publishes every show.

| File | What it is for |
| --- | --- |
| [RULES.md](RULES.md) | Rules that apply to every show |
| [pronunciation.json](pronunciation.json) | The one list of word pronunciations |
| [podcast/](podcast) | The system: reads scripts, turns them into spoken words, records, checks, and builds the feed |
| [shows.json](shows.json) | The shows that every change is tested on |
| [tests/](tests) | Checks that run before any show uses a change |

The rules here always apply. Each show's own repository covers only what makes it different. If a show's instructions conflict with a rule here, follow the rule here and correct the show's.

## What a show's repository holds

- Its topics and format, in its README or a guide of its own.
- `episodes/`: the scripts, as text (`YYYY-MM-DD.md`) or JSON (`YYYY-MM-DD.json`). A second episode that day is `YYYY-MM-DD-v2`. [podcast/script.py](podcast/script.py) describes both formats.
- `cover.jpg`, if it has cover art.
- `show.json`: its name, description, address, voice, pace, pauses and schedule. [podcast/show.py](podcast/show.py) explains every setting.
- `.github/workflows/publish.yml`: a short file that hands the work to this toolkit.

```yaml
name: Publish My Show
on:
  push:
    branches: [main]
    paths: ["episodes/**"]
permissions:
  contents: read
  pages: write
  id-token: write
jobs:
  publish:
    uses: alfduck77/podcast-toolkit/.github/workflows/publish.yml@stable
```

Never change `address` or `episode_id` for a show that already has listeners. Podcast apps would show every episode twice.

## Changing something

**A rule:** change RULES.md. It applies to the next episode of every show.

**A pronunciation:** change pronunciation.json. It applies to the next recording of every show. `phonemes` holds the exact sounds and `sounds_like` is a plain-English guide. Whole words match in any capitalization, except that words of three letters or fewer must match exactly. Plurals need their own entries. If the list has an error in it, recordings use the last version that passed the tests.

**To hear a word or a voice first:** go to [Actions → Hear a sample](https://github.com/alfduck77/podcast-toolkit/actions/workflows/sample.yml), then Run workflow. The MP3s appear under the run's Artifacts. To try a pronunciation that isn't in the list yet, write it in the text as `[word](/sounds/)`.

**The system:** change it on main. The tests then check it against every show: they run the offline tests, rebuild each live feed and compare it, and record a sample in each voice. Nothing is published. If everything passes, the `stable` branch moves to the new version, and shows use it for their next episode. To go back, point `stable` at an earlier version.
