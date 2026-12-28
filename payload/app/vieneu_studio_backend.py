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
import re
import shutil
import stat
import uuid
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


def _unsafe(path: Path, cause=None):
    error = RuntimeError(f"Tệp model có đường dẫn không an toàn: {path.name}")
    if cause is not None:
        raise error from cause
    raise error


def _reparse(info) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def _check_dirs(cache: Path, path: Path) -> None:
    """Reject directory links/junctions and non-directories, even on missing paths."""
    try:
        if not path.is_relative_to(cache):
            raise ValueError("outside cache")
        if cache.resolve(strict=False) != cache:
            raise ValueError("cache traverses a link")
        for current in (cache, *(cache.joinpath(*path.relative_to(cache).parts[:i])
                                  for i in range(1, len(path.relative_to(cache).parts) + 1))):
            try:
                info = current.lstat()
            except FileNotFoundError:
                # All deeper components are necessarily missing too.
                break
            if _reparse(info) or not stat.S_ISDIR(info.st_mode):
                raise ValueError("directory link or non-directory")
    except (OSError, RuntimeError, ValueError) as ex:
        _unsafe(path, ex)


def _artifact_location(path: Path, root: Path) -> Path | None:
    """Return a safe regular file, or None if missing. Only leaf Hub blob links permitted.

    Blob links may resolve within the repo's blobs store or the historical
    shared hub/blobs store. Neither their directories nor the blob itself
    may be an indirect link/reparse point. Regular paths are not dereferenced.
    """
    root = root.absolute()
    path = path.absolute()
    if root != Path(os.path.abspath(root)) or path != Path(os.path.abspath(path)):
        _unsafe(path)
    cache = root.parent
    shared = cache / "blobs"
    repo_blobs = root / "blobs"
    if not (path.is_relative_to(root) or path.is_relative_to(shared)):
        _unsafe(path)
    _check_dirs(cache, root)
    _check_dirs(cache, path.parent)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as ex:
        _unsafe(path, ex)
    if _reparse(info):
        # Hugging Face uses leaf symlinks to content-addressed blob files.
        # Other reparse tags, junctions, and arbitrary symlink destinations
        # are never accepted, even if the bytes happen to match.
        if not path.is_relative_to(root) or not path.is_symlink():
            _unsafe(path)
        try:
            raw_link = os.readlink(path)
            # Windows readlink may return an extended-length namespace. Normalize
            # only canonical drive/UNC paths, never arbitrary device namespaces.
            if os.name == "nt":
                if raw_link.startswith("\\\\?\\UNC\\"):
                    raw_link = "\\\\" + raw_link[8:]
                elif raw_link.startswith("\\\\?\\"):
                    if not re.match(r"^[A-Za-z]:\\", raw_link[4:]):
                        raise ValueError("unsupported link namespace")
                    raw_link = raw_link[4:]
            link = Path(raw_link)
            target = Path(os.path.abspath(path.parent / link))
            if not (target.is_relative_to(repo_blobs) or target.is_relative_to(shared)):
                raise ValueError("link outside blob stores")
            _check_dirs(cache, target.parent)
            try:
                target_info = target.lstat()
            except FileNotFoundError:
                return None
            if _reparse(target_info) or not stat.S_ISREG(target_info.st_mode):
                raise ValueError("blob link or non-regular file")
            if path.resolve(strict=True) != target:
                raise ValueError("unexpected resolved path")
            return target
        except (OSError, RuntimeError, ValueError) as ex:
            _unsafe(path, ex)
    if not stat.S_ISREG(info.st_mode):
        _unsafe(path)
    return path


def _artifact_state(path: Path, root: Path, info: dict) -> tuple[str, Path | None]:
    file = _artifact_location(path, root)
    if file is None:
        return "missing", None
    if file.stat().st_size != info["size"] or _digest(file) != info["sha256"]:
        return "corrupt", file
    return "valid", file


def _verify_model_file(path: Path, root: Path, info: dict) -> None:
    state, _ = _artifact_state(path, root, info)
    if state == "missing":
        raise RuntimeError(f"Thiếu tệp model đã ghim: {path.name}. Hãy chạy lại trình cài đặt ở đúng chế độ CPU/GPU.")
    if state == "corrupt":
        raise RuntimeError(f"Tệp model không khớp SHA-256 bản phát hành: {path.name}. Không sử dụng tệp này; chạy lại --prepare khi có Internet để sửa bộ nhớ đệm model.")


def _copy_exclusive(src: Path, dst: Path) -> None:
    # Never open an existing pathname for writing (including a symlink).
    owned = False
    try:
        with src.open("rb") as reader, dst.open("xb") as writer:
            owned = True
            shutil.copyfileobj(reader, writer, 8 * 1024 * 1024)
            writer.flush()
            os.fsync(writer.fileno())
    except Exception:
        if owned:
            dst.unlink(missing_ok=True)
        raise


def _quarantine(file: Path, snapshot_path: Path) -> Path:
    """Preserve bad bytes without modifying the shared blob or another snapshot."""
    quarantine = snapshot_path.with_name(f".{snapshot_path.name}.corrupt-{uuid.uuid4().hex}.bad")
    # Hardlink is space-efficient and does not modify the corrupt inode.
    # On filesystems that don't support hardlinks, use exclusive copy.
    try:
        os.link(file, quarantine)
    except FileExistsError:
        raise
    except OSError:
        _copy_exclusive(file, quarantine)
    return quarantine


