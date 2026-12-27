"""Private, offline voice reference library for VieNeu Studio.

References are copied only when the user explicitly saves an authorized clip.
No model/package assets, source clips, or existing history are modified.
"""
from __future__ import annotations
from contextlib import closing
from datetime import datetime
from pathlib import Path
import hashlib
import sqlite3
import uuid
import shutil
from vieneu_studio_core import fold, reference_info

GENDERS = ("Nam", "Nữ", "Khác / không rõ")
REGIONS = ("Miền Bắc", "Miền Trung", "Miền Nam", "Khác / không rõ")
STYLES = ("Tự nhiên", "Kể chuyện", "Tin tức", "Podcast", "Thuyết minh", "Quảng cáo", "Ấm áp / truyền cảm", "Khác / không rõ")


class VoiceLibrary:
    def __init__(self, root):
        self.root = Path(root)
        self.samples = self.root / "voice-library"
        self.samples.mkdir(exist_ok=True)
        self.db = self.root / "studio-voices.sqlite3"
        with closing(sqlite3.connect(self.db, timeout=5)) as con, con:
            con.execute("""CREATE TABLE IF NOT EXISTS voices (
                id TEXT PRIMARY KEY, filename TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE,
                gender TEXT NOT NULL, region TEXT NOT NULL, style TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '', transcript TEXT NOT NULL DEFAULT '',
                featured INTEGER NOT NULL DEFAULT 0,
                denoise INTEGER NOT NULL DEFAULT 1, seconds REAL NOT NULL,
                sha256 TEXT NOT NULL, consent_at TEXT NOT NULL,
                created TEXT NOT NULL, updated TEXT NOT NULL,
                archived INTEGER NOT NULL DEFAULT 0
            )""")

    def path(self, filename):
        candidate = self.samples / filename
        if (Path(filename).name != filename or candidate.suffix.lower() not in (".wav", ".flac")
                or len(candidate.stem) != 32 or not all(c in "0123456789abcdef" for c in candidate.stem)):
            return None
        try:
            return candidate if candidate.resolve().parent == self.samples.resolve() else None
        except OSError:
            return None

    def _metadata(self, *, name, gender="", region="", style="", notes="", transcript="", featured=False):
        name = " ".join(str(name).split())
        notes, transcript = str(notes).strip(), str(transcript).strip()
        if not 1 <= len(name) <= 80 or len(notes) > 400 or len(transcript) > 500:
            raise ValueError("Tên 1–80 ký tự; ghi chú tối đa 400, lời mẫu tối đa 500 ký tự.")
        if gender not in ("", *GENDERS) or region not in ("", *REGIONS) or style not in ("", *STYLES):
            raise ValueError("Thông tin giới tính, vùng hoặc phong cách không hợp lệ.")
        return dict(name=name, name_key=fold(name), gender=gender, region=region, style=style or STYLES[-1],
                    notes=notes, transcript=transcript, featured=int(bool(featured)))

    def add(self, sample, *, consent=False, denoise=True, **metadata):
        if not consent:
            raise ValueError("Chỉ lưu khi anh có quyền sử dụng giọng mẫu.")
        fields = self._metadata(**metadata)
        src = Path(sample)
        if src.suffix.lower() not in (".wav", ".flac"):
            raise ValueError("Chỉ nhận mẫu WAV hoặc FLAC.")
        # Validate before copying and again before the transaction. Copy to a new private path.
        reference_info(src)
        ident = uuid.uuid4().hex
        name = ident + src.suffix.lower()
        dest = self.path(name)
        if dest is None:
            raise ValueError("Đường dẫn lưu mẫu không hợp lệ.")
        copied = False
        try:
            with src.open("rb") as inp, dest.open("xb") as out:
                copied = True
                shutil.copyfileobj(inp, out)
            seconds = reference_info(dest)
            sha = hashlib.sha256(dest.read_bytes()).hexdigest()
            now = datetime.now().isoformat(timespec="seconds")
            with closing(sqlite3.connect(self.db, timeout=5)) as con, con:
                if con.execute("SELECT 1 FROM voices WHERE name_key=?", (fields["name_key"],)).fetchone():
                    raise ValueError("Tên giọng đã tồn tại. Hãy chọn tên khác hoặc sửa trong thư viện.")
                duplicate = con.execute("SELECT name FROM voices WHERE sha256=? AND denoise=?", (sha, int(bool(denoise)))).fetchone()
                if duplicate:
                    raise ValueError(f"Mẫu này đã có trong thư viện: {duplicate[0]}.")
                values = dict(fields, id=ident, filename=name, denoise=int(bool(denoise)), seconds=seconds,
                              sha256=sha, consent_at=now, created=now, updated=now)
                con.execute("""INSERT INTO voices
                    (id,filename,name,name_key,gender,region,style,notes,transcript,featured,denoise,
                     seconds,sha256,consent_at,created,updated)
                    VALUES (:id,:filename,:name,:name_key,:gender,:region,:style,:notes,:transcript,
                    :featured,:denoise,:seconds,:sha256,:consent_at,:created,:updated)""", values)
        except Exception:
            if copied:
                dest.unlink(missing_ok=True)
            raise
        return self.get(ident)

    def get(self, ident):
        with closing(sqlite3.connect(self.db, timeout=5)) as con:
            con.row_factory = sqlite3.Row
            row = con.execute("SELECT * FROM voices WHERE id=?", (ident,)).fetchone()
            return dict(row) if row else None

    def list(self, include_archived=False):
        with closing(sqlite3.connect(self.db, timeout=5)) as con:
            con.row_factory = sqlite3.Row
            rows = con.execute("SELECT * FROM voices " + ("" if include_archived else "WHERE archived=0 ") +
                               "ORDER BY featured DESC, updated DESC, name")
            return [dict(r) for r in rows]

    def edit(self, ident, **metadata):
        fields = self._metadata(**metadata)
        fields["id"] = ident
        fields["updated"] = datetime.now().isoformat(timespec="seconds")
        with closing(sqlite3.connect(self.db, timeout=5)) as con, con:
            if con.execute("SELECT 1 FROM voices WHERE name_key=? AND id<>?", (fields["name_key"], ident)).fetchone():
                raise ValueError("Tên giọng đã tồn tại.")
            cur = con.execute("""UPDATE voices SET name=:name,name_key=:name_key,gender=:gender,region=:region,
                style=:style,notes=:notes,transcript=:transcript,featured=:featured,updated=:updated WHERE id=:id""", fields)
            if cur.rowcount != 1:
                raise ValueError("Không tìm thấy giọng đã lưu.")
        return self.get(ident)

    def archive(self, ident, archived=True):
        with closing(sqlite3.connect(self.db, timeout=5)) as con, con:
            cur = con.execute("UPDATE voices SET archived=?,updated=? WHERE id=?",
                              (int(bool(archived)), datetime.now().isoformat(timespec="seconds"), ident))
            if cur.rowcount != 1:
                raise ValueError("Không tìm thấy giọng đã lưu.")
        return self.get(ident)

    def source(self, row, verify=False):
        if not row or not row.get("consent_at") or row.get("archived"):
            raise ValueError("Giọng đã ẩn hoặc chưa có xác nhận quyền sử dụng.")
        path = self.path(row["filename"])
        if not path or not path.is_file():
            raise ValueError("Thiếu mẫu giọng trong thư viện.")
        if verify:
            try:
                if path.stat().st_size > 20 * 1024 * 1024 or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                    raise ValueError("File mẫu thư viện đã bị thay đổi, hãy lưu lại mẫu được phép.")
            except OSError as exc:
                raise ValueError("Không đọc được mẫu giọng trong thư viện.") from exc
        return path

