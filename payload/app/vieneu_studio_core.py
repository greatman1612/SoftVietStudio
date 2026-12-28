"""Local persistence and audio rules for the VieNeu desktop interface."""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import sqlite3
import json
import os
import re
import shutil
import tempfile
import hashlib
import time
import unicodedata
import uuid
import wave


def fold(value):
    value = str(value).casefold().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", value)
                   if not unicodedata.combining(c))


@dataclass(frozen=True)
class Voice:
    key: str
    label: str
    gender: str = ""
    region: str = ""
    featured: bool = False
    style: str = ""
    description: str = ""
    source: str = "preset"
    aliases: tuple = ()


def read_voices(engine, presets):
    import re
    results = []
    for label, key in presets:
        meta = engine.get_preset_voice(key)
        gender = fold(meta.get("gender", ""))
        gender = {"male": "Nam", "nam": "Nam", "female": "Nữ", "nu": "Nữ"}.get(gender, "")
        desc = fold(" ".join(str(meta.get(k, "")) for k in ("region", "accent", "description")) + " " + label)
        parts = [fold(p.strip()) for p in str(meta.get("description", "")).split("·")]
        listed = str(meta.get("region") or meta.get("accent") or (parts[1] if len(parts) > 1 else "")).strip()
        region = {"bac":"Miền Bắc", "trung":"Miền Trung", "nam":"Miền Nam"}.get(fold(listed)) or next((label for pat, label in [
            (r"\b(?:mien bac|giong bac|northern|ha noi|bac)\b", "Miền Bắc"),
            (r"\b(?:mien trung|giong trung|central|hue|trung)\b", "Miền Trung"),
            (r"\b(?:mien nam|giong nam|southern|sai gon)\b", "Miền Nam"),
        ] if re.search(pat, desc)), "")
        raw_style = fold(meta.get("style", ""))
        style = {"tu_nhien":"Tự nhiên", "doc_truyen":"Kể chuyện", "tin_tuc":"Tin tức"}.get(raw_style, "")
        if not style:
            style = ("Kể chuyện" if "ke chuyen" in desc or "doc truyen" in desc else
                     "Tin tức" if "tin tuc" in desc else "Tự nhiên" if "tu nhien" in desc else "")
        results.append(Voice(key, label, gender, region, bool(meta.get("featured")),
                             style, str(meta.get("description", "")), "preset",
                             tuple(str(a) for a in (meta.get("aliases") or []))))
    return results


CHILD_STYLE = "Trẻ em (mô phỏng)"

def child_variants(voices):
    """Synthetic character presets derived from bundled adult TTS voices only."""
    out=[]
    preferred={"Nam":("Hải Đăng","Thanh Bình","Minh Đức","Quốc Tuấn"),
               "Nữ":("Ngọc Linh","Quỳnh Anh","Đoan Trang","Ái Hân")}
    for region in ("Miền Bắc","Miền Trung","Miền Nam"):
        for gender in ("Nam","Nữ"):
            options=[v for v in voices if v.region==region and v.gender==gender]
            if not options: continue
            base=min(options,key=lambda v: next((i for i,n in enumerate(preferred[gender]) if fold(n) in fold(v.label)),100))
            tag="boy" if gender=="Nam" else "girl"
            label=("Bé trai" if tag=="boy" else "Bé gái")+" · "+region
            out.append(Voice("child:"+tag+":"+base.key,label,gender,region,False,CHILD_STYLE,
                             "Giọng nhân vật trẻ em tổng hợp từ giọng có sẵn, không phải mẫu trẻ em thật.",
                             "preset",("child","kid","tre em","hoat hinh",base.label)))
    return list(voices)+out

def child_base(key):
    if isinstance(key,str) and key.startswith("child:"):
        prefix,tag,base=key.split(":",2)
        if tag not in ("boy","girl") or not base: raise ValueError("Mã giọng trẻ em không hợp lệ.")
        return base, tag
    return key,None

