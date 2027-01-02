"""Record spoken paragraphs as an MP3 with the free Kokoro voice software."""
import subprocess
import tempfile
from pathlib import Path

import numpy as np

RATE = 24_000
LOUDNESS = "loudnorm=I=-16:TP=-1.5"   # the same volume for every show
BITRATE = "64k"


class Voice:
    def __init__(self, name, models, host_voice=None):
        from kokoro_onnx import Kokoro
        from misaki import en, espeak
        self.voices = {"narrator": name}
        if host_voice is not None:
            self.voices["host"] = host_voice
        self.kokoro = Kokoro(str(Path(models) / "kokoro-v1.0.onnx"), str(Path(models) / "voices-v1.0.bin"))
        available = self.kokoro.get_voices()
        for voice_name in self.voices.values():
            if voice_name not in available:
                raise ValueError(f"Kokoro has no voice called {voice_name}.")
        self.sounds = en.G2P(trf=False, british=False, fallback=espeak.EspeakFallback(british=False))
        self.silence = []

    def say(self, text, speaker):
        """Return the audio for one paragraph, without the silence around it."""
        phonemes, _ = self.sounds(text)
        audio, _ = self.kokoro.create(phonemes, voice=self.voices[speaker], speed=1.0, is_phonemes=True, trim=False)
        audio = np.asarray(audio, dtype=np.float32)
        if not audio.size or not np.isfinite(audio).all():
            raise ValueError(f"No valid audio for: {text[:80]}")
        trimmed = trim(audio)
        self.silence.append((audio.size - trimmed.size) / RATE)
        return trimmed


def trim(audio, step=240):
    """Drop near-silence from both ends so the pauses in show.json are exact."""
    blocks = audio[:audio.size // step * step].reshape(-1, step)
    level = np.sqrt((blocks ** 2).mean(axis=1))
    loud = np.flatnonzero(level > level.max(initial=0) / 1000)
    return audio[max(loud[0] - 2, 0) * step:(loud[-1] + 3) * step] if loud.size else audio


def record(spoken, voice, pauses, output):
    """Record each paragraph with its assigned speaker to an MP3 and return its length in seconds."""
    def silence(seconds):
        return np.zeros(int(RATE * seconds), dtype="<f4").tobytes()
    with tempfile.TemporaryDirectory() as folder:
        raw = Path(folder) / "narration.f32"
        with raw.open("wb") as audio:
            for number, paragraph in enumerate(spoken, 1):
                if number > 1 and paragraph.pause:
                    audio.write(silence(pauses[paragraph.pause]))
                audio.write(voice.say(paragraph.text, paragraph.speaker).astype("<f4").tobytes())
                audio.write(silence(pauses["paragraph"]))
                if number % 20 == 0 or number == len(spoken):
                    print(f"Recorded {number} of {len(spoken)} paragraphs.", flush=True)
            audio.write(silence(0.5))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", str(raw),
                        "-af", LOUDNESS, "-ar", str(RATE), "-ac", "1", "-codec:a", "libmp3lame", "-b:a", BITRATE,
                        str(output)], check=True)
    return length(output)


def length(audio):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                             str(audio)], capture_output=True, text=True, check=True)
    return round(float(result.stdout))


def check_length(words, seconds, show, minutes=None):
    """Stop if a recording is much shorter (cut off) or longer (garbled) than its script.

    Real episodes land within about 7% of a show's measured pace. A new show's pace is only a guess,
    so it gets a wide range until words_per_minute is set in show.json.
    """
    expected = words / (show.words_per_minute or 165) * 60
    low, high = (0.85, 1.15) if show.words_per_minute else (0.6, 1.5)
    print(f"Length check: {words:,} words, expected about {expected / 60:.1f} minutes, got {seconds / 60:.1f}. "
          f"Pace: {words / seconds * 60:.0f} words a minute.", flush=True)
    if not expected * low <= seconds <= expected * high:
        raise ValueError(f"The recording is {seconds / 60:.1f} minutes, but its script should take about "
                         f"{expected / 60:.1f}. Not publishing.")
    target = minutes or show.usual_minutes
    if target and abs(seconds - target * 60) > 180:
        print(f"::warning::This episode is {seconds / 60:.0f} minutes. The target was {target}.", flush=True)
