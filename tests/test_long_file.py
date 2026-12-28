
import sys,tempfile,unittest,wave
from pathlib import Path
from unittest.mock import patch
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"payload/app"))
from vieneu_long_file import read_text_file,render_file_job,MAX_FILE_CHARS
from vieneu_studio_core import RenderCancelled,History,render_audio,speech_chunks
class FileJobs(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name);self.calls=[]
    def writer(self,text,p):
        self.calls.append(text)
        sf.write(p,np.full(480,dtype=np.int16,fill_value=300),48000,subtype="PCM_16")
    def job(self,text,name="out.flac",**kw):
        return render_file_job(self.folder,self.folder/name,text=text,rate=48000,speed=1,
                               settings={"voice":"qa"},write_chunk=self.writer,**kw)
    def test_encoding_and_2m_chars(self):
        p=self.folder/"source.txt"
        text="Đây là một câu có dấu. "*85000
        p.write_text(text,encoding="utf-8-sig")
        self.assertEqual(read_text_file(p),text)
        chunks=speech_chunks(text,max_chars=MAX_FILE_CHARS)
        self.assertGreater(len(chunks),1000)
        self.assertTrue(all(len(c.text)<=1800 for c in chunks))
        self.assertEqual(" ".join(c.text for c in chunks)," ".join(text.split()))
        p.write_text("a"*(MAX_FILE_CHARS+1),encoding="utf8")
        with self.assertRaises(ValueError):read_text_file(p)
        p.write_text("Tiếng Việt",encoding="utf-16")
        self.assertEqual(read_text_file(p),"Tiếng Việt")
        p.write_bytes(b"\xff\x00")
        with self.assertRaises(ValueError):read_text_file(p)
    def test_resume_and_single_flac(self):
        text="a"*9000
        with self.assertRaises(RenderCancelled):
            self.job(text,cancel=lambda:len(self.calls)>=2)
        self.assertFalse((self.folder/"out.flac").exists())
        self.assertEqual(len(self.calls),2)
        progress=[]
        secs=self.job(text,progress=lambda n,t:progress.append((n,t)))
        self.assertEqual(len(self.calls),5)
        self.assertEqual("".join(self.calls),text)
        self.assertEqual(progress[-1],(5,5))
        with sf.SoundFile(str(self.folder/"out.flac")) as f:
            self.assertEqual(f.format,"FLAC")
            self.assertAlmostEqual(len(f)/f.samplerate,secs)
        self.assertEqual(list(self.folder.rglob("*.wav")),[])
    def test_wav_and_no_history_fragments(self):
        self.job("abc "*2000,"out.wav")
        with wave.open(str(self.folder/"out.wav")) as f:self.assertGreater(f.getnframes(),0)
        self.assertEqual(len(list(self.folder.rglob("*.wav"))),1)
    def test_error_and_changed_settings(self):
        text="x"*5400
        with self.assertRaises(RenderCancelled):self.job(text,cancel=lambda:len(self.calls)>=1)
        self.calls.clear()
        render_file_job(self.folder,self.folder/"other.flac",text=text,rate=48000,speed=1,
          settings={"voice":"different"},write_chunk=self.writer)
        self.assertEqual(len(self.calls),3)
    def test_file_mode_history_only_one_audio(self):
        h=History(self.folder);h.configure_storage(self.folder/"out","full")
        class Engine:
            def infer(self,text,**opts):return np.full(480,.04,dtype=np.float32)
            def save(self,audio,path):sf.write(path,audio,48000,subtype="PCM_16")
        row,_=render_audio(Engine(),None,h,text="x"*120000,key="qa",label="QA",file_mode=True,audio_format="flac")
        self.assertEqual(len(h.list()),1)
        self.assertEqual(len(list(h.wav.glob("*.flac"))),1)
        self.assertFalse(list(h.wav.glob("*.txt")))
        self.assertFalse(list(h.wav.glob("*.json")))
        self.assertTrue(h.path(row["filename"]).is_file())
if __name__=="__main__":unittest.main()

