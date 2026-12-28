"""Voice-mode selection and local voice library management."""
from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from vieneu_studio_core import Voice, CHILD_STYLE, filter_voices, reference_info
from vieneu_voice_library import GENDERS, REGIONS, STYLES
from vieneu_studio_ui_common import ALL, CLONE, ENGLISH, LIBRARY
import kokoro_engine as kokoro

class StudioCatalogMixin:
    """Internal mixin used by Studio; state is initialized in the public entry point."""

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
        self.featured_check.configure(text="Chỉ yêu thích" if english else "Đề xuất / yêu thích")
        self.favorite_btn.configure(state="normal" if english else "disabled")
        self.quality_combo.configure(state="disabled" if english else "readonly")
        self.style_combo.configure(state="readonly")
        self.speed_combo.configure(state="readonly")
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
            displayed=0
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
                self.lib_tree.insert("","end",iid=row["id"],tags=("odd" if displayed%2 else "even",),values=(row["name"],row["gender"],row["region"],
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
