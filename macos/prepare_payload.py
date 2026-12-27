"""macOS adaptation; original Windows payload files are never modified."""
from pathlib import Path
import hashlib, json, shutil, sys

root=Path(__file__).resolve().parents[1]; dest=Path(sys.argv[1]).resolve()
dest.mkdir(parents=True,exist_ok=True)
manifest=json.loads((root/'installer/payload-manifest.json').read_text(encoding='utf-8-sig'))
for e in manifest:
    src=root/'payload/app'/e['path']
    data=src.read_bytes()
    assert hashlib.sha256(data).hexdigest()==e['sha256'],e['path']
    if e['path'].startswith('requirements-'):continue
    target=dest/e['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
def patch(name,pairs):
    p=dest/name;s=p.read_text(encoding='utf8')
    for old,new in pairs:
        assert old in s,(name,old)
        s=s.replace(old,new)
    p.write_text(s,encoding='utf8')
for file in ("vieneu_studio_ui_history.py","vieneu_studio_ui_synthesis.py"):
    patch(file,[("import winsound","import macos_audio as winsound")])
patch("vieneu_studio_ui_history.py",[("os.startfile(str(path))","winsound.open_path(path)"),("bộ phát WAV của Windows","bộ phát WAV của macOS")])
patch("vieneu_studio_ui_layout.py",[("import os\n","import os\nimport macos_audio\n"),("os.startfile(str(self.history.wav))","macos_audio.open_path(self.history.wav)"),("Segoe UI","Helvetica Neue")])
patch("vieneu_studio_ui_layout.py",[('r.bind("<Control-Return>", lambda _event: self.render())','r.bind("<Control-Return>", lambda _event: self.render())\n        r.bind("<Command-Return>", lambda _event: self.render())')])
patch("vieneu_studio.py",[("offline Windows desktop workspace","offline macOS desktop workspace")])
patch("kokoro_engine.py",[("import argparse\n","import argparse\nimport platform\n"),('if sys.version_info[:2] != (3,13) or sys.platform != "win32" or sys.maxsize <= 2**32:\n            raise RuntimeError("Kokoro runtime requires Windows x64 Python 3.13")\n        wheels = [download(source / n,u,h,s) for n,u,h,s in WHEELS]','if sys.version_info[:2] != (3,13) or sys.platform != "darwin" or platform.machine() not in ("arm64","x86_64"):\n            raise RuntimeError("Kokoro requires native macOS Python 3.13")\n        spec=json.loads(Path(__file__).with_name("kokoro-wheels-macos.json").read_text(encoding="utf8"))[platform.machine()]\n        wheels = [download(source / n,u,h,s) for n,u,h,s in spec]'),('[n for n,*_ in WHEELS]','[n for n,*_ in spec]')])
# No Windows binary runtime, Windows dependency locks, or user data in Mac bundles.
for f in ("requirements-macos-arm64.lock.txt","requirements-macos-x86_64.lock.txt","kokoro-wheels-macos.json","macos_audio.py"):
    shutil.copyfile(root/'macos'/f,dest/f)
print("Mac payload files",sum(p.is_file() for p in dest.rglob("*")))
