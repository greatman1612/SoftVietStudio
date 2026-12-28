"""UI synthesis controller, worker events, and generation lifecycle."""
from __future__ import annotations

from pathlib import Path
import queue
import threading
import time
import traceback
from tkinter import messagebox
import winsound

from vieneu_studio_core import (CHILD_STYLE, QUALITY_OPTIONS, child_variants, fold,
                                read_voices, render_audio, render_preview, validate_speed,
                                MAX_JOB_CHARS, RenderCancelled)
from vieneu_studio_ui_common import CLONE, ENGLISH, LIBRARY, PRESET
import kokoro_engine as kokoro

class StudioSynthesisMixin:
    """Internal mixin used by Studio; state is initialized in the public entry point."""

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
        content=self.editor.get("1.0","end-1c")
        has_text=self.file_text is not None or (bool(content.strip()) and len(content)<=MAX_JOB_CHARS)
        usable = (self.sample and self.consent.get()) if cloning else voice
        idle = not self.busy
        available=self.english_ready if self.mode.get()==ENGLISH else bool(self.engine)
        self.generate.configure(state="normal" if available and idle and usable and has_text else "disabled")
        self.generate.configure(text="Tạo / tiếp tục TXT" if self.file_text is not None else "Tạo audio")
        if hasattr(self,"import_btn"):
            self.import_btn.configure(state="normal" if idle else "disabled")
            self.clear_file_btn.configure(state="normal" if idle and self.file_text is not None else "disabled")
            self.file_format_combo.configure(state="readonly" if idle and self.file_text is not None else "disabled")
        self.cancel_btn.configure(state="normal" if self.busy=="render" and self.render_phase not in ("publish", "history") and not self.render_cancel.is_set() else "disabled")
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
        speed=validate_speed(self.speed.get())
        return v,speed

    def preview_voice(self):
        if self.mode.get()==ENGLISH:
            if not self.english_ready or self.busy: return
            try: voice,speed=self.english_selection()
            except ValueError as exc:
                messagebox.showwarning("Kokoro",str(exc),parent=self.root); return
            self.stop(); self.busy="preview"; self.refresh_buttons()
            self.status.set("Đang tạo đoạn nghe thử tiếng Anh...")
            self.worker("preview",lambda:kokoro.preview(self.directory,voice.key,speed,cache_dir=self.history.preview_dir))
            return
        if not self.engine or self.busy:
            return
        try:
            opts=self.voice_options()
            speed=validate_speed(self.speed.get())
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
        self.worker("preview",lambda:render_preview(self.engine,self.torch,self.directory,quality=quality,speed=speed,cache_dir=self.history.preview_dir,**opts))

    def load(self):
        engine, torch, presets = self.loader()
        return engine, torch, child_variants(read_voices(engine,presets))

    def worker(self, action, callback):
        def run():
            try:
                self.events.put((action,callback()))
            except RenderCancelled:
                self.events.put(("cancelled",None))
            except Exception as exc:
                try:
                    with (self.directory/"loi-vieneu.log").open("a",encoding="utf-8") as log:
                        if action in ("render","preview"):
                            # Model exceptions may quote input text. Log only
                            # diagnostic stack locations/type, never private text.
                            log.write(action+" "+type(exc).__name__+"\n")
                            log.write("".join(traceback.format_list(traceback.extract_tb(exc.__traceback__)))+"\n")
                        else:log.write(traceback.format_exc()+"\n")
                except OSError:pass
                self.events.put(("error",(action,type(exc).__name__,str(exc))))
        threading.Thread(target=run,daemon=True).start()

    def cancel_render(self):
        if self.busy=="render" and self.render_phase not in ("publish", "history") and not self.render_cancel.is_set():
            self.render_cancel.set()
            self.render_detail.set("Đang hủy · chờ đoạn hiện tại kết thúc")
            self.status.set("Đang hủy sau đoạn đang xử lý; nếu WAV đã lưu, tác vụ sẽ hoàn tất.")
            self.refresh_buttons()

    def _begin_render(self):
        self.render_cancel.clear()
        self.render_started = time.monotonic()
        self.render_done = self.render_total = 0
        self.render_synthesis_started = self.render_last_completed = None
        self.render_phase = "prepare"
        self._set_render_percent(0)
        self.render_detail.set("Đang chuẩn bị · chia văn bản và kiểm tra bộ nhớ")
        self._tick_render_clock()
        self.busy="render"
        self.refresh_buttons()

    def _render_progress(self,done,total):
        self.events.put(("render_progress",(done,total,time.monotonic())))

    def _render_stage(self,stage):
        self.events.put(("render_stage",stage))

    @staticmethod
    def _duration_label(seconds):
        seconds=max(0,int(seconds))
        hours,rem=divmod(seconds,3600)
        minutes,seconds=divmod(rem,60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"

    def _set_render_percent(self, percent):
        percent=max(0,min(100,int(percent)))
        self.render_progress.configure(maximum=1,value=percent/100)
        self.render_percent.set(f"{percent}%")

    def _tick_render_clock(self, *, finished=False):
        if self.render_started is None:return
        elapsed=max(0,time.monotonic()-self.render_started)
        eta="—"
        if finished:
            eta="00:00" if self.render_phase=="complete" else "—"
        elif (self.render_phase=="synthesis" and self.render_done>=2 and self.render_total>self.render_done
              and not self.render_cancel.is_set()):
            # Estimate from actual completed segments, not an artificial ticker.
            spent=self.render_last_completed-self.render_synthesis_started
            average=spent/self.render_done
            remaining=average*(self.render_total-self.render_done)-(time.monotonic()-self.render_last_completed)
            eta="~"+self._duration_label(max(1,remaining)) if remaining>0 else "Đang tính lại"
        self.render_time.set(f"Thời gian: {self._duration_label(elapsed)}  |  Còn lại: {eta}")

    def _finish_render_progress(self, state, detail):
        self.render_phase=state
        if state=="complete":self._set_render_percent(100)
        elif state in ("cancelled","error"):
            # Keep the last reached percentage visible, not a false success.
            pass
        self.render_detail.set(detail)
        self._tick_render_clock(finished=True)
        self.render_started=None

    def render(self):
        if self.mode.get()==ENGLISH:
            if not self.english_ready or self.busy or self.generate.instate(("disabled",)): return "break"
            try: voice,speed=self.english_selection()
            except ValueError as exc:
                messagebox.showwarning("Kokoro",str(exc),parent=self.root); return "break"
            self.english_pref.update(voice=voice.key.removeprefix("kokoro:"),speed=speed)
            try: kokoro.save_preferences(self.directory,self.english_pref)
            except OSError: pass
            file_mode=self.file_text is not None
            content=self.file_text if file_mode else self.editor.get("1.0","end-1c")
            audio_format=self.file_format.get().lower() if file_mode else "wav"
            self._render_file_mode=file_mode
            self._begin_render()
            self.status.set("Đang tạo WAV tiếng Anh cục bộ...")
            self.worker("render",lambda:kokoro.render(self.directory,self.history,content,voice.key,voice.label,speed,
                                                   progress=self._render_progress,stage=self._render_stage,cancel=self.render_cancel.is_set,**(dict(file_mode=True,audio_format=audio_format) if file_mode else {})))
            return "break"
        if not self.engine or self.busy or self.generate.instate(("disabled",)):
            return "break"
        try:
            opts=self.voice_options()
            speed=validate_speed(self.speed.get())
        except ValueError as exc:
            messagebox.showwarning("Soft Việt Studio",str(exc),parent=self.root)
            return "break"
        self.english_pref["speed"]=speed
        try: kokoro.save_preferences(self.directory,self.english_pref)
        except OSError: pass
        file_mode=self.file_text is not None
        text=self.file_text if file_mode else self.editor.get("1.0","end-1c")
        audio_format=self.file_format.get().lower() if file_mode else "wav"
        self._render_file_mode=file_mode
        quality=self.quality.get()
        self._begin_render()
        self.status.set("Đang tạo WAV cục bộ…")
        self.worker("render",lambda:render_audio(self.engine,self.torch,self.history,text=text,quality=quality,speed=speed,
                                                progress=self._render_progress,stage=self._render_stage,cancel=self.render_cancel.is_set,**(dict(file_mode=True,audio_format=audio_format) if file_mode else {}),**opts))
        return "break"

    def poll(self):
        try:
            while True:
                kind,payload = self.events.get_nowait()
                if kind=="update_result":
                    self.receive_update_result(payload)
                    continue  # does not modify the render/model-load lock
                if kind=="render_progress":
                    if self.busy=="render":
                        done,total,occurred=payload
                        if not done:self.render_synthesis_started=occurred
                        self.render_last_completed=occurred
                        self.render_done,self.render_total=done,total
                        self.render_phase="synthesis"
                        # 95% is based on completed chunks. Reserve the final 5%
                        # for actual publication/metadata stages, never show 100% early.
                        self._set_render_percent(95*done/max(total,1))
                        if not self.render_cancel.is_set():
                            detail=(f"Đang tạo đoạn {done+1}/{total} · Đã xong {done}/{total}" if done<total
                                    else f"Đã xử lý {done}/{total} đoạn · Đang kiểm tra WAV")
                            self.render_detail.set(detail)
                            self.status.set(detail)
                    continue  # progress does not release the render lock
                if kind=="render_stage":
                    if self.busy=="render":
                        self.render_phase=payload
                        if not self.render_cancel.is_set():
                            percent,detail={"publish":(97,"Đang hoàn thiện và lưu WAV"),
                                            "history":(99,"Đang ghi lịch sử và dữ liệu xuất")}[payload]
                            self._set_render_percent(percent)
                            self.render_detail.set(detail)
                            self.status.set(detail)
                        self.refresh_buttons()
                    continue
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
                elif kind=="cancelled":
                    self._finish_render_progress("cancelled","Đã hủy tạo audio · Không xuất bản WAV mới")
                    self.status.set("Đã tạm dừng TXT; chọn lại cùng file, giọng, tốc độ để tiếp tục." if getattr(self,"_render_file_mode",False) else "Đã hủy tạo giọng đọc. Không lưu WAV hoặc lịch sử mới.")
                elif kind=="render":
                    row,secs = payload
                    self._finish_render_progress("complete",f"Đã hoàn tất · {self.render_total}/{self.render_total} đoạn · audio {row['seconds']:.1f} giây")
                    self.latest = row
                    self.update_latest()
                    self.refresh_history()
                    warning = " · Không ghi được nhật ký, WAV vẫn đã lưu." if row.get("history_warning") else ""
                    if row.get("export_warning"):
                        warning += " | Không ghi được một số file kèm WAV; WAV vẫn được lưu."
                    prompt = " · Có thể lưu mẫu vào thư viện." if row["mode"]==CLONE else ""
                    self.status.set(f"Đã lưu {Path(row['filename']).suffix.upper()[1:]} · {row['seconds']:.1f} giây · xử lý {secs:.1f} giây" + warning + prompt)
                else:
                    action,error_type,detail = payload
                    if action=="render":self._finish_render_progress("error","Tạo audio thất bại · Hãy kiểm tra và thử lại")
                    self.status.set("Chưa nạp được mô hình." if action=="load" else "Chưa tạo được WAV.")
                    msg = detail if error_type=="ValueError" or detail=="Không đủ dung lượng trống để tạo WAV." else (
                        "Kiểm tra cấu hình, model offline và dung lượng bộ nhớ. Chi tiết trong loi-vieneu.log." if action=="load"
                        else "Kiểm tra file mẫu hoặc dung lượng bộ nhớ rồi thử lại. Chi tiết trong loi-vieneu.log.")
                    messagebox.showerror("Soft Việt Studio",msg,parent=self.root)
                self.refresh_buttons()
        except queue.Empty:
            pass
        if self.busy=="render":self._tick_render_clock()
        self.poll_timer = self.root.after(100,self.poll)

    def close(self):
        if self.busy in ("render","preview"):
            self.status.set("Đợi tạo âm thanh xong hoặc bấm Hủy tạo trước khi đóng cửa sổ.")
            return
        self.stop()
        self.root.after_cancel(self.poll_timer)
        self.root.destroy()
