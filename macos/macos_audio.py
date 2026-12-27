"""Small compatibility adapter for the shared Studio UI, using native macOS audio."""
import atexit
import subprocess
import threading
from pathlib import Path
SND_FILENAME=1
SND_ASYNC=2
SND_NODEFAULT=4
_lock=threading.RLock()
_process=None
def PlaySound(path, flags=0):
    global _process
    with _lock:
        if _process is not None:
            if _process.poll() is None:
                _process.terminate()
                try:_process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    _process.kill();_process.wait(timeout=2)
            _process=None
        if path is None:return
        p=Path(path).resolve()
        if not p.is_file():raise RuntimeError("WAV không tồn tại")
        try:_process=subprocess.Popen(["/usr/bin/afplay",str(p)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except OSError as exc:raise RuntimeError("Không mở được trình phát macOS") from exc
def open_path(path):
    p=Path(path).resolve()
    if p.exists():subprocess.Popen(["/usr/bin/open",str(p)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
atexit.register(lambda:PlaySound(None))
