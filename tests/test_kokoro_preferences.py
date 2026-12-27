"""Malformed local Kokoro preferences recover independently and read-only."""
from pathlib import Path
import json
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "payload" / "app"
sys.path.insert(0, str(APP))
import kokoro_engine as kokoro

DEFAULT = {"favorites": [], "voice": "af_heart", "speed": 1.0}


class TestKokoroPreferences(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="sv251-kokoro-pref-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "kokoro-preferences.json"

    def check_raw(self, data, expected):
        self.path.write_bytes(data)
        self.assertEqual(kokoro.preferences(self.root), expected)
        self.assertEqual(self.path.read_bytes(), data, "reading must not rewrite the preference file")
        self.assertEqual({p.name for p in self.root.iterdir()}, {self.path.name})

    def check_json(self, data, expected):
        self.check_raw(json.dumps(data, ensure_ascii=False).encode("utf8"), expected)

    def test_missing_and_invalid_document(self):
        self.assertEqual(kokoro.preferences(self.root), DEFAULT)
        self.assertFalse(self.path.exists())
        for raw in (b"", b"{broken", b"\xff\xfe", b"[" * 1500 + b"]" * 1500):
            with self.subTest(data=raw[:16]):
                self.check_raw(raw, DEFAULT)

    def test_valid_windows_utf8_bom_keeps_values(self):
        valid=dict(favorites=["bf_lily"], voice="bm_fable", speed=1.25)
        self.check_raw(b"\xef\xbb\xbf" + json.dumps(valid).encode("utf8"), valid)

    def test_non_dictionary_root(self):
        for obj in (None, [], ["af_heart"], "string", 2, True):
            with self.subTest(obj=obj):
                self.check_json(obj, DEFAULT)

    def test_invalid_favorites_shape_retains_other_fields(self):
        for favorites in (None, "af_heart", {"af_heart": True}, False, 5):
            with self.subTest(favorites=favorites):
                self.check_json(dict(favorites=favorites, voice="bf_lily", speed=1.25),
                                dict(favorites=[], voice="bf_lily", speed=1.25))

    def test_mixed_favorites_filtered_in_stable_order(self):
        values = ["bf_lily", "child:girl:af_sky", None, {}, [], 4, "unknown",
                  "bf_lily", "af_heart", "child:boy:bm_fable"]
        expected = ["bf_lily", "child:girl:af_sky", "af_heart", "child:boy:bm_fable"]
        self.check_json(dict(favorites=values, voice="af_nova", speed=.85),
                        dict(favorites=expected, voice="af_nova", speed=.85))

    def test_invalid_voice_retains_other_fields(self):
        for voice in (None, [], {}, 1, True, "", "invalid", "kokoro:af_heart"):
            with self.subTest(voice=voice):
                self.check_json(dict(favorites=["af_heart"], voice=voice, speed=1.2),
                                dict(favorites=["af_heart"], voice="af_heart", speed=1.2))

    def test_invalid_speed_retains_other_fields(self):
        bad = (None, [], {}, False, True, "", "fast", .649, 1.501, -1, 0,
               float("nan"), float("inf"), float("-inf"), "nan", "Infinity", "-Infinity",
               "1e999", 10**400)
        for speed in bad:
            with self.subTest(speed=speed):
                self.check_json(dict(favorites=["bf_lily"], voice="child:girl:af_sky", speed=speed),
                                dict(favorites=["bf_lily"], voice="child:girl:af_sky", speed=1.0))

    def test_valid_numeric_speeds_and_voice_ids(self):
        for speed, value in ((.65,.65), (1,1.0), (1.5,1.5), ("0.75",.75), ("1.25",1.25)):
            with self.subTest(speed=speed):
                self.check_json(dict(favorites=["af_nova"], voice="bm_fable", speed=speed),
                                dict(favorites=["af_nova"], voice="bm_fable", speed=value))

    def test_missing_fields_are_independent(self):
        self.check_json(dict(voice="af_sky"), dict(favorites=[], voice="af_sky", speed=1.0))
        self.check_json(dict(speed=1.5), dict(favorites=[], voice="af_heart", speed=1.5))
        self.check_json(dict(favorites=["af_heart"]), dict(favorites=["af_heart"], voice="af_heart", speed=1.0))

    def test_explicit_save_still_persists_valid_data(self):
        valid = dict(favorites=["bm_fable", "child:boy:am_puck"], voice="bm_fable", speed=.75)
        kokoro.save_preferences(self.root, valid)
        self.assertEqual(kokoro.preferences(self.root), valid)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), valid)
        self.assertEqual({p.name for p in self.root.iterdir()}, {self.path.name})


if __name__ == "__main__":
    unittest.main(verbosity=2)
