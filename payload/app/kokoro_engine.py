"""Local Kokoro v1.0 (hexgrad) via sherpa-onnx CPU, independent runtime."""
from __future__ import annotations

import argparse
import atexit
import queue
import threading
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import uuid
import wave
from datetime import datetime
import time
import shutil

VERSION = "2.0.4"
MODEL = "kokoro-multi-lang-v1_0"
ARCHIVE = MODEL + ".tar.bz2"
ASSET_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/" + ARCHIVE
ARCHIVE_HASH = "554078e536e7f426be00f3bda601307dbc26b3baa3607af962abe61fe167c25c"
ARCHIVE_SIZE = 349894751
WHEELS = (
    ("sherpa_onnx-2.0.4-cp313-cp313-win_amd64.whl",
     "https://files.pythonhosted.org/packages/2a/75/c07ceae87b318f2dd462fb43914a4311ec2b050897a3708b603a390b724e/sherpa_onnx-2.0.4-cp313-cp313-win_amd64.whl",
     "b2ebde323122c5fc999fc12c86c928366345821b919055b6b46e5d172fea17c8", 2837009),
    ("sherpa_onnx_core-2.0.4-py3-none-win_amd64.whl",
     "https://files.pythonhosted.org/packages/17/1c/c257f40d17c228c627961f7d65fbb2aa4397c7393cb6779b99eeb32f9947/sherpa_onnx_core-2.0.4-py3-none-win_amd64.whl",
     "c4ae7a06bedc35b52f1278c2dbddd5d33758ae0573a11357bcf87577c8502574", 18346926),
)
# Official Sherpa v1.0 model IDs; 0-19 US, 20-27 UK.
VOICE_IDS = ("af_alloy","af_aoede","af_bella","af_heart","af_jessica","af_kore","af_nicole",
             "af_nova","af_river","af_sarah","af_sky","am_adam","am_echo","am_eric","am_fenrir",
             "am_liam","am_michael","am_onyx","am_puck","am_santa","bf_alice","bf_emma",
             "bf_isabella","bf_lily","bm_daniel","bm_fable","bm_george","bm_lewis")
CHILD_IDS = {"child:girl:af_sky":"Bé gái · Anh-Mỹ", "child:boy:am_puck":"Bé trai · Anh-Mỹ",
             "child:girl:bf_lily":"Bé gái · Anh-Anh", "child:boy:bm_fable":"Bé trai · Anh-Anh"}
PREVIEW = "Welcome to Soft Viet Studio. Discover clear, expressive English narration for your everyday creative projects."
FILES = ("model.onnx","voices.bin","tokens.txt","lexicon-us-en.txt","lexicon-gb-en.txt")
READY = "kokoro-v1.0-sherpa-2.0.4.json"


def _runtime_data(data):
    override = os.environ.get("KOKORO_DATA_DIR")
    return Path(override if override else data).resolve()


def model_dir(data):
    return _runtime_data(data) / "kokoro-model" / MODEL


def model_ready(data):
    p = model_dir(data)
    return all((p / f).is_file() for f in FILES) and (p / "espeak-ng-data").is_dir()


def ready(data):
    p = _runtime_data(data)
    return (p / "kokoro-runtime" / READY).is_file() and model_ready(p)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1024*1024), b""):
            h.update(b)
    return h.hexdigest()


def download(path, url, sha, size):
    path = Path(path)
    if path.is_file() and path.stat().st_size == size and digest(path) == sha:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".part")
    total = 0
    h = hashlib.sha256()
    try:
        req = urllib.request.Request(url, headers={"User-Agent":"SoftVietStudio/2.5.1"})
        with urllib.request.urlopen(req, timeout=60) as response, tmp.open("wb") as out:
            for chunk in iter(lambda: response.read(1024*1024), b""):
                total += len(chunk)
                if total > size:
                    raise RuntimeError("Unexpected download size")
                h.update(chunk); out.write(chunk)
        if total != size or h.hexdigest() != sha:
            raise RuntimeError("Download verification failed")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return path


