"""Offline DSP regression: generated test tone, no model/audio downloads."""
from pathlib import Path
import sys, tempfile, unittest, wave

import numpy as np
import soundfile as sf
from scipy.signal import periodogram
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "payload/app"))

from vieneu_studio_core import stretch_speech, render_audio, render_preview, History, validate_speed

RATE = 48000
TONE = (.15*np.sin(2*np.pi*217*np.arange(RATE*2)/RATE)).astype(np.float32)
SPEEDS = (0.65, 0.75, 1.0, 1.3, 1.5)


def dominant_frequency(x):
    f, p = periodogram(x[4800:-4800], RATE)
    return float(f[np.argmax(p)])


class Engine:
    def __init__(self):
        self.calls = []

    def infer(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return TONE

    def save(self, audio, path):
        sf.write(path, audio, RATE, format="WAV", subtype="PCM_16")


class SpeedTests(unittest.TestCase):
    def test_pitch_and_length(self):
        self.assertIs(stretch_speech(TONE, RATE, 1), TONE)
        for speed in (0.65, 0.75, 0.9, 1.1, 1.3, 1.5):
            with self.subTest(speed=speed):
                y = stretch_speech(TONE, RATE, speed)
                self.assertEqual(len(y), round(len(TONE)/speed))
                self.assertTrue(np.isfinite(y).all())
                self.assertLess(abs(dominant_frequency(y)-217), 2.0)

    def test_invalid_speeds(self):
        for speed in (float("nan"), float("inf"), 0.2, 2, "bad", None):
            with self.subTest(speed=speed):
                with self.assertRaises(ValueError):
                    validate_speed(speed)

    def test_default_preserves_waveform(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            hist = History(root)
            e = Engine()
            row, _ = render_audio(e, None, hist, text="QA test", label="QA", key="preset")
            with wave.open(str(hist.path(row["filename"]))) as wav:
                self.assertEqual(wav.getframerate(), RATE)
                self.assertEqual(wav.getnframes(), len(TONE))
            samples, rate = sf.read(hist.path(row["filename"]), dtype="float32")
            np.testing.assert_allclose(samples, TONE, atol=1/32768, rtol=0)
            self.assertEqual(rate, RATE)

    def test_all_vietnamese_modes_history_and_preview(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            hist = History(root)
            e = Engine()
            ref = root / "reference.wav"
            sf.write(ref, np.tile(TONE, 2), RATE)
            modes = [
                ("preset", dict(key="preset")),
                ("child", dict(key="child:boy:test")),
                ("clone", dict(sample=ref)),
                ("library", dict(sample=ref, library_key="clone:xyz")),
            ]
            for name, opts in modes:
                all_rows = []
                for speed in SPEEDS:
                    with self.subTest(mode=name, speed=speed):
                        row, _ = render_audio(e, None, hist, text="QA synthetic test", label="QA", speed=speed, **opts)
                        self.assertAlmostEqual(row["seconds"], 2/speed, places=3)
                        # Query a new History object each time: checks real SQLite persistence.
                        last = History(root).last()
                        self.assertEqual(last["filename"], row["filename"])
                        self.assertAlmostEqual(last["seconds"], 2/speed, places=3)
                        self.assertEqual(row["speed"], speed)
                        self.assertEqual(last["speed"], speed)
                        all_rows.append(row["filename"])
                        with wave.open(str(hist.path(row["filename"]))) as wav:
                            self.assertEqual(wav.getframerate(), RATE)
                            self.assertEqual(wav.getnframes(), round(len(TONE)/speed))
                self.assertEqual(len(set(all_rows)), len(SPEEDS))
                preview_opts = {k:v for k,v in opts.items() if k != "library_key"}
                paths = []
                for speed in (0.75, 1, 1.3):
                    path = render_preview(e, None, root, speed=speed, **preview_opts)
                    n = len(e.calls)
                    self.assertEqual(path, render_preview(e, None, root, speed=speed, **preview_opts))
                    self.assertEqual(len(e.calls), n)
                    with wave.open(str(path)) as wav:
                        self.assertEqual(wav.getnframes(), round(len(TONE)/speed))
                    paths.append(path)
                self.assertEqual(len(set(paths)), 3)

    def test_corrupt_cache_regenerates(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            e = Engine()
            p = render_preview(e, None, root, key="preset", speed=0.75)
            p.write_bytes(b"not a wav")
            n = len(e.calls)
            self.assertEqual(render_preview(e, None, root, key="preset", speed=0.75), p)
            self.assertEqual(len(e.calls), n+1)
            with wave.open(str(p)) as wav:
                self.assertEqual(wav.getframerate(), RATE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
