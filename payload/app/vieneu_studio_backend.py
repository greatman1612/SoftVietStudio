"""Portable local backend for Soft Việt Digital's independent VieNeu Studio UI.

Installing packages/model weights requires internet. The UI itself never uses
the cloud backend and always runs with Hugging Face/Transformers offline.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import gc
import hashlib
from functools import partial
from importlib.metadata import version as package_version
from unittest.mock import patch
import json
import logging
import os
import sys
import tempfile
import wave

LOG = logging.getLogger("softviet-vieneu")
DEVICE_MODES = ("auto", "cpu", "gpu")
MODEL_LOCK = Path(__file__).with_name("vieneu-model-lock.json")


def _digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def _verify_model_file(path: Path, root: Path, info: dict) -> None:
    """Only trust bytes within the selected model repo's Hugging Face cache."""
    if not path.is_file():
        raise RuntimeError(f"Thiếu tệp model đã ghim: {path.name}. Hãy chạy lại trình cài đặt ở đúng chế độ CPU/GPU.")
    try:
        cache = root.parent.resolve(strict=True)
        resolved = path.resolve(strict=True)
        # Some previous Windows Hub installs use a shared hub/blobs store.
        # Accept that narrow location as well as normal models--repo/blobs;
        # neither root may resolve outside the designated Hub cache.
        allowed = (root.resolve(strict=True), (cache / "blobs").resolve())
        if not any(base.is_relative_to(cache) and resolved.is_relative_to(base) for base in allowed):
            raise ValueError("artifact outside Hub cache")
    except (OSError, ValueError) as ex:
        raise RuntimeError(f"Tệp model có đường dẫn không an toàn: {path.name}") from ex
    if path.stat().st_size != info["size"] or _digest(path) != info["sha256"]:
        raise RuntimeError(f"Tệp model không khớp SHA-256 bản phát hành: {path.name}. Không sử dụng tệp này; cần sửa bộ nhớ đệm model.")


def _pinned_paths(device: str, *, prepare: bool) -> dict[str, Path]:
    """Resolve only exact immutable snapshot revisions; never trust refs/main.

    Installation downloads an explicit allowlist of files from the official Hub.
    Runtime reads the pinned paths directly and performs no model-download call.
    The existing Hub cache and previously used model snapshots are preserved.
    """
    if device not in ("cpu", "gpu"):
        raise ValueError("Invalid model device")
    manifest = json.loads(MODEL_LOCK.read_text("utf-8"))
    if manifest.get("schema") != 1 or package_version("vieneu") != manifest["sdk_version"]:
        raise RuntimeError("Phiên bản VieNeu SDK không khớp bản phát hành đã ghim.")
    cache = Path(os.environ["HF_HUB_CACHE"]).resolve()
    paths = {}
    keys = ("vieneu", "moss_gpu" if device == "gpu" else "moss_cpu")
    for key in keys:
        repo = manifest["repositories"][key]
        root = cache / ("models--" + repo["repo"].replace("/", "--"))
        revision = repo["revision"]
        snapshot = root / "snapshots" / revision
        for name, info in repo["files"].items():
            if info["backend"] not in ("common", device):
                continue
            file_path = snapshot / name
            if prepare and not file_path.is_file():
                from huggingface_hub import hf_hub_download
                downloaded = Path(hf_hub_download(
                    repo_id=repo["repo"], filename=name, revision=revision,
                    repo_type="model", cache_dir=str(cache), token=False,
                    local_files_only=False,
                ))
                if downloaded.resolve(strict=True) != file_path.resolve(strict=True):
                    raise RuntimeError(f"Đường dẫn tệp model không khớp revision: {name}")
            _verify_model_file(file_path, root, info)
        # The pinned release has no model-repo voice override; the 25 official
        # presets live inside the hashed VieNeu wheel. Do not load an unpinned
        # override added to the local snapshot. The GPU codec executes model
        # code, so reject extra Python files not covered by its artifact lock.
        if key == "vieneu" and (snapshot / "voices_v3_turbo.json").exists() and "voices_v3_turbo.json" not in repo["files"]:
            raise RuntimeError("Snapshot chứa thư viện giọng chưa được ghim; không sử dụng bản model này.")
        if key == "moss_gpu":
            extras = [p.name for p in snapshot.glob("*.py") if p.name not in repo["files"]]
            if extras:
                raise RuntimeError("Snapshot MOSS chứa mã Python không có trong bản phát hành đã ghim.")
        paths[key] = snapshot
        LOG.info("Verified pinned model %s @ %s", repo["repo"], revision)
    return paths


