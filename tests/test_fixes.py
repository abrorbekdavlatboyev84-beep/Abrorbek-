import base64, importlib.util, io, math, struct, sys, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"source"))
import core, desktop_voice, local_stt
from voice_audio import validate_wav
def audio():
    b=io.BytesIO()
    with wave.open(b,"wb") as w:
        w.setparams((1,2,16000,16000,"NONE","not compressed"))
        w.writeframes(b"".join(struct.pack("<h",int(1800*math.sin(i*.3))) for i in range(16000)))
    return b.getvalue()
class Repair(unittest.TestCase):
    def test_microphone_endpoint_consent_and_data(self):
        data=audio()
        with self.assertRaises(ValueError):desktop_voice.transcribe({"audio":base64.b64encode(data).decode()})
        with self.assertRaises(ValueError):desktop_voice.transcribe({"audio":"?", "confirmed":True})
        with patch.object(local_stt,"transcribe",side_effect=lambda d:"Salom" if validate_wav(d) else ""):
            self.assertEqual(desktop_voice.transcribe({"audio":base64.b64encode(data).decode(),"confirmed":True}),{"text":"Salom"})
    def test_recover_corrupt_memory(self):
        with tempfile.TemporaryDirectory() as td,patch.object(core,"DATA",Path(td)),patch.object(core,"STATE_FILE",Path(td)/"state_v7.json"):
            core.STATE_FILE.write_text("{invalid")
            self.assertTrue(core.state()["chats"])
            self.assertTrue(list(Path(td).glob("state_v7_recovery_*.json")))
            self.assertEqual(core.state()["prefs"]["voice_mode"],"single")
    def test_restore_active(self):
        s=core.defaults({"chats":[core.new_chat()],"active":"missing","prefs":None})
        self.assertEqual(s["active"],s["chats"][0]["id"])
if __name__=="__main__":unittest.main(verbosity=2)
