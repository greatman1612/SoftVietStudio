"""Persistent-worker protocol and optional offline actual-model regression tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "payload" / "app"))
import kokoro_engine as k


class ProtocolTests(unittest.TestCase):
    def tearDown(self):
        k.close_worker()

    def test_framing_and_limit(self):
        obj = {"v": 1, "id": "abc", "text": "café ☀️\nnext"}
        self.assertEqual(k._decode(k._line(obj)), obj)
        for raw in (b"", b"{}", b"oops\n", b"[]\n", b"x"*(k.MAX_FRAME_BYTES+1)):
            with self.assertRaises(k._TransportError):
                k._decode(raw)
        with self.assertRaises(k._TransportError):
            k._line({"text": "x"*k.MAX_FRAME_BYTES})

    def test_runtime_override_keeps_personal_data_separate(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as model:
            with patch.dict(os.environ, {"KOKORO_DATA_DIR": model}):
                p=Path(model)
                (p/"kokoro-runtime").mkdir()
                (p/"kokoro-runtime"/k.READY).write_text("{}")
                md=k.model_dir(root); md.mkdir(parents=True)
                for name in k.FILES: (md/name).touch()
                (md/"espeak-ng-data").mkdir()
                self.assertTrue(k.ready(root))
                self.assertEqual(md, p.resolve()/"kokoro-model"/k.MODEL)
                self.assertEqual(k.preferences(root)["speed"],1.0)
                k.save_preferences(root,{"voice":"af_heart","speed":1.2,"favorites":[]})
                self.assertTrue((Path(root)/"kokoro-preferences.json").exists())
                self.assertFalse((p/"kokoro-preferences.json").exists())

    def test_one_retry_and_no_clobber(self):
        class Faulty:
            def __init__(self, crash): self.crash=crash
            def request(self, path, *args):
                path.write_bytes(b"partial")
                if self.crash: raise k._TransportError("unavailable")
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"))
                    w.writeframes(b"\x10\x10"*240)
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"sample.wav"; p.write_bytes(b"keep")
            with patch.object(k,"ready",return_value=True), patch.object(k,"_get_worker",side_effect=[Faulty(True), Faulty(False)]) as g:
                self.assertAlmostEqual(k.synthesize(root,p,"test","af_heart"),.01)
                self.assertEqual(g.call_count,2)
            p.write_bytes(b"keep")
            with patch.object(k,"ready",return_value=True), patch.object(k,"_get_worker",side_effect=[Faulty(True), Faulty(True)]) as g:
                with self.assertRaises(RuntimeError): k.synthesize(root,p,"test","af_heart")
                self.assertEqual(g.call_count,2)
                self.assertEqual(p.read_bytes(),b"keep")
            self.assertEqual(list(Path(root).iterdir()),[p])

    def test_application_failure_not_retried(self):
        class Broken:
            def request(self,*args): raise k._EngineError("generic")
        with tempfile.TemporaryDirectory() as root, patch.object(k,"ready",return_value=True), patch.object(k,"_get_worker",return_value=Broken()) as g:
            with self.assertRaises(k._EngineError):
                k.synthesize(root,Path(root)/"sample.wav","hello","af_heart")
            self.assertEqual(g.call_count,1)


@unittest.skipUnless(os.environ.get("KOKORO_TEST_ACTUAL"), "set KOKORO_TEST_ACTUAL to an installed model/runtime root")
class ActualModelTests(unittest.TestCase):
    def tearDown(self): k.close_worker()

    def test_idle_exit_and_orphan_eof(self):
        with patch.dict(os.environ, {"KOKORO_DATA_DIR":os.environ["KOKORO_TEST_ACTUAL"]}):
            root=os.environ["KOKORO_TEST_ACTUAL"]
            command=[sys.executable,str(Path(k.__file__).resolve()),"--persistent-worker",root,"us"]
            proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            try:
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=30),0)
            finally:
                if proc.poll() is None: proc.kill();proc.wait(timeout=5)
                proc.stdout.close()
            code=("import sys;sys.path.insert(0,sys.argv[1]);import kokoro_engine as k;"
                  "k.WORKER_IDLE_SECONDS=.25;k._persistent_main(sys.argv[2],'us')")
            proc=subprocess.Popen([sys.executable,"-c",code,str(Path(k.__file__).parent),root],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            try:
                self.assertEqual(proc.wait(timeout=30),0)
            finally:
                if proc.poll() is None: proc.kill();proc.wait(timeout=5)
                proc.stdin.close();proc.stdout.close()

    def test_reuse_region_speed_child_crash_and_legacy_cli(self):
        timings={}
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{"KOKORO_DATA_DIR":os.environ["KOKORO_TEST_ACTUAL"]}), patch.object(k,"WORKER_TIMEOUT_SECONDS",45):
            self.assertTrue(k.ready(root))
            p=Path(root)/"sound.wav"
            phrase="Welcome to Soft Viet Studio. Enjoy clear and natural storytelling."
            def speak(label,key,speed):
                print("KOKORO_TEST_STEP",label,flush=True)
                started=time.perf_counter()
                sec=k.synthesize(root,p,phrase,key,speed)
                timings[label]={"wall_seconds":round(time.perf_counter()-started,3),"wav_seconds":round(sec,3),"pid":k._active.process.pid}
                print(timings[label],flush=True)
                self.assertGreater(sec,.1)
                self.assertEqual(sec,k.wav_info(p))
                with wave.open(str(p),"rb") as w:
                    self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate()),(1,2,24000))
                    pcm=w.readframes(w.getnframes())
                    self.assertTrue(any(pcm))
                return sec
            speak("US-cold","af_heart",1.0)
            speak("US-warm","am_adam",1.0)
            self.assertEqual(timings["US-cold"]["pid"],timings["US-warm"]["pid"])
            slow=speak("US-slow","af_heart",.65)
            fast=speak("US-fast","af_heart",1.5)
            self.assertGreater(slow,fast)
            old=k._active.process
            speak("UK-cold","bf_emma",1.0)
            self.assertIsNotNone(old.poll())
            speak("UK-child","child:boy:bm_fable",1.0)
            self.assertEqual(timings["UK-cold"]["pid"],timings["UK-child"]["pid"])
            old=k._active.process; old.kill(); old.wait(timeout=5)
            speak("UK-recovered","bm_george",1.0)
            self.assertNotEqual(old.pid,k._active.process.pid)
            k.close_worker()
            # Old CLI remains compatible, with stdout not needed for legacy output.
            legacy=Path(root)/"legacy.wav"
            res=subprocess.run([sys.executable,str(Path(k.__file__).resolve()),"--worker",root,str(legacy)],
                input=json.dumps({"text":"Hello, this is a legacy worker test.","voice":"af_sky","speed":1}).encode(),
                capture_output=True, timeout=120)
            self.assertEqual(res.returncode,0)
            self.assertGreater(k.wav_info(legacy),.1)
            print("KOKORO_ACTUAL",json.dumps(timings),flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