def _construct_cpu(Vieneu, paths: dict[str, Path]):
    # VieNeu 3.8.7's public wrapper accepts onnx_dir but does not forward
    # codec_dir, even though the engine supports it. Scope the shim to this
    # constructor only; avoid defaulting to the codec repo's mutable main.
    from vieneu._v3_turbo_engine import onnx_runtime_lite
    constructor = onnx_runtime_lite.OnnxV3LiteEngine
    pinned_constructor = partial(constructor, codec_dir=str(paths["moss_cpu"]))
    with patch.object(onnx_runtime_lite, "OnnxV3LiteEngine", pinned_constructor):
        return Vieneu(mode="v3turbo", device="cpu", backend="onnx", precision="fp32",
                      backbone_repo=str(paths["vieneu"]), onnx_dir=str(paths["vieneu"] / "onnx_update"))


def _construct_gpu(Vieneu, paths: dict[str, Path]):
    # MOSS's official code is required by its model; only the precise checked
    # local snapshot's Python source can be trusted. Never enable broad trust
    # for arbitrary paths or mutable remote repository content.
    from vieneu._v3_turbo_engine import inference_v3_turbo
    trusted_path = str(paths["moss_gpu"])
    with patch.object(inference_v3_turbo, "moss_trust_remote_code", lambda path: str(path) == trusted_path):
        return Vieneu(mode="v3turbo", device="cuda", backend="pytorch", max_batch_size=4,
                      backbone_repo=str(paths["vieneu"]), model_subfolder="update",
                      moss_tokenizer=trusted_path)



def configure_environment(data: Path, *, prepare: bool) -> None:
    data.mkdir(parents=True, exist_ok=True)
    cache = Path(os.environ.get("VIENEU_CACHE_DIR", str(data / "model-cache"))).resolve()
    # Do not inherit an unrelated Hugging Face home, implicit saved login, or token.
    os.environ["HF_HOME"] = str(cache)
    os.environ["HF_ENDPOINT"] = "https://huggingface.co"
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    os.environ["HF_MODULES_CACHE"] = str(data / "hf-modules-pinned-v1")
    os.environ.pop("VIENEU_TRUST_REMOTE_CODE", None)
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


def load_backend(device: str, *, prepare: bool = False):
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
            engine = _construct_gpu(Vieneu, _pinned_paths("gpu", prepare=prepare))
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
        engine = _construct_cpu(Vieneu, _pinned_paths("cpu", prepare=prepare))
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


def smoke(device: str, *, clone: bool, prepare: bool = False):
    """Test actual synthesis; install also warms local clone artifacts.

    The test reference is freshly synthesized from an official bundled preset,
    not any user's voice or pre-existing WAV. All temporary audio is removed.
    """
    import numpy as np

    engine, torch, presets = load_backend(device, prepare=prepare)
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
    args.add_argument("--kokoro-data-dir", type=Path, help="Thư mục dữ liệu Kokoro riêng khi thử/cài đặt")
    opt = args.parse_args()
    if opt.kokoro_data_dir is not None:
        if not opt.kokoro_data_dir.is_absolute():
            args.error("--kokoro-data-dir must be an absolute path")
        os.environ["KOKORO_DATA_DIR"] = str(opt.kokoro_data_dir.resolve())
    data = opt.data_dir.resolve()
    if opt.prepare_english or opt.smoke_english:
        import kokoro_engine as kokoro
        (kokoro.prepare if opt.prepare_english else kokoro.smoke)(data)
        return
    configure_environment(data, prepare=opt.prepare)
    if opt.prepare or opt.smoke or opt.smoke_preset:
        logging.basicConfig(level=logging.INFO)
        smoke(opt.device, clone=(opt.prepare or opt.smoke), prepare=opt.prepare)
    else:
        logging.basicConfig(filename=str(data / "loi-vieneu.log"), encoding="utf-8", level=logging.WARNING)
        run(data, lambda: load_backend(opt.device))