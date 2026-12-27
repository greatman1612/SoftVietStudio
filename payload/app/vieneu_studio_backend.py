"""Portable local backend for Soft Việt Digital's independent VieNeu Studio UI.

Installing packages/model weights requires internet. The UI itself never uses
the cloud backend and always runs with Hugging Face/Transformers offline.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import gc
import json
import logging
import os
import sys
import tempfile
import wave

LOG = logging.getLogger("softviet-vieneu")
DEVICE_MODES = ("auto", "cpu", "gpu")


def configure_environment(data: Path, *, prepare: bool) -> None:
    data.mkdir(parents=True, exist_ok=True)
    cache = Path(os.environ.get("VIENEU_CACHE_DIR", str(data / "model-cache"))).resolve()
    # Do not inherit an unrelated Hugging Face home, implicit saved login, or token.
    os.environ["HF_HOME"] = str(cache)
    os.environ["HF_HUB_CACHE"] = str(cache / "hub")
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "120"
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    os.environ["DO_NOT_TRACK"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["NUMBA_CACHE_DIR"] = str(data / "numba-cache")
    if prepare:
        os.environ.pop("HF_HUB_OFFLINE", None)
        os.environ.pop("TRANSFORMERS_OFFLINE", None)
    else:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"


def load_backend(device: str):
    """Return (engine, torch-or-None, actual supported preset pairs)."""
    if device not in DEVICE_MODES:
        raise ValueError("Thiết bị chỉ chấp nhận auto, cpu hoặc gpu.")
    # Explicit CPU must never import torch; the CPU path works even if absent.
    torch = None
    if device != "cpu":
        try:
            import torch as candidate
            if not candidate.cuda.is_available():
                raise RuntimeError("Không có CUDA tương thích.")
            if device == "auto" and candidate.cuda.get_device_properties(0).total_memory < 5.7 * 1024**3:
                raise RuntimeError("Bộ nhớ GPU dưới mức khuyến nghị cho bản Studio.")
            torch = candidate
        except Exception:
            if device == "gpu":
                raise RuntimeError("GPU NVIDIA/CUDA không khả dụng. Kiểm tra driver hoặc cài chế độ CPU.")
            LOG.warning("Không tìm thấy GPU phù hợp; chọn CPU.")
    from vieneu import Vieneu
    if torch is not None:
        try:
            torch.cuda.set_device(0)
            engine = Vieneu(mode="v3turbo", device="cuda", backend="pytorch", max_batch_size=4)
            torch.cuda.synchronize()
            if engine.backend != "pytorch" or not str(engine.engine.device).startswith("cuda"):
                raise RuntimeError("Không nạp được model lên CUDA.")
        except Exception:
            if device == "gpu":
                raise
            LOG.exception("Không khởi tạo được CUDA; thử CPU.")
            torch = None
    if torch is None:
        gc.collect()
        engine = Vieneu(mode="v3turbo", device="cpu", backend="onnx", precision="fp32")
        if engine.backend != "onnx":
            raise RuntimeError("Không nạp đúng ONNX CPU backend.")
    presets = list(engine.list_preset_voices())
    if not presets:
        raise RuntimeError("Bộ model không chứa giọng đọc mặc định.")
    return engine, torch, presets


def _valid_wav(path: Path):
    with wave.open(str(path), "rb") as snd:
        frames, rate = snd.getnframes(), snd.getframerate()
    if not frames or rate != 48000:
        raise RuntimeError("Không tạo được WAV 48 kHz hợp lệ.")
    return frames / rate


def smoke(device: str, *, clone: bool):
    """Test actual synthesis; install also warms local clone artifacts.

    The test reference is freshly synthesized from an official bundled preset,
    not any user's voice or pre-existing WAV. All temporary audio is removed.
    """
    import numpy as np

    engine, torch, presets = load_backend(device)
    with tempfile.TemporaryDirectory(prefix="softviet-vieneu-check-") as tmp:
        base = Path(tmp)
        key = presets[0][1]
        # A sufficiently long official preset utterance, then trim to 4s for clone.
        audio = np.asarray(engine.infer("Xin chào các bạn. Chúng ta hãy cùng tìm hiểu cách tạo giọng đọc tiếng Việt trên máy tính.", voice=key), dtype=np.float32)
        if not len(audio) or not np.isfinite(audio).all() or np.max(np.abs(audio)) < 0.001:
            raise RuntimeError("Mẫu kiểm tra không có âm thanh hợp lệ.")
        preset_path = base / "preset.wav"
        engine.save(audio, str(preset_path))
        seconds = _valid_wav(preset_path)
        info = {
            "status": "ok", "backend": engine.backend,
            "device": "gpu" if torch is not None else "cpu",
            "presets": len(presets), "preset_wav_seconds": round(seconds,3),
            "sample_rate": 48000, "clone_tested": False,
        }
        if clone:
            if len(audio) < 3 * 48000:
                audio = np.tile(audio, int(np.ceil(4 * 48000 / len(audio))))
            test_ref = base / "generated_official_reference.wav"
            engine.save(audio[:4 * 48000], str(test_ref))
            _valid_wav(test_ref)
            cloned = np.asarray(engine.infer("Xin chào, tôi đang kiểm tra giọng đọc cục bộ.", ref_audio=str(test_ref), denoise=True), dtype=np.float32)
            if not len(cloned) or not np.isfinite(cloned).all() or np.max(np.abs(cloned)) < 0.001:
                raise RuntimeError("Mẫu kiểm tra clone không có âm thanh hợp lệ.")
            out = base / "clone.wav"
            engine.save(cloned, str(out))
            info["clone_wav_seconds"] = round(_valid_wav(out),3)
            info["clone_tested"] = True
        if torch is not None:
            torch.cuda.synchronize()
    print(json.dumps(info, ensure_ascii=True), flush=True)
    return info


def main(run):
    args = argparse.ArgumentParser(description="Soft Việt Digital – VieNeu Studio 2")
    args.add_argument("--device", choices=DEVICE_MODES, default=os.environ.get("VIENEU_DEVICE", "auto"))
    group = args.add_mutually_exclusive_group()
    group.add_argument("--prepare", action="store_true", help="Tải model và kiểm tra tạo/clone giọng cho lần cài đặt đầu tiên")
    group.add_argument("--smoke", action="store_true", help="Kiểm tra tạo/clone giọng với model đã cài (offline)")
    group.add_argument("--smoke-preset", action="store_true", help="Kiểm tra tạo giọng có sẵn bằng model đã cài (offline)")
    group.add_argument("--prepare-english", action="store_true", help="Download and test local Kokoro English voices")
    group.add_argument("--smoke-english", action="store_true", help="Test Kokoro English voices offline")
    args.add_argument("--data-dir", type=Path, default=Path(os.environ.get("VIENEU_DATA_DIR", str(Path(__file__).resolve().parent.parent / "data"))))
    opt = args.parse_args()
    data = opt.data_dir.resolve()
    if opt.prepare_english or opt.smoke_english:
        import kokoro_engine as kokoro
        (kokoro.prepare if opt.prepare_english else kokoro.smoke)(data)
        return
    configure_environment(data, prepare=opt.prepare)
    if opt.prepare or opt.smoke or opt.smoke_preset:
        logging.basicConfig(level=logging.INFO)
        smoke(opt.device, clone=(opt.prepare or opt.smoke))
    else:
        logging.basicConfig(filename=str(data / "loi-vieneu.log"), encoding="utf-8", level=logging.WARNING)
        run(data, lambda: load_backend(opt.device))