def child_audio(audio, rate, tag):
    """Pitch and vocal-tract scale, time-restored using waveform-similarity overlap-add.
    Does not use any recordings of children and keeps native sample rate and duration."""
    if not tag: return audio
    import numpy as np
    from scipy import signal
    from fractions import Fraction
    x=np.asarray(audio,dtype=np.float32)
    if x.ndim!=1 or len(x)<rate//10: return audio
    factor=1.34 if tag=="boy" else 1.23
    frac=Fraction(1/factor).limit_denominator(200)
    y=signal.resample_poly(x,frac.numerator,frac.denominator).astype(np.float32)
    # Quarter-overlap, local correlation to align pitch periods instead of phase smearing.
    n=max(32,int(rate*.040)); overlap=n//2; hop=n-overlap; search=int(rate*.012)
    fade=np.linspace(0,1,overlap,dtype=np.float32)
    out=np.zeros(len(x)+n,dtype=np.float32)
    padded=np.pad(y,(0,n+search))
    out[:n]=padded[:n]
    previous=0
    for pos in range(hop,len(x),hop):
        center=round(pos/factor)
        low=max(previous+1,center-search,0); hi=min(len(y),center+search+1)
        if hi<=low: break
        ref=out[pos:pos+overlap]
        seg=padded[low:hi+overlap-1]
        if float(np.dot(ref,ref))>1e-8 and len(seg)>=overlap:
            corr=signal.correlate(seg,ref,mode="valid",method="fft")
            energies=np.maximum(signal.fftconvolve(seg*seg,np.ones(overlap,dtype=np.float32),mode="valid"),1e-8)
            score=corr/np.sqrt(energies)-.015*np.abs(np.arange(len(corr))+low-center)/max(1,search)
            index=low+int(np.argmax(score))
        else: index=min(max(center,low),hi-1)
        previous=index
        frame=padded[index:index+n]
        out[pos:pos+overlap]=ref*(1-fade)+frame[:overlap]*fade
        out[pos+overlap:pos+n]=frame[overlap:]
    out=out[:len(x)]
    peak=float(np.max(np.abs(out)))
    if peak>.98: out*=.98/peak
    return out

def validate_speed(speed):
    try:
        speed = float(speed)
    except (TypeError, ValueError) as exc:
        raise ValueError("Tốc độ không hợp lệ.") from exc
    if not .65 <= speed <= 1.5:
        raise ValueError("Tốc độ phải từ 0,65x đến 1,50x.")
    return speed


