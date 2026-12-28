"""Tk layout, brand, and text-editor interactions."""
from __future__ import annotations

import os
from pathlib import Path
import json
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from vieneu_studio_core import CHILD_STYLE, QUALITY_OPTIONS, MAX_JOB_CHARS
from vieneu_voice_library import GENDERS, REGIONS, STYLES
from vieneu_studio_ui_common import ALL, CLONE, ENGLISH, LIBRARY, MODES, PRESET, STUDIO_VERSION

class StudioLayoutMixin:
    """Internal mixin used by Studio; state is initialized in the public entry point."""

    def _dialog(self, attr, title, width, parent=None):
        existing=getattr(self,attr,None)
        if existing is not None and existing.winfo_exists():
            existing.lift();existing.focus_set();return None
        parent=parent or self.root
        win=tk.Toplevel(parent);win.withdraw();win.title(title);win.transient(parent)
        win.configure(bg=self.palette["bg"]);win.resizable(False,False)
        try:win.iconbitmap(str(Path(__file__).resolve().parent/"studio-assets"/"softviet.ico"))
        except (OSError,tk.TclError):pass
        setattr(self,attr,win)
        def close():
            try:
                if win.grab_current()==win:win.grab_release()
            except tk.TclError:pass
            win.destroy()
            if parent is not self.root and parent.winfo_exists() and parent.winfo_viewable():
                parent.grab_set();parent.focus_set()
        win.protocol("WM_DELETE_WINDOW",close)
        win.bind("<Escape>",lambda _e:close())
        return win,close,min(width,self.root.winfo_screenwidth()-40)

    def _show_dialog(self,win,width):
        win.update_idletasks()
        h=win.winfo_reqheight();screen_w=win.winfo_screenwidth();screen_h=win.winfo_screenheight()
        x=max(12,(screen_w-width)//2);y=max(12,(screen_h-h)//2)
        win.geometry(f"{width}x{h}+{x}+{y}")
        win.deiconify();win.update_idletasks()
        if self.root.winfo_viewable() and win.winfo_viewable():
            win.grab_set();win.focus_set()

    def about(self):
        result=self._dialog("about_dialog","Giới thiệu · Soft Việt Studio",640)
        if result is None:return
        win,close,width=result
        p=self.palette
        frame=ttk.Frame(win,padding=16)
        frame.pack(fill="both",expand=True)
        hero=ttk.Frame(frame,style="Brand.TFrame",padding=15);hero.pack(fill="x")
        logo=Path(__file__).resolve().parent/"studio-assets"/"softviet-logo.png"
        try:
            win.logo=tk.PhotoImage(file=str(logo)).subsample(3,3)
            ttk.Label(hero,image=win.logo,background="white").pack(side="left",padx=(0,13))
        except (OSError,tk.TclError):pass
        titles=ttk.Frame(hero,style="Brand.TFrame");titles.pack(side="left",fill="x",expand=True)
        ttk.Label(titles,text="SOFT VIỆT DIGITAL  /  VOICE AI",style="Brand.TLabel").pack(anchor="w")
        ttk.Label(titles,text="Soft Việt Studio",style="BrandTitle.TLabel").pack(anchor="w",pady=3)
        ttk.Label(titles,text=f"Phiên bản {STUDIO_VERSION}  •  Xử lý giọng đọc cục bộ",style="Brand.TLabel").pack(anchor="w")
        card=ttk.Frame(frame,padding=14,style="Card.TFrame");card.pack(fill="x",pady=(10,0))
        ttk.Label(card,text="Biến ý tưởng thành giọng nói",style="Section.TLabel").pack(anchor="w")
        ttk.Label(card,text="Studio giọng đọc dành cho nhà sáng tạo nội dung, doanh nghiệp và cộng đồng. "
                  "Tạo giọng Việt/Anh, clone giọng được phép, xử lý TXT tới 2 triệu ký tự và xuất một file WAV/FLAC.",style="Card.TLabel",wraplength=width-90,justify="left").pack(anchor="w",pady=(5,8))
        ttk.Label(card,text="RIÊNG TƯ · Văn bản và mẫu giọng xử lý trên máy.",style="Step.TLabel",wraplength=width-90).pack(anchor="w")
        contacts=ttk.Frame(card,style="Card.TFrame");contacts.pack(fill="x",pady=(8,0))
        ttk.Button(contacts,text="Website · softviet.vn",command=lambda:self.open_contact("https://softviet.vn")).pack(side="left",padx=(0,5))
        ttk.Button(contacts,text="Zalo · 0972.555.414",command=lambda:self.open_contact("https://zalo.me/0972555414")).pack(side="left")
        authors=ttk.Frame(frame,padding=12,style="Card.TFrame");authors.pack(fill="x",pady=(10,0))
        ttk.Label(authors,text="Phát triển & nguồn mở",style="Section.TLabel").pack(anchor="w")
        ttk.Label(authors,text="Giao diện độc lập do Soft Việt Digital phát triển. VieNeu-TTS v3 Turbo: Phạm Nguyễn Ngọc Bảo (Apache-2.0). Kokoro 82M: hexgrad; sherpa-onnx: k2-fsa (Apache-2.0). Không phải ứng dụng chính thức của VieNeu-TTS. Chỉ clone giọng có quyền sử dụng.",
                  style="Muted.TLabel",wraplength=width-85,justify="left").pack(anchor="w",pady=(5,7))
        sources=ttk.Frame(authors,style="Card.TFrame");sources.pack(fill="x")
        for title,url in (("VieNeu-TTS","https://github.com/pnnbao97/VieNeu-TTS"),
                          ("Model VieNeu","https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo"),
                          ("Kokoro","https://huggingface.co/hexgrad/Kokoro-82M"),
                          ("sherpa-onnx","https://github.com/k2-fsa/sherpa-onnx")):
            ttk.Button(sources,text=title,command=lambda u=url:self.open_contact(u)).pack(side="left",padx=(0,4))
        updates_card=ttk.Frame(frame,padding=10,style="Card.TFrame");updates_card.pack(fill="x",pady=(10,0))
        ttk.Label(updates_card,text="Phiên bản & cập nhật",style="AudioState.TLabel").pack(anchor="w")
        ttk.Label(updates_card,textvariable=self.update_status,style="Muted.TLabel",wraplength=width-80).pack(anchor="w",pady=(3,4))
        controls=ttk.Frame(updates_card,style="Card.TFrame");controls.pack(fill="x")
        ttk.Button(controls,text="Kiểm tra ngay",command=lambda:self.check_updates(manual=True)).pack(side="left",padx=(0,4))
        ttk.Button(controls,text="GitHub Releases",command=self.open_update_page).pack(side="left")
        ttk.Checkbutton(updates_card,text="Kiểm tra tự động khi mở",variable=self.update_auto,command=self.set_auto_update).pack(anchor="w",pady=(3,0))
        footer=ttk.Frame(frame);footer.pack(fill="x",pady=(12,0))
        ttk.Button(footer,text="Ủng hộ tác giả · DONATE",style="Donate.TButton",command=lambda:self.donate(win)).pack(side="left")
        ttk.Button(footer,text="Đóng",command=close).pack(side="right")
        ttk.Label(frame,text="Chuyên cung cấp giải pháp số và chuyển đổi số cho doanh nghiệp.",
                  style="Marketing.TLabel",wraplength=width-60).pack(anchor="w",pady=(8,0))
        self._show_dialog(win,width)

    def donate(self,parent=None):
        result=self._dialog("donate_dialog","Ủng hộ tác giả · Soft Việt Studio",460,parent)
        if result is None:return
        win,close,width=result
        path=Path(__file__).resolve().parent/"studio-assets"/"donate-qr.jpg"
        frame=ttk.Frame(win,padding=14);frame.pack(fill="both",expand=True)
        hero=ttk.Frame(frame,style="Brand.TFrame",padding=10);hero.pack(fill="x")
        ttk.Label(hero,text="Cảm ơn anh/chị!",style="BrandTitle.TLabel").pack(anchor="center")
        ttk.Label(hero,text="ỦNG HỘ TÁC GIẢ  ·  SOFT VIỆT STUDIO",style="Brand.TLabel").pack(anchor="center")
        ttk.Label(frame,text="Sự ủng hộ hoàn toàn tự nguyện, giúp duy trì và phát triển phần mềm.",wraplength=width-50,justify="center").pack(pady=(8,5))
        try:
            from PIL import Image,ImageTk
            with Image.open(path) as original:
                # Keep the original file unchanged. Only omit empty margin in the preview.
                picture=original.crop((120,200,471,850)) if original.size==(591,1280) else original.copy()
                limit=min(540,max(300,win.winfo_screenheight()-340))
                picture.thumbnail((width-44,limit),Image.Resampling.LANCZOS)
                win.qr_image=ImageTk.PhotoImage(picture,master=win)
            ttk.Label(frame,image=win.qr_image,background="#F5F8E8").pack(pady=(2,5))
            ttk.Label(frame,text="Quét QR trên ứng dụng ngân hàng. Kiểm tra người nhận trước khi chuyển.",wraplength=width-50,justify="center").pack(pady=(2,8))
            def view_original():
                try:
                    if os.name=="nt":os.startfile(str(path))
                    else:webbrowser.open(path.as_uri())
                except OSError:messagebox.showwarning("QR","Không mở được ảnh gốc.",parent=win)
            ttk.Button(frame,text="Xem ảnh QR gốc",command=view_original).pack(side="left")
        except (OSError,ValueError,ImportError,tk.TclError):
            ttk.Label(frame,text="Không tìm thấy ảnh QR. Vui lòng liên hệ Soft Việt Digital.",wraplength=width-50,justify="center").pack(pady=20)
        ttk.Button(frame,text="Đóng",command=close).pack(side="right")
        self._show_dialog(win,width)

    def _donate_pulse(self,step=0):
        # A slow, subtle amber pulse, not an on/off flash. No animation while hidden.
        try:
            if not self.root.winfo_exists():return
            if self.root.winfo_viewable():
                colors=("#FFC66A","#FFDB91","#FFE6AB","#FFDB91")
                ttk.Style(self.root).configure("Donate.TButton",background=colors[step%len(colors)])
                step+=1
            self.donate_timer=self.root.after(900,lambda:self._donate_pulse(step))
        except tk.TclError:pass

    def open_contact(self, url):
        # Explicit user click only; the offline synthesizer never opens any site.
        try:
            if not webbrowser.open(url, new=2):
                raise RuntimeError("Không mở được trình duyệt.")
        except Exception:
            messagebox.showinfo("Soft Việt Digital", "Website: softviet.vn\nZalo: 0972.555.414", parent=self.root)

    PALETTES = {
        "dark": dict(bg="#101725", panel="#1A2435", raised="#222F44", field="#111C2D",
                     text="#F1F5FA", muted="#AABAD0", line="#34445C", primary="#17A681",
                     primary_hover="#21BE96", primary_text="#071C18", selected="#265A59",
                     focus="#59DBC3", warning="#F7CD92", danger="#F5A4B2", header="#17253D"),
        "light": dict(bg="#EDF2F7", panel="#FFFFFF", raised="#E8EEF5", field="#F7F9FC",
                      text="#15263D", muted="#54657C", line="#C8D3E1", primary="#087E64",
                      primary_hover="#076650", primary_text="#FFFFFF", selected="#D2F0E8",
                      focus="#087E64", warning="#80500B", danger="#A33146", header="#17253D"),
    }

    def apply_theme(self, name):
        self.theme_name = name
        p = self.palette = self.PALETTES[name]
        r = self.root
        r.configure(bg=p["bg"])
        st = ttk.Style(r); st.theme_use("clam")
        font=("Segoe UI", 10)
        st.configure(".", font=font, foreground=p["text"], background=p["bg"],
                     bordercolor=p["line"], lightcolor=p["line"], darkcolor=p["line"],
                     troughcolor=p["field"], focuscolor=p["focus"], selectbackground=p["selected"],
                     selectforeground=p["text"], insertcolor=p["text"])
        st.configure("TFrame", background=p["bg"])
        st.configure("Card.TFrame", background=p["panel"])
        st.configure("TLabel", background=p["bg"], foreground=p["text"])
        st.configure("Card.TLabel", background=p["panel"], foreground=p["text"])
        st.configure("Muted.TLabel", background=p["panel"], foreground=p["muted"], font=("Segoe UI",9))
        st.configure("Title.TLabel", font=("Segoe UI",22,"bold"), foreground=p["text"], background=p["bg"])
        st.configure("Section.TLabel", font=("Segoe UI",15,"bold"), foreground=p["text"], background=p["panel"])
        st.configure("Step.TLabel", font=("Segoe UI",9,"bold"), foreground=p["focus"], background=p["panel"])
        st.configure("Brand.TFrame", background=p["header"])
        st.configure("Brand.TLabel", background=p["header"], foreground="#C6D8EE", font=("Segoe UI",9,"bold"))
        st.configure("BrandTitle.TLabel", background=p["header"], foreground="#F4F8FF", font=("Segoe UI",20,"bold"))
        st.configure("Donate.TButton",background="#FFC66A",foreground="#30220B",padding=(10,6),font=("Segoe UI",10,"bold"),borderwidth=1)
        st.map("Donate.TButton",background=[("active","#FFE6AB")],foreground=[("!disabled","#30220B")])
        st.configure("Brand.TButton", background="#273B57", foreground="#EFF6FF", padding=(9,5), borderwidth=0)
        st.map("Brand.TButton", background=[("active","#355473")], foreground=[("disabled","#90A2BB")])
        st.configure("Marketing.TFrame", background=p["bg"])
        st.configure("Marketing.TLabel", background=p["bg"], foreground=p["muted"], font=("Segoe UI",9))
        st.configure("TButton", background=p["raised"], foreground=p["text"], borderwidth=1, padding=(9,5), relief="flat")
        st.map("TButton", background=[("disabled",p["panel"]),("active",p["selected"])],
               foreground=[("disabled",p["muted"]),("!disabled",p["text"])], bordercolor=[("focus",p["focus"])])
        st.configure("Primary.TButton", foreground=p["primary_text"], background=p["primary"],
                     borderwidth=1, padding=(13,8), font=("Segoe UI",11,"bold"))
        st.map("Primary.TButton", background=[("disabled",p["raised"]),("active",p["primary_hover"])],
               foreground=[("disabled",p["muted"]),("!disabled",p["primary_text"])])
        st.configure("Source.TRadiobutton", background=p["raised"], foreground=p["text"], padding=(8,6))
        st.map("Source.TRadiobutton", background=[("selected",p["selected"]),("active",p["raised"])],
               indicatorcolor=[("selected",p["focus"]),("!selected",p["field"])])
        st.configure("TCheckbutton", background=p["panel"], foreground=p["text"], padding=(0,2))
        st.map("TCheckbutton", background=[("active",p["panel"])], indicatorcolor=[("selected",p["focus"]),("!selected",p["field"])])
        st.configure("TEntry", fieldbackground=p["field"], foreground=p["text"], padding=6, insertcolor=p["text"])
        st.configure("TCombobox", fieldbackground=p["field"], foreground=p["text"], background=p["raised"], padding=4, arrowcolor=p["text"])
        st.map("TCombobox", fieldbackground=[("readonly",p["field"]),("disabled",p["raised"])],
               foreground=[("readonly",p["text"]),("disabled",p["muted"])], selectbackground=[("readonly",p["field"])],
               selectforeground=[("readonly",p["text"])])
        st.configure("TNotebook", background=p["bg"], borderwidth=0, tabmargins=(0,0,0,0))
        st.configure("TNotebook.Tab", background=p["raised"], foreground=p["muted"], padding=(19,9), font=("Segoe UI",10,"bold"))
        st.map("TNotebook.Tab", background=[("selected",p["panel"]),("active",p["selected"])],
               foreground=[("selected",p["text"]),("active",p["text"])])
        st.configure("Treeview", background=p["panel"], fieldbackground=p["panel"], foreground=p["text"], rowheight=34, borderwidth=0)
        st.configure("Treeview.Heading", background=p["raised"], foreground=p["text"], font=("Segoe UI",10,"bold"), padding=(5,7))
        st.map("Treeview", background=[("selected",p["selected"])], foreground=[("selected",p["text"])])
        st.map("Treeview.Heading", background=[("active",p["selected"])])
        st.configure("Vertical.TScrollbar", background=p["raised"], arrowcolor=p["muted"], troughcolor=p["field"], width=12)
        st.configure("Audio.Horizontal.TProgressbar", troughcolor=p["field"], background=p["primary"],
                     lightcolor=p["primary"], darkcolor=p["primary"], thickness=12, borderwidth=0)
        st.configure("AudioPercent.TLabel", background=p["panel"], foreground=p["focus"], font=("Segoe UI",23,"bold"))
        st.configure("AudioState.TLabel", background=p["panel"], foreground=p["text"], font=("Segoe UI",10,"bold"))
        r.option_add("*TCombobox*Listbox.background",p["field"])
        r.option_add("*TCombobox*Listbox.foreground",p["text"])
        r.option_add("*TCombobox*Listbox.selectBackground",p["selected"])
        r.option_add("*TCombobox*Listbox.selectForeground",p["text"])
        for attr in ("editor","file_preview"):
            widget=getattr(self,attr,None)
            if widget is not None:
                widget.configure(bg=p["field"],fg=p["text"],insertbackground=p["text"],
                                 selectbackground=p["selected"],selectforeground=p["text"],
                                 highlightbackground=p["line"],highlightcolor=p["focus"])
        if hasattr(self,"voice_list"):
            self.voice_list.configure(bg=p["field"],fg=p["text"],selectbackground=p["selected"],
                selectforeground=p["text"],highlightbackground=p["line"],highlightcolor=p["focus"])
        if hasattr(self,"workspace_canvas"):self.workspace_canvas.configure(bg=p["bg"])
        if hasattr(self,"theme_btn"):self.theme_btn.configure(text="Giao diện sáng" if name=="dark" else "Giao diện tối")
        for tree in (getattr(self,"tree",None),getattr(self,"lib_tree",None)):
            if tree is not None:
                tree.tag_configure("odd",background=p["panel"]);tree.tag_configure("even",background=p["raised"])

    def theme_preference(self):
        try:
            value=json.loads((self.directory/"studio-ui.json").read_text(encoding="utf8"))
            return value.get("theme") if isinstance(value,dict) and value.get("theme") in self.PALETTES else "dark"
        except (OSError,ValueError): return "dark"

    def toggle_theme(self):
        self.apply_theme("light" if self.theme_name=="dark" else "dark")
        # Separate, atomic preference: never mutate voice, output or history configuration.
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",dir=self.directory,prefix=".studio-ui-",delete=False) as f:
                temp=Path(f.name);json.dump({"theme":self.theme_name},f)
            os.replace(temp,self.directory/"studio-ui.json")
        except OSError:
            if temp is not None:temp.unlink(missing_ok=True)

    def init_ui(self):
        r = self.root
        r.title(f"Soft Việt Studio {STUDIO_VERSION} · Soft Việt Digital")
        r.minsize(860, 620)
        wp,hp = r.winfo_screenwidth(),r.winfo_screenheight()
        r.geometry(f"{min(wp-30,1280)}x{min(hp-78,880)}")
        self.apply_theme(self.theme_preference())
        p = self.palette
        c = ttk.Frame(r, padding=(14, 10))
        c.pack(fill="both", expand=True)
        head = ttk.Frame(c, padding=(12,6),style="Brand.TFrame")
        head.pack(fill="x", pady=(0,9))
        assets = Path(__file__).resolve().parent / "studio-assets"
        try:
            self.logo = tk.PhotoImage(file=str(assets/"softviet-logo.png")).subsample(4,4)
            ttk.Label(head, image=self.logo, background="#FFFFFF").pack(side="left", padx=(0,12))
            r.iconbitmap(str(assets/"softviet.ico"))
        except (OSError, tk.TclError):
            pass
        heading = ttk.Frame(head,style="Brand.TFrame")
        heading.pack(side="left", fill="x", expand=True)
        ttk.Label(heading, text="Soft Việt Studio", style="BrandTitle.TLabel").pack(anchor="w")
        ttk.Label(heading, text=f"VOICE AI  /  PHÒNG THU SỐ  ·  V{STUDIO_VERSION}", style="Brand.TLabel").pack(anchor="w", pady=(1,0))
        self.engine_label = tk.StringVar(value="VieNeu V3 Turbo · Kokoro · Offline")
        ttk.Label(heading, textvariable=self.engine_label, style="Brand.TLabel").pack(anchor="w", pady=(3,0))
        links=ttk.Frame(head,style="Brand.TFrame")
        links.pack(side="right", padx=(8,0))
        ttk.Button(links, text="Website: softviet.vn", style="Brand.TButton", command=lambda: self.open_contact("https://softviet.vn")).pack(fill="x", pady=(0,3))
        ttk.Button(links, text="Zalo: 0972.555.414", style="Brand.TButton", command=lambda: self.open_contact("https://zalo.me/0972555414")).pack(fill="x", pady=(0,3))
        # Cosmetic only: no fake waveforms or activity meters.
        self.theme_btn=ttk.Button(head,text="Giao diện sáng",style="Brand.TButton",command=self.toggle_theme)
        self.theme_btn.pack(side="right",padx=(4,0))
        ttk.Button(head,text="Giới thiệu",style="Brand.TButton",command=self.about).pack(side="right",padx=(4,0))
        self.donate_btn=ttk.Button(head,text="Ủng hộ · Donate",style="Donate.TButton",command=self.donate)
        self.donate_btn.pack(side="right",padx=(4,0))
        brand_foot=ttk.Frame(c, padding=(4,2), style="Marketing.TFrame")
        brand_foot.pack(side="bottom", fill="x", pady=(7,0))
        ttk.Label(brand_foot, text="Soft Việt Digital  |  Chuyên cung cấp giải pháp số và chuyển đổi số cho doanh nghiệp.", style="Marketing.TLabel", anchor="center", wraplength=820).pack(fill="x")
        self.update_banner=ttk.Frame(c,padding=(10,7),style="Card.TFrame")
        ttk.Label(self.update_banner,textvariable=self.update_notice,style="AudioState.TLabel",wraplength=560).pack(side="left",fill="x",expand=True)
        ttk.Button(self.update_banner,text="Xem bản mới",style="Primary.TButton",command=self.open_update_page).pack(side="right")
        ttk.Button(self.update_banner,text="Để sau",command=self.defer_update).pack(side="right",padx=6)
        nb = self.tabs = ttk.Notebook(c)
        nb.pack(fill="both", expand=True)
        nb.enable_traversal()
        create, history, library = (ttk.Frame(nb, padding=8) for _ in range(3))
        self.create_tab = create
        self.library_tab = library
        nb.add(create, text="01  Tạo giọng đọc")
        nb.add(library, text="02  Thư viện giọng")
        nb.add(history, text="03  Lịch sử audio")
        storage = ttk.Frame(nb, padding=22)
        nb.add(storage, text="04  Lưu trữ & xuất")
        self.storage_dir = tk.StringVar(value=str(self.history.wav))
        options = {"wav": "Chỉ WAV", "text": "WAV + nội dung (.txt)",
                   "full": "Đầy đủ: WAV + nội dung + thông tin (.json)"}
        self.storage_mode = tk.StringVar(value=options[self.history.output_mode])
        ttk.Label(storage,text="Không gian lưu trữ",style="Title.TLabel").pack(anchor="w",pady=(0,4))
        ttk.Label(storage,text="Chọn ổ đĩa, quản lý đầu ra và tiết kiệm dung lượng.").pack(anchor="w",pady=(0,18))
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
                  "File nghe thử và file tạm mới nằm trong thư mục đã cấu hình; lịch sử và thư viện giọng không bị xóa.\nTXT dài luôn chỉ xuất một WAV/FLAC; đoạn tạm được giữ khi dừng và dọn khi hoàn thành.",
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
        ttk.Separator(storage).pack(fill="x",pady=(14,10))
        ttk.Label(storage,text="Cập nhật phần mềm",style="Title.TLabel").pack(anchor="w",pady=(0,5))
        ttk.Checkbutton(storage,text="Tự kiểm tra phiên bản mới khi mở Soft Việt Studio",variable=self.update_auto,command=self.set_auto_update).pack(anchor="w")
        ttk.Label(storage,text="Chỉ đọc thông tin bản phát hành công khai trên GitHub, không gửi văn bản, giọng đọc hoặc lịch sử. Không tự tải/cài bản mới.",wraplength=640).pack(anchor="w",pady=(4,5))
        ttk.Label(storage,textvariable=self.update_status,wraplength=640).pack(anchor="w")
        ttk.Button(storage,text="Kiểm tra ngay",command=lambda:self.check_updates(manual=True)).pack(anchor="w",pady=(5,0))
        # Scroll only the workspace when the laptop window is short. Controls remain native.
        self.action_strip=ttk.Frame(create,padding=(8,6),style="Card.TFrame")
        self.action_strip.pack(side="bottom",fill="x",pady=(5,0))
        self.workspace_canvas=tk.Canvas(create,bg=p["bg"],highlightthickness=0)
        viewport=self.workspace_canvas
        scroll=ttk.Scrollbar(create,orient="vertical",command=viewport.yview)
        viewport.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");viewport.pack(side="left",fill="both",expand=True)
        create=ttk.Frame(viewport)
        window=viewport.create_window(0,0,anchor="nw",window=create)
        def fit_workspace(_event=None):
            viewport.itemconfigure(window,width=max(1,viewport.winfo_width()),
                height=max(430,viewport.winfo_height(),create.winfo_reqheight()+6))
            viewport.configure(scrollregion=viewport.bbox("all"))
        viewport.bind("<Configure>",fit_workspace)
        create.bind("<Configure>",lambda _e:viewport.configure(scrollregion=viewport.bbox("all")))
        self.workspace_frame=create
        create.columnconfigure(1, weight=1)
        create.rowconfigure(0, weight=1)
        left = ttk.Frame(create, padding=12, style="Card.TFrame", width=328)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,12))
        left.grid_propagate(False)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(3, weight=1)
        ttk.Label(left,text="01  ·  Chọn chất giọng",style="Section.TLabel").grid(sticky="w",row=1)
        selector = ttk.Frame(left,style="Card.TFrame")
        selector.grid(row=2,column=0,sticky="ew",pady=(6,7))
        for i,(title,value) in enumerate((("Tiếng Việt",PRESET),("Tiếng Anh",ENGLISH),("Clone giọng",CLONE),("Giọng đã lưu",LIBRARY))):
            selector.columnconfigure(i%2,weight=1)
            ttk.Radiobutton(selector,text=title,value=value,variable=self.mode,command=self.switch_mode,style="Source.TRadiobutton").grid(row=i//2,column=i%2,sticky="ew",padx=2,pady=2)
        self.preset = ttk.Frame(left, style="Card.TFrame")
        self.preset.grid(row=3, column=0, sticky="nsew")
        searchrow=ttk.Frame(self.preset,style="Card.TFrame")
        searchrow.pack(fill="x",pady=(0,5))
        ttk.Label(searchrow,text="Tìm giọng",style="Card.TLabel").pack(side="left",padx=(0,7))
        ttk.Entry(searchrow,textvariable=self.search,width=16).pack(side="left",fill="x",expand=True)
        f = ttk.Frame(self.preset, style="Card.TFrame")
        f.pack(fill="x")
        for col, (title, variable, values) in enumerate((
            ("Giới tính", self.gender, GENDERS), ("Vùng giọng", self.region, REGIONS))):
            f.columnconfigure(col, weight=1)
            ttk.Label(f, text=title, style="Card.TLabel").grid(row=0, column=col, sticky="w")
            combo=ttk.Combobox(f, textvariable=variable, values=(ALL,*values), width=12, state="readonly")
            combo.grid(row=1,column=col,sticky="ew",padx=(0,3))
            if variable is self.region: self.region_combo=combo
        stylerow=ttk.Frame(self.preset,style="Card.TFrame")
        stylerow.pack(fill="x",pady=(5,2))
        ttk.Label(stylerow,text="Phong cách",style="Card.TLabel").pack(side="left",padx=(0,6))
        self.style_combo=ttk.Combobox(stylerow,textvariable=self.style_filter,width=15,
                                     values=(ALL,*STYLES[:3],CHILD_STYLE),state="readonly")
        self.style_combo.pack(side="left",fill="x",expand=True)
        filter_actions=ttk.Frame(self.preset,style="Card.TFrame")
        filter_actions.pack(fill="x",pady=(0,2))
        self.featured_check=ttk.Checkbutton(filter_actions,text="Đề xuất / yêu thích",variable=self.featured)
        self.featured_check.pack(side="left")
        ttk.Button(filter_actions,text="Xóa lọc",command=self.reset_filters).pack(side="right")
        countrow=ttk.Frame(self.preset,style="Card.TFrame")
        countrow.pack(fill="x",pady=(0,3))
        self.favorite_btn=ttk.Button(countrow,text="Yêu thích",command=self.toggle_favorite)
        self.favorite_btn.pack(side="right")
        ttk.Label(countrow,textvariable=self.count_voices,style="Muted.TLabel").pack(side="left")
        list_wrap = ttk.Frame(self.preset, style="Card.TFrame")
        list_wrap.pack(fill="both", expand=True)
        self.voice_list = tk.Listbox(list_wrap, height=5, exportselection=False, activestyle="dotbox", font=("Segoe UI", 10),
                                     selectbackground=p["selected"],selectforeground=p["text"],bg=p["field"],fg=p["text"],relief="flat",bd=0,highlightthickness=1,highlightbackground=p["line"],highlightcolor=p["focus"])
        v = ttk.Scrollbar(list_wrap, command=self.voice_list.yview)
        self.voice_list.configure(yscrollcommand=v.set)
        v.pack(side="right", fill="y")
        self.voice_list.pack(side="left", fill="both", expand=True)
        self.voice_list.bind("<<ListboxSelect>>", self.choose_preset)
        ttk.Label(self.preset, textvariable=self.voice_info, style="Muted.TLabel",
                  wraplength=296).pack(anchor="w",pady=(3,0))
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
        ttk.Label(right,text="02  ·  Nội dung cần đọc",style="Section.TLabel").pack(anchor="w",pady=(0,3))
        ttk.Label(right,text="Soạn tối đa 100.000 ký tự · Mở TXT tới 2 triệu ký tự · Một file WAV/FLAC.",
                  style="Muted.TLabel",wraplength=470).pack(anchor="w")
        filebar = ttk.Frame(right, style="Card.TFrame")
        filebar.pack(fill="x", pady=(3,2))
        self.import_btn=ttk.Button(filebar,text="Mở TXT…",command=self.pick_text_file)
        self.import_btn.pack(side="left")
        self.clear_file_btn=ttk.Button(filebar,text="Bỏ TXT",command=self.clear_text_file,state="disabled")
        self.clear_file_btn.pack(side="left",padx=4)
        self.file_format_combo=ttk.Combobox(filebar,textvariable=self.file_format,values=("FLAC","WAV"),state="disabled",width=7)
        self.file_format_combo.pack(side="right")
        ttk.Label(filebar,text="Định dạng:",style="Card.TLabel").pack(side="right",padx=4)
        ttk.Label(right,textvariable=self.file_name,style="Muted.TLabel",wraplength=470).pack(anchor="w")
        ttk.Label(right,textvariable=self.current,style="AudioState.TLabel",wraplength=470).pack(anchor="w",pady=(4,6))
        controls = ttk.Frame(right, style="Card.TFrame")
        controls.pack(fill="x", pady=(0,4))
        ttk.Label(controls, text="Phát âm", style="Card.TLabel").pack(side="left", padx=(0,7))
        self.quality_combo=ttk.Combobox(controls, textvariable=self.quality, values=tuple(QUALITY_OPTIONS), width=23, state="readonly")
        self.quality_combo.pack(side="left")
        self.speed_label=ttk.Label(controls,text="Tốc độ (x)",style="Card.TLabel")
        self.speed_label.pack(side="left",padx=(10,4))
        self.speed_combo=ttk.Combobox(controls,textvariable=self.speed,values=("0.65","0.75","0.85","0.90","1.00","1.10","1.20","1.30","1.50"),width=6,state="readonly")
        self.speed_combo.pack(side="left")
        self.engine_help=tk.StringVar(value="Phong cách nằm trong giọng mẫu. Chế độ linh hoạt có thể thay đổi nhịp diễn đạt.")
        ttk.Label(right, textvariable=self.engine_help,
                  style="Muted.TLabel",wraplength=470).pack(anchor="w", pady=(0,5))
        cues = self.cues = ttk.Frame(right, style="Card.TFrame")
        cues.pack(fill="x", pady=(0,5))
        ttk.Label(cues, text="Biểu cảm thử nghiệm:", style="Card.TLabel").pack(side="left", padx=(0,5))
        for label, cue in (("Cười", "[cười]"), ("Thở dài", "[thở dài]"), ("Hắng giọng", "[hắng giọng]")):
            ttk.Button(cues, text=label, command=lambda v=cue: self.insert_cue(v)).pack(side="left", padx=(0,4))
        tw = ttk.Frame(right, style="Card.TFrame")
        tw.pack(fill="both", expand=True)
        self.editor = tk.Text(tw,height=4,font=("Segoe UI",12),wrap="word",padx=12,pady=10,
                              undo=True,bg=p["field"],fg=p["text"],relief="flat",bd=0,insertbackground=p["text"],
                              highlightthickness=1,highlightbackground=p["line"],highlightcolor=p["focus"])
        self.file_preview=tk.Text(tw,height=4,font=("Segoe UI",11),wrap="word",padx=12,pady=10,bd=0,
                              bg=p["field"],fg=p["text"],relief="flat",highlightthickness=1,highlightbackground=p["line"])
        self.file_preview.configure(state="disabled")
        self.editor_scroll=ttk.Scrollbar(tw,command=self.editor.yview)
        self.editor.configure(yscrollcommand=self.editor_scroll.set)
        self.file_preview.configure(yscrollcommand=self.editor_scroll.set)
        self.editor_scroll.pack(side="right",fill="y")
        self.editor.pack(side="left", fill="both", expand=True)
        self.editor.bind("<<Modified>>", self.count_text)
        ttk.Label(right,textvariable=self.counter,style="Muted.TLabel").pack(anchor="e",pady=(3,5))
        bar = self.action_strip
        ttk.Label(bar,text="BƯỚC 03  /  XUẤT AUDIO",style="Step.TLabel").grid(row=0,column=0,sticky="w",padx=(0,6))
        ttk.Label(bar,textvariable=self.last_label,style="Muted.TLabel",wraplength=270).grid(row=1,column=0,sticky="w",padx=(0,8))
        self.generate=ttk.Button(bar,text="Tạo audio",style="Primary.TButton",command=self.render)
        self.generate.grid(row=0,column=4,rowspan=2,sticky="nsew",padx=(7,0))
        self.preview_btn=ttk.Button(bar,text="Nghe thử giọng",command=self.preview_voice)
        self.preview_btn.grid(row=0,column=1,rowspan=2,sticky="ew",padx=3)
        self.play_last_btn=ttk.Button(bar,text="Nghe gần nhất",command=lambda:self.play(self.latest))
        self.play_last_btn.grid(row=0,column=2,rowspan=2,sticky="ew",padx=3)
        ttk.Button(bar,text="Dừng nghe",command=self.stop).grid(row=0,column=3,rowspan=2,sticky="ew",padx=3)
        bar.columnconfigure(0,weight=1);bar.columnconfigure(4,weight=1)
        top = ttk.Frame(library)
        top.pack(fill="x", pady=(0,8))
        ttk.Label(top,text="Thư viện cá nhân",style="Title.TLabel").pack(side="left")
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
        self.lib_empty=ttk.Label(table,text="Chưa có giọng đã lưu.\nChọn «Thêm mẫu đã được phép» để bắt đầu.",
                                   style="Card.TLabel",justify="center",padding=12)
        self.lib_count=tk.StringVar(value="0 giọng")
        ttk.Label(top,textvariable=self.lib_count).pack(side="left",padx=12)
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
        ttk.Label(f,text="Tìm file / giọng").pack(side="left")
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
        self.history_empty=ttk.Label(table,text="Chưa có audio.\nTạo giọng đọc để bắt đầu.",style="Card.TLabel",justify="center",padding=12)
        self.history_count=tk.StringVar(value="0 audio")
        ttk.Label(f,textvariable=self.history_count).pack(side="right",padx=8)
        self.tree.bind("<Double-1>", lambda _event: self.play(self.selected()))
        self.tree.bind("<Return>", lambda _event: self.play(self.selected()))
        line = ttk.Frame(history)
        line.pack(fill="x", pady=(8,0))
        ttk.Button(line,text="Nghe bản đã chọn",command=lambda: self.play(self.selected())).pack(side="left")
        ttk.Button(line,text="Dừng nghe",command=self.stop).pack(side="left",padx=5)
        ttk.Button(line,text="Mở file đã chọn",command=self.open_selected).pack(side="left",padx=5)
        ttk.Button(line,text="Mở thư mục audio",command=self.open_output_directory).pack(side="right")
        for var in (self.history_search,self.history_kind):

            var.trace_add("write",lambda *_: self.refresh_history())
        # Global job panel stays visible while browsing History, Library or Storage.
        progress_card=ttk.Frame(c,padding=(10,5),style="Card.TFrame")
        progress_card.pack(side="bottom",fill="x",pady=(5,0),before=nb)
        progress_card.columnconfigure(1,weight=1)
        ttk.Label(progress_card,textvariable=self.render_percent,style="AudioPercent.TLabel",width=5,anchor="center").grid(row=0,column=0,rowspan=2,sticky="ns",padx=(0,8))
        ttk.Label(progress_card,textvariable=self.render_detail,style="AudioState.TLabel",wraplength=590).grid(row=0,column=1,sticky="w")
        self.render_progress=ttk.Progressbar(progress_card,mode="determinate",maximum=1,value=0,style="Audio.Horizontal.TProgressbar")
        self.render_progress.grid(row=1,column=1,sticky="ew",pady=(4,0))
        ttk.Label(progress_card,textvariable=self.render_time,style="Muted.TLabel").grid(row=2,column=1,sticky="w",pady=(3,0))
        self.cancel_btn=ttk.Button(progress_card,text="Dừng / Hủy",command=self.cancel_render,state="disabled")
        self.cancel_btn.grid(row=0,column=2,rowspan=3,sticky="e",padx=(12,0))
        foot = ttk.Frame(c)
        foot.pack(side="bottom", fill="x", pady=(9,0), before=nb)
        ttk.Label(foot, textvariable=self.status, wraplength=715).pack(side="left", fill="x", expand=True)
        ttk.Button(foot, text="Mở thư mục audio", command=self.open_output_directory).pack(side="right")
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.bind("<Control-Return>", lambda _event: self.render())
        r.bind("<Control-o>",lambda _event: (self.tabs.select(self.create_tab),self.pick_text_file(),"break")[-1])
        self.apply_theme(self.theme_name)
        def stop_donate_pulse(event):
            if event.widget is r and getattr(self,"donate_timer",None) is not None:
                try:r.after_cancel(self.donate_timer)
                except tk.TclError:pass
                self.donate_timer=None
        r.bind("<Destroy>",stop_donate_pulse,add="+")
        self._donate_pulse()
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
        self.editor.pack_forget()
        self.file_preview.configure(state="normal");self.file_preview.delete("1.0","end")
        self.file_preview.insert("1.0","XEM TRƯỚC FILE TXT\n\n"+content[:2400]+("\n\n… (toàn bộ nội dung sẽ được đọc)" if len(content)>2400 else ""))
        self.file_preview.configure(state="disabled")
        self.file_preview.pack(side="left",fill="both",expand=True)
        self.editor_scroll.configure(command=self.file_preview.yview)
        self.counter.set(f"{len(content):,} / 2.000.000 ký tự TXT".replace(",","."))
        self.file_format_combo.configure(state="readonly");self.clear_file_btn.configure(state="normal")
        self.refresh_buttons()

    def clear_text_file(self):
        if self.busy: return
        self.file_text=None
        self.file_name.set("Chưa chọn TXT · Ctrl+O để nhập văn bản dài")
        self.file_preview.pack_forget()
        self.editor.configure(state="normal")
        self.editor.pack(side="left",fill="both",expand=True)
        self.editor_scroll.configure(command=self.editor.yview)
        self.file_format_combo.configure(state="disabled");self.clear_file_btn.configure(state="disabled")
        self.counter.set(f"{len(self.editor.get('1.0','end-1c')):,} / {MAX_JOB_CHARS:,} ký tự".replace(",","."))
        self.refresh_buttons()

    def count_text(self, _event=None):
        if self.editor.edit_modified():
            n = len(self.editor.get("1.0","end-1c"))
            if self.file_text is None:self.counter.set(f"{n:,} / {MAX_JOB_CHARS:,} ký tự".replace(",", "."))
            self.editor.edit_modified(False)
            self.refresh_buttons()

    def insert_cue(self, cue):
        if self.file_text is not None: return
        self.editor.insert("insert", " " + cue + " ")
        self.editor.focus_set()
        self.editor.edit_modified(True)
        self.count_text()
