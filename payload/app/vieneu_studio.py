"""Soft Việt Studio: an offline Windows desktop workspace.

The public Studio and run entrypoints remain here. Layout, local catalogs/history,
and synthesis lifecycle reside in dedicated GUI mixins.
"""
from __future__ import annotations

from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import messagebox

from vieneu_studio_core import History, DEFAULT_QUALITY, MAX_JOB_CHARS
from vieneu_voice_library import VoiceLibrary
import kokoro_engine as kokoro
import vieneu_update as updates
import time

# Keep established public mode constants importable from this module.
from vieneu_studio_ui_common import ALL, PRESET, CLONE, LIBRARY, ENGLISH, MODES, STUDIO_VERSION
from vieneu_studio_ui_layout import StudioLayoutMixin
from vieneu_studio_ui_catalog import StudioCatalogMixin
from vieneu_studio_ui_history import StudioHistoryMixin
from vieneu_studio_ui_synthesis import StudioSynthesisMixin


class Studio(StudioLayoutMixin, StudioCatalogMixin, StudioHistoryMixin, StudioSynthesisMixin):
    """Concrete Tk workspace with a single initialized state and controller."""
    def __init__(self, root, directory, loader):
        self.root, self.loader = root, loader
        self.directory = Path(directory)
        self.history = History(self.directory)
        self.library = VoiceLibrary(self.directory)
        self.events = queue.Queue()
        self.engine = None
        self.english_ready = kokoro.ready(self.directory)
        self.english_pref = kokoro.preferences(self.directory)
        self.english_voices = kokoro.voices(self.english_pref["favorites"])
        self.speed = tk.StringVar(value=f'{min(1.5,max(.65,self.english_pref["speed"])):.2f}')
        self.last_mode = PRESET
        self.busy = "load"
        self.render_cancel = threading.Event()
        self.render_started = None
        self.render_done = self.render_total = 0
        self.render_phase = "idle"
        self.render_percent = tk.StringVar(value="0%")
        self.render_detail = tk.StringVar(value="Chưa có tác vụ tạo audio")
        self.render_time = tk.StringVar(value="Thời gian: 00:00  |  Còn lại: —")
        self.voices, self.custom_voices, self.voice_ids = [], [], []
        self.library_rows = {}
        self.active_voice = None
        self.sample = None
        self.latest = self.history.last()
        self.rows = {}
        self.mode = tk.StringVar(value=PRESET)
        self.search, self.history_search = tk.StringVar(), tk.StringVar()
        self.gender, self.region, self.history_kind = (tk.StringVar(value=ALL) for _ in range(3))
        self.featured, self.consent = tk.BooleanVar(), tk.BooleanVar()
        self.style_filter = tk.StringVar(value=ALL)
        self.quality = tk.StringVar(value=DEFAULT_QUALITY)
        self.include_archived = tk.BooleanVar(value=False)
        self.voice_info = tk.StringVar(value="Chọn giọng để xem phong cách")
        self.library_info = tk.StringVar(value="Lưu mẫu đã được phép để dùng lại, hoàn toàn trên máy.")
        self.denoise = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="Đang nạp mô hình cục bộ…")
        self.current = tk.StringVar(value="Chưa chọn giọng")
        self.sample_label = tk.StringVar(value="Chưa chọn file mẫu")
        self.last_label = tk.StringVar()
        self.counter = tk.StringVar(value=f"0 / {MAX_JOB_CHARS:,} ký tự".replace(",", "."))
        self.file_text = None
        self.file_name = tk.StringVar(value="Chưa chọn TXT · Ctrl+O để nhập")
        self.file_format = tk.StringVar(value="FLAC")
        self.count_voices = tk.StringVar()
        self.update_settings=updates.load_settings(self.directory)
        self.update_auto=tk.BooleanVar(value=self.update_settings["auto"])
        self.update_status=tk.StringVar(value="Chưa kiểm tra phiên bản")
        self.update_notice=tk.StringVar()
        self.update_result=None
        self.update_inflight=False
        self.update_deferred=False
        self.init_ui()
        self.update_latest()
        self.refresh_history()
        self.refresh_library()
        self.worker("load", self.load)
        self.poll_timer = root.after(100, self.poll)

    def set_auto_update(self):
        self.update_settings["auto"]=bool(self.update_auto.get())
        if not updates.save_settings(self.directory,self.update_settings):
            self.update_status.set("Không lưu được tùy chọn kiểm tra cập nhật.")
            return
        if self.update_auto.get():
            self.update_deferred=False
            self.start_auto_update()
        else:
            self.defer_update()
            if not self.update_inflight:self.update_status.set("Đã tắt kiểm tra tự động.")

    def start_auto_update(self):
        if not self.update_auto.get():return
        result=updates.cached_result(self.update_settings,STUDIO_VERSION)
        if result is not None:self.show_update_result(result)
        else:self.check_updates()

    def check_updates(self,manual=False):
        if self.update_inflight:return
        if manual:self.update_deferred=False
        self.update_inflight=True
        self.update_status.set("Đang kiểm tra bản phát hành GitHub…")
        def worker():
            result=updates.check_release(STUDIO_VERSION)
            self.events.put(("update_result",result))
        threading.Thread(target=worker,daemon=True,name="studio-update-check").start()

    def receive_update_result(self,result):
        self.update_inflight=False
        self.update_settings.update(checked_at=time.time(),failed=result.get("status")=="unavailable")
        if result.get("status")!="unavailable":self.update_settings["tag"]=result.get("tag")
        updates.save_settings(self.directory,self.update_settings)
        self.show_update_result(result)

    def show_update_result(self,result):
        self.update_result=result
        status=result.get("status")
        if status=="available":
            self.update_status.set(f"Có phiên bản mới {result['version']} · đang dùng {STUDIO_VERSION}")
            self.update_notice.set(f"Bản mới {result['version']} đã sẵn sàng  ·  Xem và tải từ GitHub")
            if not self.update_deferred:
                self.update_banner.pack(fill="x",pady=(0,7),before=self.tabs)
        else:
            self.update_banner.pack_forget()
            self.update_status.set({"current":"Đang sử dụng phiên bản mới nhất.",
                 "ahead":f"Bản cục bộ {STUDIO_VERSION} mới hơn bản công khai {result.get('version','')}.",
                 "unavailable":"Không kiểm tra được phiên bản. Phần mềm vẫn dùng offline."}.get(status,"Chưa kiểm tra phiên bản"))

    def defer_update(self):
        self.update_deferred=True
        self.update_banner.pack_forget()

    def open_update_page(self):
        result=self.update_result or {}
        tag=result.get("tag")
        url=updates.release_url(tag) if result.get("status")=="available" and updates.version_tuple(tag) else updates.RELEASES_URL
        self.open_contact(url)



def run(directory, loader):
    root = tk.Tk()
    try:
        studio = Studio(root,directory,loader)
        root.protocol("WM_DELETE_WINDOW", studio.close)
        root.after(1200,studio.start_auto_update)
    except Exception as exc:
        messagebox.showerror("Soft Việt Studio","Không mở được thư mục làm việc hoặc lịch sử trên máy.\n"+str(exc),parent=root)
        root.destroy()
        return
    root.mainloop()



if __name__ == "__main__":
    from vieneu_studio_backend import main
    main(run)
