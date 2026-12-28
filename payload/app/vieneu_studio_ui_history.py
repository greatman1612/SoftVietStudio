"""Local WAV history, selection and playback."""
from __future__ import annotations

import math
import os
from datetime import datetime
import winsound

from vieneu_studio_core import fold
from vieneu_studio_ui_common import ALL, MODES

def format_speed(row):
    """Old records may not have a stored speed; never invent one in the UI."""
    try:
        speed = float(row.get("speed"))
        return f"{speed:.2f}×" if math.isfinite(speed) and .65 <= speed <= 1.50 else "—"
    except (TypeError, ValueError):
        return "—"


class StudioHistoryMixin:
    """Internal mixin used by Studio; state is initialized in the public entry point."""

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
                if p.suffix.lower()==".flac":
                    self.open_audio_file(p)
                else: winsound.PlaySound(str(p), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                self.status.set("Đang nghe: " + p.name)
            except (RuntimeError,OSError):
                self.status.set("Không phát được file này bằng bộ phát WAV của Windows.")

    def stop(self):
        winsound.PlaySound(None, 0)

    def open_audio_file(self,path):
        os.startfile(str(path))

    def open_selected(self):
        path = self.file_for(self.selected())
        if path is not None:
            os.startfile(str(path))

    def open_output_directory(self):
        try:
            os.startfile(str(self.history.wav))
        except OSError:
            self.status.set("Thư mục đầu ra không khả dụng. Kiểm tra ổ đĩa hoặc mục Lưu trữ & xuất.")

    def update_latest(self):
        if self.latest:
            self.last_label.set(f"Bản gần nhất: {self.latest['voice_label']} · {self.latest['seconds']:.1f} giây"
                                + (f" · {format_speed(self.latest)}" if format_speed(self.latest) != "—" else ""))
        else:
            self.last_label.set("Bản xuất mới sẽ tự lưu trong thư mục đầu ra đã cấu hình.")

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
            self.tree.insert("", "end", iid=ident, tags=("odd" if len(self.rows)%2 else "even",), values=(stamp, row["voice_label"], f"{row['seconds']:.1f} s", format_speed(row), ident))
        if current and current[0] in self.rows:
            self.tree.selection_set(current[0])
        if hasattr(self,"history_count"):
            self.history_count.set(f"{len(self.rows)} audio")
            if self.rows:self.history_empty.place_forget()
            else:
                self.history_empty.configure(text="Không có kết quả phù hợp." if entries else "Chưa có audio.\nTạo giọng đọc để bắt đầu.")
                self.history_empty.place(relx=.5,rely=.48,anchor="center")
