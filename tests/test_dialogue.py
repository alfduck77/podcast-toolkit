"""The same checks apply to a solo reading and to a host and narrator."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from podcast import __main__ as commands, feed, script, show, voice


class Dialogue(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "episodes").mkdir()
        self.settings = dict(folder=self.root, name="Test", description="Test",
                             address="https://example.org/test", voice="am_michael")
        self.show = show.Show(**self.settings, host_voice="af_heart", pauses={"story": 2.2})
        self.data = json.loads((Path(__file__).parents[1] / "starter/example-dialogue.json").read_text())

    def read(self, settings=None):
        (self.root / "episodes/2027-01-02.json").write_text(json.dumps(self.data))
        return script.read(settings or self.show, "2027-01-02")

    def test_roles_and_story_pauses(self):
        episode = self.read()
        self.assertEqual([p.speaker for p in episode.spoken],
                         ["host", "host", "narrator", "narrator", "host", "narrator", "host"])
        self.assertEqual([p.pause for p in episode.spoken], ["", "story", "", "", "", "", "story"])
        self.assertIn("The last seat", feed.show_notes(episode))
        self.assertNotIn("Michael", feed.show_notes(episode))

    def test_optional_host_does_not_change_old_scripts(self):
        self.data.update(intro="Hello.", outro="Goodbye.")
        self.data["stories"][0]["narration"] = "One.\n\nTwo."
        self.assertEqual(self.read(), self.read(show.Show(**self.settings)))
        self.assertTrue(all(p.speaker == "narrator" for p in self.read().spoken))
        text = script.from_text(self.show, "2027-01-02", "# Title\n\nNews.", "", "")
        self.assertTrue(all(p.speaker == "narrator" for p in text.spoken))

    def test_missing_or_invalid_host(self):
        with self.assertRaisesRegex(ValueError, "host_voice"):
            self.read(show.Show(**self.settings))
        for invalid in ("am_michael", "heart", 7, ""):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                show.Show(**self.settings, host_voice=invalid)

    def test_bad_turns_fail_before_recording(self):
        for invalid in ([], {}, [None], ["Hello."], [{"speaker": "host"}],
                        [{"speaker": "guest", "text": "Hi."}], [{"speaker": "host", "text": " "}],
                        [{"speaker": "host", "text": "Hi.", "speed": 2}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.data["stories"][0]["narration"] = invalid
                self.read()

    def test_recording_switches_voices_without_extra_pauses(self):
        kokoro, misaki = mock.Mock(), mock.Mock()
        model = kokoro.Kokoro.return_value
        model.get_voices.return_value = ["am_michael", "af_heart"]
        misaki.en.G2P.return_value.side_effect = lambda text: (text, None)
        tone = 0.1 * np.sin(2 * np.pi * 440 * np.arange(6000) / voice.RATE)
        model.create.return_value = (tone, voice.RATE)
        output = self.root / "test.mp3"
        lines = [script.Paragraph("", "Hello.", "host"), script.Paragraph("", "One answer."),
                 script.Paragraph("story", "Another question?", "host")]
        with mock.patch.dict(sys.modules, kokoro_onnx=kokoro, misaki=misaki):
            _, count = commands.record_episode(self.show, lines, output, self.root)
            kokoro.Kokoro.assert_called_once()
            model.get_voices.return_value = ["am_michael"]
            with self.assertRaisesRegex(ValueError, "af_heart"):
                voice.Voice("am_michael", self.root, "af_heart")
        self.assertEqual(count, 5)
        self.assertEqual([c.kwargs["voice"] for c in model.create.call_args_list],
                         ["af_heart", "am_michael", "af_heart"])
        self.assertTrue(all(c.kwargs["speed"] == 1.0 for c in model.create.call_args_list))
        self.assertEqual([c.args[0] for c in model.create.call_args_list],
                         ["Hello.", "One answer.", "Another question?"])
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(output), "-f", "f32le", "-"])
        gaps = np.diff(np.flatnonzero(abs(np.frombuffer(raw, dtype="<f4")) > .006)) / voice.RATE
        np.testing.assert_allclose(gaps[gaps > .2], [.8, 3.0], atol=.03)
