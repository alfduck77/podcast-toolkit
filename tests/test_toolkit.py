"""Offline tests. Run: python -m unittest discover tests"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from podcast import __main__ as commands, feed, script, show, spoken, voice  # noqa: E402

WORDS = spoken.load_words()
ADDRESS = "https://example.github.io/show"
TEXT = """# Morning Show: Monday, December 7, 2026

Good morning. Markets were calm.

---
## 1. Markets & Economy

### Stocks drift:
The S&P 500 rose 0.40 percent, [Reuters says](https://example.com/inline).

[Reuters](https://example.com/a) | [AP](https://example.com/b)

| Team | W-L | Pct |
|---|---|---|
| Chiefs | 9-3 | .750 |
"""
JSON = {"title": "A title", "summary": "A summary", "intro": "Hello.\n\nWelcome.", "outro": "Goodbye.",
        "stories": [{"title": "Is it over?", "narration": "One.\n\nTwo.",
                     "sources": [{"label": "WSJ — Greg Ip", "url": "https://www.wsj.com/a"},
                                 {"label": "AP", "url": "https://apnews.com/b"}]}]}


def say(text, words=None):
    return spoken.speakable(text, words or {})


class Spoken(unittest.TestCase):
    def check(self, cases, words=None):
        for written, expected in cases.items():
            with self.subTest(written):
                self.assertEqual(say(written, words), expected)

    def test_dates_and_times(self):
        self.check({
            "2026-12-05 and the 2025-26 season.": "December fifth, 2026 and the 2025 to 26 season.",
            "December 2, Jan. 1 and March 31.": "December second, January first and March thirty-first.",
            "May 2026; December 32.": "May 2026; December 32.",
            "At 11:55 a.m. it opens. At 4 p.m. Eastern Time, it closes.":
                "At 11:55 [AM](/ˈA ˈɛm/) it opens. At 4 [PM](/pˈi ˈɛm/) Eastern Time, it closes.",
            "It begins at 7 p.m. Fans arrive early.": "It begins at 7 [PM](/pˈi ˈɛm/). Fans arrive early.",
            "From 9am to 5pm, daily.": "From 9 [AM](/ˈA ˈɛm/) to 5 [PM](/pˈi ˈɛm/), daily.",
            "I am ready. AM radio and PM duties.": "I am ready. AM radio and PM duties."})

    def test_date_ranges_and_slashes(self):
        self.check({
            "May 10-12, Sept. 5 and 12/5/2026.": "May tenth to twelfth, September fifth and December fifth, 2026.",
            "Soldiers march 2 miles. It may 10 times.": "Soldiers march 2 miles. It may 10 times.",
            "3/4 of them, 2 1/2 years, 24/7 and 9/11.":
                "three quarters of them, 2 and one half years, 24, 7 and 9, 11."})

    def test_money_and_units(self):
        self.check({
            "$1.5B-plus, $500M-a-year, $50K and $1.5bn-a-year.":
                "1.5 billion dollars-plus, 500 million dollars-a-year, 50 thousand dollars and "
                "1.5 billion dollars-a-year.",
            "The $20s and $3.5x.": "The $20s and $3.5x.",
            "$500 t-shirts, $100 m/m, $1.5bn and $500m.":
                "500 dollar t-shirts, 100 dollars m/m, 1.5 billion dollars and 500 million dollars.",
            "$2.4B, $3.5 million and $25.": "2.4 billion dollars, 3.5 million dollars and 25 dollars.",
            "$3.5 and $3.05 and $4.00.": "3 dollars and 50 cents and 3 dollars and 5 cents and 4 dollars.",
            "$1, $1.01 and a $1.5-billion deal": "1 dollar, 1 dollar and 1 cent and a 1.5 billion dollar deal",
            "a $255 million contract": "a 255 million dollar contract",
            "C$10 and A$20.": "C$10 and A$20.",
            "32°F, 15 mph, 52% and 0.40%.":
                "32 degrees Fahrenheit, 15 miles per hour, 52 percent and 0.4 percent.",
            "401(k) plans and 401 (K)s.": "four-oh-one [K](/kˈA/) plans and four-oh-one [Ks](/kˈAz/)."})

    def test_sports(self):
        self.check({
            "a 9-3 record and a 9-3-1 record": "a record of 9 wins and 3 losses and a record of 9 wins and 3 losses and 1 tie",
            "The 3-8 Saints and 9–3 Chiefs. A 34-17 victory.": "The 3 and 8 Saints and 9 and 3 Chiefs. A 34-17 victory.",
            "1:01 left; 0:30 to go; 2:00 remaining.": "1 minute and 1 second left; 30 seconds to go; 2 minutes remaining.",
            "He hit .249, then .305. They are above .500.": "He hit 2 49, then 3 oh 5. They are above 5 hundred."})

    def test_names_and_numerals(self):
        self.check({
            "King Charles III met Joe Milton III. Super Bowl LX; World War II; Title IX.":
                "King Charles the third met Joe Milton the third. Super Bowl 60; World War 2; Title 9.",
            "MI6, I agree, IV therapy, Super Bowl IIX.": "MI6, I agree, IV therapy, Super Bowl IIX.",
            "Class C shares, Medicare Part D and Type C. Phase III. Grand Theft Auto VI.":
                "Class C shares, Medicare Part D and Type C. Phase 3. Grand Theft Auto 6.",
            "On Monday X announced it. In Kansas I saw rain.": "On Monday X announced it. In Kansas I saw rain.",
            "Martin Luther King Jr. Day is Monday.": "Martin Luther King Junior Day is Monday.",
            "Demetrius Knight Jr. did not practice": "Demetrius Knight Junior did not practice",
            "He praised King Jr. Then he left.": "He praised King Junior. Then he left.",
            "A resume featuring wins. Play will resume.": "A résumé featuring wins. Play will resume."})

    def test_initials(self):
        self.check({
            "The CEO's ETFs rose.": "The [CEO's](/sˈi ˈi ˈOz/) [ETFs](/ˈi tˈi ˈɛfs/) rose.",
            "A 2.35 ERA. The Equal Rights Amendment (ERA).":
                "A 2.35 [ERA](/ˈi ˈɑɹ ˈA/). The Equal Rights Amendment ([ERA](/ˈi ˈɑɹ ˈA/)).",
            "No. 4 in the poll. No. That is wrong.": "number 4 in the poll. No. That is wrong.",
            "AI tools, AIs, AI's role, AI-focused and OpenAI. Ai Weiwei.":
                "[AI](/ˌAˈI/) tools, [AIs](/ˌAˈIz/), [AI's](/ˌAˈIz/) role, [AI](/ˌAˈI/)-focused and OpenAI. Ai Weiwei."})

    def test_word_list(self):
        self.check({
            "Kelce, KELCE and Kelceville.": "[Kelce](/kˈɛlsi/), [KELCE](/kˈɛlsi/) and Kelceville.",
            "Notre Dame and Notre-Dame": "[Notre Dame](/nˈOɾəɹ dˈAm/) and [Notre-Dame](/nˈOɾəɹ dˈAm/)",
            "Restaurants closed. One restaurant’s chef. A restaurateur.":
                "[Restaurants](/ɹˈɛstɹˌɑnts/) closed. One [restaurant’s](/ɹˈɛstɹˌɑnts/) chef. A restaurateur.",
            "Xi's aides met Xi. The starting XI's flight to Xi'an.":
                "[Xi's](/ʒˈiz/) aides met [Xi](/ʒˈi/). The starting XI's flight to Xi'an.",
            "S&P's best": "[S&P's](/ˈɛs ænd pˈiz/) best",
            "Uber Eats and Kelce's own": "[Uber](/ˈubəɹ/) Eats and [Kelce's](/kˈɛlsiz/) own"}, WORDS)

    def test_every_listed_word_is_used(self):
        for word, entry in WORDS.items():
            with self.subTest(word):
                self.assertEqual(spoken.pronounce(f"Then {word} spoke.", WORDS),
                                 f"Then [{word}](/{entry['phonemes']}/) spoke.")

    def test_names_with_hyphens(self):
        words = {"Smith-Jones": {"phonemes": "bˈi"}}
        self.assertEqual(spoken.pronounce("Smith-Jones and Smith Jones's", words),
                         "[Smith-Jones](/bˈi/) and [Smith Jones's](/bˈiz/)")

    def test_count_ignores_sound_spellings(self):
        self.assertEqual(spoken.count("[Notre Dame](/nˈOɾəɹ dˈAm/) won twice."), 4)

    def test_bad_word_list_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "words.json"
            for bad in ("", "{}", "[1]", '{"x": {}}', '{"x": {"phonemes": "QQ"}}', '{"a]b": {"phonemes": "b"}}'):
                file.write_text(bad)
                with self.subTest(bad), self.assertRaises(ValueError):
                    spoken.load_words(file)


class Shows(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "episodes").mkdir()
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def show(self, **settings):
        settings = {"name": "Show", "description": "About it", "address": ADDRESS, "voice": "am_liam", **settings}
        (self.folder / "show.json").write_text(json.dumps(settings))
        return show.load(self.folder)

    def write(self, name, text):
        (self.folder / "episodes" / name).write_text(text if isinstance(text, str) else json.dumps(text))

    def site(self, a_show, live, request=None, seconds=600):
        """Build a site with pretend audio and return (episodes recorded, feed entries)."""
        recorded = []

        def record(episode, audio):
            recorded.append(episode.name)
            audio.write_bytes(b"new")
            return seconds
        output = self.folder / f"site{len(list(self.folder.glob('site*')))}"
        with mock.patch.object(feed, "fetch", return_value=b"new"):
            feed.build(a_show, output, live, feed.choose(a_show, live, request), record)
        self.output = output
        return recorded, list(feed.ET.parse(output / "feed.xml").iterfind("./channel/item"))

    def live(self, items):
        return {i.find("enclosure").get("url").rsplit("/", 1)[1][:-4]: i for i in items}

    def test_settings_are_checked(self):
        for bad in ({"voice": "liam"}, {"address": ADDRESS + "/"}, {"new_episodes": "sometimes"}, {"vioce": "x"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.show(**bad)

    def test_text_script(self):
        a_show = self.show(opening="Here is {date}.", closing="Bye.", episode_title="Morning Show: {date}")
        self.write("2026-12-07.md", TEXT)
        episode = script.read(a_show, "2026-12-07")
        self.assertEqual(episode.title, "Morning Show: Monday, December 7, 2026")
        self.assertEqual(episode.summary, "Good morning. Markets were calm.")
        self.assertEqual([(p.pause, p.text) for p in episode.spoken], [
            ("", "Here is Monday, December 7, 2026."), ("", "Good morning. Markets were calm."),
            ("section", "Markets and Economy."), ("story", "Stocks drift."),
            ("", "The S&P 500 rose 0.40 percent, Reuters says."), ("", "Chiefs, record 9 and 3."), ("", "Bye.")])
        notes = feed.show_notes(episode)
        self.assertIn('<p><b>Markets &amp; Economy</b></p><ul><li>Stocks drift (<a href="https://example.com/inline">', notes)
        self.assertIn('; <a href="https://example.com/a">Reuters</a>; <a href="https://example.com/b">AP</a>)</li>', notes)

    def test_headings_that_are_questions(self):
        self.write("2026-12-07.md", "# Hello\n\n## News\n\n### Is it over?\n\nYes.\n")
        self.assertEqual([p.text for p in script.read(self.show(), "2026-12-07").spoken],
                         ["Hello.", "News.", "Is it over?", "Yes."])

    def test_json_script(self):
        self.write("2026-12-07.json", JSON)
        episode = script.read(self.show(), "2026-12-07")
        self.assertEqual([(p.pause, p.text) for p in episode.spoken],
                         [("", "Hello."), ("", "Welcome."), ("story", "One."), ("", "Two."), ("story", "Goodbye.")])
        self.assertIn('<ol><li>Is it over? (<a href="https://www.wsj.com/a">WSJ: Greg Ip</a>; '
                      '<a href="https://apnews.com/b">AP</a>)</li></ol>', feed.show_notes(episode))

    def test_incomplete_json_script(self):
        story = JSON["stories"][0]
        for change in ({"intro": ""}, {"stories": []}, {"stories": [story, story]},
                       {"stories": [{**story, "sources": []}]}, {"stories": [{**story, "narration": " "}]},
                       {"stories": [{**story, "sources": [{"label": "X", "url": "http://x.com"}]}]}):
            self.write("2026-12-07.json", {**JSON, **change})
            with self.subTest(change), self.assertRaises(ValueError):
                script.read(self.show(), "2026-12-07")

    def test_corrections(self):
        self.write("2026-12-07.json", JSON)
        self.write("2026-12-07.corrections", "It was Tuesday.")
        self.assertIn("<p><b>Correction:</b> It was Tuesday.</p>",
                      feed.show_notes(script.read(self.show(), "2026-12-07")))

    def test_every_script_show(self):
        a_show = self.show(episode_id="show-{episode}", keep=2)
        for day in (5, 6):
            self.write(f"2026-12-0{day}.json", JSON)
        recorded, items = self.site(a_show, {})
        self.assertEqual(recorded, ["2026-12-06", "2026-12-05"])
        self.write("2026-12-07.json", JSON)
        recorded, items = self.site(a_show, self.live(items))
        self.assertEqual(recorded, ["2026-12-07"])          # published episodes are never recorded again
        self.assertEqual([i.findtext("guid") for i in items], ["show-2026-12-07", "show-2026-12-06"])
        self.assertEqual(feed.differences(a_show, self.output, self.live(items)), ([], []))

    def test_on_request_show(self):
        a_show = self.show(new_episodes="on request")
        for name in ("2026-12-05", "2026-12-06", "2026-12-06-v2"):
            self.write(name + ".json", JSON)
        (self.folder / "publish-request.json").write_text('{"episode": "2026-12-06", "first_episode": true}')
        self.assertEqual(feed.request(a_show), ("2026-12-06", True))
        recorded, items = self.site(a_show, {}, "2026-12-06")
        self.assertEqual(recorded, ["2026-12-06"])          # the other scripts weren't asked for
        self.assertEqual(items[0].findtext("guid"), ADDRESS + "/episodes/2026-12-06.mp3")
        recorded, items = self.site(a_show, self.live(items), "2026-12-06-v2")
        self.assertEqual(recorded, ["2026-12-06-v2"])       # a second episode on one day comes first
        self.assertEqual([i.findtext("pubDate") for i in items],
                         ["Sun, 06 Dec 2026 07:01:00 -0600", "Sun, 06 Dec 2026 07:00:00 -0600"])
        self.assertEqual(self.site(a_show, self.live(items), "2026-12-06")[0], [])
        with self.assertRaises(FileNotFoundError):
            feed.choose(a_show, {}, "2026-12-09")

    def test_episode_without_a_script_stays(self):
        a_show = self.show()
        self.write("2026-12-05.json", JSON)
        _, items = self.site(a_show, {})
        (self.folder / "episodes" / "2026-12-05.json").unlink()
        self.assertEqual(len(self.site(a_show, self.live(items))[1]), 1)

    def test_missing_or_empty_feed_stops(self):
        a_show = self.show()
        with mock.patch.object(feed, "fetch", return_value=None):
            self.assertEqual(feed.live_episodes(a_show, first_episode=True), {})
            with self.assertRaises(RuntimeError):
                feed.live_episodes(a_show)
        with mock.patch.object(feed, "fetch", return_value=b"<rss><channel/></rss>"), \
                self.assertRaises(RuntimeError):
            feed.live_episodes(a_show, first_episode=True)

    def test_new_show_needs_no_feed(self):
        self.write("2026-12-05.json", JSON)
        with mock.patch.object(feed, "fetch", return_value=None):
            self.assertEqual(feed.live_episodes(self.show()), {})               # its first script
            self.write("2026-12-06.json", JSON)
            self.assertEqual(feed.live_episodes(self.show(online=False)), {})   # not online yet
            with self.assertRaises(RuntimeError):
                feed.live_episodes(self.show())

    def test_starter_kit(self):
        starter = Path(__file__).resolve().parent.parent / "starter"
        with self.assertRaisesRegex(ValueError, "blanks"):
            show.load(starter)
        settings = json.loads((starter / "show.json").read_text())
        self.assertFalse(settings["online"])
        a_show = self.show(**{**settings, "name": "New", "description": "About", "address": ADDRESS})
        self.write("2026-12-05.json", (starter / "example-script.json").read_text())
        self.assertEqual(self.site(a_show, {})[0], ["2026-12-05"])

    def test_address_must_match_the_repository(self):
        with mock.patch.dict("os.environ", GITHUB_REPOSITORY="example/other"), self.assertRaises(SystemExit):
            commands.publish(self.show(), None)

    def test_dropped_downloads_are_tried_again(self):
        good = mock.MagicMock()
        good.__enter__.return_value.read.return_value = b"all of it"
        busy = feed.HTTPError("https://x", 429, "busy", None, None)
        drops = [feed.IncompleteRead(b"part"), ConnectionResetError(), busy, good]
        with mock.patch.object(feed, "urlopen", side_effect=drops), mock.patch("time.sleep"):
            self.assertEqual(feed.fetch("https://x"), b"all of it")
        refused = feed.HTTPError("https://x", 403, "no", None, None)
        with mock.patch.object(feed, "urlopen", side_effect=refused), self.assertRaises(feed.HTTPError):
            feed.fetch("https://x")

    def test_live_feed_is_never_a_saved_copy(self):
        self.write("2026-12-05.json", JSON)
        with mock.patch.object(feed, "fetch", return_value=None) as fetch:
            feed.live_episodes(self.show())
            feed.live_episodes(self.show())
        first, second = (call.args[0] for call in fetch.call_args_list)
        self.assertTrue(first.startswith(ADDRESS + "/feed.xml?fresh="))
        self.assertNotEqual(first, second)

    def test_recording_that_fails_the_length_check_is_kept(self):
        self.write("2026-12-05.json", JSON)
        here = os.getcwd()
        os.chdir(self.folder)
        self.addCleanup(os.chdir, here)

        def recording(a_show, paragraphs, output, models):
            Path(output).write_bytes(b"too short")
            return 5, 1000
        arguments = mock.Mock(episode="", first_episode=False, output="site", models="")
        with mock.patch.object(feed, "fetch", return_value=None), \
                mock.patch.object(commands, "record_episode", recording), \
                mock.patch.dict("os.environ", GITHUB_REPOSITORY="", GITHUB_OUTPUT=""), \
                self.assertRaisesRegex(ValueError, "Not publishing"):
            commands.publish(self.show(), arguments)
        self.assertTrue((self.folder / "new-audio" / "2026-12-05.mp3").exists())

    def test_incomplete_download_stops(self):
        a_show = self.show()
        self.write("2026-12-05.json", JSON)
        _, items = self.site(a_show, {})
        with mock.patch.object(feed, "fetch", return_value=b"ne"), self.assertRaises(RuntimeError):
            feed.build(a_show, self.folder / "broken", self.live(items), ["2026-12-05"], None)

    def test_episode_names(self):
        for name in ("2026-12-31-v1", "2026-12-31-2", "2026-13-01", "20261231", "../2026-12-31"):
            with self.subTest(name), self.assertRaises(ValueError):
                self.show().published(name)

    def test_recording_length(self):
        measured, new = self.show(words_per_minute=175), self.show()
        for seconds in (520, 600, 680):
            voice.check_length(1750, seconds, measured)
        for seconds in (360, 500, 700, 900):        # a 10-minute script
            with self.subTest(seconds), self.assertRaises(ValueError):
                voice.check_length(1750, seconds, measured)
        voice.check_length(1750, 750, new)          # a new show's pace is a guess: about 140 is fine
        for seconds in (300, 1000):
            with self.subTest(seconds), self.assertRaises(ValueError):
                voice.check_length(1750, seconds, new)


if __name__ == "__main__":
    unittest.main()
