"""Exercise the real Mac-adapted Tk GUI with mock speech, same tests as Windows."""
from pathlib import Path
import sys,os
repo=Path(__file__).resolve().parents[1]
app=Path(os.environ["SV_MAC_APP"]).resolve()
target=sys.argv.pop(1) if len(sys.argv)>1 and sys.argv[1] in {"test_gui_25.py","test_long_text_gui.py","test_long_text.py"} else "test_gui_25.py"
src=(repo/"tests"/target).read_text(encoding="utf-8-sig")
src=src.replace('str(Path(__file__).resolve().parent.parent/"payload"/"app")','str(app)')
src=src.replace('str(Path(__file__).resolve().parents[1]/"payload"/"app")','str(app)')
src=src.replace('"winsound.PlaySound"','"macos_audio.PlaySound"')

exec(compile(src,target+"_macos","exec"),globals())
