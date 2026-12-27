"""Long-script jobs: offline synthetic fixtures; no private voices or GPU."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import sys
import tempfile
import threading
import wave
import numpy as np
import soundfile as sf

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"payload"/"app"))
import vieneu_studio_core as c
import kokoro_engine as k

RATE=48000

def write_pcm(path,rate=RATE,frames=4800,channels=1,amplitude=1000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(channels);w.setsampwidth(2);w.setframerate(rate)
        w.writeframes(np.full(frames*channels,amplitude,dtype="<i2").tobytes())

class Engine:
    def __init__(self, fail_at=None):
        self.calls=[];self.fail_at=fail_at
    def infer(self,text,**opts):
        self.calls.append((text,opts))
        if self.fail_at==len(self.calls):raise RuntimeError("simulated inference failure")
        return (.08*np.sin(2*np.pi*220*np.arange(4800)/RATE)).astype(np.float32)
    def save(self,audio,path):
        sf.write(path,audio,RATE,subtype="PCM_16",format="WAV")

class SplitTests(TestCase):
    def test_lossless_unicode_paragraphs_sentences_and_long_tokens(self):
        inputs=[
            "  Xin chào. Đây là đoạn tiếng Việt có dấu!\r\n\r\n"+"Kể chuyện tiếp theo. "*300,
            "A\u0301 e\u0301 👩\u200d👩\u200d👧\u200d👦 👍🏽 [thở dài] "*130,
            "z"*7001,
            "abc"+" "*5000+"def",
            "a\u0301"*1000,
            "こんにちは。世界！"*1000,
            "za"*125+"[thở dài]"+"b"*90,
        ]
        for text in inputs:
            for limit in (31,1800):
                with self.subTest(limit=limit,chars=len(text)):
                    chunks=c.split_text(text,limit)
                    self.assertEqual("".join(chunks),text)
                    self.assertTrue(all(0<len(q)<=limit for q in chunks))
            spoken=c.speech_chunks(text)
            self.assertEqual("".join(q.text for q in spoken).replace(" ","").replace("\r","").replace("\n",""),
                             text.replace(" ","").replace("\r","").replace("\n",""))
            self.assertTrue(all(q.text and len(q.text)<=c.MAX_CHUNK_CHARS for q in spoken))
    def test_prefer_paragraph_and_sentence_boundaries(self):
        text="a"*40+".\n\n"+"b"*30+". "+"c"*60
        parts=c.split_text(text,60)
        self.assertTrue(parts[0].endswith("\n\n"))
        self.assertEqual("".join(parts),text)
        job=c.speech_chunks("a"*1700+"\n\n"+"b"*500)
        self.assertEqual(len(job),2)
        self.assertEqual(job[1].pause_before,.28)
    def test_limit_exact_and_no_blank(self):
        self.assertEqual(c.validate_job_text("a"*100000),"a"*100000)
        for bad in ("a"*100001,"   \n",None):
            with self.assertRaises(ValueError):c.validate_job_text(bad)
    def test_combining_and_expression_cues_not_cut_when_possible(self):
        text="x"*1795+" [thở dài] "+"y"*400
        parts=c.split_text(text)
        self.assertTrue(any("[thở dài]" in p for p in parts))
        self.assertEqual("".join(parts),text)
        parts=c.split_text("x"*1799+"a\u0301"+"z"*100)
        self.assertFalse(parts[1].startswith("\u0301"))

class JobTests(TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="sv-long-job-")
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.hist=c.History(self.root)
    def assert_clean(self):
        self.assertFalse(list(self.hist.wav.glob(".render-*")))
    def test_exact_100k_one_final_and_single_history(self):
        e=Engine();progress=[]
        text="a"*100000
        row,_=c.render_audio(e,None,self.hist,text=text,key="preset",label="QA",
                             progress=lambda d,t:progress.append((d,t)))
        self.assertEqual("".join(t for t,_ in e.calls),text)
        self.assertTrue(all(len(t)<=c.MAX_CHUNK_CHARS for t,_ in e.calls))
        self.assertGreater(len(e.calls),50)
        self.assertEqual(len(self.hist.list()),1)
        self.assertEqual(len(list(self.hist.wav.glob("*.wav"))),1)
        self.assertEqual(progress[0],(0,len(e.calls)))
        self.assertEqual(progress[-1],(len(e.calls),len(e.calls)))
        self.assertAlmostEqual(row["seconds"],.1*len(e.calls))
        self.assert_clean()
    def test_all_vn_modes_keep_same_voice_quality_speed(self):
        ref=self.root/"reference.wav"
        sf.write(ref,np.full(4*16000,.06,dtype=np.float32),16000,subtype="PCM_16")
        for mode,opts in [("preset",{"key":"voice"}),("preset",{"key":"child:girl:voice"}),
                          ("clone",{"sample":ref}),("library",{"sample":ref,"library_key":"clone:test"})]:
            for speed in (.65,1.5):
                with self.subTest(mode=mode,opts=opts,speed=speed):
                    e=Engine()
                    row,_=c.render_audio(e,None,self.hist,text="z"*3100,label="QA",
                                         speed=speed,quality=list(c.QUALITY_OPTIONS)[1],**opts)
                    self.assertEqual(len(e.calls),2)
                    self.assertTrue(all(call[1]==e.calls[0][1] for call in e.calls))
                    self.assertEqual(e.calls[0][1]["temperature"],.65)
                    self.assertEqual(row["mode"],mode)
                    self.assertEqual(row["speed"],speed)
                    expected=2*round(4800/speed)
                    with wave.open(str(self.hist.path(row["filename"])),"rb") as w:
                        self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth()),(48000,1,2))
                        self.assertEqual(w.getnframes(),expected)
                    self.assertEqual(self.hist.last()["speed"],speed)
        self.assertEqual(len(self.hist.list()),8)
        self.assert_clean()
    def test_english_long_job_one_history_and_native_rate(self):
        calls=[]
        def fake(data,path,text,key,speed):
            calls.append((text,key,speed));write_pcm(path,24000,frames=2400)
            return .1
        progress=[]
        with patch.object(k,"ready",return_value=True),patch.object(k,"synthesize",side_effect=fake):
            row,_=k.render(self.root,self.hist,"a"*8100,"kokoro:child:boy:am_puck","QA",.75,
                           progress=lambda d,t:progress.append((d,t)))
        self.assertEqual("".join(t for t,*_ in calls),"a"*8100)
        self.assertTrue(all(key=="kokoro:child:boy:am_puck" and speed==.75 for _,key,speed in calls))
        self.assertEqual(len(self.hist.list()),1)
        self.assertEqual(row["mode"],"english")
        self.assertEqual(row["speed"],.75)
        self.assertEqual(progress[-1],(len(calls),len(calls)))
        with wave.open(str(self.hist.path(row["filename"])),"rb") as w:
            self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth()),(24000,1,2))
            self.assertEqual(w.getnframes(),2400*len(calls))
        self.assert_clean()
    def test_english_long_job_uses_bounded_persistent_protocol(self):
        class Client:
            def __init__(self):self.calls=[]
            def request(self,path,text,key,speed):
                self.calls.append((text,key,speed))
                write_pcm(path,24000,frames=2400)
        client=Client()
        with patch.object(k,"ready",return_value=True),patch.object(k,"_get_worker",return_value=client) as getter:
            row,_=k.render(self.root,self.hist,"e"*7100,"kokoro:af_heart","QA",1.5)
        self.assertEqual("".join(x[0] for x in client.calls),"e"*7100)
        self.assertEqual(getter.call_count,len(client.calls))
        self.assertTrue(all(len(x[0])<=c.MAX_CHUNK_CHARS and x[1]=="af_heart" and x[2]==1.5 for x in client.calls))
        self.assertTrue(all(call.args[1]=="us" for call in getter.call_args_list))
        self.assertEqual(len(self.hist.list()),1)
        self.assertEqual(row["speed"],1.5)
        self.assert_clean()

    def test_cancel_after_last_segment_before_publication(self):
        e=Engine();event=threading.Event()
        with self.assertRaises(c.RenderCancelled):
            c.render_audio(e,None,self.hist,text="short",key="voice",label="QA",
                           cancel=event.is_set,progress=lambda done,total:event.set() if done==total else None)
        self.assertEqual(len(e.calls),1)
        self.assertFalse(self.hist.list())
        self.assert_clean()

    def test_pause_inserted_only_when_needed(self):
        txt="a"*1700+"\n\n"+"b"*500
        for silence in (0,9600):
            calls=[]
            def write(text,path):
                calls.append(text)
                a=np.concatenate([np.zeros(silence,dtype="<i2"),
                                  np.full(4800,1000,dtype="<i2"),np.zeros(silence,dtype="<i2")])
                with wave.open(str(path),"wb") as w:
                    w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(a.tobytes())
            dest=self.hist.wav/f"pause-{silence}.wav"
            c.render_job_wav(self.hist.wav,dest,text=txt,rate=RATE,speed=1,write_chunk=write)
            with wave.open(str(dest),"rb") as w:
                expected=2*(4800+2*silence)+max(0,round(.28*RATE)-2*silence)
                self.assertEqual(w.getnframes(),expected)
            self.assertEqual(len(calls),2)
        self.assert_clean()
    def test_failed_later_chunk_does_not_publish_or_add_history(self):
        e=Engine(fail_at=2)
        original=self.hist.wav/"prior.wav";write_pcm(original)
        before=original.read_bytes()
        with self.assertRaises(RuntimeError):
            c.render_audio(e,None,self.hist,text="x"*5000,key="voice",label="QA")
        self.assertEqual(len(e.calls),2)
        self.assertEqual(original.read_bytes(),before)
        self.assertEqual([p.name for p in self.hist.wav.glob("*.wav")],["prior.wav"])
        self.assertIsNone(self.hist.last())
        self.assert_clean()
    def test_cancel_between_chunks_and_before_start(self):
        event=threading.Event();e=Engine()
        def progress(done,total):
            if done==1:event.set()
        with self.assertRaises(c.RenderCancelled):
            c.render_audio(e,None,self.hist,text="x"*6000,key="voice",label="QA",
                           progress=progress,cancel=event.is_set)
        self.assertEqual(len(e.calls),1)
        self.assertEqual(self.hist.list(),[])
        self.assert_clean()
        with self.assertRaises(c.RenderCancelled):
            c.render_audio(e,None,self.hist,text="valid",key="voice",label="QA",cancel=event.is_set)
        self.assertEqual(len(e.calls),1)
    def test_english_cancel_and_error_no_partial(self):
        calls=[];stop=threading.Event()
        def fake(data,path,text,key,speed):
            calls.append(text);write_pcm(path,24000)
            if len(calls)==2:raise RuntimeError("worker failed")
        with patch.object(k,"ready",return_value=True),patch.object(k,"synthesize",side_effect=fake):
            with self.assertRaises(RuntimeError):
                k.render(self.root,self.hist,"x"*6500,"kokoro:af_heart","QA",1)
        self.assertEqual(len(calls),2);self.assertEqual(self.hist.list(),[]);self.assert_clean()
        calls.clear()
        def cancel_after(done,total):
            if done==1:stop.set()
        with patch.object(k,"ready",return_value=True),patch.object(k,"synthesize",side_effect=fake):
            with self.assertRaises(c.RenderCancelled):
                k.render(self.root,self.hist,"x"*6500,"kokoro:af_heart","QA",1,
                         cancel=stop.is_set,progress=cancel_after)
        self.assertEqual(len(calls),1);self.assertEqual(self.hist.list(),[]);self.assert_clean()
    def test_malformed_results_and_disk_guard(self):
        for bad in ("rate","stereo","silent","truncated"):
            def writer(text,path):
                if bad=="rate":write_pcm(path,24000)
                elif bad=="stereo":write_pcm(path,channels=2)
                elif bad=="silent":write_pcm(path,amplitude=0)
                else:
                    write_pcm(path)
                    path.write_bytes(path.read_bytes()[:-16])
            dest=self.hist.wav/"bad.wav"
            with self.subTest(bad=bad),self.assertRaises((RuntimeError,ValueError,wave.Error,EOFError)):
                c.render_job_wav(self.hist.wav,dest,text="valid",rate=RATE,speed=1,write_chunk=writer)
            self.assertFalse(dest.exists());self.assert_clean()
        e=Engine()
        with patch.object(c.shutil,"disk_usage",return_value=SimpleNamespace(free=0)):
            with self.assertRaises(OSError):
                c.render_audio(e,None,self.hist,text="valid",key="voice",label="QA")
        self.assertEqual(e.calls,[]);self.assertEqual(self.hist.list(),[])
    def test_atomic_publication_refuses_collision(self):
        dest=self.hist.wav/"collision.wav";dest.write_bytes(b"old")
        calls=[]
        def writer(text,path):calls.append(text);write_pcm(path)
        with self.assertRaises(FileExistsError):
            c.render_job_wav(self.hist.wav,dest,text="hello",rate=RATE,speed=1,write_chunk=writer)
        self.assertEqual(dest.read_bytes(),b"old");self.assertEqual(calls,[])
        dest.unlink()
        def progress(done,total):
            if done==total:dest.write_bytes(b"new unrelated file")
        with self.assertRaises(FileExistsError):
            c.render_job_wav(self.hist.wav,dest,text="hello",rate=RATE,speed=1,
                             write_chunk=writer,progress=progress)
        self.assertEqual(dest.read_bytes(),b"new unrelated file");self.assert_clean()

if __name__=="__main__":main(verbosity=2)
