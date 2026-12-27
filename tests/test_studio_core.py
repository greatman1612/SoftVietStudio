"""Offline regression tests. Mock inference; real GPU smoke test is separate."""
from pathlib import Path
import tempfile,sys,sqlite3,json,shutil,wave,unittest
from datetime import datetime
from contextlib import closing
from types import SimpleNamespace
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "payload/app"))
from vieneu_studio_core import (History,read_voices,filter_voices,fold,reference_info,render_audio,
                                render_preview,DEFAULT_QUALITY,QUALITY_OPTIONS,PREVIEW_TEXT)
from vieneu_voice_library import VoiceLibrary,STYLES

ROOT=Path(__file__).resolve().parent
PRESETS=json.loads((ROOT/'fixtures/preset_metadata_v3turbo.json').read_text(encoding='utf8'))

class FakeEngine:
    def __init__(self):
        self.calls=[]
    def get_preset_voice(self,key):return PRESETS[key]
    def infer(self,text,**opts):
        self.calls.append((text,opts))
        return np.full(48000,.08,dtype=np.float32)
    def save(self,audio,path):sf.write(path,audio,48000,subtype="PCM_16",format="WAV")
class FakeTorch:
    cuda=SimpleNamespace(synchronize=lambda:None)

class Basics(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="vieneu-test-")
        self.root=Path(self.tmp.name)
        self.ref=self.root/"test.wav"
        sf.write(self.ref,np.full(4*16000,.05,dtype=np.float32),16000)
        self.engine=FakeEngine()
    def tearDown(self):self.tmp.cleanup()
    def new(self,name="Giọng kiểm thử",**kw):
        opts=dict(consent=True,gender="Nam",region="Miền Trung",style="Kể chuyện",featured=True,notes="Podcast",transcript="Kiểm thử")
        opts.update(kw)
        return VoiceLibrary(self.root).add(self.ref,name=name,**opts)
    def test_voices(self):
        v=read_voices(self.engine,[(k,k) for k in PRESETS])
        self.assertEqual(len(v),25)
        self.assertEqual(sum(x.featured for x in v),10)
        self.assertEqual(set(x.style for x in v),set(STYLES[:3]))
        self.assertEqual(len(filter_voices(v,search="minh quan")),1)
        self.assertEqual(filter_voices(v,search="hai dang")[0].style,"Tự nhiên")
        self.assertTrue(all(x.gender and x.region and x.style for x in v))
        self.assertTrue(all(x.style=="Kể chuyện" for x in filter_voices(v,style="Kể chuyện")))
    def test_save_reopen(self):
        r=self.new()
        self.assertEqual(r["style"],"Kể chuyện")
        l=VoiceLibrary(self.root)
        self.assertIn("test.wav",str(self.ref))
        self.assertTrue(l.path(r["filename"]).exists())
        self.assertEqual(len(l.list()),1)
        self.assertEqual(l.source(r,verify=True).read_bytes(),self.ref.read_bytes())
        self.ref.unlink()
        self.assertTrue(l.source(l.get(r["id"]),verify=True).is_file())
        self.assertEqual(l.get(r["id"])["name"],"Giọng kiểm thử")
    def test_consent(self):
        with self.assertRaises(ValueError):self.new(consent=False)
        self.assertFalse(VoiceLibrary(self.root).list())
    def test_duplicates(self):
        self.new()
        with self.assertRaises(ValueError):self.new(name="Giong kiem thu")
        with self.assertRaises(ValueError):self.new(name="Tên khác")
        l=VoiceLibrary(self.root)
        self.assertEqual(len(l.list()),1)
        self.assertEqual(len(list(l.samples.iterdir())),1)
    def test_archive_and_edit(self):
        r=self.new()
        l=VoiceLibrary(self.root)
        l.edit(r["id"],name="Tên mới",style="Podcast")
        self.assertEqual(l.get(r["id"])["style"],"Podcast")
        l.archive(r["id"])
        self.assertEqual(l.list(),[])
        self.assertEqual(len(l.list(True)),1)
        with self.assertRaises(ValueError):l.source(l.get(r["id"]))
        l.archive(r["id"],False)
        self.assertTrue(l.source(l.get(r["id"])).is_file())
    def test_path_and_tamper(self):
        r=self.new()
        l=VoiceLibrary(self.root)
        self.assertIsNone(l.path("../test.wav"))
        with l.source(r).open("ab") as f:f.write(b"x")
        with self.assertRaises(ValueError):l.source(r,verify=True)
    def test_reference_validation(self):
        self.assertAlmostEqual(reference_info(self.ref),4)
        bad=self.root/"short.wav"
        sf.write(bad,np.full(16000,.05,dtype=np.float32),16000)
        with self.assertRaises(ValueError):reference_info(bad)
        silent=self.root/"silent.wav"
        sf.write(silent,np.zeros(64000),16000)
        with self.assertRaises(ValueError):reference_info(silent)
    def test_history_migration(self):
        db=self.root/"studio-history.sqlite3"
        with closing(sqlite3.connect(db)) as con,con:
            con.execute("""CREATE TABLE renders(filename TEXT PRIMARY KEY,created TEXT NOT NULL,mode TEXT NOT NULL,
                voice_key TEXT,voice_label TEXT NOT NULL,seconds REAL NOT NULL,reference_path TEXT,denoise INTEGER NOT NULL DEFAULT 1)""")
            con.execute("INSERT INTO renders VALUES('legacy.wav','2026-12-19T12:00:00','preset','Hải Đăng','Hải Đăng',2,NULL,1)")
        # Simulate 2.4 settings table too: previous release had quality only.
        with closing(sqlite3.connect(db)) as con,con:
            con.execute("CREATE TABLE render_settings(filename TEXT PRIMARY KEY,quality TEXT NOT NULL)")
            con.execute("INSERT INTO render_settings VALUES(?,?)",("legacy.wav",DEFAULT_QUALITY))
        h=History(self.root)
        self.assertEqual(h.last()["speed"],1.0)
        self.assertEqual(h.last()["quality"],DEFAULT_QUALITY)
        self.assertEqual(h.last()["voice_key"],"Hải Đăng")
        # Old Studio can still insert with the original 8-value statement while V2 is installed.
        with closing(sqlite3.connect(db)) as con,con:
            self.assertEqual(len(list(con.execute("PRAGMA table_info(renders)"))),8)
            con.execute("INSERT INTO renders VALUES('old-ui.wav','2026-12-20T12:00:00','preset','Hải Đăng','Hải Đăng',2,NULL,1)")
        self.assertEqual(h.last()["filename"],"old-ui.wav")
        self.assertEqual(h.last()["speed"],1.0)
        self.assertEqual(h.last()["quality"],DEFAULT_QUALITY)
    def test_render_saved(self):
        r=self.new()
        l=VoiceLibrary(self.root)
        h=History(self.root)
        quality=list(QUALITY_OPTIONS)[1]
        row,_=render_audio(self.engine,FakeTorch,h,text="Xin chào",sample=l.source(r),label=r["name"],
                           library_key="clone:"+r["id"],quality=quality)
        opts=self.engine.calls[-1][1]
        self.assertEqual(opts["temperature"],0.65)
        self.assertFalse("style" in opts)
        self.assertEqual(h.last()["mode"],"library")
        self.assertEqual(h.last()["voice_key"],"clone:"+r["id"])
        with closing(sqlite3.connect(h.db)) as con:
            self.assertEqual(con.execute("SELECT mode FROM renders").fetchone()[0],"clone")
        self.assertEqual(h.last()["quality"],quality)
        self.assertTrue(h.path(row["filename"]).is_file())
        with wave.open(str(h.path(row["filename"])),"rb") as w:self.assertEqual(w.getframerate(),48000)
    def test_preview_cache(self):
        path=render_preview(self.engine,FakeTorch,self.root,key="Hải Đăng")
        self.assertEqual(self.engine.calls[0][0],PREVIEW_TEXT)
        self.assertTrue(path.is_file())
        self.assertEqual(path,render_preview(self.engine,FakeTorch,self.root,key="Hải Đăng"))
        self.assertEqual(len(self.engine.calls),1)
        self.assertNotEqual(path,render_preview(self.engine,FakeTorch,self.root,key="Hải Đăng",quality=list(QUALITY_OPTIONS)[2]))


if __name__=="__main__":unittest.main(verbosity=2)
