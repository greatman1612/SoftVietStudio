"""Exercise the real Mac-adapted Tk GUI with mock speech, same tests as Windows."""
from pathlib import Path
import sys,os,types
repo=Path(__file__).resolve().parents[1]
app=Path(os.environ["SV_MAC_APP"]).resolve()
target=sys.argv.pop(1) if len(sys.argv)>1 and sys.argv[1] in {"test_gui_25.py","test_long_text_gui.py","test_long_text.py","test_storage.py","test_long_file.py","test_updates.py"} else "test_gui_25.py"
def adapted(name):
    src=(repo/"tests"/name).read_text(encoding="utf-8-sig")
    src=src.replace('str(Path(__file__).resolve().parent.parent/"payload"/"app")','str(app)')
    src=src.replace('str(Path(__file__).resolve().parents[1]/"payload"/"app")','str(app)')
    src=src.replace('"winsound.PlaySound"','"macos_audio.PlaySound"')

    return src

if target=="test_storage.py":
    fixture=types.ModuleType("test_gui_25")
    fixture.__file__=str(repo/"tests"/"test_gui_25.py")
    fixture.app=app
    sys.modules[fixture.__name__]=fixture
    exec(compile(adapted("test_gui_25.py"),fixture.__file__,"exec"),fixture.__dict__)
exec(compile(adapted(target),target+"_macos","exec"),globals())
