"""Bounded local microphone endpoint. No external speech API by default."""
import base64, binascii, threading
import core, local_stt
from voice_audio import MAX_WAV
_STT_LOCK = threading.Lock()
def transcribe(body):
    if body.get("confirmed") is not True:raise ValueError("Ovozga rozilik kerak.")
    data=body.get("audio")
    if not isinstance(data,str) or len(data)>((MAX_WAV+2)//3)*4:raise ValueError("Ovoz hajmi noto'g'ri.")
    try:raw=base64.b64decode(data,validate=True)
    except (ValueError,binascii.Error):raise ValueError("Audio formati xato.")
    if not _STT_LOCK.acquire(False):raise RuntimeError("Ovoz tanish band.")
    try:
        if not core.AI_LOCK.acquire(False):raise RuntimeError("AI hozir band.")
        try:return {"text":local_stt.transcribe(raw)}
        finally:core.AI_LOCK.release()
    finally:_STT_LOCK.release()
