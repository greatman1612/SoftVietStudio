"""Local Kokoro v1.0 (hexgrad) via sherpa-onnx CPU, independent runtime."""
from __future__ import annotations

import argparse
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


def model_dir(data):
    return Path(data) / "kokoro-model" / MODEL


def model_ready(data):
    p = model_dir(data)
    return all((p / f).is_file() for f in FILES) and (p / "espeak-ng-data").is_dir()


def ready(data):
    p = Path(data)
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
        req = urllib.request.Request(url, headers={"User-Agent":"SoftVietStudio/2.2"})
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
    data = Path(data).resolve()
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
    p = Path(data)/"kokoro-preferences.json"
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
        return {"favorites":[s for s in obj.get("favorites",[]) if s in VOICE_IDS or s in CHILD_IDS],
                "voice":obj.get("voice","af_heart"), "speed":float(obj.get("speed",1))}
    except (OSError,ValueError,TypeError):
        return {"favorites":[],"voice":"af_heart","speed":1.0}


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


def synthesize(data, path, text, key, speed=1.0):
    if not ready(data):
        raise ValueError("Kokoro chưa được cài đặt; dùng bộ cài hoặc --prepare-english.")
    key = key.removeprefix("kokoro:")
    if key not in VOICE_IDS and key not in CHILD_IDS or not 0.65 <= float(speed) <= 1.5 or not 1 <= len(text.strip()) <= 6000:
        raise ValueError("Chọn giọng Anh hợp lệ, tốc độ 0.65–1.50 và văn bản 1–6.000 ký tự.")
    payload = json.dumps({"text":text.strip(),"voice":key,"speed":float(speed)},ensure_ascii=False).encode("utf-8")
    result = subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker",str(Path(data).resolve()),
                             str(Path(path).resolve())],input=payload,capture_output=True,
                            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),timeout=900)
    if result.returncode != 0:
        # Never include the user's text or command stdin in logs.
        raise RuntimeError("Kokoro backend failed (exit "+str(result.returncode)+").")
    return wav_info(path)


def worker(data, path, request):
    # Separate process and import path prevent ONNX runtime/DLL conflicts with VieNeu.
    sys.path.insert(0,str(Path(data)/"kokoro-runtime"))
    import sherpa_onnx
    import numpy as np
    p = model_dir(data)
    from vieneu_studio_core import child_base, child_audio
    k,tag = child_base(request["voice"])
    if k not in VOICE_IDS:
        raise ValueError("Unknown speaker")
    region = "gb" if k.startswith("b") else "us"
    cfg = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(p/"model.onnx"),voices=str(p/"voices.bin"),tokens=str(p/"tokens.txt"),
                data_dir=str(p/"espeak-ng-data"),lexicon=str(p/f"lexicon-{region}-en.txt")),
            provider="cpu",debug=False,num_threads=min(6,os.cpu_count() or 2)),
        max_num_sentences=2)
    if not cfg.validate():
        raise RuntimeError("Kokoro configuration invalid")
    tts=sherpa_onnx.OfflineTts(cfg)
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


def preview(data, key, speed):
    token=hashlib.sha256(f"kokoro-v1-preview:{key}:{speed}".encode()).hexdigest()[:24]
    folder=Path(data)/"voice-previews"; folder.mkdir(exist_ok=True)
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


def render(data, history, text, key, label, speed):
    started=time.perf_counter()
    created=datetime.now()
    name=f"Kokoro-{created:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}.wav"
    path=history.path(name); stage=history.wav/(".render-"+name)
    try:
        seconds=synthesize(data,stage,text,key,speed)
        stage.replace(path)
    finally:
        stage.unlink(missing_ok=True)
    row=dict(filename=name,created=created.isoformat(timespec="seconds"),mode="english",voice_key=key,
             voice_label=label, seconds=seconds,reference_path=None,denoise=0,quality=f"Kokoro · {speed:.2f}x")
    try: history.add(row)
    except Exception: row["history_warning"]=True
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


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--worker",nargs=2,required=True)
    opt=parser.parse_args()
    worker(*opt.worker,json.loads(sys.stdin.buffer.read()))

