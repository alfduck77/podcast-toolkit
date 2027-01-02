# Podcast Toolkit

Everything the podcasts share: the rules, the word list, and the system that records and publishes every show.

| File | What it is for |
| --- | --- |
| [RULES.md](RULES.md) | Rules that apply to every show |
| [pronunciation.json](pronunciation.json) | The one list of word pronunciations |
| [podcast/](podcast) | The system: reads scripts, turns them into spoken words, records, checks, and builds the feed |
| [NEW-SHOW.md](NEW-SHOW.md) and [starter/](starter) | How to start a new show, and the files it needs |
| [shows.json](shows.json) | The shows that every change is tested on |
| [tests/](tests) | Checks that run before any show uses a change |

The rules here always apply. Each show's own repository covers only what makes it different. If a show's instructions conflict with a rule here, follow the rule here and correct the show's.

## What a show's repository holds

- Its topics and format, in its README or a guide of its own.
- `episodes/`: the scripts, as text (`YYYY-MM-DD.md`) or JSON (`YYYY-MM-DD.json`). A second episode that day is `YYYY-MM-DD-v2`. [podcast/script.py](podcast/script.py) describes both formats.
- `cover.jpg`, if it has cover art.
- `show.json`: its name, description, address, voice, pace, pauses and schedule. [podcast/show.py](podcast/show.py) explains every setting.
- `.github/workflows/publish.yml`: a short file that hands the work to this toolkit.

To start a new show, follow [NEW-SHOW.md](NEW-SHOW.md).

Never change `address` or `episode_id` for a show that already has listeners. Podcast apps would show every episode twice.

## Optional host for JSON scripts

Keep `voice` as the narrator. To add a host, set a distinct `"host_voice": "af_heart"` in the show's `show.json`. The narrator and host share the same Kokoro model, word list and normal speed. Leave the setting out for a single voice. Existing text scripts and plain JSON strings always use the narrator.

In [the dialogue example](starter/example-dialogue.json), `intro`, each story's `narration` and `outro` use ordered lists of turns. Each turn has exactly two fields, for example `{"speaker": "host", "text": "What happened next?"}`. Use `host` or `narrator`. Roles stay out of speech and show notes. One turn can contain several paragraphs. The story pause applies once before each story and the outro. Ordinary exchanges use the paragraph pause. Count the spoken words of both roles together when estimating the running time.

To preview locally, use `python -m podcast sample SHOW --models ~/voice-files` on a working copy with a test script as its latest episode. Keep test scripts out of a live show's episodes folder.

## Changing something

**A rule:** change RULES.md. It applies to the next episode of every show.

**A pronunciation:** change pronunciation.json. The tests run, which takes about three minutes, and then it applies to the next recording of every show. `phonemes` holds the exact sounds and `sounds_like` is a plain-English guide. Whole words match in any capitalization, except that words of three letters or fewer must match exactly. Plurals need their own entries. If a test fails, recordings keep using the last list that passed.

**To hear a word or a voice first:** go to [Actions → Hear a sample](https://github.com/alfduck77/podcast-toolkit/actions/workflows/sample.yml), then Run workflow. The MP3s appear under the run's Artifacts. To try a pronunciation that isn't in the list yet, write it in the text as `[word](/sounds/)`.

**The system:** change it on main. The tests then check it against every show: they run the offline tests, rebuild each live feed and compare it, record a sample in each voice, and set up a pretend show from the starter kit. Nothing is published. If everything passes, the `stable` branch moves to the new version, and shows use it for their next episode. To go back, point `stable` at an earlier version.
