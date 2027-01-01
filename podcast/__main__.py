"""Commands for the shared podcast system.

python -m podcast publish SHOW    record any new episode and build the website in ./site
python -m podcast check SHOW      rebuild the live feed without recording, and report any differences
python -m podcast sample SHOW     record the first few paragraphs of the newest script
python -m podcast say VOICE TEXT  record TEXT in any Kokoro voice, such as am_liam
python -m podcast words FILE      check a word list and start using it

SHOW is the folder holding the show's repository. Nothing here puts anything online.
"""
import argparse
import os
import shutil
import sys
import time
from pathlib import Path

from . import feed, script, show as shows, spoken


def record_episode(show, paragraphs, output, models):
    from . import voice
    words = spoken.load_words()
    lines = [(pause, spoken.speakable(text, words)) for pause, text in paragraphs]
    speaker = voice.Voice(show.voice, models)
    start = time.time()
    seconds = voice.record(lines, speaker, show.pauses, output)
    print(f"Recorded {seconds / 60:.1f} minutes of audio in {(time.time() - start) / 60:.1f} minutes. "
          f"Silence trimmed per paragraph: {sum(speaker.silence) / len(speaker.silence):.2f} seconds.", flush=True)
    return seconds, sum(spoken.count(text) for _, text in lines)


def publish(show, args):
    from . import voice
    repository = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    if all(repository) and show.address != f"https://{repository[0].lower()}.github.io/{repository[2]}":
        sys.exit(f"The address in show.json, {show.address}, doesn't match this repository, {repository[2]}.")
    name, first = args.episode, args.first_episode
    if not name:
        name, asked_first = feed.request(show)
        first = first or asked_first
    live = feed.live_episodes(show, first)
    Path("new-audio").mkdir(exist_ok=True)

    def record(episode, audio):
        seconds, words = record_episode(show, episode.spoken, audio, args.models)
        voice.check_length(words, seconds, show, episode.minutes)
        shutil.copy(audio, "new-audio")
        return seconds
    feed.build(show, args.output, live, feed.choose(show, live, name or None), record)
    if not show.online:
        print("::notice::This show isn't online yet. The recording is under Artifacts on this page.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(f"online={str(show.online).lower()}\n")


def check(show, args):
    live = feed.live_episodes(show)
    for name in script.names(show):
        script.read(show, name)
    feed.build(show, args.output, live, list(live), record=None, download=False)
    problems, notes = feed.differences(show, args.output, live)
    print(f"{show.name}: {len(live)} live episodes, {len(problems)} differences, "
          f"{len(notes)} with reworded or reformatted show notes.")
    if problems:
        sys.exit("\n".join(problems))


def sample(show, args):
    newest = script.read(show, script.names(show)[0])
    record_episode(show, newest.spoken[:args.paragraphs], args.output, args.models)


def say(args):
    from . import voice
    text = spoken.speakable(args.text, spoken.load_words())
    speaker = voice.Voice(args.target, args.models)
    print(f"Text sent to the voice: {text}\nSounds: {speaker.sounds(text)[0]}")
    voice.record([("", text)], speaker, {"paragraph": 0}, args.output)


def words(file):
    """Replace the word list for this run, or keep the built-in copy if the new one has an error."""
    try:
        count = len(spoken.load_words(file))
    except (OSError, ValueError) as error:
        print(f"::warning::Using the built-in word list. The newest one has a problem: {error}")
        return
    shutil.copyfile(file, spoken.WORD_LIST)
    print(f"Using the newest word list ({count} words).")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["publish", "check", "sample", "say", "words"])
    parser.add_argument("target", help="a show's folder, a voice or a word list file")
    parser.add_argument("text", nargs="?", default="")
    parser.add_argument("--episode", default="", help="YYYY-MM-DD; leave out to publish whatever is new")
    parser.add_argument("--first-episode", action="store_true", help="only for a brand-new show")
    parser.add_argument("--models", default="models", help="folder with the voice files")
    parser.add_argument("--output", help="where to put the result")
    parser.add_argument("--paragraphs", type=int, default=8)
    args = parser.parse_args()
    if args.command == "words":
        return words(args.target)
    args.output = args.output or ("site" if args.command in ("publish", "check") else "sample.mp3")
    if args.command == "say":
        return say(args)
    {"publish": publish, "check": check, "sample": sample}[args.command](shows.load(args.target), args)


if __name__ == "__main__":
    main()
