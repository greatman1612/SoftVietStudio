
from __future__ import annotations
import hashlib, json, os, wave
from pathlib import Path
from contextlib import contextmanager

MAX_FILE_CHARS = 2_000_000
MAX_FILE_BYTES = 8_000_004

def read_text_file(path):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("File TXT vượt giới hạn 8 MB.")
    try:
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = raw.decode("utf-16")
        else:
            text = raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValueError("Hãy lưu file TXT bằng UTF-8 hoặc UTF-16 có BOM.") from exc
    if not text.strip() or "\x00" in text or len(text) > MAX_FILE_CHARS:
        raise ValueError("File TXT phải có nội dung hợp lệ, tối đa 2.000.000 ký tự.")
    return text

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(65536),b""): h.update(block)
    return h.hexdigest()

def fingerprint(text, settings):
    h = hashlib.sha256(text.encode("utf-8"))
    h.update(json.dumps(settings, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    return h.hexdigest()

@contextmanager
def job_lock(path):
    with path.open("a+b") as f:
        if f.tell() == 0:
            f.write(b"0"); f.flush()
        f.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("Tác vụ này đang chạy ở cửa sổ khác.") from exc
        try: yield
        finally:
            f.seek(0)
            if os.name == "nt": msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else: fcntl.flock(f, fcntl.LOCK_UN)

def render_file_job(folder, destination, *, text, rate, speed, settings, write_chunk,
                    progress=None, stage=None, cancel=None):
    """Bounded inference and durable per-segment checkpoints. Never publish fragments."""
    import soundfile as sf
    import numpy as np
    from vieneu_studio_core import (speech_chunks, _inspect_pcm, _check_cancel,
        _check_disk, _publish_wav, MAX_WAV_DATA_BYTES)
    folder, destination = Path(folder), Path(destination)
    if destination.resolve().parent != folder.resolve() or destination.suffix not in (".wav", ".flac"):
        raise ValueError("Đường dẫn audio không hợp lệ.")
    chunks = speech_chunks(text, max_chars=MAX_FILE_CHARS)
    sig = fingerprint(text, {"schema":1, "rate":rate, "speed":speed, **settings})
    work = folder / ".softviet-long-jobs" / sig
    work.mkdir(parents=True, exist_ok=True)
    if work.resolve().parent.parent != folder.resolve():
        raise ValueError("Thư mục tiến trình không hợp lệ.")
    total = len(chunks); records = []
    with job_lock(work / "job.lock"):
        _check_cancel(cancel)
        if progress: progress(0,total)
        for i, chunk in enumerate(chunks):
            _check_cancel(cancel)
            part = work / f"{i:07d}.wav"
            if part.is_symlink(): raise ValueError("Tệp tiến trình không hợp lệ.")
            checksum=work/f"{i:07d}.sha256"
            if checksum.is_symlink(): raise ValueError("Tệp tiến trình không hợp lệ.")
            if part.is_file():
                try:
                    if checksum.read_text(encoding="ascii") != digest(part): raise RuntimeError("Checksum sai.")
                    meta = _inspect_pcm(part, rate)
                except (OSError, EOFError, RuntimeError, UnicodeError, wave.Error):
                    part.unlink(); meta = None
            else: meta = None
            if meta is None:
                _check_disk(folder, int(len(chunk.text)*.16*rate*2/speed))
                tmp = work / f"{i:07d}.partial.wav"
                if tmp.is_symlink(): raise ValueError("Tệp tiến trình không hợp lệ.")
                tmp.unlink(missing_ok=True)
                try:
                    write_chunk(chunk.text,tmp)
                    meta = _inspect_pcm(tmp,rate)
                    with tmp.open("r+b") as f: os.fsync(f.fileno())
                    os.replace(tmp,part)
                    checksum.write_text(digest(part),encoding="ascii")
                finally: tmp.unlink(missing_ok=True)
            records.append(meta)
            if progress: progress(i+1,total)
            _check_cancel(cancel)
        tail=0; written=0; pauses=[]
        for chunk,(frames,leading,trailing) in zip(chunks, records):
            pause=max(0,round(chunk.pause_before*rate/speed)-tail-leading)
            written+=pause+frames; pauses.append(pause); tail=trailing
        if destination.suffix==".wav" and written*2>MAX_WAV_DATA_BYTES:
            raise ValueError("Audio vượt 4 GiB. Chọn FLAC để ghép thành một file duy nhất.")
        _check_disk(folder, written*2 + 4096)
        _check_cancel(cancel)
        if stage: stage("publish")
        final = work / ("finished"+destination.suffix)
        if final.is_symlink(): raise ValueError("Tệp tiến trình không hợp lệ.")
        final.unlink(missing_ok=True)
        fmt = "FLAC" if destination.suffix == ".flac" else "WAV"
        try:
            with sf.SoundFile(str(final),mode="w",samplerate=rate,channels=1,format=fmt,subtype="PCM_16") as out:
                for i,((frames,_,_),pause) in enumerate(zip(records,pauses)):
                    if pause: out.write(np.zeros(pause,dtype=np.int16))
                    with sf.SoundFile(str(work / f"{i:07d}.wav")) as src:
                        while True:
                            buf=src.read(65536,dtype="int16")
                            if not len(buf): break
                            out.write(buf)
            with sf.SoundFile(str(final)) as check:
                if (len(check),check.samplerate,check.channels)!=(written,rate,1):
                    raise RuntimeError("Không kiểm tra được audio đã ghép.")
            _publish_wav(final,destination)
        finally:
            final.unlink(missing_ok=True)
        # Only owned, indexed chunks, after publication. Keep lock file for safe concurrency.
        for i in range(total):
            for suffix in (".wav",".sha256"):
                try: (work/f"{i:07d}{suffix}").unlink()
                except OSError: pass
    return written/rate

