"""Soft Việt Studio: an offline Windows desktop workspace."""
from __future__ import annotations

import os
import queue
import threading
import traceback
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import winsound
import webbrowser

from vieneu_studio_core import (History, Voice, filter_voices, fold, read_voices, reference_info,
                                render_audio, render_preview, QUALITY_OPTIONS, DEFAULT_QUALITY, child_variants, CHILD_STYLE)
from vieneu_voice_library import VoiceLibrary, GENDERS, REGIONS, STYLES
import kokoro_engine as kokoro

ALL = "Tất cả"
PRESET = "preset"
CLONE = "clone"
LIBRARY = "library"
ENGLISH = "english"
MODES = {"english": "Giọng tiếng Anh", "preset": "Giọng có sẵn", "clone": "Giọng mẫu", "library": "Giọng thư viện", "legacy": "WAV cũ"}


class Studio:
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
        self.counter = tk.StringVar(value="0 / 6.000 ký tự")
        self.count_voices = tk.StringVar()
        self.init_ui()
        self.update_latest()
        self.refresh_history()
        self.refresh_library()
        self.worker("load", self.load)
        self.poll_timer = root.after(100, self.poll)

    def about(self):
        messagebox.showinfo("Giới thiệu Soft Việt Studio", "Soft Việt Studio 2.4 · Soft Việt Digital\nChuyên cung cấp giải pháp số và chuyển đổi số cho doanh nghiệp.\nWebsite: https://softviet.vn\nZalo: 0972.555.414\n\nKokoro 82M v1.0 (hexgrad, Apache-2.0), qua sherpa-onnx (Apache-2.0) chạy CPU ngoại tuyến, 28 giọng gốc Anh-Mỹ/Anh-Anh và 4 giọng trẻ em mô phỏng, WAV 24 kHz.\nhttps://huggingface.co/hexgrad/Kokoro-82M\nhttps://github.com/k2-fsa/sherpa-onnx\nGiao diện tùy chỉnh độc lập dựa trên VieNeu-TTS v3 Turbo của Phạm Nguyễn Ngọc Bảo (Apache-2.0).\nMã nguồn: https://github.com/pnnbao97/VieNeu-TTS\nModel: https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo\nKhông phải ứng dụng chính thức của tác giả VieNeu-TTS.\nChỉ clone giọng có quyền sử dụng.", parent=self.root)

    def open_contact(self, url):
        # Explicit user click only; the offline synthesizer never opens any site.
        try:
            if not webbrowser.open(url, new=2):
                raise RuntimeError("Không mở được trình duyệt.")
        except Exception:
            messagebox.showinfo("Soft Việt Digital", "Website: softviet.vn\nZalo: 0972.555.414", parent=self.root)

    def init_ui(self):
        r = self.root
        r.title("Soft Việt Studio 2.4 · Soft Việt Digital")
        r.minsize(880, 620)
        wp, hp = r.winfo_screenwidth(), r.winfo_screenheight()
        r.geometry(f"{min(wp-48,1160)}x{min(hp-96,790)}")
        r.configure(bg="#eef2f7")
        style = ttk.Style(r)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground="#1b2940")
        style.configure("TFrame", background="#eef2f7")
        style.configure("Card.TFrame", background="#ffffff")
        style.configure("TLabel", background="#eef2f7")
        style.configure("Card.TLabel", background="#ffffff")
        style.configure("Title.TLabel", font=("Segoe UI", 23, "bold"), foreground="#183445", background="#eef2f7")
        style.configure("Brand.TLabel", background="#eef2f7", foreground="#315765", font=("Segoe UI", 10, "bold"))
        style.configure("Brand.TButton", background="#e1efe3", foreground="#17613b", font=("Segoe UI", 10, "bold"), padding=(10,5))
        style.map("Brand.TButton", background=[("active","#cbe5d1")], foreground=[("active","#12442e")])
        style.configure("Marketing.TFrame", background="#e4eee9")
        style.configure("Marketing.TLabel", background="#e4eee9", foreground="#235745", font=("Segoe UI", 10, "bold"))
        style.configure("Section.TLabel", font=("Segoe UI", 12, "bold"), background="#ffffff")
        style.configure("Primary.TButton", foreground="#ffffff", background="#0b598f",
                        padding=(14, 8), font=("Segoe UI", 10, "bold"))
        style.map("Primary.TButton", background=[("disabled", "#708599"), ("active", "#084571")],
                  foreground=[("disabled", "#ffffff"), ("!disabled", "#ffffff")])
        style.configure("TNotebook.Tab", padding=(16, 8))
        style.configure("Treeview", rowheight=30)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        c = ttk.Frame(r, padding=(18, 12))
        c.pack(fill="both", expand=True)
        head = ttk.Frame(c)
        head.pack(fill="x", pady=(0,10))
        assets = Path(__file__).resolve().parent / "studio-assets"
        try:
            self.logo = tk.PhotoImage(file=str(assets/"softviet-logo.png")).subsample(3,3)
            ttk.Label(head, image=self.logo).pack(side="left", padx=(0,12))
            r.iconbitmap(str(assets/"softviet.ico"))
        except (OSError, tk.TclError):
            pass
        heading = ttk.Frame(head)
        heading.pack(side="left", fill="x", expand=True)
        ttk.Label(heading, text="Soft Việt Studio", style="Title.TLabel").pack(anchor="w")
        ttk.Label(heading, text="SOFT VIỆT DIGITAL   ·   Voice AI Studio 2.4", style="Brand.TLabel").pack(anchor="w", pady=(1,0))
        self.engine_label = tk.StringVar(value="VieNeu V3 Turbo · Kokoro · Offline")
        ttk.Label(heading, textvariable=self.engine_label).pack(anchor="w", pady=(1,0))
        links=ttk.Frame(head)
        links.pack(side="right", padx=(8,0))
        ttk.Button(links, text="Website: softviet.vn", style="Brand.TButton", command=lambda: self.open_contact("https://softviet.vn")).pack(fill="x", pady=(0,3))
        ttk.Button(links, text="Zalo: 0972.555.414", style="Brand.TButton", command=lambda: self.open_contact("https://zalo.me/0972555414")).pack(fill="x", pady=(0,3))
        ttk.Button(head, text="Giới thiệu", command=self.about).pack(side="right", padx=(3,0))
        brand_foot=ttk.Frame(c, padding=(10,7), style="Marketing.TFrame")
        brand_foot.pack(side="bottom", fill="x", pady=(7,0))
        ttk.Label(brand_foot, text="Soft Việt Digital  |  Chuyên cung cấp giải pháp số và chuyển đổi số cho doanh nghiệp.", style="Marketing.TLabel", anchor="center", wraplength=820).pack(fill="x")
        nb = self.tabs = ttk.Notebook(c)
        nb.pack(fill="both", expand=True)
        create, history, library = (ttk.Frame(nb, padding=12) for _ in range(3))
        self.create_tab = create
        self.library_tab = library
        nb.add(create, text="Tạo giọng đọc")
        nb.add(library, text="Thư viện giọng")
        nb.add(history, text="Lịch sử WAV")
        create.columnconfigure(1, weight=1)
        create.rowconfigure(0, weight=1)
        left = ttk.Frame(create, padding=12, style="Card.TFrame", width=342)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,12))
        left.grid_propagate(False)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(3, weight=1)
        ttk.Label(left, text="1. Chọn nguồn giọng", style="Section.TLabel").grid(sticky="w")
        selector = ttk.Frame(left)
        selector.grid(row=1, column=0, sticky="ew", pady=(8,8))
        for title, value in (("Tiếng Việt", PRESET), ("English", ENGLISH), ("Clone", CLONE), ("Đã lưu", LIBRARY)):
            ttk.Radiobutton(selector, text=title, value=value, variable=self.mode, command=self.switch_mode).pack(side="left", padx=2, pady=4)
        self.preset = ttk.Frame(left, style="Card.TFrame")
        self.preset.grid(row=3, column=0, sticky="nsew")
        ttk.Label(self.preset, text="Tìm theo tên (có hoặc không dấu)", style="Card.TLabel").pack(anchor="w")
        ttk.Entry(self.preset, textvariable=self.search).pack(fill="x", pady=(3,7))
        f = ttk.Frame(self.preset, style="Card.TFrame")
        f.pack(fill="x")
        for col, (title, variable, values) in enumerate((
            ("Giới tính", self.gender, GENDERS), ("Vùng giọng", self.region, REGIONS))):
            f.columnconfigure(col, weight=1)
            ttk.Label(f, text=title, style="Card.TLabel").grid(row=0, column=col, sticky="w")
            combo=ttk.Combobox(f, textvariable=variable, values=(ALL,*values), width=12, state="readonly")
            combo.grid(row=1,column=col,sticky="ew",padx=(0,3))
            if variable is self.region: self.region_combo=combo
        ttk.Label(self.preset, text="Phong cách giọng đọc", style="Card.TLabel").pack(anchor="w", pady=(6,0))
        self.style_combo=ttk.Combobox(self.preset, textvariable=self.style_filter,
                                     values=(ALL,*STYLES[:3],CHILD_STYLE),state="readonly")
        self.style_combo.pack(fill="x", pady=(2,2))
        self.featured_check = ttk.Checkbutton(self.preset, text="Chỉ giọng đề xuất / yêu thích", variable=self.featured)
        self.featured_check.pack(anchor="w", pady=(2,1))
        self.favorite_btn=ttk.Button(self.preset,text="Đánh dấu / bỏ yêu thích",command=self.toggle_favorite)
        self.favorite_btn.pack(fill="x",pady=(1,2))
        ttk.Label(self.preset, textvariable=self.count_voices, style="Card.TLabel").pack(anchor="w", pady=(0,3))
        list_wrap = ttk.Frame(self.preset, style="Card.TFrame")
        list_wrap.pack(fill="both", expand=True)
        self.voice_list = tk.Listbox(list_wrap, height=5, exportselection=False, activestyle="dotbox", font=("Segoe UI", 10),
                                     selectbackground="#d7ebfa", selectforeground="#132b45", relief="solid", bd=1)
        v = ttk.Scrollbar(list_wrap, command=self.voice_list.yview)
        self.voice_list.configure(yscrollcommand=v.set)
        v.pack(side="right", fill="y")
        self.voice_list.pack(side="left", fill="both", expand=True)
        self.voice_list.bind("<<ListboxSelect>>", self.choose_preset)
        ttk.Label(self.preset, textvariable=self.voice_info, style="Card.TLabel",
                  wraplength=306).pack(anchor="w", pady=(5,0))
        for var in (self.search, self.gender, self.region, self.featured, self.style_filter):
            var.trace_add("write", lambda *_: self.refresh_voices())
        self.clone = ttk.Frame(left, style="Card.TFrame")
        self.clone.grid(row=3, column=0, sticky="nsew")
        ttk.Label(self.clone, text="Clone qua VieNeu v3 Turbo (Việt / Việt-Anh).\nMẫu nói 3–8 giây, chỉ một người.\nKhông lẫn nhạc hoặc tiếng ồn lớn.",
                  style="Card.TLabel", wraplength=260).pack(anchor="w", pady=(0,10))
        self.pick = ttk.Button(self.clone, text="Chọn file mẫu WAV / FLAC", command=self.pick_sample)
        self.pick.pack(fill="x")
        ttk.Label(self.clone, textvariable=self.sample_label, style="Card.TLabel",
                  wraplength=260).pack(anchor="w", pady=7)
        ttk.Checkbutton(self.clone, text="Giảm tiếng ồn trong mẫu", variable=self.denoise).pack(anchor="w", pady=4)
        ttk.Checkbutton(self.clone, text="Tôi có quyền sử dụng giọng này", variable=self.consent,
                        command=self.refresh_buttons).pack(anchor="w", pady=4)
        self.save_clone_btn = ttk.Button(self.clone, text="＋ Lưu vào thư viện giọng", command=self.save_clone)
        self.save_clone_btn.pack(fill="x", pady=(5,3))
        ttk.Label(self.clone, text="Mẫu chỉ được sao chép vào thư viện khi anh chủ động lưu. Không gửi lên mạng; lần sau chọn Đã lưu.",
                  style="Card.TLabel", wraplength=302).pack(anchor="w", pady=(5,0))
        right = ttk.Frame(create, padding=12, style="Card.TFrame")
        right.grid(row=0, column=1, sticky="nsew")
        ttk.Label(right, text="2. Soạn nội dung", style="Section.TLabel").pack(anchor="w")
        ttk.Label(right, textvariable=self.current, style="Card.TLabel", wraplength=650).pack(anchor="w", pady=(3,6))
        controls = ttk.Frame(right, style="Card.TFrame")
        controls.pack(fill="x", pady=(0,4))
        ttk.Label(controls, text="Phát âm", style="Card.TLabel").pack(side="left", padx=(0,7))
        self.quality_combo=ttk.Combobox(controls, textvariable=self.quality, values=tuple(QUALITY_OPTIONS), width=27, state="readonly")
        self.quality_combo.pack(side="left")
        self.speed_label=ttk.Label(controls,text="Tốc độ",style="Card.TLabel")
        self.speed_label.pack(side="left",padx=(10,4))
        self.speed_combo=ttk.Combobox(controls,textvariable=self.speed,values=("0.65","0.75","0.85","0.90","1.00","1.10","1.20","1.30","1.50"),width=6,state="readonly")
        self.speed_combo.pack(side="left")
        self.engine_help=tk.StringVar(value="Phong cách nằm trong giọng mẫu. Chế độ linh hoạt có thể thay đổi nhịp diễn đạt.")
        ttk.Label(right, textvariable=self.engine_help,
                  style="Card.TLabel", wraplength=650, font=("Segoe UI",9)).pack(anchor="w", pady=(0,5))
        cues = self.cues = ttk.Frame(right, style="Card.TFrame")
        cues.pack(fill="x", pady=(0,5))
        ttk.Label(cues, text="Biểu cảm thử nghiệm:", style="Card.TLabel").pack(side="left", padx=(0,5))
        for label, cue in (("Cười", "[cười]"), ("Thở dài", "[thở dài]"), ("Hắng giọng", "[hắng giọng]")):
            ttk.Button(cues, text=label, command=lambda v=cue: self.insert_cue(v)).pack(side="left", padx=(0,4))
        tw = ttk.Frame(right, style="Card.TFrame")
        tw.pack(fill="both", expand=True)
        self.editor = tk.Text(tw, height=5, font=("Segoe UI", 12), wrap="word", padx=10, pady=9,
                              undo=True, bg="#f8fafc", fg="#17243a", relief="solid", bd=1, insertbackground="#17243a")
        text_scroll = ttk.Scrollbar(tw, command=self.editor.yview)
        self.editor.configure(yscrollcommand=text_scroll.set)
        text_scroll.pack(side="right", fill="y")
        self.editor.pack(side="left", fill="both", expand=True)
        self.editor.bind("<<Modified>>", self.count_text)
        ttk.Label(right, textvariable=self.counter, style="Card.TLabel").pack(anchor="e", pady=(3,6))
        bar = ttk.Frame(right, style="Card.TFrame")
        bar.pack(fill="x")
        self.generate = ttk.Button(bar, text="Tạo WAV", style="Primary.TButton", command=self.render)
        self.generate.pack(side="left")
        self.preview_btn = ttk.Button(bar, text="Nghe thử giọng", command=self.preview_voice)
        self.preview_btn.pack(side="left", padx=(6,0))
        self.play_last_btn = ttk.Button(bar, text="Nghe gần nhất", command=lambda: self.play(self.latest))
        self.play_last_btn.pack(side="left", padx=(6,0))
        ttk.Button(bar, text="Dừng nghe", command=self.stop).pack(side="left", padx=(6,0))
        ttk.Label(right, textvariable=self.last_label, style="Card.TLabel", wraplength=450).pack(anchor="w", pady=(6,0))
        top = ttk.Frame(library)
        top.pack(fill="x", pady=(0,8))
        ttk.Label(top, text="Thư viện cá nhân · Lưu offline, dùng lại không cần tìm file mẫu.", font=("Segoe UI",11,"bold")).pack(side="left")
        ttk.Checkbutton(top, text="Hiện giọng đã ẩn", variable=self.include_archived,
                        command=self.refresh_library).pack(side="right")
        table = ttk.Frame(library)
        table.pack(fill="both", expand=True)
        self.lib_tree = ttk.Treeview(table, columns=("name","gender","region","style","duration","available"), show="headings", selectmode="browse")
        for key,title,width in (("name","Tên giọng",190),("gender","Giới tính",90),("region","Vùng",120),("style","Phong cách",155),("duration","Mẫu",72),("available","Trạng thái",105)):
            self.lib_tree.heading(key,text=title)
            self.lib_tree.column(key,width=width,minwidth=60,stretch=key in ("name","style"),anchor="w")
        ly = ttk.Scrollbar(table, command=self.lib_tree.yview)
        self.lib_tree.configure(yscrollcommand=ly.set)
        ly.pack(side="right",fill="y")
        self.lib_tree.pack(side="left",fill="both",expand=True)
        self.lib_tree.bind("<<TreeviewSelect>>",lambda _e:self.show_library_detail())
        self.lib_tree.bind("<Double-1>",lambda _e:self.use_saved_voice())
        libbar = ttk.Frame(library)
        libbar.pack(fill="x", pady=(8,4))
        ttk.Button(libbar,text="Dùng giọng này",style="Primary.TButton",command=self.use_saved_voice).pack(side="left")
        ttk.Button(libbar,text="Thêm mẫu đã được phép",command=self.add_from_library).pack(side="left",padx=5)
        ttk.Button(libbar,text="Sửa thông tin",command=self.edit_saved_voice).pack(side="left",padx=5)
        ttk.Button(libbar,text="Ẩn / Khôi phục",command=self.toggle_saved_voice).pack(side="left",padx=5)
        ttk.Button(libbar,text="Tải lại",command=self.refresh_library).pack(side="right")
        ttk.Label(library,textvariable=self.library_info,wraplength=800).pack(anchor="w")
        f = ttk.Frame(history)
        f.pack(fill="x", pady=(0,8))
        ttk.Label(f, text="Tìm tên file hoặc giọng").pack(side="left")
        ttk.Entry(f, textvariable=self.history_search).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Combobox(f, textvariable=self.history_kind, values=(ALL,*MODES.values()),
                     width=15, state="readonly").pack(side="left")
        ttk.Button(f, text="Tải lại", command=self.refresh_history).pack(side="left", padx=(6,0))
        table = ttk.Frame(history)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("when","voice","length","name"), show="headings", selectmode="browse")
        for k, title, width in (("when","Ngày giờ",150),("voice","Giọng sử dụng",175),("length","Thời lượng",85),("name","Tên file WAV",285)):
            self.tree.heading(k, text=title)
            self.tree.column(k, width=width, minwidth=65, stretch=k in ("voice","name"), anchor="center" if k=="length" else "w")
        y = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=y.set)
        y.pack(side="right",fill="y")
        self.tree.pack(side="left",fill="both",expand=True)
        self.tree.bind("<Double-1>", lambda _event: self.play(self.selected()))
        self.tree.bind("<Return>", lambda _event: self.play(self.selected()))
        line = ttk.Frame(history)
        line.pack(fill="x", pady=(8,0))
        ttk.Button(line,text="Nghe bản đã chọn",command=lambda: self.play(self.selected())).pack(side="left")
        ttk.Button(line,text="Dừng nghe",command=self.stop).pack(side="left",padx=5)
        ttk.Button(line,text="Mở file đã chọn",command=self.open_selected).pack(side="left",padx=5)
        ttk.Button(line,text="Mở thư mục WAV",command=lambda: os.startfile(str(self.history.wav))).pack(side="right")
        for var in (self.history_search,self.history_kind):

            var.trace_add("write",lambda *_: self.refresh_history())
        foot = ttk.Frame(c)
        foot.pack(side="bottom", fill="x", pady=(9,0), before=nb)
        ttk.Label(foot, textvariable=self.status, wraplength=715).pack(side="left", fill="x", expand=True)
        ttk.Button(foot, text="Mở thư mục WAV", command=lambda: os.startfile(str(self.history.wav))).pack(side="right")
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.bind("<Control-Return>", lambda _event: self.render())
        self.switch_mode()
        self.editor.focus_set()

    def selected(self):
        ids = self.tree.selection()
        return self.rows.get(ids[0]) if ids else None

    def file_for(self, row):
        p = self.history.path(row["filename"]) if row else None
        if p is None or not p.is_file():
            self.status.set("Chưa chọn bản thu, hoặc file WAV đã được di chuyển.")
            return None
        return p

    def play(self, row):
        p = self.file_for(row)
        if p is not None:
            try:
                winsound.PlaySound(str(p), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                self.status.set("Đang nghe: " + p.name)
            except RuntimeError:
                self.status.set("Không phát được file này bằng bộ phát WAV của Windows.")

    def stop(self):
        winsound.PlaySound(None, 0)

    def open_selected(self):
        path = self.file_for(self.selected())
        if path is not None:
            os.startfile(str(path))

    def count_text(self, _event=None):
        if self.editor.edit_modified():
            n = len(self.editor.get("1.0","end-1c"))
            self.counter.set(f"{n:,}".replace(",",".") + " / 6.000 ký tự")
            self.editor.edit_modified(False)
            self.refresh_buttons()

    def update_latest(self):
        if self.latest:
            self.last_label.set(f"Bản gần nhất: {self.latest['voice_label']} · {self.latest['seconds']:.1f} giây")
        else:
            self.last_label.set("Bản xuất mới sẽ tự lưu trong thư mục WAV.")

    def refresh_history(self):
        current = self.tree.selection()
        self.rows = {}
        self.tree.delete(*self.tree.get_children())
        terms = fold(self.history_search.get()).split()
        try:
            entries = self.history.list()
        except Exception:
            self.status.set("Không đọc được lịch sử. Các file WAV vẫn nằm trong thư mục xuất.")
            return
        for row in entries:
            mode = MODES.get(row["mode"], row["mode"])
            ident = row["filename"]
            if self.history_kind.get() not in (ALL,mode) or not all(
                    w in fold(ident+" "+row["voice_label"]) for w in terms):
                continue
            self.rows[ident] = row
            stamp = datetime.fromisoformat(row["created"]).strftime("%d/%m/%Y %H:%M")
            self.tree.insert("", "end", iid=ident, values=(stamp, row["voice_label"], f"{row['seconds']:.1f} s", ident))
        if current and current[0] in self.rows:
            self.tree.selection_set(current[0])

    def switch_mode(self):
        mode=self.mode.get()
        english=mode==ENGLISH
        if mode != self.last_mode:
            self.last_mode=mode
            self.region.set(ALL)
            self.style_filter.set(ALL)
            self.gender.set(ALL)
            self.featured.set(False)
            self.search.set("")
            if english:
                self.active_voice="kokoro:"+str(self.english_pref.get("voice","af_heart"))
        self.region_combo.configure(values=(ALL,"Anh-Mỹ","Anh-Anh") if english else (ALL,*REGIONS))
        self.featured_check.configure(text="Chỉ giọng yêu thích" if english else "Chỉ giọng đề xuất / yêu thích")
        self.favorite_btn.configure(state="normal" if english else "disabled")
        self.quality_combo.configure(state="disabled" if english else "readonly")
        self.style_combo.configure(state="readonly")
        self.speed_combo.configure(state="readonly" if english else "disabled")
        self.engine_help.set("Kokoro · CPU ONNX · WAV 24 kHz · không hỗ trợ clone." if english else "VieNeu · WAV 48 kHz · phong cách nằm trong giọng mẫu.")
        for child in self.cues.winfo_children():
            if isinstance(child,ttk.Button): child.configure(state="disabled" if english else "normal")
        if self.mode.get()==CLONE:
            self.preset.grid_remove()
            self.clone.grid()
        else:
            self.clone.grid_remove()
            self.preset.grid()
            available=(ALL,*STYLES) if self.mode.get()==LIBRARY else (ALL,CHILD_STYLE) if english else (ALL,*STYLES[:3],CHILD_STYLE)
            self.style_combo.configure(values=available)
            if self.style_filter.get() not in available:
                self.style_filter.set(ALL)
            self.refresh_voices()
        self.refresh_buttons()

    def source_voices(self):
        return self.english_voices if self.mode.get()==ENGLISH else self.custom_voices if self.mode.get()==LIBRARY else self.voices

    def selected_voice(self):
        return next((v for v in self.source_voices() if v.key == self.active_voice), None)

    def refresh_voices(self):
        self.voice_list.delete(0,"end")
        source = self.source_voices()
        items = filter_voices(source,self.search.get(), "" if self.gender.get()==ALL else self.gender.get(),
                              "" if self.region.get()==ALL else self.region.get(),self.featured.get(),
                              "" if self.style_filter.get()==ALL else self.style_filter.get())
        self.voice_ids = [v.key for v in items]
        if items:
            self.voice_list.insert("end", *(v.label for v in items))
            if self.active_voice not in self.voice_ids:
                self.active_voice = self.voice_ids[0]
            n = self.voice_ids.index(self.active_voice)
            self.voice_list.selection_set(n)
            self.voice_list.see(n)
        else:
            self.active_voice = None
        self.count_voices.set(f"{len(items)} / {len(source)} giọng" if items else
                             ("Không có giọng phù hợp" if source else "Thư viện đang trống" if self.mode.get()==LIBRARY else "Đang chờ mô hình"))
        self.refresh_buttons()

    def toggle_favorite(self):
        voice=self.selected_voice()
        if self.mode.get()!=ENGLISH or not voice: return
        key=voice.key.removeprefix("kokoro:")
        fav=set(self.english_pref["favorites"])
        if key in fav: fav.remove(key)
        else: fav.add(key)
        self.english_pref["favorites"]=sorted(fav)
        try: kokoro.save_preferences(self.directory,self.english_pref)
        except OSError:
            messagebox.showwarning("Kokoro","Không lưu được yêu thích.",parent=self.root); return
        self.english_voices=kokoro.voices(fav)
        self.refresh_voices()

    def choose_preset(self, _event=None):
        sel = self.voice_list.curselection()
        if sel:
            self.active_voice = self.voice_ids[sel[0]]
        self.refresh_buttons()

    def insert_cue(self, cue):
        self.editor.insert("insert", " " + cue + " ")
        self.editor.focus_set()
        self.editor.edit_modified(True)
        self.count_text()

    def metadata_dialog(self, title, defaults):
        # All metadata stays local; a reference transcript is optional (Turbo uses the clip itself).
        win = tk.Toplevel(self.root)
        win.title(title)
        win.transient(self.root)
        win.resizable(False,False)
        frame = ttk.Frame(win,padding=17)
        frame.pack(fill="both",expand=True)
        values = {k:tk.StringVar(value=defaults.get(k,"")) for k in ("name","gender","region","style","notes","transcript")}
        values["style"].set(values["style"].get() or STYLES[-1])
        favorite = tk.BooleanVar(value=bool(defaults.get("featured",False)))
        result = []
        for i,(label,key,choices) in enumerate((("Tên giọng *","name",None),("Giới tính","gender",("",*GENDERS)),
                ("Vùng giọng","region",("",*REGIONS)),("Phong cách","style",STYLES),
                ("Ghi chú","notes",None),("Lời trong mẫu (không bắt buộc)","transcript",None))):
            ttk.Label(frame,text=label).grid(row=i,column=0,sticky="w",padx=(0,10),pady=5)
            widget = (ttk.Combobox(frame,textvariable=values[key],values=choices,state="readonly",width=35) if choices
                      else ttk.Entry(frame,textvariable=values[key],width=38))
            widget.grid(row=i,column=1,sticky="ew",pady=5)
            if i==0:
                name_editor=widget
        ttk.Checkbutton(frame,text="Đánh dấu yêu thích",variable=favorite).grid(row=6,column=1,sticky="w",pady=5)
        ttk.Label(frame,text="Thông tin chỉ để phân loại. Phong cách thực tế lấy từ file ghi âm.",
                  wraplength=420).grid(row=7,column=0,columnspan=2,sticky="w",pady=7)
        def ok():
            data={k:v.get() for k,v in values.items()}
            if not data["name"].strip():
                messagebox.showwarning(title,"Nhập tên giọng.",parent=win)
                return
            data["featured"]=favorite.get()
            result.append(data)
            win.destroy()
        bar=ttk.Frame(frame)
        bar.grid(row=8,column=0,columnspan=2,sticky="e")
        ttk.Button(bar,text="Hủy",command=win.destroy).pack(side="left",padx=5)
        ttk.Button(bar,text="Lưu giọng",style="Primary.TButton",command=ok).pack(side="left")
        win.bind("<Return>",lambda _e:ok())
        win.bind("<Escape>",lambda _e:win.destroy())
        win.grab_set()
        name_editor.focus_set()
        self.root.wait_window(win)
        return result[0] if result else None

    def save_clone(self):
        if self.busy=="render" or self.busy=="preview" or not self.sample or not self.consent.get():
            return
        data=self.metadata_dialog("Lưu giọng vào thư viện",{"name":self.sample.stem[:80]})
        if data is None:
            return
        try:
            row=self.library.add(self.sample,consent=self.consent.get(),denoise=self.denoise.get(),**data)
        except (OSError,ValueError) as exc:
            messagebox.showwarning("Thư viện giọng",str(exc),parent=self.root)
            return
        except Exception:
            messagebox.showerror("Thư viện giọng","Không lưu được mẫu. Kiểm tra dung lượng ổ đĩa hoặc tên trùng.",parent=self.root)
            return
        self.refresh_library()
        self.status.set(f"Đã lưu '{row['name']}' vào thư viện riêng. Lần sau chọn Đã lưu để tái sử dụng.")
        self.mode.set(LIBRARY)
        self.reset_filters()
        self.active_voice = "clone:"+row["id"]
        self.switch_mode()

    def reset_filters(self):
        for v in (self.gender,self.region,self.style_filter): v.set(ALL)
        self.search.set("")
        self.featured.set(False)

    def add_from_library(self):
        if self.busy in ("render","preview"):
            return
        self.tabs.select(self.create_tab)
        self.mode.set(CLONE)
        self.switch_mode()
        self.pick_sample()
        self.status.set("Chọn mẫu, xác nhận quyền sử dụng rồi bấm Lưu vào thư viện giọng.")

    def selected_library(self):
        selected=self.lib_tree.selection()
        return self.library_rows.get(selected[0]) if selected else None

    def show_library_detail(self):
        row=self.selected_library()
        if row:
            self.library_info.set(f"{row['name']} · {row['style']} · {'Giảm ồn' if row['denoise'] else 'Không giảm ồn'} · "
                                  + ("Đã ẩn" if row["archived"] else "Đã lưu trên máy")
                                  + (" · "+row["notes"] if row["notes"] else ""))
        else:
            self.library_info.set("Lưu mẫu đã được phép để dùng lại, hoàn toàn trên máy.")

    def refresh_library(self):
        try:
            rows=self.library.list(include_archived=True)
            before=self.lib_tree.selection()
            self.library_rows={r["id"]:r for r in rows}
            self.lib_tree.delete(*self.lib_tree.get_children())
            self.custom_voices=[]
            for row in rows:
                source_path=self.library.path(row["filename"])
                available=bool(source_path and source_path.is_file())
                if not row["archived"] and available:
                    label=row["name"]+" · "+row["style"]
                    self.custom_voices.append(Voice("clone:"+row["id"],label,row["gender"],row["region"],
                                                   bool(row["featured"]),row["style"],row["notes"],LIBRARY))
                if row["archived"] and not self.include_archived.get():
                    continue
                state="Đã ẩn" if row["archived"] else "Sẵn sàng" if available else "Thiếu mẫu"
                self.lib_tree.insert("","end",iid=row["id"],values=(row["name"],row["gender"],row["region"],
                                     row["style"],f"{row['seconds']:.1f}s",state))
            if before and self.lib_tree.exists(before[0]):
                self.lib_tree.selection_set(before[0])
            self.show_library_detail()
            if self.mode.get()==LIBRARY:
                self.refresh_voices()
        except Exception:
            self.status.set("Không đọc được thư viện giọng. Mẫu đã lưu vẫn nằm trên máy.")

    def use_saved_voice(self):
        row=self.selected_library()
        if not row:
            return
        try:
            self.library.source(row)
        except ValueError as exc:
            messagebox.showwarning("Thư viện giọng",str(exc),parent=self.root)
            return
        self.tabs.select(self.create_tab)
        self.mode.set(LIBRARY)
        self.reset_filters()
        self.active_voice="clone:"+row["id"]
        self.switch_mode()

    def edit_saved_voice(self):
        row=self.selected_library()
        if not row or self.busy in ("render","preview"):
            return
        data=self.metadata_dialog("Sửa thông tin giọng",row)
        if data is not None:
            try:
                self.library.edit(row["id"],**data)
                self.refresh_library()
            except (OSError,ValueError) as exc:
                messagebox.showwarning("Thư viện giọng",str(exc),parent=self.root)
            except Exception:
                messagebox.showerror("Thư viện giọng","Không cập nhật được thư viện.",parent=self.root)

    def toggle_saved_voice(self):
        row=self.selected_library()
        if not row or self.busy in ("render","preview"):
            return
        if not row["archived"] and not messagebox.askyesno("Ẩn khỏi thư viện",
            "Ẩn giọng này khỏi danh sách chọn? Mẫu vẫn còn trên máy và có thể khôi phục.",parent=self.root):
            return
        try:
            self.library.archive(row["id"],not row["archived"])
            self.refresh_library()
        except Exception:
            messagebox.showerror("Thư viện giọng","Không đổi được trạng thái giọng.",parent=self.root)
    def pick_sample(self):
        if self.busy in ("render","preview"):
            return
        value = filedialog.askopenfilename(title="Chọn mẫu giọng 3–8 giây",
                                           filetypes=[("Âm thanh WAV / FLAC","*.wav *.flac")])
        if not value:
            return
        candidate = Path(value)
        try:
            seconds = reference_info(candidate)
        except ValueError as exc:
            messagebox.showwarning("Kiểm tra mẫu giọng", str(exc), parent=self.root)
            return
        self.sample = candidate
        self.consent.set(False)
        self.sample_label.set(f"{candidate.name} · {seconds:.1f} giây")
        self.refresh_buttons()

    def refresh_buttons(self):
        voice = self.selected_voice()
        cloning = self.mode.get()==CLONE
        if cloning:
            self.current.set("Nguồn: " + (self.sample.name if self.sample else "Chưa có mẫu giọng"))
        else:
            self.current.set("Giọng đang dùng: " + (voice.label if voice else "Chưa chọn"))
        hints={"Tự nhiên":"Video hướng dẫn, giới thiệu, thuyết minh",
               "Kể chuyện":"Podcast, truyện, nội dung cảm xúc",
               "Tin tức":"Bản tin, nội dung thông tin rõ ràng"}
        hint=hints.get(voice.style,"") if voice and voice.source==PRESET else ""
        self.voice_info.set(("Kokoro · "+voice.region+" · "+voice.gender+(" · yêu thích" if voice.featured else "") if self.mode.get()==ENGLISH and voice else ("Phong cách: "+(voice.style or "Chưa phân loại")+
                             (" · Đề xuất / yêu thích" if voice.featured else "")+
                             ("\nGợi ý: "+hint if hint else "")) if voice else "Chọn giọng để xem phong cách"))
        if voice and voice.style == CHILD_STYLE:
            self.voice_info.set("Giọng trẻ em mô phỏng · dành cho hoạt hình, truyện và nội dung giáo dục; không clone trẻ em thật.")
        has_text = 1 <= len(self.editor.get("1.0","end-1c").strip()) <= 6000
        usable = (self.sample and self.consent.get()) if cloning else voice
        idle = not self.busy
        available=self.english_ready if self.mode.get()==ENGLISH else bool(self.engine)
        self.generate.configure(state="normal" if available and idle and usable and has_text else "disabled")
        self.preview_btn.configure(state="normal" if available and idle and usable else "disabled")
        if self.mode.get()==ENGLISH and not self.english_ready and idle:
            self.status.set("Kokoro chưa sẵn sàng: chạy bộ cài nâng cấp tiếng Anh.")
        self.save_clone_btn.configure(state="normal" if self.sample and self.consent.get() and self.busy not in ("render","preview") else "disabled")
        self.play_last_btn.configure(state="normal" if self.latest else "disabled")

    def voice_options(self):
        voice = self.selected_voice()
        if self.mode.get()==CLONE:
            if not self.sample or not self.consent.get():
                raise ValueError("Hãy chọn mẫu giọng được phép sử dụng.")
            return dict(sample=self.sample,key=None,label="Mẫu "+self.sample.stem,denoise=self.denoise.get())
        if not voice:
            raise ValueError("Chưa chọn giọng.")
        if self.mode.get()==LIBRARY:
            row = self.library.get(voice.key.removeprefix("clone:"))
            source = self.library.source(row,verify=True)
            return dict(sample=source,key=None,label=row["name"],denoise=bool(row["denoise"]),library_key=voice.key)
        return dict(sample=None,key=voice.key,label=voice.label,denoise=True)

    def english_selection(self):
        v=self.selected_voice()
        if not v or self.mode.get()!=ENGLISH: raise ValueError("Chưa chọn giọng tiếng Anh.")
        speed=float(self.speed.get())
        if not .65<=speed<=1.5: raise ValueError("Tốc độ không hợp lệ.")
        return v,speed

    def preview_voice(self):
        if self.mode.get()==ENGLISH:
            if not self.english_ready or self.busy: return
            try: voice,speed=self.english_selection()
            except ValueError as exc:
                messagebox.showwarning("Kokoro",str(exc),parent=self.root); return
            self.stop(); self.busy="preview"; self.refresh_buttons()
            self.status.set("Đang tạo đoạn nghe thử tiếng Anh...")
            self.worker("preview",lambda:kokoro.preview(self.directory,voice.key,speed))
            return
        if not self.engine or self.busy:
            return
        try:
            opts=self.voice_options()
        except ValueError as exc:
            messagebox.showwarning("Soft Việt Studio",str(exc),parent=self.root)
            return
        opts.pop("label",None)
        opts.pop("library_key",None)
        quality=self.quality.get()
        self.stop()
        self.busy="preview"
        self.status.set("Đang tạo đoạn nghe thử cục bộ…")
        self.refresh_buttons()
        self.worker("preview",lambda:render_preview(self.engine,self.torch,self.directory,quality=quality,**opts))

    def load(self):
        engine, torch, presets = self.loader()
        return engine, torch, child_variants(read_voices(engine,presets))

    def worker(self, action, callback):
        def run():
            try:
                self.events.put((action,callback()))
            except Exception as exc:
                with (self.directory/"loi-vieneu.log").open("a",encoding="utf-8") as log:
                    log.write(traceback.format_exc()+"\n")
                self.events.put(("error",(action,type(exc).__name__,str(exc))))
        threading.Thread(target=run,daemon=True).start()

    def render(self):
        if self.mode.get()==ENGLISH:
            if not self.english_ready or self.busy or self.generate.instate(("disabled",)): return "break"
            try: voice,speed=self.english_selection()
            except ValueError as exc:
                messagebox.showwarning("Kokoro",str(exc),parent=self.root); return "break"
            self.english_pref.update(voice=voice.key.removeprefix("kokoro:"),speed=speed)
            try: kokoro.save_preferences(self.directory,self.english_pref)
            except OSError: pass
            content=self.editor.get("1.0","end-1c")
            self.busy="render"; self.refresh_buttons()
            self.status.set("Đang tạo WAV tiếng Anh cục bộ...")
            self.worker("render",lambda:kokoro.render(self.directory,self.history,content,voice.key,voice.label,speed))
            return "break"
        if not self.engine or self.busy or self.generate.instate(("disabled",)):
            return "break"
        try:
            opts=self.voice_options()
        except ValueError as exc:
            messagebox.showwarning("Soft Việt Studio",str(exc),parent=self.root)
            return "break"
        text=self.editor.get("1.0","end-1c")
        quality=self.quality.get()
        self.busy="render"
        self.status.set("Đang tạo WAV cục bộ…")
        self.refresh_buttons()
        self.worker("render",lambda:render_audio(self.engine,self.torch,self.history,text=text,quality=quality,**opts))
        return "break"

    def poll(self):
        try:
            while True:
                kind,payload = self.events.get_nowait()
                self.busy = None
                if kind=="load":
                    self.engine,self.torch,self.voices = payload
                    self.active_voice = next((v.key for v in self.voices if fold(v.key)=="quang son"),
                                             self.voices[0].key if self.voices else None)
                    if self.latest and self.latest.get("voice_key") in [v.key for v in self.voices]:
                        self.active_voice = self.latest["voice_key"]
                    if self.latest and self.latest.get("quality") in QUALITY_OPTIONS:
                        self.quality.set(self.latest["quality"])
                    if self.latest and self.latest.get("mode")==LIBRARY and self.latest.get("voice_key") in [v.key for v in self.custom_voices]:
                        self.mode.set(LIBRARY)
                        self.active_voice=self.latest["voice_key"]
                        self.switch_mode()
                    if self.latest and self.latest.get("mode")=="clone" and self.latest.get("reference_path"):
                        p = Path(self.latest["reference_path"])
                        if p.is_file():
                            self.sample = p
                            self.sample_label.set(p.name + " · mẫu dùng gần nhất")
                            self.denoise.set(bool(self.latest.get("denoise",1)))
                            self.mode.set(CLONE)
                            self.switch_mode()
                    if self.latest and self.latest.get("mode")==ENGLISH and self.english_ready:
                        self.mode.set(ENGLISH); self.switch_mode()
                        self.active_voice=self.latest.get("voice_key") or self.active_voice
                    self.refresh_voices()
                    label = "GPU NVIDIA" if self.torch is not None else "CPU ONNX"
                    self.engine_label.set(f"VieNeu {label} · Kokoro CPU · Offline")
                    self.status.set(f"{label} sẵn sàng. Không gửi văn bản hoặc mẫu giọng qua mạng.")
                elif kind=="preview":
                    try:
                        winsound.PlaySound(str(payload), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                        self.status.set("Đang nghe đoạn thử · Có thể đổi giọng hoặc chế độ phát âm để so sánh.")
                    except RuntimeError:
                        self.status.set("Đã tạo đoạn thử nhưng không phát được âm thanh.")
                elif kind=="render":
                    row,secs = payload
                    self.latest = row
                    self.update_latest()
                    self.refresh_history()
                    warning = " · Không ghi được nhật ký, WAV vẫn đã lưu." if row.get("history_warning") else ""
                    prompt = " · Có thể lưu mẫu vào thư viện." if row["mode"]==CLONE else ""
                    self.status.set(f"Đã lưu WAV · {row['seconds']:.1f} giây · xử lý {secs:.1f} giây" + warning + prompt)
                else:
                    action,error_type,detail = payload
                    self.status.set("Chưa nạp được mô hình." if action=="load" else "Chưa tạo được WAV.")
                    msg = detail if error_type=="ValueError" else (
                        "Kiểm tra cấu hình, model offline và dung lượng bộ nhớ. Chi tiết trong loi-vieneu.log." if action=="load"
                        else "Kiểm tra file mẫu hoặc dung lượng bộ nhớ rồi thử lại. Chi tiết trong loi-vieneu.log.")
                    messagebox.showerror("Soft Việt Studio",msg,parent=self.root)
                self.refresh_buttons()
        except queue.Empty:
            pass
        self.poll_timer = self.root.after(100,self.poll)

    def close(self):
        if self.busy in ("render","preview"):
            self.status.set("Đợi tạo âm thanh xong trước khi đóng cửa sổ.")
            return
        self.stop()
        self.root.after_cancel(self.poll_timer)
        self.root.destroy()


def run(directory, loader):
    root = tk.Tk()
    try:
        studio = Studio(root,directory,loader)
        root.protocol("WM_DELETE_WINDOW", studio.close)
    except Exception as exc:
        messagebox.showerror("Soft Việt Studio","Không mở được thư mục làm việc hoặc lịch sử trên máy.\n"+str(exc),parent=root)
        root.destroy()
        return
    root.mainloop()



if __name__ == "__main__":
    from vieneu_studio_backend import main
    main(run)