def prepare(data):
    data = _runtime_data(data)
    data.mkdir(parents=True, exist_ok=True)
    source = data / "kokoro-download"
    runtime = data / "kokoro-runtime"
    if not (runtime / READY).is_file():
        if sys.version_info[:2] != (3,13) or sys.platform != "win32" or sys.maxsize <= 2**32:
            raise RuntimeError("Kokoro runtime requires Windows x64 Python 3.13")
        wheels = [download(source / n,u,h,s) for n,u,h,s in WHEELS]
        stage = data / ("kokoro-runtime-stage-" + uuid.uuid4().hex)
        try:
            subprocess.run([sys.executable,"-m","pip","--isolated","install","--no-index","--no-deps",
                            "--disable-pip-version-check","--target",str(stage),*[str(v) for v in wheels]],
                           check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),timeout=180)
            (stage / READY).write_text(json.dumps({"runtime":VERSION,"wheels":[n for n,*_ in WHEELS]}),encoding="utf-8")
            if runtime.exists():
                runtime.rename(data / ("kokoro-runtime-backup-" + uuid.uuid4().hex))
            stage.rename(runtime)
        finally:
            if stage.exists(): shutil.rmtree(stage)
    if not model_ready(data):
        archive = download(source / ARCHIVE, ASSET_URL, ARCHIVE_HASH, ARCHIVE_SIZE)
        stage = data / ("kokoro-model-stage-" + uuid.uuid4().hex)
        stage.mkdir()
        try:
            with tarfile.open(archive,"r:bz2") as tar:
                for member in tar.getmembers():
                    name = member.name.replace("\\","/")
                    if not (member.isdir() or member.isfile()) or not name.startswith(MODEL + "/") and name != MODEL:
                        raise RuntimeError("Unexpected model archive member")
                tar.extractall(stage, filter="data")
            unpacked = stage / MODEL
            if not all((unpacked / f).is_file() for f in FILES):
                raise RuntimeError("Model archive missing required files")
            dst = model_dir(data)
            dst.parent.mkdir(exist_ok=True)
            if dst.exists(): dst.rename(dst.with_name(dst.name+"-backup-"+uuid.uuid4().hex))
            unpacked.rename(dst)
        finally:
            shutil.rmtree(stage)
    # All downloads are public fixed artifacts. The first actual generation is the smoke test.
    return smoke(data)


def voices(favorites=()):
    from vieneu_studio_core import Voice
    result = []
    for key in VOICE_IDS:
        accent = "Anh-Mỹ" if key.startswith("a") else "Anh-Anh"
        gender = "Nữ" if key[1]=="f" else "Nam"
        name = key.split("_",1)[1].title()
        result.append(Voice("kokoro:"+key,f"{name} · {accent} ({gender})",gender,accent,
                     key in favorites,"","Kokoro 82M · "+key,"english",(name,key,"English")))
    from vieneu_studio_core import CHILD_STYLE
    for key,label in CHILD_IDS.items():
        _,tag,base=key.split(":")
        accent="Anh-Mỹ" if base.startswith("a") else "Anh-Anh"
        result.append(Voice("kokoro:"+key,label,"Nữ" if tag=="girl" else "Nam",accent,key in favorites,
                            CHILD_STYLE,"Giọng nhân vật trẻ em tổng hợp, không phải mẫu trẻ em thật.",
                            "english",("child","kid","tre em","hoat hinh")))
    return result


