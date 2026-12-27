"""Real offline speech smoke. Explicit CLI only; never downloads or uses personal WAVs."""
import argparse
import importlib.abc
import os
from pathlib import Path
import socket
import sys
import tempfile
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "payload/app"))


class DenyTorch(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "torch" or fullname.startswith("torch."):
            raise AssertionError("Explicit CPU attempted to import torch: " + fullname)
        return None


def deny_network(*args, **kwargs):
    raise AssertionError("Offline speech attempted network access")


def smoke(kind, data):
    # Local CPU/GPU caches may be prepared previously; all outputs and DBs stay temporary.
    data = data.resolve()
    if not (data/"model-cache").exists():
        raise FileNotFoundError("Prepare the model cache first: " + str(data/"model-cache"))
    os.environ["VIENEU_CACHE_DIR"] = str(data/"model-cache")
    if kind == "cpu":
        # Stronger than checking sys.modules after: fails on a swallowed, attempted torch import.
        sys.meta_path.insert(0, DenyTorch())
    from vieneu_studio_backend import configure_environment, load_backend
    from vieneu_studio_core import render_audio, render_preview, History, stretch_speech
    from vieneu_voice_library import VoiceLibrary
    import numpy as np
    import soundfile as sf

    with tempfile.TemporaryDirectory(prefix="softviet-real-speech-") as tmp:
        tmp = Path(tmp)
        configure_environment(tmp, prepare=False)
        assert os.environ["HF_HUB_OFFLINE"] == "1"
        assert os.environ["TRANSFORMERS_OFFLINE"] == "1"
        # Block Python outbound connections; this is not a machine-wide firewall.
        socket.socket.connect = deny_network
        socket.socket.connect_ex = deny_network
        socket.create_connection = deny_network
        engine, torch, presets = load_backend(kind)
        assert engine.backend == ("onnx" if kind=="cpu" else "pytorch")
        assert (torch is None) == (kind == "cpu")
        assert len(presets) >= 25
        key = presets[0][1]
        hist = History(tmp)
        phrase = "Xin chào. Hôm nay chúng ta cùng khám phá những câu chuyện thú vị trong cuộc sống."
        row, _ = render_audio(engine, torch, hist, text=phrase, key=key, label="QA preset", speed=1.0)
        p = hist.path(row["filename"])
        assert 3 <= row["seconds"] <= 15
        x, sr = sf.read(p, dtype="float32")
        assert sr == 48000 and x.ndim == 1
        # Compare identical real speech because model sampling is stochastic.
        for speed in (0.65, 0.75, 1.0, 1.3, 1.5):
            y = stretch_speech(x, sr, speed)
            assert len(y)==round(len(x)/speed) and np.isfinite(y).all() and np.max(np.abs(y))>.005
            print(kind, "SPEECH TIMESTRETCH", speed, len(y)/sr, flush=True)
        for speed in (.75, 1.5):
            row, _ = render_audio(engine, torch, hist, text=phrase, key=key, label="QA preset", speed=speed)
            assert row["seconds"]>1 and hist.last()["speed"]==speed
            preview=render_preview(engine, torch, tmp, key=key, speed=speed)
            with wave.open(str(preview)) as wav:
                assert wav.getframerate()==48000 and wav.getnframes()>0
            print(kind, "PRESET/PREVIEW", speed, row["seconds"], flush=True)
        lib=VoiceLibrary(tmp)
        v=lib.add(p, consent=True, name="QA synthetic bundled preset")
        for speed in (.85, 1.3):
            row, _=render_audio(engine, torch, hist, text="Đây là bản thử nghiệm điều chỉnh tốc độ giọng nói.",
                sample=lib.source(v, verify=True), denoise=False, label="QA clone",
                library_key="clone:"+v["id"], speed=speed)
            assert row["seconds"]>1 and hist.last()["mode"]=="library"
            assert hist.last()["speed"]==speed
            print(kind, "CLONE",speed,row["seconds"],flush=True)
        if kind=="cpu":
            assert "torch" not in sys.modules
    print(kind, "OFFLINE REAL SPEECH PASS", flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("kind", choices=("cpu","gpu"))
    parser.add_argument("data",type=Path,help="Previously prepared local cache root; data/model-cache")
    args=parser.parse_args()
    smoke(args.kind,args.data)
