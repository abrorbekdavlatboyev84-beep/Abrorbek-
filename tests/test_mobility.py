"""Offline integration tests: mock STT and OpenAI; actual bounded HTTP APIs."""
import importlib.util, io, json, math, struct, sys, tempfile, threading, unittest, urllib.request, urllib.error, wave
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"source"))
import core, mobile, local_stt, voice_audio
spec=importlib.util.spec_from_file_location("cloud_server",ROOT/"cloud_relay/server.py")
cloud=importlib.util.module_from_spec(spec);spec.loader.exec_module(cloud)
def sample(silent=False,rate=16000):
    buf=io.BytesIO()
    with wave.open(buf,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h",0 if silent else int(2200*math.sin(i*.4))) for i in range(rate)))
    return buf.getvalue()
def post(url,path,body,token="",mime="application/json",consent=False):
    if not isinstance(body,bytes):body=json.dumps(body).encode()
    req=urllib.request.Request(url+path,data=body,headers={"Content-Type":mime,"Authorization":"Bearer "+token})
    if consent:req.add_header("X-Abror-Voice-Consent","yes")
    try:
        with urllib.request.urlopen(req,timeout=8) as r:return r.status,r.read()
    except urllib.error.HTTPError as e:return e.code,e.read()
class TestMobility(unittest.TestCase):
    def test_wav_format(self):
        self.assertEqual(voice_audio.validate_wav(sample()),sample())
        for value in (b"bad",sample(True),sample(rate=8000),b"x"*(voice_audio.MAX_WAV+1)):
            with self.assertRaises(ValueError):voice_audio.validate_wav(value)
    def test_local_authenticated_voice(self):
        with tempfile.TemporaryDirectory() as d,patch.object(core,"DATA",Path(d)),patch.object(core,"STATE_FILE",Path(d)/"state_v7.json"):
            srv=mobile.create_server(0)
            th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
            url=f"http://127.0.0.1:{srv.server_port}"
            try:
                self.assertEqual(post(url,"/transcribe",sample(),mime="audio/wav",consent=True)[0],403)
                status,b=post(url,"/pair",{"code":srv.service.code});self.assertEqual(status,200);token=json.loads(b)["token"]
                self.assertEqual(post(url,"/transcribe",sample(),token,"audio/wav")[0],400)
                with patch.object(local_stt,"transcribe",side_effect=lambda x: "Salom JARVIS" if voice_audio.validate_wav(x) else "") as recognize:
                    self.assertEqual(post(url,"/transcribe",sample(),token,"audio/wav",True),(200,b'{"text": "Salom JARVIS"}'))
                    self.assertEqual(post(url,"/transcribe",sample(True),token,"audio/wav",True)[0],400)
                    self.assertEqual(recognize.call_count,2)
                self.assertEqual(post(url,"/logout",{},token)[0],200)
                self.assertEqual(post(url,"/transcribe",sample(),token,"audio/wav",True)[0],403)
            finally:srv.shutdown();srv.server_close();th.join()
    def test_cloud_voice_and_stream(self):
        with tempfile.TemporaryDirectory() as d,patch.object(cloud,"DATA",Path(d)/"cloud.json"),patch.object(cloud,"CODE","abcdef1234567890"),patch.object(cloud,"SESSIONS",{}),patch.object(cloud,"ATTEMPTS",[]):
            srv=cloud.ThreadingHTTPServer(("127.0.0.1",0),cloud.Handler);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();url=f"http://127.0.0.1:{srv.server_port}"
            calls=[]
            def upstream(path,body,ctype="application/json",timeout=75):
                calls.append(path)
                if path.endswith("transcriptions"):
                    self.assertIn(b'filename="speech.wav"',body);self.assertIn(cloud.STT_MODEL.encode(),body)
                    return io.BytesIO(b'{"text":"Python nima"}')
                payload=json.loads(body);self.assertTrue(payload["stream"]);self.assertFalse(payload["store"])
                return io.BytesIO(b'data: {"choices":[{"delta":{"content":"Python dasturlash tili."}}]}\n\ndata: [DONE]\n')
            try:
                self.assertEqual(post(url,"/chat",{"question":"salom"})[0],403)
                self.assertEqual(post(url,"/pair",{"code":"bad"})[0],403)
                st,b=post(url,"/pair",{"code":cloud.CODE});self.assertEqual(st,200);token=json.loads(b)["token"]
                with patch.object(cloud,"upstream",side_effect=upstream):
                    self.assertEqual(post(url,"/transcribe",sample(),token,"audio/wav")[0],400)
                    st,b=post(url,"/transcribe",sample(),token,"audio/wav",True);self.assertEqual(st,200);self.assertEqual(json.loads(b)["text"],"Python nima")
                    st,b=post(url,"/chat",{"question":"Python nima","spoken":True,"assistant":"jarvis"},token);self.assertEqual(st,200)
                    events=[json.loads(x) for x in b.splitlines()]
                    self.assertEqual(events[-1]["type"],"done");self.assertEqual(events[-1]["messages"][-1]["content"],"Python dasturlash tili.")
                    self.assertEqual(len(calls),2)
                    self.assertEqual(post(url,"/speech",{"text":"Salom"},token)[0],400)
                    with patch.object(cloud,"speech",return_value=b"audio"):
                        self.assertEqual(post(url,"/speech",{"text":"Salom","confirmed":True},token),(200,b"audio"))
                    self.assertEqual(post(url,"/logout",{},token)[0],200);self.assertEqual(post(url,"/history",{},token)[0],403)
            finally:srv.shutdown();srv.server_close();th.join()
if __name__=="__main__":unittest.main(verbosity=2)