def preferences(data):
    """Read local preferences without rewriting a broken or partial file.

    Each field is validated independently so one bad value cannot discard
    unrelated valid favorites, voice selection, or playback speed.
    """
    p = Path(data) / "kokoro-preferences.json"
    try:
        obj = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, TypeError, RecursionError):
        obj = None
    if not isinstance(obj, dict):
        obj = {}

    def known_voice(key):
        return isinstance(key, str) and (key in VOICE_IDS or key in CHILD_IDS)

    raw_favorites = obj.get("favorites")
    favorites = []
    if isinstance(raw_favorites, list):
        # Preserve the original order; favorites represent a set of voice IDs.
        seen = set()
        for key in raw_favorites:
            if known_voice(key) and key not in seen:
                seen.add(key)
                favorites.append(key)

    voice = obj.get("voice")
    if not known_voice(voice):
        voice = "af_heart"

    raw_speed = obj.get("speed", 1.0)
    speed = 1.0
    # Numeric strings were accepted by prior releases. Do not interpret
    # booleans, containers, NaN or unbounded numbers as a user selection.
    if isinstance(raw_speed, (int, float, str)) and not isinstance(raw_speed, bool):
        try:
            candidate = float(raw_speed)
            if .65 <= candidate <= 1.50:
                speed = candidate
        except (TypeError, ValueError, OverflowError):
            pass
    return {"favorites": favorites, "voice": voice, "speed": speed}


def save_preferences(data, prefs):
    p = Path(data) / "kokoro-preferences.json"
    tmp = p.with_name(p.name+"."+uuid.uuid4().hex+".tmp")
    tmp.write_text(json.dumps(prefs,ensure_ascii=False),encoding="utf-8")
    tmp.replace(p)


def wav_info(path):
    with wave.open(str(path),"rb") as w:
        if w.getframerate() != 24000 or w.getnchannels()!=1 or w.getsampwidth()!=2 or not w.getnframes():
            raise RuntimeError("Kokoro output is not mono PCM WAV 24 kHz")
        return w.getnframes() / 24000


# One model-bearing subprocess per Studio process. A US/UK switch discards the
# old subprocess, so ONNX native allocators cannot retain both model instances.
WORKER_IDLE_SECONDS = 180
WORKER_TIMEOUT_SECONDS = 900
MAX_FRAME_BYTES = 64 * 1024
_PROTOCOL_VERSION = 1
_worker_lock = threading.RLock()
_active = None


class _TransportError(RuntimeError):
    """A worker was unavailable, crashed, timed out or broke framing."""


class _EngineError(RuntimeError):
    """A valid reply reported a synthesis error; no automatic retry."""


def _line(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(raw) > MAX_FRAME_BYTES:
        raise _TransportError("Kokoro request exceeds protocol limit")
    return raw


def _decode(raw):
    if not raw or len(raw) > MAX_FRAME_BYTES or not raw.endswith(b"\n"):
        raise _TransportError("Kokoro protocol framing error")
    try:
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError
        return obj
    except (ValueError, UnicodeError) as exc:
        raise _TransportError("Kokoro protocol frame invalid") from exc


def _console_python():
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        console = exe.with_name("python.exe")
        if console.is_file():
            return str(console)
    return str(exe)


class _PersistentWorker:
    def __init__(self, data, region):
        self.data = Path(data).resolve()
        self.region = region
        self.results = queue.Queue(maxsize=1)
        self.process = subprocess.Popen(
            [_console_python(), str(Path(__file__).resolve()), "--persistent-worker",
             str(self.data), region],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), bufsize=0,
        )
        self.reader = threading.Thread(target=self._read, name="Kokoro-replies", daemon=True)
        self.reader.start()

    def _read(self):
        try:
            while True:
                raw = self.process.stdout.readline(MAX_FRAME_BYTES + 1)
                if not raw:
                    raise _TransportError("Kokoro worker exited")
                reply = _decode(raw)
                self.results.put_nowait(reply)
        except (OSError, ValueError, queue.Full, _TransportError):
            try: self.results.put_nowait(None)
            except queue.Full: pass

    def request(self, path, text, voice, speed):
        if self.process.poll() is not None:
            raise _TransportError("Kokoro worker exited")
        request_id = uuid.uuid4().hex
        frame = _line({"v": _PROTOCOL_VERSION, "id": request_id, "path": str(path),
                       "text": text, "voice": voice, "speed": speed})
        # Bound even the pipe-write step: if a hung worker stops reading, an
        # input larger than the OS pipe buffer must not block Studio forever.
        def send():
            try:
                view = memoryview(frame)
                while view:
                    count = self.process.stdin.write(view)
                    if not count:
                        raise OSError("closed")
                    view = view[count:]
                self.process.stdin.flush()
            except (OSError, ValueError):
                try: self.results.put_nowait(None)
                except queue.Full: pass
        writer = threading.Thread(target=send, name="Kokoro-request", daemon=True)
        writer.start()
        try:
            reply = self.results.get(timeout=WORKER_TIMEOUT_SECONDS)
        except queue.Empty as exc:
            raise _TransportError("Kokoro worker timed out") from exc
        if not reply or reply.get("v") != _PROTOCOL_VERSION or reply.get("id") != request_id:
            raise _TransportError("Kokoro worker unavailable or reply invalid")
        if reply.get("ok") is not True:
            raise _EngineError("Kokoro could not synthesize this request.")

    def close(self):
        # Kill before closing streams to unblock any reader/writer in the OS.
        if self.process.poll() is None:
            try: self.process.terminate()
            except OSError: pass
        try: self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        for stream in (self.process.stdin, self.process.stdout):
            try: stream.close()
            except (OSError, ValueError): pass


