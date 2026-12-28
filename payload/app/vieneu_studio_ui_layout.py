"""Tk layout, brand, and text-editor interactions."""
from __future__ import annotations

import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from vieneu_studio_core import CHILD_STYLE, QUALITY_OPTIONS, MAX_JOB_CHARS
from vieneu_voice_library import GENDERS, REGIONS, STYLES
from vieneu_studio_ui_common import ALL, CLONE, ENGLISH, LIBRARY, MODES, PRESET, STUDIO_VERSION

class StudioLayoutMixin:
    """Internal mixin used by Studio; state is initialized in the public entry point."""

    def about(self):
        messagebox.showinfo("Giới thiệu Soft Việt Studio", f"Soft Việt Studio {STUDIO_VERSION} · Soft Việt Digital\nChuyên cung cấp giải pháp số và chuyển đổi số cho doanh nghiệp.\nWebsite: https://softviet.vn\nZalo: 0972.555.414\n\nKokoro 82M v1.0 (hexgrad, Apache-2.0), qua sherpa-onnx (Apache-2.0) chạy CPU ngoại tuyến, 28 giọng gốc Anh-Mỹ/Anh-Anh và 4 giọng trẻ em mô phỏng, WAV 24 kHz.\nhttps://huggingface.co/hexgrad/Kokoro-82M\nhttps://github.com/k2-fsa/sherpa-onnx\nGiao diện tùy chỉnh độc lập dựa trên VieNeu-TTS v3 Turbo của Phạm Nguyễn Ngọc Bảo (Apache-2.0).\nMã nguồn: https://github.com/pnnbao97/VieNeu-TTS\nModel: https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo\nKhông phải ứng dụng chính thức của tác giả VieNeu-TTS.\nChỉ clone giọng có quyền sử dụng.", parent=self.root)

    def open_contact(self, url):
        # Explicit user click only; the offline synthesizer never opens any site.
        try:
            if not webbrowser.open(url, new=2):
                raise RuntimeError("Không mở được trình duyệt.")
        except Exception:
            messagebox.showinfo("Soft Việt Digital", "Website: softviet.vn\nZalo: 0972.555.414", parent=self.root)

    def init_ui(self):
        r = self.root
        r.title(f"Soft Việt Studio {STUDIO_VERSION} · Soft Việt Digital")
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
        style.configure("Audio.Horizontal.TProgressbar", troughcolor="#dce7ed", background="#25845d", lightcolor="#25845d", darkcolor="#25845d", thickness=13)
        style.configure("AudioPercent.TLabel", background="#ffffff", foreground="#17613b", font=("Segoe UI", 18, "bold"))
        style.configure("AudioState.TLabel", background="#ffffff", foreground="#183445", font=("Segoe UI", 10, "bold"))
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
        ttk.Label(heading, text=f"SOFT VIỆT DIGITAL   ·   Voice AI Studio {STUDIO_VERSION} · Audio Progress", style="Brand.TLabel").pack(anchor="w", pady=(1,0))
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
        nb.add(history, text="Lịch sử audio")
        storage = ttk.Frame(nb, padding=22)
        nb.add(storage, text="Lưu trữ & xuất")
        self.storage_dir = tk.StringVar(value=str(self.history.wav))
        options = {"wav": "Chỉ WAV", "text": "WAV + nội dung (.txt)",
                   "full": "Đầy đủ: WAV + nội dung + thông tin (.json)"}
        self.storage_mode = tk.StringVar(value=options[self.history.output_mode])
        ttk.Label(storage, text="Cấu hình lưu trữ", style="Title.TLabel").pack(anchor="w", pady=(0,14))
        ttk.Label(storage, text="Thư mục đầu ra — các bản ghi cũ giữ nguyên.").pack(anchor="w")
        path_row = ttk.Frame(storage)
        path_row.pack(fill="x", pady=(6,12))
        ttk.Entry(path_row, textvariable=self.storage_dir).pack(side="left", fill="x", expand=True)
        def pick_directory():
            path = filedialog.askdirectory(parent=r, initialdir=self.storage_dir.get(), mustexist=False)
            if path:
                self.storage_dir.set(path)
        ttk.Button(path_row, text="Chọn thư mục…", command=pick_directory).pack(side="left", padx=8)
        ttk.Label(storage, text="Chế độ xuất dữ liệu").pack(anchor="w")
        ttk.Combobox(storage, textvariable=self.storage_mode, state="readonly",
                     values=tuple(options.values()), width=50).pack(anchor="w", pady=(6,12))
        ttk.Label(storage, text="Chỉ WAV là chế độ gọn nhất. Đầy đủ lưu nội dung và thông tin giọng, tốc độ, thời lượng.\n"
                  "File nghe thử và file tạm mới nằm trong thư mục đã cấu hình; lịch sử và thư viện giọng không bị xóa.",
                  wraplength=680).pack(anchor="w", pady=(0,12))
        def save_storage():
            if self.busy:
                messagebox.showwarning("Lưu trữ", "Hãy đợi tác vụ hiện tại hoàn tất.", parent=r)
                return
            try:
                mode = next(k for k,v in options.items() if v == self.storage_mode.get())
                self.history.configure_storage(self.storage_dir.get(), mode)
                self.storage_dir.set(str(self.history.wav))
                self.refresh_history()
                self.status.set("Đã lưu cấu hình. Bản ghi mới sẽ xuất vào thư mục đã chọn.")
            except (OSError, ValueError, StopIteration) as exc:
                messagebox.showerror("Lưu trữ", "Không thể lưu cấu hình: " + str(exc), parent=r)
        ttk.Button(storage, text="Lưu cấu hình", style="Primary.TButton", command=save_storage).pack(anchor="w")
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
        ttk.Label(right,text="Soạn tối đa 100.000 ký tự · Mở TXT tới 2 triệu ký tự · Một file WAV/FLAC.",
                  style="Card.TLabel",font=("Segoe UI",9),wraplength=650).pack(anchor="w")
        filebar = ttk.Frame(right, style="Card.TFrame")
        filebar.pack(fill="x", pady=(3,2))
        ttk.Button(filebar,text="Mở TXT…",command=self.pick_text_file).pack(side="left")
        ttk.Button(filebar,text="Bỏ TXT",command=self.clear_text_file).pack(side="left",padx=4)
        ttk.Combobox(filebar,textvariable=self.file_format,values=("FLAC","WAV"),state="readonly",width=7).pack(side="right")
        ttk.Label(filebar,text="Định dạng:",style="Card.TLabel").pack(side="right",padx=4)
        ttk.Label(right,textvariable=self.file_name,style="Card.TLabel",wraplength=620).pack(anchor="w")
        ttk.Label(right, textvariable=self.current, style="Card.TLabel", wraplength=650).pack(anchor="w", pady=(3,6))
        controls = ttk.Frame(right, style="Card.TFrame")
        controls.pack(fill="x", pady=(0,4))
        ttk.Label(controls, text="Phát âm", style="Card.TLabel").pack(side="left", padx=(0,7))
        self.quality_combo=ttk.Combobox(controls, textvariable=self.quality, values=tuple(QUALITY_OPTIONS), width=27, state="readonly")
        self.quality_combo.pack(side="left")
        self.speed_label=ttk.Label(controls,text="Tốc độ (x)",style="Card.TLabel")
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
        self.generate = ttk.Button(bar, text="Tạo audio", style="Primary.TButton", command=self.render)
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
        self.tree = ttk.Treeview(table, columns=("when","voice","length","speed","name"), show="headings", selectmode="browse")
        for k, title, width in (("when","Ngày giờ",150),("voice","Giọng sử dụng",175),("length","Thời lượng",85),("speed","Tốc độ",75),("name","Tên file audio",260)):
            self.tree.heading(k, text=title)
            self.tree.column(k, width=width, minwidth=65, stretch=k in ("voice","name"), anchor="center" if k in ("length","speed") else "w")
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
        ttk.Button(line,text="Mở thư mục WAV",command=self.open_output_directory).pack(side="right")
        for var in (self.history_search,self.history_kind):

            var.trace_add("write",lambda *_: self.refresh_history())
        # Global job panel stays visible while browsing History, Library or Storage.
        progress_card=ttk.Frame(c,padding=(12,7),style="Card.TFrame")
        progress_card.pack(side="bottom",fill="x",pady=(5,0),before=nb)
        progress_card.columnconfigure(1,weight=1)
        ttk.Label(progress_card,textvariable=self.render_percent,style="AudioPercent.TLabel",width=5,anchor="center").grid(row=0,column=0,rowspan=2,sticky="ns",padx=(0,8))
        ttk.Label(progress_card,textvariable=self.render_detail,style="AudioState.TLabel",wraplength=590).grid(row=0,column=1,sticky="w")
        self.render_progress=ttk.Progressbar(progress_card,mode="determinate",maximum=1,value=0,style="Audio.Horizontal.TProgressbar")
        self.render_progress.grid(row=1,column=1,sticky="ew",pady=(4,0))
        ttk.Label(progress_card,textvariable=self.render_time,style="Card.TLabel",font=("Segoe UI",9)).grid(row=2,column=1,sticky="w",pady=(3,0))
        self.cancel_btn=ttk.Button(progress_card,text="Dừng / Hủy",command=self.cancel_render,state="disabled")
        self.cancel_btn.grid(row=0,column=2,rowspan=3,sticky="e",padx=(12,0))
        foot = ttk.Frame(c)
        foot.pack(side="bottom", fill="x", pady=(9,0), before=nb)
        ttk.Label(foot, textvariable=self.status, wraplength=715).pack(side="left", fill="x", expand=True)
        ttk.Button(foot, text="Mở thư mục WAV", command=self.open_output_directory).pack(side="right")
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.bind("<Control-Return>", lambda _event: self.render())
        self.switch_mode()
        self.editor.focus_set()

    def pick_text_file(self):
        if self.busy: return
        path=filedialog.askopenfilename(parent=self.root,filetypes=[("Văn bản TXT","*.txt")])
        if not path: return
        try:
            from vieneu_long_file import read_text_file
            content=read_text_file(path)
        except (OSError, ValueError) as exc:
            messagebox.showwarning("File TXT",str(exc),parent=self.root);return
        self.file_text=content
        self.file_format.set("FLAC" if len(content)>100_000 else "WAV")
        self.file_name.set(f"{Path(path).name} · {len(content):,} ký tự · chọn lại cùng file và giọng để tiếp tục".replace(",","."))
        self.editor.configure(state="disabled")
        self.refresh_buttons()

    def clear_text_file(self):
        if self.busy: return
        self.file_text=None
        self.file_name.set("Chưa chọn TXT")
        self.editor.configure(state="normal")
        self.refresh_buttons()

    def count_text(self, _event=None):
        if self.editor.edit_modified():
            n = len(self.editor.get("1.0","end-1c"))
            self.counter.set(f"{n:,} / {MAX_JOB_CHARS:,} ký tự".replace(",", "."))
            self.editor.edit_modified(False)
            self.refresh_buttons()

    def insert_cue(self, cue):
        if self.file_text is not None: return
        self.editor.insert("insert", " " + cue + " ")
        self.editor.focus_set()
        self.editor.edit_modified(True)
        self.count_text()
