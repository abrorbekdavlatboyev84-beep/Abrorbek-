"""Optional local, multilingual faster-whisper CPU recognition."""
import io, os, threading
from voice_audio import validate_wav
_MODEL=None
_LOCK=threading.Lock()
_TRANSCRIBE_LOCK=threading.Lock()
def model_name():
    v=os.getenv("ABROR_STT_MODEL","tiny")
    return v if v in ("tiny","base") else "tiny"
def load():
    global _MODEL
    with _LOCK:
        if _MODEL is None:
            try:from faster_whisper import WhisperModel
            except ImportError:raise RuntimeError("Android ovoz uchun SETUP_ANDROID_VOICE.bat ni ishga tushiring.")
            _MODEL=WhisperModel(model_name(),device="cpu",compute_type="int8",cpu_threads=max(1,min(4,os.cpu_count() or 2)),num_workers=1)
        return _MODEL
def prepare():
    load()
    return {"message":"Lokal o‘zbekcha nutq modeli tayyor."}
def transcribe(data):
    validate_wav(data)
    with _TRANSCRIBE_LOCK:
        model=load()
        segments,_=model.transcribe(io.BytesIO(data),language="uz",beam_size=1,vad_filter=False,condition_on_previous_text=False,initial_prompt="Salom JARVIS, FRIDAY, EDITH. O'zbek tili.")
        return " ".join(s.text.strip() for s in segments if s.no_speech_prob<0.8).strip()[:1800]
if __name__=="__main__":
    load()
    print("Local Uzbek speech model ready:",model_name())