def _close_locked():
    global _active
    old, _active = _active, None
    if old is not None:
        old.close()


def close_worker():
    """Public optional shutdown hook; also registered with atexit."""
    with _worker_lock:
        _close_locked()


def _exit_worker():
    # Never wait for a synthesis thread to release its lock during interpreter
    # shutdown. The child also exits on stdin EOF if the parent is terminated.
    worker = _active
    if worker is not None and worker.process.poll() is None:
        try: worker.process.terminate()
        except OSError: pass
        try: worker.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try: worker.process.kill()
            except OSError: pass


atexit.register(_exit_worker)


def _region(key):
    base = key.rsplit(":", 1)[-1]
    return "gb" if base.startswith("b") else "us"


def _get_worker(data, region):
    global _active
    data = _runtime_data(data)
    if _active and (_active.data != data or _active.region != region or
                    _active.process.poll() is not None):
        _close_locked()
    if _active is None:
        try:
            _active = _PersistentWorker(data, region)
        except OSError as exc:
            raise _TransportError("Kokoro worker failed to start") from exc
    return _active


def synthesize(data, path, text, key, speed=1.0):
    if not ready(data):
        raise ValueError("Kokoro chưa được cài đặt; dùng bộ cài hoặc --prepare-english.")
    key = key.removeprefix("kokoro:")
    if key not in VOICE_IDS and key not in CHILD_IDS or not 0.65 <= float(speed) <= 1.5 or not 1 <= len(text.strip()) <= 6000:
        raise ValueError("Đoạn gửi tới bộ máy Kokoro phải có giọng hợp lệ, tốc độ 0.65–1.50 và dài 1–6.000 ký tự.")
    path = Path(path).resolve()
    # Never expose a truncated result or overwrite an existing file on error.
    with _worker_lock:
        for attempt in range(2):
            stage = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".worker.wav")
            try:
                client = _get_worker(data, _region(key))
                client.request(stage, text.strip(), key, float(speed))
                seconds = wav_info(stage)
                stage.replace(path)
                return seconds
            except _TransportError:
                _close_locked()
                if attempt:
                    raise RuntimeError("Kokoro backend did not respond after one restart.") from None
            except _EngineError:
                # A model-side error is not retried. Discard native state to
                # let the next user request start cleanly.
                _close_locked()
                raise
            finally:
                stage.unlink(missing_ok=True)


def _load_tts(data, region):
    data = _runtime_data(data)
    # Separate process and import path prevent ONNX runtime/DLL conflicts with VieNeu.
    sys.path.insert(0, str(Path(data) / "kokoro-runtime"))
    import sherpa_onnx
    p = model_dir(data)
    cfg = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(p/"model.onnx"), voices=str(p/"voices.bin"), tokens=str(p/"tokens.txt"),
                data_dir=str(p/"espeak-ng-data"), lexicon=str(p/f"lexicon-{region}-en.txt")),
            provider="cpu", debug=False, num_threads=min(6, os.cpu_count() or 2)),
        max_num_sentences=2)
    if not cfg.validate():
        raise RuntimeError("Kokoro configuration invalid")
    return sherpa_onnx.OfflineTts(cfg)