def stretch_speech(audio, rate, speed=1.0):
    """Pitch-preserving waveform-similarity overlap-add (WSOLA), offline.
    Length = original / speed; no resampling or extra model dependencies.
    At 1x the original waveform is returned unchanged.
    """
    speed = validate_speed(speed)
    if speed == 1.0:
        return audio
    import numpy as np
    from scipy import signal
    x = np.asarray(audio, dtype=np.float32)
    if x.ndim != 1 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Âm thanh nguồn không hợp lệ.")
    target = max(1, round(len(x)/speed))
    # Normalized time-domain overlap correlation keeps local pitch periods aligned.
    frame = min(max(32, int(rate*.040)), len(x))
    hop = max(1, frame//2)
    overlap = frame-hop
    if frame < 4:
        return np.pad(x[:target], (0,max(0,target-len(x))))
    radius = max(1, int(rate*.012))
    fade = np.linspace(0,1,overlap,dtype=np.float32)
    padded = np.pad(x, (0,frame+radius))
    out = np.zeros(target+frame,dtype=np.float32)
    out[:frame] = padded[:frame]
    previous = 0
    for pos in range(hop,target,hop):
        center = min(max(0,round(pos*speed)),max(0,len(x)-1))
        lo = min(max(0,previous+1,center-radius),len(x)-1)
        hi = min(len(x),center+radius+1)
        if hi <= lo:
            lo = hi-1
        ref = out[pos:pos+overlap].copy()
        seg = padded[lo:hi+overlap-1]
        if len(seg)>=overlap and float(np.dot(ref,ref))>1e-9:
            corr=signal.correlate(seg,ref,mode="valid",method="fft")
            energy=np.maximum(signal.fftconvolve(seg*seg,np.ones(overlap,dtype=np.float32),mode="valid"),1e-9)
            score=corr/np.sqrt(energy)-.015*np.abs(np.arange(len(corr))+lo-center)/radius
            idx=lo+int(np.argmax(score))
        else:
            idx=min(max(center,lo),hi-1)
        previous=idx
        chunk=padded[idx:idx+frame]
        out[pos:pos+overlap]=ref*(1-fade)+chunk[:overlap]*fade
        out[pos+overlap:pos+frame]=chunk[overlap:]
    return out[:target]


def filter_voices(items, search="", gender="", region="", featured=False, style="", source=""):
    words = fold(search).split()
    return [v for v in items if (not gender or v.gender == gender)
            and (not region or v.region == region) and (not featured or v.featured)
            and (not style or v.style == style) and (not source or v.source == source)
            and all(w in fold(" ".join((v.key, v.label, v.gender, v.region, v.style,
                                       v.description, *v.aliases))) for w in words)]


# Turbo ignores its deprecated "style" argument. These are real sampling controls,
# not newly invented voices. Default preserves the SDK settings exactly.
QUALITY_OPTIONS = {
    "Tự nhiên (mặc định)": {},
    "Ổn định · rõ lời": {"temperature": 0.65, "top_p": 0.93, "top_k": 25},
    "Linh hoạt (thử nghiệm)": {"temperature": 0.88, "top_p": 0.96, "top_k": 30},
}
DEFAULT_QUALITY = next(iter(QUALITY_OPTIONS))
PREVIEW_TEXT = ("Có những câu chuyện bắt đầu từ một điều thật giản dị. "
                "Hãy cùng khám phá những điều thú vị trong cuộc sống mỗi ngày.")


def quality_options(quality):
    if quality not in QUALITY_OPTIONS:
        raise ValueError("Chế độ phát âm không hợp lệ.")
    return dict(QUALITY_OPTIONS[quality])


EXPORT_MODES = ("wav", "text", "full")


class History:
    def __init__(self, root):
        self.root = Path(root)
        self.default_wav = self.root / "WAV"
        self.default_wav.mkdir(parents=True, exist_ok=True)
        self.storage_file = self.root / "studio-storage.json"
        self.wav = self.default_wav
        self.output_mode = "wav"
        try:
            cfg = json.loads(self.storage_file.read_text(encoding="utf-8"))
            directory = cfg.get("output_directory")
            mode = cfg.get("output_mode", "wav")
            if isinstance(directory, str) and Path(directory).is_absolute() and mode in EXPORT_MODES:
                self.wav = Path(directory)
                self.output_mode = mode
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.db = self.root / "studio-history.sqlite3"
        with closing(sqlite3.connect(self.db, timeout=4)) as con, con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("""CREATE TABLE IF NOT EXISTS renders (
                filename TEXT PRIMARY KEY, created TEXT NOT NULL, mode TEXT NOT NULL,
                voice_key TEXT, voice_label TEXT NOT NULL, seconds REAL NOT NULL,
                reference_path TEXT, denoise INTEGER NOT NULL DEFAULT 1
            )""")
            # Keep the original 8-column renders schema: an already-open V1 UI
            # may still issue INSERT INTO renders VALUES (...) until restarted.
            con.execute("""CREATE TABLE IF NOT EXISTS render_settings (
                filename TEXT PRIMARY KEY, quality TEXT NOT NULL,
                speed REAL NOT NULL DEFAULT 1.0
            )""")
            if not any(r[1]=="speed" for r in con.execute("PRAGMA table_info(render_settings)")):
                con.execute("ALTER TABLE render_settings ADD COLUMN speed REAL NOT NULL DEFAULT 1.0")
                # Recover the old English speed when it was encoded in a display label.
                for filename, quality in con.execute("SELECT filename,quality FROM render_settings"):
                    if quality.startswith("Kokoro · ") and quality.endswith("x"):
                        try:
                            old_speed = validate_speed(quality[len("Kokoro · "):-1])
                        except ValueError:
                            continue
                        con.execute("UPDATE render_settings SET speed=? WHERE filename=?", (old_speed, filename))
            self._legacy_quality_column = any(r[1]=="quality" for r in con.execute("PRAGMA table_info(renders)"))
            con.execute("""CREATE TABLE IF NOT EXISTS render_locations (
                filename TEXT PRIMARY KEY, directory TEXT NOT NULL
            )""")

    def configure_storage(self, directory, mode):
        if mode not in EXPORT_MODES:
            raise ValueError("Invalid export mode.")
        folder = Path(directory).expanduser()
        if not folder.is_absolute():
            raise ValueError("Choose an absolute output directory.")
        folder = folder.resolve()
        folder.mkdir(parents=True, exist_ok=True)
        # Verify writable without touching user files.
        with tempfile.NamedTemporaryFile(prefix=".sv-write-", dir=folder):
            pass
        temp = self.storage_file.with_name(".studio-storage-" + uuid.uuid4().hex + ".json")
        try:
            with temp.open("x", encoding="utf-8") as f:
                json.dump({"output_directory": str(folder), "output_mode": mode}, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            temp.replace(self.storage_file)
        finally:
            temp.unlink(missing_ok=True)
        self.wav, self.output_mode = folder, mode

    @property
    def preview_dir(self):
        if self.wav.resolve() == self.default_wav.resolve():
            return self.root / "voice-previews"
        return self.wav / ".voice-previews"

    @staticmethod
    def _candidate(folder, name):
        if not isinstance(name, str) or not name or Path(name).name != name or Path(name).suffix.lower() not in (".wav", ".flac"):
            return None
        candidate = folder / name
        try:
            return candidate if candidate.resolve().parent == folder.resolve() else None
        except (OSError, ValueError):
            return None

    def render_path(self, name):
        candidate = self._candidate(self.wav, name)
        if candidate is None:
            return None
        # Do not silently recreate missing drive roots or fall back to system disk.
        self.wav.mkdir(parents=True, exist_ok=True)
        return candidate

    def write_export_sidecars(self, path, content, row):
        """WAV is always authoritative; sidecar failure is surfaced without removing it."""
        if self.output_mode == "wav":
            return
        items = [(path.with_suffix(".txt"), content)]
        if self.output_mode == "full":
            metadata = {k: row.get(k) for k in ("filename", "created", "mode", "voice_key",
                "voice_label", "seconds", "quality", "speed")}
            metadata["export_mode"] = "full"
            items.append((path.with_suffix(".json"), json.dumps(metadata, ensure_ascii=False, indent=2)))
        for target, value in items:
            # Do not overwrite similarly named user files.
            created = False
            try:
                with target.open("x", encoding="utf-8", newline="") as f:
                    created = True
                    f.write(value)
                    f.flush()
                    os.fsync(f.fileno())
            except (OSError, UnicodeError):
                if created:
                    try:
                        target.unlink()
                    except OSError:
                        pass
                row["export_warning"] = True

    def add(self, row):
        if self._candidate(self.wav, row["filename"]) is None:
            raise ValueError("Tên file WAV không hợp lệ.")
        with closing(sqlite3.connect(self.db, timeout=4)) as con, con:
            stored=dict(row,mode="clone" if row.get("mode")=="library" else row["mode"])
            con.execute("""INSERT INTO renders
                         (filename,created,mode,voice_key,voice_label,seconds,reference_path,denoise)
                         VALUES (:filename,:created,:mode,:voice_key,:voice_label,:seconds,
                                 :reference_path,:denoise)""", stored)
            con.execute("INSERT INTO render_settings(filename,quality,speed) VALUES (?,?,?)",
                        (row["filename"],row.get("quality", DEFAULT_QUALITY),validate_speed(row.get("speed",1.0))))
            con.execute("INSERT INTO render_locations(filename,directory) VALUES (?,?)",
                        (row["filename"], str(self.wav.resolve())))

    def path(self, name):
        if self._candidate(self.wav, name) is None:
            return None
        with closing(sqlite3.connect(self.db, timeout=4)) as con:
            stored = con.execute("SELECT directory FROM render_locations WHERE filename=?", (name,)).fetchone()
            if stored:
                return self._candidate(Path(stored[0]), name)
            # Legacy DB rows always belonged to the original WAV folder.
            if con.execute("SELECT 1 FROM renders WHERE filename=?", (name,)).fetchone():
                return self._candidate(self.default_wav, name)
        original = self._candidate(self.default_wav, name)
        if original and original.is_file():
            return original
        return self._candidate(self.wav, name)

    def _rows(self, clause=""):
        with closing(sqlite3.connect(self.db, timeout=4)) as con:
            con.row_factory = sqlite3.Row
            quality_fallback="r.quality," if self._legacy_quality_column else ""
            query=("SELECT r.filename,r.created,CASE WHEN r.mode='clone' AND r.voice_key LIKE 'clone:%' "
                   "THEN 'library' ELSE r.mode END AS mode,r.voice_key,r.voice_label,r.seconds,r.reference_path,r.denoise,"
                   f"COALESCE(s.quality,{quality_fallback}?) AS quality,COALESCE(s.speed,1.0) AS speed FROM renders r "
                   "LEFT JOIN render_settings s ON s.filename=r.filename "
                   "ORDER BY r.created DESC, r.rowid DESC"+clause)
            return [dict(r) for r in con.execute(query,(DEFAULT_QUALITY,))]

    def last(self):
        rows = self._rows(" LIMIT 1")
        return rows[0] if rows else None

    def list(self):
        tracked = {r["filename"]: r for r in self._rows()}
        # Unavailable external disks must not hide existing tracked or legacy history.
        # Custom folders may contain unrelated WAV files; only discover Studio outputs there.
        def candidates():
            for folder in dict.fromkeys((self.default_wav, self.wav)):
                try:
                    for p in folder.iterdir():
                        if folder == self.default_wav or p.name.startswith(("VieNeu-", "Kokoro-")):
                            yield p
                except OSError:
                    continue
        for p in candidates():
            if p.suffix.lower() not in (".wav", ".flac") or p.name.startswith(".render-") or p.name in tracked:
                continue
            try:
                if self.path(p.name) is None or not p.is_file():
                    continue
                if p.suffix.lower()==".flac":
                    import soundfile as sf
                    with sf.SoundFile(str(p)) as w: seconds=len(w)/w.samplerate
                else:
                    with wave.open(str(p), "rb") as w: seconds=w.getnframes()/w.getframerate()
                tracked[p.name] = dict(filename=p.name, created=datetime.fromtimestamp(
                    p.stat().st_mtime).isoformat(timespec="seconds"), mode="legacy",
                    voice_label="Giọng không rõ", seconds=seconds)
            except (OSError, RuntimeError, wave.Error, EOFError, ZeroDivisionError):
                continue
        return sorted(tracked.values(), key=lambda r: (r["created"], r["filename"]), reverse=True)


def reference_info(file):
    import soundfile as sf
    try:
        if not file.is_file() or file.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("File mẫu không tồn tại hoặc vượt 20 MB.")
        with sf.SoundFile(str(file)) as src:
            seconds = len(src) / src.samplerate
            if seconds < 3 or seconds > 8.1:
                raise ValueError("Mẫu giọng cần dài từ 3 đến 8 giây. Anh hãy cắt đoạn nói rõ nhất.")
            data = src.read(dtype="float32", always_2d=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError("Không đọc được file mẫu. Hãy dùng một file WAV hoặc FLAC hợp lệ.") from exc
    import numpy as np
    if not len(data) or not np.isfinite(data).all() or float(abs(data).max()) < .008:
        raise ValueError("Mẫu thu quá nhỏ hoặc không có tiếng nói.")
    return seconds


# A job may contain a long script, but the model sees bounded natural-text
# batches. These limits protect native memory and the standard RIFF WAV format.
MAX_JOB_CHARS = 100_000
MAX_CHUNK_CHARS = 1_800
MAX_CHUNK_SECONDS = 900
MAX_WAV_DATA_BYTES = 0xFFFFFF00
DISK_RESERVE_BYTES = 32 * 1024 * 1024


class RenderCancelled(Exception):
    """A user opted to stop after the current inference, before publication."""


def validate_job_text(text):
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_JOB_CHARS:
        raise ValueError("Nhập văn bản từ 1 đến 100.000 ký tự.")
    return text


def _safe_text_boundary(text, start, stop):
    # Avoid separating combining marks, joiner sequences, or a short inline
    # expression cue such as [thở dài] at an otherwise reasonable boundary.
    cut = stop
    if cut < len(text):
        left = text.rfind("[", max(start, cut-80), cut)
        right = text.rfind("]", max(start, cut-80), cut)
        if left > right and left > start and text.find("]", cut, min(len(text), cut+80)) >= 0:
            cut = left
        while cut > start+1 and (
            unicodedata.category(text[cut]) in ("Mn", "Mc", "Me") or
            text[cut] == "‍" or text[cut-1] == "‍" or
            0x1F3FB <= ord(text[cut]) <= 0x1F3FF
        ):
            cut -= 1
    return cut if cut > start else stop


def split_text(text, limit=MAX_CHUNK_CHARS):
    """Lossless partition at paragraphs, sentences, clauses or word boundaries.

    The concatenated chunks equal the original text exactly. A hard split is
    reserved for an unusually long token or uninterrupted text; Unicode
    characters themselves are never truncated or normalized.
    """
    if not isinstance(text, str):
        raise ValueError("Văn bản không hợp lệ.")
    if not isinstance(limit, int) or not 2 <= limit <= 6000:
        raise ValueError("Giới hạn đoạn đọc không hợp lệ.")
    if not text:
        return []
    out=[]; start=0
    patterns=(r"(?:\r?\n[\t ]*){2,}",r"\r?\n",r"[.!?…]+(?:[\"'”’»)]*)\s+",
              r"[,;:]+\s+",r"\s+")
    while start < len(text):
        stop = min(len(text), start+limit)
        if stop < len(text):
            window=text[start:stop]
            floor=max(1, int(limit*.52))
            for pattern in patterns:
                choices=[m.end() for m in re.finditer(pattern,window) if m.end()>=floor]
                if choices:
                    stop=start+choices[-1]
                    break
            stop=_safe_text_boundary(text,start,stop)
        out.append(text[start:stop]); start=stop
    return out


@dataclass(frozen=True)
class SpeechChunk:
    text: str
    pause_before: float


def speech_chunks(text, *, max_chars=MAX_JOB_CHARS):
    """Discard only non-spoken whitespace; retain all punctuation and text."""
    if not isinstance(text,str) or not text.strip() or len(text)>max_chars:
        raise ValueError("Văn bản vượt giới hạn hoặc trống.")
    chunks=[]; gap=""; previous=""
    for raw in split_text(text.strip()):
        content=raw.strip()
        if not content:
            gap+=raw
            continue
        lead=raw[:len(raw)-len(raw.lstrip())]
        trail=raw[len(raw.rstrip()):]
        between=gap+lead
        pause=0.0
        if chunks:
            if between.count("\n")>=2: pause=.28
            elif "\n" in between or "\r" in between: pause=.18
            elif previous.endswith((".", "!", "?", "…", "”", "’")): pause=.13
            elif previous.endswith((",", ";", ":")): pause=.09
            elif between: pause=.06
            # Unbroken tokens split only by the hard limit receive no artificial
            # pause; the model may itself have a short natural edge silence.
        chunks.append(SpeechChunk(content,pause))
        previous=content; gap=trail
    return chunks


def _check_cancel(cancel):
    if cancel is not None and cancel():
        raise RenderCancelled("Đã hủy tạo giọng đọc.")


def _check_disk(folder, needed=0):
    # A modest floor also protects the per-chunk temp file, RIFF header, SQLite
    # journal and operating-system writes from exhausting the disk mid-job.
    if shutil.disk_usage(folder).free < DISK_RESERVE_BYTES + max(0,int(needed)):
        raise OSError("Không đủ dung lượng trống để tạo WAV.")


def _wav_meta(path, rate):
    with wave.open(str(path),"rb") as w:
        frames=w.getnframes()
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,rate,"NONE") or not frames:
            raise RuntimeError(f"File xuất không phải WAV PCM 16-bit mono {rate//1000} kHz hợp lệ.")
        if frames > rate*MAX_CHUNK_SECONDS:
            raise RuntimeError("Một đoạn âm thanh dài bất thường; không thể ghép an toàn.")
        return frames


def _silence_frames(raw, from_end=False):
    import numpy as np
    a=np.frombuffer(raw,dtype="<i2").astype(np.int32)
    if from_end: a=a[::-1]
    active=np.flatnonzero(np.abs(a)>32)
    return int(active[0]) if len(active) else len(a)


def _inspect_pcm(path,rate):
    """Validate real data length and audibility, reading only small PCM blocks."""
    import numpy as np
    frames=_wav_meta(path,rate)
    edge=min(frames,int(rate*.45))
    audible=False
    with wave.open(str(path),"rb") as w:
        leading=_silence_frames(w.readframes(edge))
        w.setpos(frames-edge)
        trailing=_silence_frames(w.readframes(edge),True)
        w.rewind()
        remaining=frames
        while remaining:
            take=min(remaining,65536)
            raw=w.readframes(take)
            if len(raw)!=take*2:
                raise RuntimeError("File WAV bị thiếu dữ liệu (không hoàn chỉnh).")
            if not audible:
                audible=bool(np.max(np.abs(np.frombuffer(raw,dtype="<i2").astype(np.int32)))>=32)
            remaining-=take
    if not audible:
        raise RuntimeError("Đoạn âm thanh không có tiếng đọc hợp lệ.")
    return frames,leading,trailing


def _copy_pcm(src,writer,frames):
    with wave.open(str(src),"rb") as reader:
        remaining=frames
        while remaining:
            take=min(remaining,65536); raw=reader.readframes(take)
            if len(raw)!=take*2:
                raise RuntimeError("Đoạn âm thanh bị thiếu dữ liệu khi ghép.")
            writer.writeframesraw(raw);remaining-=take


def _publish_wav(stage, destination):
    """Atomically publish a finished file without replacing an existing WAV."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Tên file WAV đã tồn tại.")
    # Close/flush the WAV header and PCM before making the name public.
    # The private staging file is ours; a disk-flush failure aborts publication.
    with stage.open("r+b") as finished:
        finished.flush()
        os.fsync(finished.fileno())
    # Same-volume hardlink is atomic and non-clobber on Windows and POSIX.
    # Windows rename also refuses existing destinations and supports exFAT.
    try:
        os.link(stage,destination)
    except FileExistsError:
        raise
    except OSError:
        if os.name!="nt": raise
        os.rename(stage,destination)


def render_job_wav(folder,destination,*,text,rate,speed,write_chunk,progress=None,stage=None,cancel=None):
    """Create one WAV from bounded inference chunks, with no partial public file.

    write_chunk(text, path) must synchronously produce a mono PCM16 file at
    the specified native sample rate. The job owns one private temp directory.
    progress(completed,total) and stage(name) are optional worker callbacks.
    cancel() is cooperative: checked before/after inference and publication.
    """
    folder=Path(folder);destination=Path(destination)
    if destination.parent.resolve()!=folder.resolve() or destination.suffix.lower()!=".wav":
        raise ValueError("Tên file WAV không hợp lệ.")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Tên file WAV đã tồn tại.")
    speed=validate_speed(speed); chunks=speech_chunks(text);total=len(chunks)
    _check_cancel(cancel)
    # Conservative duration estimate; the real size is checked again before
    # each synthesis/append. Standard RIFF cannot exceed 4 GiB of PCM.
    estimate=int(sum(len(x.text) for x in chunks)*.16*rate*2/speed)
    if estimate>MAX_WAV_DATA_BYTES:
        raise ValueError("Văn bản dài quá giới hạn WAV; hãy chia thành hai lần tạo.")
    _check_disk(folder,estimate)
    if progress: progress(0,total)
    with tempfile.TemporaryDirectory(prefix=".render-",dir=folder) as tmp:
        work=Path(tmp);part=work/"segment.wav";whole=work/"finished.wav"
        if total==1:
            _check_cancel(cancel);write_chunk(chunks[0].text,part);_check_cancel(cancel)
            frames,_,_=_inspect_pcm(part,rate)
            if progress: progress(1,1)
            _check_cancel(cancel)
            if stage:stage("publish")
            _publish_wav(part,destination)
            return frames/rate
        written=0;previous_tail=0
        with wave.open(str(whole),"wb") as writer:
            writer.setnchannels(1);writer.setsampwidth(2);writer.setframerate(rate)
            for i,chunk in enumerate(chunks):
                _check_cancel(cancel)
                _check_disk(folder,int(len(chunk.text)*.16*rate*2/speed))
                write_chunk(chunk.text,part)
                _check_cancel(cancel)
                frames,leading,trailing=_inspect_pcm(part,rate)
                # Do not remove or cut spoken samples; only add enough silence
                # for natural paragraph/sentence boundaries, accounting for
                # native pauses already present on both sides.
                pause=max(0,round(chunk.pause_before*rate/speed)-previous_tail-leading) if i else 0
                if (written+pause+frames)*2>MAX_WAV_DATA_BYTES:
                    raise RuntimeError("WAV vượt giới hạn 4 GiB; hãy chia thành hai lần tạo.")
                _check_disk(folder,(pause+frames)*2)
                if pause:writer.writeframesraw(b"\0"*(pause*2))
                _copy_pcm(part,writer,frames)
                written+=pause+frames;previous_tail=trailing
                part.unlink()
                if progress:progress(i+1,total)
                _check_cancel(cancel)
        with wave.open(str(whole),"rb") as check:
            if check.getnframes()!=written or check.getframerate()!=rate:
                raise RuntimeError("Không thể kiểm tra WAV đã ghép.")
        _check_cancel(cancel)
        if stage:stage("publish")
        _publish_wav(whole,destination)
        return written/rate


def render_audio(engine, torch, history, *, text, key=None, label, sample=None, denoise=True,
                 quality=DEFAULT_QUALITY, library_key=None, speed=1.0, progress=None, stage=None, cancel=None, file_mode=False, audio_format="wav"):
    import numpy as np
    speed = validate_speed(speed)
    if not file_mode: validate_job_text(text)
    if library_key and not sample:
        raise ValueError("Giọng thư viện phải có mẫu đã lưu.")
    if bool(sample) == bool(key):
        raise ValueError("Hãy chọn đúng một giọng có sẵn hoặc một file mẫu.")
    _check_cancel(cancel)
    if sample:
        sample = Path(sample).resolve()
        reference_info(sample)
    started = time.perf_counter()
    base, tag = child_base(key)
    opts = dict(ref_audio=str(sample), denoise=denoise) if sample else dict(voice=base)
    params=quality_options(quality)
    def write_chunk(content,path):
        # Every inference keeps identical voice/sample, sampling options,
        # speed and SDK watermarking. Only the text is partitioned.
        if torch is not None: torch.cuda.synchronize()
        audio=engine.infer(content,**opts,**params)
        audio=np.asarray(audio)
        if (audio.ndim!=1 or not len(audio) or len(audio)>48000*MAX_CHUNK_SECONDS
                or not np.isfinite(audio).all() or float(np.max(np.abs(audio)))<.001):
            raise RuntimeError("Âm thanh xuất ra không hợp lệ.")
        audio=child_audio(audio,48000,tag)
        audio=stretch_speech(audio,48000,speed)
        if torch is not None:torch.cuda.synchronize()
        if (audio.ndim!=1 or not len(audio) or len(audio)>48000*MAX_CHUNK_SECONDS
                or not np.isfinite(audio).all() or float(np.max(np.abs(audio)))<.001):
            raise RuntimeError("Âm thanh xuất ra không hợp lệ.")
        engine.save(audio,str(path))
    created = datetime.now()
    name = f"VieNeu-{created:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}.{audio_format if file_mode else 'wav'}"
    path = history.render_path(name)
    if path is None: raise ValueError("Tên file WAV không hợp lệ.")
    if file_mode:
        from vieneu_long_file import render_file_job
        settings=dict(engine="vieneu-v3turbo", key=key, sample=hashlib.sha256(sample.read_bytes()).hexdigest() if sample else None,
                      denoise=denoise,quality=quality,library_key=library_key, backend="gpu" if torch is not None else "cpu")
        seconds=render_file_job(history.wav,path,text=text,rate=48000,speed=speed,settings=settings,
                                write_chunk=write_chunk,progress=progress,stage=stage,cancel=cancel)
    else:
        seconds=render_job_wav(history.wav,path,text=text,rate=48000,speed=speed,
                               write_chunk=write_chunk,progress=progress,stage=stage,cancel=cancel)
    if stage:stage("history")
    row = dict(filename=name, created=created.isoformat(timespec="seconds"), mode="library" if library_key else "clone" if sample else "preset",
               voice_key=library_key or key, voice_label=label, seconds=seconds,
               reference_path=str(sample) if sample else None, denoise=int(denoise), quality=quality, speed=speed)
    try:
        history.add(row)
    except (OSError, sqlite3.Error):
        # Preserve the completed WAV; the folder list will still discover it.
        row["history_warning"] = True
    if not file_mode: history.write_export_sidecars(path, text, row)
    return row, time.perf_counter() - started



def render_preview(engine, torch, directory, *, key=None, sample=None, denoise=True,
                   quality=DEFAULT_QUALITY, speed=1.0, cache_dir=None):
    import numpy as np
    speed = validate_speed(speed)
    if bool(sample) == bool(key):
        raise ValueError("Chọn giọng muốn nghe thử.")
    base, tag = child_base(key)
    if sample:
        sample = Path(sample)
        reference_info(sample)
        signature = hashlib.sha256(sample.read_bytes()).hexdigest()
        opts = dict(ref_audio=str(sample), denoise=denoise)
    else:
        signature = str(key)
        opts = dict(voice=base)
    params = quality_options(quality)
    token = hashlib.sha256(("v3turbo-preview-v3:" + signature + ":" +
                            str(denoise) + ":" + quality + ":" + format(speed,".6f")).encode()).hexdigest()[:24]
    folder = Path(cache_dir) if cache_dir else Path(directory) / "voice-previews"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (token + ".wav")
    if path.is_file():
        try:
            with wave.open(str(path), "rb") as w:
                if w.getnframes() and w.getframerate() == 48000:
                    return path
        except (OSError, EOFError, wave.Error):
            pass
    if torch is not None:
        torch.cuda.synchronize()
    audio = engine.infer(PREVIEW_TEXT, **opts, **params)
    audio = child_audio(audio, 48000, tag)
    audio = stretch_speech(audio, 48000, speed)
    if torch is not None:
        torch.cuda.synchronize()
    if not len(audio) or not np.isfinite(audio).all() or float(np.max(np.abs(audio))) < .001:
        raise RuntimeError("Bản nghe thử không hợp lệ.")
    staging = folder / (".render-" + uuid.uuid4().hex + ".wav")
    try:
        engine.save(audio, str(staging))
        with wave.open(str(staging), "rb") as w:
            if w.getframerate() != 48000 or not w.getnframes():
                raise RuntimeError("Bản nghe thử không phải WAV 48 kHz.")
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)
    return path
