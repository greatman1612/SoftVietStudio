"""Deterministic, explicit installer payload for Soft Việt Studio 2.6.3."""
from pathlib import Path
import zipfile, hashlib, json, sys, os, uuid

root = Path(__file__).resolve().parent.parent
source = root / "payload" / "app"
VERSION = "2.6.3"
FIXED_DATE = (2026, 12, 27, 0, 0, 0)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def windows_release():
    """Build the public Windows ZIP from explicit, already-built files."""
    dist = root / "dist"
    exe_name = f"SoftViet-Studio-Setup-{VERSION}.exe"
    zip_name = f"SoftViet-Studio-{VERSION}.zip"
    exact_files = {
        exe_name: dist / exe_name,
        "HUONG-DAN-CAI-DAT.md": root / "HUONG-DAN.md",
        "LICENSE": root / "LICENSE",
    }
    payload = {}
    for name, path in exact_files.items():
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise RuntimeError(f"Missing or unsafe release input: {name}")
        payload[name] = path.read_bytes()
    if not payload[exe_name].startswith(b"MZ"):
        raise RuntimeError("Windows installer is not an executable")
    exe_hash = digest(payload[exe_name])
    payload["SHA256SUMS-EXE.txt"] = (f"{exe_hash}  {exe_name}\n").encode("ascii")
    temp = dist / ("." + zip_name + "." + uuid.uuid4().hex + ".tmp")
    final = dist / zip_name
    try:
        with zipfile.ZipFile(temp, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name, blob in payload.items():
                info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, blob)
        with zipfile.ZipFile(temp, "r") as z:
            if z.testzip() is not None or z.namelist() != list(payload):
                raise RuntimeError("Invalid Windows release ZIP")
            for name, blob in payload.items():
                if z.read(name) != blob:
                    raise RuntimeError(f"ZIP byte verification failed: {name}")
        os.replace(temp, final)
    finally:
        temp.unlink(missing_ok=True)
    zip_hash = digest(final.read_bytes())
    sums = dist / f"SHA256SUMS-Windows-{VERSION}.txt"
    sums.write_text(f"{exe_hash}  {exe_name}\n{zip_hash}  {zip_name}\n", encoding="ascii", newline="\n")
    print("Packaged Windows release:", exe_name, zip_name)
    print("SHA-256", exe_hash, exe_name)
    print("SHA-256", zip_hash, zip_name)


if sys.argv[1:] == ["--windows-release"]:
    windows_release()
    raise SystemExit(0)
if len(sys.argv) != 1:
    raise SystemExit("Usage: build-payload.py [--windows-release]")

files = [
    "HUONG-DAN.txt",
    "vieneu_studio.py",
    "vieneu_studio_core.py",
    "vieneu_long_file.py",
    "vieneu_update.py",
    "vieneu_voice_library.py",
    "vieneu_studio_backend.py",
    "kokoro_engine.py",
    "vieneu_studio_ui_common.py",
    "vieneu_studio_ui_layout.py",
    "vieneu_studio_ui_catalog.py",
    "vieneu_studio_ui_history.py",
    "vieneu_studio_ui_synthesis.py",
    "requirements-cpu.lock.txt",
    "requirements-gpu.lock.txt",
    "vieneu-model-lock.json",
    "licenses/SoftViet-COPYRIGHT.txt",
    "licenses/Kokoro-LICENSE.txt",
    "licenses/Kokoro-NOTICE.txt",
    "licenses/Sherpa-ONNX-LICENSE.txt",
    "licenses/VieNeu-LICENSE.txt",
    "licenses/VieNeu-NOTICE.txt",
    "studio-assets/softviet-logo.png",
    "studio-assets/donate-qr.jpg",
    "studio-assets/softviet.ico",
]
# Keep the runtime extract allowlist and generated manifest identical.
import re
setup=(root/"installer"/"Setup.cs").read_text(encoding="utf-8-sig")
declaration=re.search(r"string\[\] Files=\{([^}]+)\};", setup)
assert declaration, "Missing Windows extractor allowlist"
allowed=re.findall(r'"([^"]+)"', declaration.group(1))
assert len(allowed)==len(set(allowed)) and set(allowed)==set(files), "Windows extractor allowlist and payload differ"
manifest = []
with zipfile.ZipFile(root / "installer" / "payload.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name in files:
        p = source / name
        assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(source.resolve())
        assert 0 < p.stat().st_size < 1024 * 1024, p
        blob = p.read_bytes()
        info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, blob)
        manifest.append({"path": name, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()})
(root / "installer" / "payload-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8", newline="\n")
print("Packaged", len(files), "whitelisted app files.")