def worker(data, path, request, tts=None):
    # Legacy single-shot CLI remains supported.
    import numpy as np
    from vieneu_studio_core import child_base, child_audio
    k, tag = child_base(request["voice"])
    if k not in VOICE_IDS:
        raise ValueError("Unknown speaker")
    if tts is None:
        tts = _load_tts(data, _region(k))
    text=request["text"].strip()
    chunks=[]
    # Bound chunk lengths; preserve word boundaries and natural sentence punctuation.
    for sentence in re.split(r"(?<=[.!?;])\s+|\n+",text):
        while len(sentence)>300:
            split=sentence.rfind(" ",0,300)
            split=split if split>0 else 300
            chunks.append(sentence[:split]); sentence=sentence[split:].lstrip()
        if sentence.strip(): chunks.append(sentence)
    arrays=[]
    for text in chunks:
        spoken=tts.generate(text, sid=VOICE_IDS.index(k), speed=float(request["speed"]))
        samples=np.asarray(spoken.samples,dtype=np.float32)
        if spoken.sample_rate!=24000 or not len(samples) or not np.isfinite(samples).all():
            raise RuntimeError("Invalid Kokoro audio")
        if arrays: arrays.append(np.zeros(2400,dtype=np.float32))
        arrays.append(samples)
    if not arrays:
        raise ValueError("No valid input")
    audio=child_audio(np.concatenate(arrays),24000,tag)
    if float(np.max(np.abs(audio)))<.001:
        raise RuntimeError("No audible Kokoro output")
    pcm=(np.clip(audio,-1,1)*32767).astype("<i2")
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm.tobytes())


def preview(data, key, speed, *, cache_dir=None):
    token=hashlib.sha256(f"kokoro-v1-preview:{key}:{speed}".encode()).hexdigest()[:24]
    folder=Path(cache_dir) if cache_dir else Path(data)/"voice-previews"; folder.mkdir(parents=True, exist_ok=True)
    path=folder/(token+".wav")
    if path.is_file():
        try: wav_info(path); return path
        except (ValueError,RuntimeError,OSError,wave.Error,EOFError): pass
    stage=folder/(".render-"+uuid.uuid4().hex+".wav")
    try:
        synthesize(data, stage, PREVIEW, key, speed)
        stage.replace(path)
    finally:
        stage.unlink(missing_ok=True)
    return path


def render(data, history, text, key, label, speed, *, progress=None, stage=None, cancel=None, file_mode=False, audio_format="wav"):
    from vieneu_studio_core import render_job_wav, validate_job_text, validate_speed
    speed=validate_speed(speed)
    if not file_mode: validate_job_text(text)
    short_key=key.removeprefix("kokoro:")
    if short_key not in VOICE_IDS and short_key not in CHILD_IDS:
        raise ValueError("Chọn giọng tiếng Anh hợp lệ.")
    if not ready(data):
        raise ValueError("Kokoro chưa được cài đặt; dùng bộ cài hoặc --prepare-english.")
    started=time.perf_counter()
    created=datetime.now()
    name=f"Kokoro-{created:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}.{audio_format if file_mode else 'wav'}"
    path=history.render_path(name)
    if path is None: raise ValueError("Tên file WAV không hợp lệ.")
    # Keep the persistent protocol bounded at its existing limit. Each chunk
    # is written via the same isolated CPU worker and joined as native PCM.
    # No individual segment is exposed in history or the public WAV folder.
    def write_chunk(content,segment):
        synthesize(data,segment,content,key,speed)
    if file_mode:
        from vieneu_long_file import render_file_job
        seconds=render_file_job(history.wav,path,text=text,rate=24000,speed=speed,
                                settings=dict(engine="kokoro-v1",key=key),write_chunk=write_chunk,
                                progress=progress,stage=stage,cancel=cancel)
    else:
        seconds=render_job_wav(history.wav,path,text=text,rate=24000,speed=speed,
                               write_chunk=write_chunk,progress=progress,stage=stage,cancel=cancel)
    if stage:stage("history")
    row=dict(filename=name,created=created.isoformat(timespec="seconds"),mode="english",voice_key=key,
             voice_label=label, seconds=seconds,reference_path=None,denoise=0,speed=float(speed),quality=f"Kokoro · {speed:.2f}x")
    try: history.add(row)
    except Exception: row["history_warning"]=True
    if not file_mode: history.write_export_sidecars(path, text, row)
    return row,time.perf_counter()-started


