from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import json, sqlite3, sys, wave
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"payload"/"app"))
from vieneu_studio_core import History, render_audio
import test_gui_25 as fixture
from test_gui_25 import FakeEngine
import kokoro_engine as kokoro

def tiny_wav(p):
    with wave.open(str(p),"wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000);f.writeframes(b"\0\0"*80)

class StorageTests(TestCase):
    def test_legacy_history_and_two_directories_after_restart(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve(); h=History(root)
            old=root/"WAV"/"old.wav"; tiny_wav(old)
            row=dict(filename="old.wav",created="2026-01-01T12:00:00",mode="preset",voice_key="test",voice_label="Test",seconds=.01,reference_path=None,denoise=1)
            h.add(row)
            # Mimic existing 2.5.2 DB row without location.
            with closing(sqlite3.connect(h.db)) as db, db:
                db.execute("DELETE FROM render_locations WHERE filename='old.wav'")
            first=root/"external-A";h.configure_storage(first,"text")
            result,_=render_audio(FakeEngine(),None,h,text="Xin chào!",key="test",label="Test")
            a=first/result["filename"]
            self.assertEqual(a.with_suffix(".txt").read_text(encoding="utf8"),"Xin chào!")
            self.assertFalse(a.with_suffix(".json").exists())
            second=root/"external-B";h.configure_storage(second,"full")
            result,_=render_audio(FakeEngine(),None,h,text="Full export",key="test",label="Test")
            b=second/result["filename"]
            self.assertTrue(b.with_suffix(".txt").is_file())
            self.assertEqual(json.loads(b.with_suffix(".json").read_text(encoding="utf8"))["export_mode"],"full")
            h=History(root)
            self.assertEqual(h.wav,second.resolve())
            self.assertEqual(h.path(a.name),a.resolve())
            self.assertEqual(h.path(b.name),b.resolve())
            self.assertEqual(h.path(old.name),old)
            self.assertEqual(len(h.list()),3)
            self.assertIsNone(h.path("../outside.wav"))
            self.assertEqual(h.preview_dir,second/".voice-previews")
            h.configure_storage(second,"wav")
            result,_=render_audio(FakeEngine(),None,h,text="Only WAV",key="test",label="Test")
            c=second/result["filename"]
            self.assertTrue(c.is_file())
            self.assertFalse(c.with_suffix(".txt").exists())
            self.assertFalse(c.with_suffix(".json").exists())

    def test_kokoro_uses_same_export_and_history_settings(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve(); h=History(root)
            h.configure_storage(root/"english-output","full")
            def mocked(data,path,text,key,speed):
                with wave.open(str(path),"wb") as f:
                    f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000)
                    f.writeframes((b"\xe8\x03\x18\xfc"*12000))
            with patch.object(kokoro,"ready",return_value=True), patch.object(kokoro,"synthesize",side_effect=mocked):
                row,_=kokoro.render(root,h,"Hello local!","kokoro:af_heart","English voice",1.0)
            p=h.wav/row["filename"]
            self.assertEqual(p.with_suffix(".txt").read_text(encoding="utf8"),"Hello local!")
            self.assertEqual(json.loads(p.with_suffix(".json").read_text(encoding="utf8"))["mode"],"english")
            self.assertEqual(History(root).path(p.name),p.resolve())

    def test_config_corruption_and_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve(); h=History(root)
            h.storage_file.write_text("[]",encoding="utf8")
            self.assertEqual(History(root).wav,root/"WAV")
            with self.assertRaises(ValueError): h.configure_storage("relative","wav")
            h.configure_storage(root/"output","full")
            wav=h.wav/"example.wav";tiny_wav(wav)
            wav.with_suffix(".txt").write_text("Existing",encoding="utf8")
            row={}
            h.write_export_sidecars(wav,"Do not overwrite",row)
            self.assertEqual(wav.with_suffix(".txt").read_text(encoding="utf8"),"Existing")
            self.assertTrue(row["export_warning"])
            self.assertTrue(wav.is_file())

class StorageUiTest(fixture.StudioIntegration):
    # Run the actual Tk UI entry point and storage tab save.
    def test_storage_tab_export(self):
        target=self.folder/"new-output"
        self.app.storage_dir.set(str(target))
        self.app.storage_mode.set("WAV + nội dung (.txt)")
        def walk(w):
            for child in w.winfo_children():
                yield child
                yield from walk(child)
        button=next(w for w in walk(self.root) if w.winfo_class()=="TButton" and w.cget("text")=="Lưu cấu hình")
        button.invoke()
        self.assertEqual(self.app.history.wav,target.resolve())
        self.text("Kiểm tra lưu trữ.")
        self.app.render();self.wait_idle()
        self.assertFalse(self.error_mock.called)
        p=target/self.app.latest["filename"]
        self.assertTrue(p.is_file())
        self.assertEqual(p.with_suffix(".txt").read_text(encoding="utf8"),"Kiểm tra lưu trữ.")
if __name__=="__main__":main()