def _repair_locked(cache: Path, root: Path, path: Path, repo: dict, name: str, info: dict) -> None:
    """Verify remote data in isolation, and atomically activate just this snapshot file.

    The original path survives any download/verification error. A corrupt blob
    link is repaired by replacing only the snapshot entry, never the shared blob.
    The fresh private Hub cache prevents force_download from overwriting a blob
    used by another revision or application. There is no download at runtime.
    """
    root_name, revision = _locked_repo_parts(repo, name)
    if (root != cache / root_name or path != root / "snapshots" / revision / name
            or repo.get("files", {}).get(name) != info):
        raise RuntimeError("Không được sửa tệp ngoài khóa phát hành.")
    state, _ = _artifact_state(path, root, info)
    if state == "valid":
        return
    _check_dirs(cache, cache)
    cache.mkdir(parents=True, exist_ok=True)
    _check_dirs(cache, cache)
    with tempfile.TemporaryDirectory(prefix=".svd-", dir=cache) as scratch:
        from huggingface_hub import hf_hub_download
        staging = Path(scratch).absolute()
        staging_root = staging / root.name
        expected = staging_root / "snapshots" / repo["revision"] / name
        downloaded = Path(hf_hub_download(
            repo_id=repo["repo"], filename=name, revision=repo["revision"],
            repo_type="model", cache_dir=str(staging), token=False,
            local_files_only=False, force_download=True,
        )).absolute()
        if downloaded != expected:
            raise RuntimeError(f"Đường dẫn tệp model không khớp revision: {name}")
        # Validate staged source independently; it cannot point into the active cache.
        _verify_model_file(expected, staging_root, info)
        source = _artifact_location(expected, staging_root)
        if source is None:  # raced with an external cache cleanup
            raise RuntimeError("Tệp model tạm đã biến mất trước khi sửa.")
        _check_dirs(cache, path.parent)
        path.parent.mkdir(parents=True, exist_ok=True)
        _check_dirs(cache, path.parent)
        candidate = path.with_name(f".sv-model-repair-{uuid.uuid4().hex}.tmp")
        owns_candidate = False
        try:
            # A unique name plus exclusive creation protects other artifacts.
            try:
                with source.open("rb") as reader, candidate.open("xb") as writer:
                    owns_candidate = True
                    shutil.copyfileobj(reader, writer, 8 * 1024 * 1024)
                    writer.flush()
                    os.fsync(writer.fileno())
            except FileExistsError:
                raise
            _verify_model_file(candidate, root, info)
            # Recheck the target after download; another legitimate repair may
            # already have installed valid bytes while we were downloading.
            current, current_file = _artifact_state(path, root, info)
            if current == "valid":
                return
            if current == "corrupt":
                backup = _quarantine(current_file, path)
                LOG.warning("Corrupt pinned model %s preserved as %s", path.name, backup.name)
            _check_dirs(cache, path.parent)
            os.replace(candidate, path)  # same directory; no interval without original
            owns_candidate = False
            _verify_model_file(path, root, info)
            LOG.info("Repaired pinned model artifact %s @ %s", name, repo["revision"])
        finally:
            if owns_candidate:
                candidate.unlink(missing_ok=True)


def _locked_repo_parts(repo: dict, name: str) -> tuple[str, str]:
    repo_id, revision = repo["repo"], repo["revision"]
    # The release lock is shipped with the app. Validate path-like fields too,
    # so malformed entries cannot cause a write outside the intended repo.
    if (not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_id)
            or any(part in (".", "..") for part in repo_id.split("/"))
            or not re.fullmatch(r"[a-f0-9]{40}", revision)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", name)
            or any(part in (".", "..") or part.endswith(".")
                   or re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part)
                   for part in name.split("/"))):
        raise RuntimeError("Định danh tệp/revision trong khóa phát hành không hợp lệ.")
    return "models--" + repo_id.replace("/", "--"), revision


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
    cache = Path(os.environ["HF_HUB_CACHE"]).absolute()
    _check_dirs(cache, cache)
    paths = {}
    keys = ("vieneu", "moss_gpu" if device == "gpu" else "moss_cpu")
    for key in keys:
        repo = manifest["repositories"][key]
        snapshot = None
        for name, info in repo["files"].items():
            if info["backend"] not in ("common", device):
                continue
            root_name, revision = _locked_repo_parts(repo, name)
            root = cache / root_name
            snapshot = root / "snapshots" / revision
            file_path = snapshot / name
            if prepare:
                _repair_locked(cache, root, file_path, repo, name, info)
            _verify_model_file(file_path, root, info)
        if snapshot is None:
            raise RuntimeError("Khóa model thiếu tệp cho chế độ đã chọn.")
        # The pinned release has no model-repo voice override; the 25 official
        # presets live inside the hashed VieNeu wheel. Do not load an unpinned
        # override added to the local snapshot. The GPU codec executes model
        # code, so reject extra Python files not covered by its artifact lock.
        if key == "vieneu" and ((snapshot / "voices_v3_turbo.json").exists() or (snapshot / "voices_v3_turbo.json").is_symlink()) and "voices_v3_turbo.json" not in repo["files"]:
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
    args = argparse.ArgumentParser(description="Soft Việt Digital – Soft Việt Studio 2.6.2")
    args.add_argument("--device", choices=DEVICE_MODES, default=os.environ.get("VIENEU_DEVICE", "auto"))
    group = args.add_mutually_exclusive_group()
    group.add_argument("--prepare", action="store_true", help="Tải hoặc sửa model đã ghim và kiểm tra tạo/clone giọng (cần Internet)")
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