def smoke(data):
    with tempfile.TemporaryDirectory(prefix="kokoro-test-",dir=Path(data)) as work:
        results=[]
        for key in ("af_heart","bm_george"):
            path=Path(work)/(key+".wav")
            seconds=synthesize(data,path,PREVIEW,key,1.0)
            results.append({"voice":key,"seconds":round(seconds,3),"sample_rate":24000})
        info={"status":"ok","engine":"kokoro-v1.0","backend":"sherpa-onnx-cpu","voices":len(VOICE_IDS),"tested":results}
        print(json.dumps(info),flush=True)
        return info


def _persistent_main(data, region):
    """One request at a time; EOF immediately terminates orphaned workers."""
    # Duplicate the original protocol stdout then divert library/native output.
    # stderr is suppressed by the parent; neither user text nor paths are logged.
    proto = os.fdopen(os.dup(sys.stdout.fileno()), "wb", buffering=0)
    if os.name == "nt":
        import msvcrt
        msvcrt.setmode(proto.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
    with open(os.devnull, "wb") as sink:
        os.dup2(sink.fileno(), sys.stdout.fileno())
        os.dup2(sink.fileno(), sys.stderr.fileno())
    # Import numpy/child processing before sherpa/ONNX, matching the legacy
    # one-shot import order to avoid native numerical runtime conflicts.
    import numpy
    try:
        import scipy.signal  # child pitch processing, load numerical DLLs before ONNX
    except ImportError:
        pass  # adult speech works; child requests report a generic engine error
    from vieneu_studio_core import child_base, child_audio
    inbound = queue.Queue(maxsize=1)

    def read_input():
        try:
            while True:
                raw = sys.stdin.buffer.readline(MAX_FRAME_BYTES + 1)
                if not raw:
                    os._exit(0)  # parent exited, even while native inference runs
                req = _decode(raw)
                inbound.put_nowait(req)
        except (OSError, ValueError, queue.Full, _TransportError):
            os._exit(2)
    threading.Thread(target=read_input, name="Kokoro-input", daemon=True).start()
    tts = None
    while True:
        try:
            req = inbound.get(timeout=WORKER_IDLE_SECONDS)
        except queue.Empty:
            os._exit(0)  # do not finalize a blocked daemon stdin reader
        request_id = req.get("id")
        try:
            if (req.get("v") != _PROTOCOL_VERSION or not isinstance(request_id, str)
                or not isinstance(req.get("text"), str)
                or not 1 <= len(req["text"].strip()) <= 6000
                or req.get("voice") not in VOICE_IDS + tuple(CHILD_IDS)
                or not 0.65 <= float(req["speed"]) <= 1.5
                or _region(req["voice"]) != region
                or not isinstance(req.get("path"), str)):
                raise ValueError("Invalid request")
            if tts is None:
                tts = _load_tts(data, region)
            worker(data, req["path"], req, tts=tts)
            reply = {"v": _PROTOCOL_VERSION, "id": request_id, "ok": True}
        except Exception:
            reply = {"v": _PROTOCOL_VERSION, "id": request_id, "ok": False}
            tts = None
        try:
            proto.write(_line(reply))
            proto.flush()
        except (OSError, _TransportError):
            os._exit(0)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--worker",nargs=2)
    modes.add_argument("--persistent-worker",nargs=2)
    opt=parser.parse_args()
    if opt.worker:
        worker(*opt.worker,json.loads(sys.stdin.buffer.read()))
    else:
        data, region = opt.persistent_worker
        if region not in ("us", "gb"):
            parser.error("Invalid region")
        _persistent_main(data, region)
