"""Hidden, offline Tk integration: exercises the public Studio entry point.

No live model, network, audio device, private history, or Windows input is used.
"""
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
from datetime import datetime
import sys
import tempfile
import time
import wave
import tkinter as tk
import numpy as np
import soundfile as sf

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"payload"/"app"))
from vieneu_studio import Studio, ALL, PRESET, CLONE, LIBRARY, ENGLISH, STUDIO_VERSION
from vieneu_studio_core import History
from vieneu_studio_ui_history import format_speed
import kokoro_engine as kokoro

class FakeEngine:
    def get_preset_voice(self,key):
        return dict(gender="male",region="Trung",style="tu_nhien",featured=True)
    def infer(self,text,**options):
        t=np.arange(48000*2)/48000
        return (.06*np.sin(2*np.pi*200*t)).astype(np.float32)
    def save(self,audio,path):
        sf.write(path,audio,48000,subtype="PCM_16")

def make_sample(path):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        t=np.arange(16000*4)/16000; w.writeframes((3000*np.sin(2*np.pi*200*t)).astype("<i2").tobytes())
    return path

class StudioIntegration(TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="sv25-hidden-gui-")
        self.folder=Path(self.tmp.name)
        self.ref=make_sample(self.folder/"consented-test.wav")
        self.root=tk.Tk(); self.root.withdraw()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.destroy_root)
        self.play=patch("winsound.PlaySound"); self.play.start();self.addCleanup(self.play.stop)
        self.ready=patch.object(kokoro,"ready",return_value=True)
        self.ready.start();self.addCleanup(self.ready.stop)
        self.warning=patch("tkinter.messagebox.showwarning");self.warning.start();self.addCleanup(self.warning.stop)
        self.error=patch("tkinter.messagebox.showerror");self.error_mock=self.error.start();self.addCleanup(self.error.stop)
        self.app=Studio(self.root,self.folder,lambda:(FakeEngine(),None,[("Test Voice","test")]))
        self.wait_idle()
        self.assertIsNotNone(self.app.engine)
        self.assertFalse(self.error_mock.called)
    def destroy_root(self):
        try:
            if hasattr(self,"app"): self.root.after_cancel(self.app.poll_timer)
            self.root.destroy()
        except tk.TclError: pass
    def wait_idle(self):
        end=time.monotonic()+15
        while time.monotonic()<end:
            self.root.update()
            if self.app.busy is None:
                return
            time.sleep(.01)
        self.fail("UI worker did not return to idle")
    def change_mode(self,mode):
        self.app.mode.set(mode)
        self.app.switch_mode()
        self.root.update()
        self.assertEqual(str(self.app.speed_combo.cget("state")),"readonly")
    def text(self,value):
        self.app.editor.delete("1.0","end")
        self.app.editor.insert("1.0",value)
        self.app.editor.edit_modified(True)
        self.app.count_text()
    def test_theme_persistence_and_native_controls(self):
        import json
        app=self.app
        self.assertEqual(app.theme_name,"dark")
        app.toggle_theme()
        self.assertEqual(app.theme_name,"light")
        self.assertEqual(app.theme_preference(),"light")
        self.assertEqual(app.editor.cget("background"),app.PALETTES["light"]["field"])
        self.assertTrue(app.generate.winfo_manager())
        app.toggle_theme()
        self.assertEqual(json.loads((self.folder/"studio-ui.json").read_text())["theme"],"dark")
        self.assertEqual(app.theme_name,"dark")

    def test_update_notice_does_not_release_render_lock(self):
        app=self.app
        app.busy="render"
        app.events.put(("update_result",{"status":"available","tag":"v2.8.0","version":"2.8.0"}))
        # poll() is already scheduled; allow it to process without starting a model.
        end=time.monotonic()+3
        while time.monotonic()<end and app.update_result is None:
            self.root.update();time.sleep(.01)
        self.assertEqual(app.busy,"render")
        self.assertIn("2.8.0",app.update_notice.get())
        self.assertEqual(app.update_banner.winfo_manager(),"pack")
        with patch.object(app,"open_contact") as opened:
            app.open_update_page()
            opened.assert_called_once_with("https://github.com/greatman1612/SoftVietStudio/releases/tag/v2.8.0")
        app.defer_update()
        self.assertEqual(app.update_banner.winfo_manager(),"")
        app.busy=None
        app.update_auto.set(False);app.set_auto_update()
        self.assertFalse(app.update_settings["auto"])
        with patch.object(app,"check_updates") as check:app.start_auto_update();check.assert_not_called()

    def test_donate_dialog_and_asset(self):
        app=self.app
        self.assertEqual(str(app.donate_btn.cget("style")),"Donate.TButton")
        app.donate()
        self.assertTrue(app.donate_dialog.winfo_exists())
        self.assertTrue(hasattr(app.donate_dialog,"qr_image"))
        self.assertGreater(app.donate_dialog.qr_image.width(),150)
        app.donate_dialog.destroy()
        self.root.update()

    def test_public_entrypoint_layout_and_local_history(self):
        self.assertEqual(STUDIO_VERSION,"2.6.4")
        self.assertIn("2.6.4",self.root.title())
        self.assertEqual(self.root.state(),"withdrawn")
        self.app.about()
        self.assertTrue(self.app.about_dialog.winfo_exists())
        self.assertIn("Giới thiệu",self.app.about_dialog.title())
        self.app.about_dialog.event_generate("<Escape>")
        self.root.update()
        if self.app.about_dialog.winfo_exists():self.app.about_dialog.destroy()
        self.text("Xin chao")
        self.app.speed.set("1.50")
        self.assertEqual(self.app.render(),"break")
        self.wait_idle()
        self.assertFalse(self.error_mock.called)
        self.assertAlmostEqual(self.app.latest["seconds"],2/1.5,places=3)
        self.assertEqual(self.app.english_pref["speed"],1.5)
        self.assertEqual(len(self.app.history.list()),1)
        self.assertEqual(len(self.app.tree.get_children()),1)
        self.app.history_search.set("no-match")
        self.assertEqual(len(self.app.tree.get_children()),0)
        self.app.history_search.set("")
        self.assertEqual(len(self.app.tree.get_children()),1)
        self.assertEqual(History(self.folder).last()["filename"],self.app.latest["filename"])
        self.assertEqual(tuple(self.app.tree.cget("columns")),("when","voice","length","speed","name"))
        self.assertEqual(format_speed({}),"—")
        self.assertEqual(format_speed({"speed":float("nan")}),"—")
        self.assertEqual(format_speed({"speed":1.5}),"1.50×")
        self.app.latest=dict(self.app.latest,speed=1.5)
        self.app.update_latest()
        self.assertIn("1.50×",self.app.last_label.get())
    def test_modes_and_speed_dispatch(self):
        app=self.app
        app.library.add(self.ref,name="Voice local test",consent=True,gender="Nam",region="Miền Trung")
        app.refresh_library()
        self.text("Localized test content.")
        app.speed.set("0.75")
        for mode in (PRESET,CLONE,LIBRARY):
            self.change_mode(mode)
            if mode==CLONE:
                app.sample=self.ref
                app.consent.set(True)
            app.refresh_buttons()
            self.assertEqual(str(app.generate.cget("state")),"normal",mode)
            app.preview_voice()
            self.wait_idle()
            app.render()
            self.wait_idle()
            self.assertFalse(self.error_mock.called,mode)
            self.assertAlmostEqual(app.latest["seconds"],2/.75,places=3,msg=mode)
        self.change_mode(ENGLISH)
        self.text("A mock English narration.")
        def fake_render(data,history,text,key,label,speed,*,progress=None,stage=None,cancel=None):
            self.assertEqual(speed,.75)
            self.assertTrue(key.startswith("kokoro:"))
            name="english-test.wav"
            if progress:progress(0,1)
            if progress:progress(1,1)
            if stage:stage("publish")
            make_sample(history.path(name))
            if stage:stage("history")
            row=dict(filename=name,created=datetime.now().isoformat(),mode="english",
                     voice_key=key,voice_label=label,seconds=4.0,reference_path=None,denoise=0)
            history.add(row)
            return row,.1
        with patch.object(kokoro,"preview",return_value=self.ref) as preview,patch.object(kokoro,"render",side_effect=fake_render) as render:
            app.preview_voice()
            self.wait_idle()
            self.assertEqual(preview.call_args.args[-1],.75)
            app.render()
            self.wait_idle()
            self.assertTrue(render.called)
            self.assertEqual(app.latest["mode"],"english")
        self.assertFalse(self.error_mock.called)
        self.assertEqual(kokoro.preferences(self.folder)["speed"],.75)

if __name__=="__main__":
    main(verbosity=2)

