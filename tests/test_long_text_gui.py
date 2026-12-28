"""Hidden Tk tests for long-text progress/cancellation; no real inference/GPU."""
from pathlib import Path
import sys
import tempfile
import threading
import time
import tkinter as tk
from unittest import TestCase, main
from unittest.mock import patch
import wave
import numpy as np
import soundfile as sf

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"payload"/"app"))
from vieneu_studio import Studio, ENGLISH
from vieneu_studio_core import MAX_JOB_CHARS
import kokoro_engine as k

class Engine:
    def __init__(self):
        self.calls=[]
        self.started=threading.Event()
        self.release=threading.Event();self.release.set()
    def get_preset_voice(self,key):
        return dict(gender="male",region="Trung",style="tu_nhien",featured=True)
    def infer(self,text,**opts):
        self.calls.append(text);self.started.set()
        if not self.release.wait(10):raise RuntimeError("test fixture timeout")
        t=np.arange(4800)/48000
        return (.08*np.sin(2*np.pi*220*t)).astype(np.float32)
    def save(self,audio,path):
        sf.write(path,audio,48000,subtype="PCM_16",format="WAV")

class LongTextGUI(TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(prefix="sv-long-gui-")
        self.addCleanup(self.folder.cleanup)
        self.root=tk.Tk();self.root.withdraw();self.addCleanup(self.destroy)
        self.engine=Engine()
        for target,kw in (("winsound.PlaySound",{}),("tkinter.messagebox.showwarning",{}),
                          ("tkinter.messagebox.showerror",{}),("kokoro_engine.ready",{"return_value":True})):
            p=patch(target,**kw);mock=p.start();self.addCleanup(p.stop)
            if "showerror" in target:self.errors=mock
        self.app=Studio(self.root,Path(self.folder.name),
                        lambda:(self.engine,None,[("Test Voice","qa")]))
        self.wait_idle()
        self.assertFalse(self.errors.called)
    def destroy(self):
        try:
            self.engine.release.set()
            if hasattr(self,"app"):self.root.after_cancel(self.app.poll_timer)
            self.root.destroy()
        except tk.TclError:pass
    def wait_until(self,condition,timeout=15):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            self.root.update()
            if condition():return
            time.sleep(.01)
        self.fail("UI did not complete expected event")
    def wait_idle(self):
        self.wait_until(lambda:self.app.busy is None)
    def text(self,value):
        self.app.editor.delete("1.0","end");self.app.editor.insert("1.0",value)
        self.app.editor.edit_modified(True);self.app.count_text()
    def test_txt_import_over_editor_limit_and_single_file(self):
        path=Path(self.folder.name)/"long-script.txt"
        path.write_text("x"*101000,encoding="utf8")
        with patch("tkinter.filedialog.askopenfilename",return_value=str(path)):
            self.app.pick_text_file()
        self.assertEqual(len(self.app.file_text),101000)
        self.assertEqual(self.app.file_format.get(),"FLAC")
        self.assertEqual(str(self.app.editor.cget("state")),"disabled")
        self.app.render();self.wait_idle()
        self.assertFalse(self.errors.called)
        rows=self.app.history.list()
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]["filename"].endswith(".flac"))
        self.assertEqual(float(self.app.render_progress.cget("value")),1.0)
        self.app.clear_text_file()
        self.assertIsNone(self.app.file_text)
        self.assertEqual(str(self.app.editor.cget("state")),"normal")

    def test_limit_counter_and_long_vietnamese_success(self):
        self.text("a"*MAX_JOB_CHARS)
        self.assertEqual(self.app.counter.get(),"100.000 / 100.000 ký tự")
        self.assertEqual(str(self.app.generate.cget("state")),"normal")
        self.text("a"*(MAX_JOB_CHARS+1))
        self.assertEqual(str(self.app.generate.cget("state")),"disabled")
        self.text("a"*7000)
        self.app.render();self.wait_idle()
        self.assertFalse(self.errors.called)
        self.assertGreater(len(self.engine.calls),1)
        self.assertEqual("".join(self.engine.calls),"a"*7000)
        self.assertEqual(len(self.app.history.list()),1)
        self.assertEqual(float(self.app.render_progress.cget("value")),1.0)
        self.assertEqual(str(self.app.cancel_btn.cget("state")),"disabled")
    def test_progress_keeps_busy_and_cancel_does_not_publish(self):
        self.text("x"*7200)
        self.engine.release.clear()
        self.app.render()
        self.wait_until(lambda:self.engine.started.is_set())
        self.wait_until(lambda:"Đang tạo đoạn" in self.app.status.get())
        self.assertEqual(self.app.busy,"render")
        self.assertEqual(str(self.app.generate.cget("state")),"disabled")
        self.assertEqual(str(self.app.cancel_btn.cget("state")),"normal")
        self.app.cancel_btn.invoke()
        self.assertTrue(self.app.render_cancel.is_set())
        self.assertEqual(self.app.busy,"render")
        self.assertIn("Đang hủy",self.app.status.get())
        self.engine.release.set()
        self.wait_idle()
        self.assertIn("Đã hủy",self.app.status.get())
        self.assertEqual(len(self.engine.calls),1)
        self.assertFalse(self.app.history.list())
        self.assertFalse(list(self.app.history.wav.glob(".render-*")))
        self.assertFalse(self.errors.called)
        self.assertEqual(str(self.app.generate.cget("state")),"normal")
    def test_progress_is_global_measured_and_holds_100_until_export(self):
        self.text("a"*7200)
        original=self.engine.infer
        third=threading.Event();resume=threading.Event()
        saving=threading.Event();allow_save=threading.Event()
        actual_sidecars=self.app.history.write_export_sidecars
        def infer(text,**options):
            if len(self.engine.calls)==2:
                third.set()
                if not resume.wait(10):raise RuntimeError("test timeout")
            time.sleep(.15)
            return original(text,**options)
        def sidecars(*args):
            saving.set()
            if not allow_save.wait(10):raise RuntimeError("test timeout")
            return actual_sidecars(*args)
        self.addCleanup(resume.set);self.addCleanup(allow_save.set)
        with patch.object(self.engine,"infer",side_effect=infer),patch.object(self.app.history,"write_export_sidecars",side_effect=sidecars):
            self.app.render()
            try:
                self.wait_until(lambda:third.is_set() and self.app.render_done==2)
                self.assertEqual(self.app.render_total,4)
                self.assertEqual(self.app.render_percent.get(),"47%")
                self.assertAlmostEqual(float(self.app.render_progress.cget("value")),.47)
                self.assertIn("3/4",self.app.render_detail.get())
                self.assertIn("Còn lại: ~",self.app.render_time.get())
                self.app.tabs.select(self.app.library_tab);self.root.update()
                self.assertNotEqual(self.app.render_progress.winfo_parent(),str(self.app.create_tab))
                self.assertEqual(self.app.busy,"render")
                resume.set()
                self.wait_until(lambda:saving.is_set() and self.app.render_phase=="history")
                self.assertEqual(self.app.render_percent.get(),"99%")
                self.assertEqual(str(self.app.cancel_btn.cget("state")),"disabled")
                self.assertEqual(self.app.busy,"render")
                allow_save.set();self.wait_idle()
                self.assertEqual(self.app.render_percent.get(),"100%")
                self.assertIn("4/4",self.app.render_detail.get())
                self.assertEqual(self.app.render_started,None)
                self.assertIn("Còn lại: 00:00",self.app.render_time.get())
                self.assertTrue(self.app.history.path(self.app.latest["filename"]).is_file())
                self.assertFalse(self.errors.called)
            finally:
                resume.set();allow_save.set()

    def test_failed_partial_job_does_not_show_success(self):
        self.text("a"*7200)
        original=self.engine.infer
        def infer(text,**opts):
            if self.engine.calls:raise RuntimeError("fixture failure")
            return original(text,**opts)
        with patch.object(self.engine,"infer",side_effect=infer):
            self.app.render();self.wait_idle()
        self.assertEqual(self.app.render_percent.get(),"23%")
        self.assertEqual(self.app.render_phase,"error")
        self.assertIn("thất bại",self.app.render_detail.get())
        self.assertFalse(self.app.history.list())
        self.assertTrue(self.errors.called)

    def test_english_long_job_uses_same_worker_voice_speed(self):
        self.app.mode.set(ENGLISH);self.app.switch_mode()
        self.text("a"*8500);self.app.speed.set(".75")
        calls=[]
        def synth(data,path,text,key,speed):
            calls.append((text,key,speed))
            with wave.open(str(path),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000)
                w.writeframes(np.full(2400,1000,dtype="<i2").tobytes())
            return .1
        with patch.object(k,"synthesize",side_effect=synth):
            self.app.render();self.wait_idle()
        self.assertEqual("".join(x[0] for x in calls),"a"*8500)
        self.assertGreater(len(calls),1)
        self.assertTrue(all(x[1]==calls[0][1] and x[2]==.75 for x in calls))
        self.assertEqual(len(self.app.history.list()),1)
        self.assertEqual(self.app.latest["mode"],"english")
        self.assertEqual(self.app.latest["speed"],.75)
        self.assertFalse(self.errors.called)

if __name__=="__main__":main(verbosity=2)
