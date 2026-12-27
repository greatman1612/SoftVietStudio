"""Exercise the real Mac-adapted Tk GUI with mock speech, same tests as Windows."""
from pathlib import Path
import sys,os
repo=Path(__file__).resolve().parents[1]
app=Path(os.environ["SV_MAC_APP"]).resolve()
src=(repo/"tests/test_gui_25.py").read_text(encoding="utf-8-sig")
src=src.replace('str(Path(__file__).resolve().parent.parent/"payload"/"app")','str(app)')
src=src.replace('patch("winsound.PlaySound")','patch("macos_audio.PlaySound")')

exec(compile(src,"test_gui_25_macos.py","exec"),globals())
