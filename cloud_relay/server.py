"""Private personal cloud relay. No API key is shipped to mobile clients."""
import asyncio, hmac, json, os, re, secrets, threading, time, urllib.request, urllib.error
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timezone
from voice_audio import validate_wav, MAX_WAV
import personas
KEY=os.environ.get("OPENAI_API_KEY","")
CODE=os.environ.get("ABROR_PAIR_CODE","").strip()
CHAT_MODEL=os.getenv("ABROR_CHAT_MODEL","gpt-4.1-mini")
STT_MODEL=os.getenv("ABROR_TRANSCRIBE_MODEL","gpt-transcribe")
DATA=Path(os.getenv("ABROR_DATA_DIR","data"))/"cloud_state.json"
LIMITS={"transcribe":120,"chat":80,"speech":120}
LOCK=threading.RLock()
WORK=threading.BoundedSemaphore(1)
SESSIONS={}
ATTEMPTS=[]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
OPENER=urllib.request.build_opener(NoRedirect)
def load():
    try:
        v=json.loads(DATA.read_text(encoding="utf-8"))
        if isinstance(v,dict):return v
    except (OSError,ValueError):pass
    return {"messages":[],"date":"","counts":{}}
def save(v):
    DATA.parent.mkdir(parents=True,exist_ok=True)
    tmp=DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(v,ensure_ascii=False),encoding="utf-8")
    os.replace(tmp,DATA)
def history():
    with LOCK:return load().get("messages",[])[-40:]
def quota(kind):
    with LOCK:
        v=load();day=datetime.now(timezone.utc).date().isoformat()
        if v.get("date")!=day:v["date"]=day;v["counts"]={}
        counts=v.setdefault("counts",{})
        if counts.get(kind,0)>=LIMITS[kind]:raise RuntimeError("Bugungi xavfsiz cloud so'rov limiti tugadi.")
        counts[kind]=counts.get(kind,0)+1;save(v)
def pair(code):
    now=time.monotonic()
    with LOCK:
        ATTEMPTS[:]=[x for x in ATTEMPTS if now-x<60]
        if len(ATTEMPTS)>=8:raise PermissionError("Ko'p urinish. Bir daqiqa kuting.")
        ATTEMPTS.append(now)
        if not isinstance(code,str) or len(code)>100 or not hmac.compare_digest(code.strip().encode(),CODE.encode()):raise PermissionError("Juftlash kodi noto'g'ri.")
        for t in list(SESSIONS):
            if SESSIONS[t]["expires"]<=now:SESSIONS.pop(t,None)
        if len(SESSIONS)>=5:raise PermissionError("Sessiyalar limiti. Avval eski ulanishdan chiqing.")
        token=secrets.token_urlsafe(32)
        SESSIONS[token]={"expires":now+8*3600,"cancel":threading.Event()}
    return {"token":token,"messages":history()}
def session(token):
    with LOCK:
        s=SESSIONS.get(token)
        if not s or s["expires"]<=time.monotonic():
            SESSIONS.pop(token,None);raise PermissionError("Qayta juftlash kerak.")
        return s
def value(v,n):
    if not isinstance(v,str) or not v.strip() or len(v)>n:raise ValueError("Matn hajmi noto'g'ri.")
    return v.strip()
def upstream(path,body,ctype="application/json",timeout=75):
    if path not in ("/v1/audio/transcriptions","/v1/chat/completions"):raise ValueError("Endpoint")
    request=urllib.request.Request("https://api.openai.com"+path,data=body,method="POST",headers={"Authorization":"Bearer "+KEY,"Content-Type":ctype})
    try:return OPENER.open(request,timeout=timeout)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Cloud AI HTTP {e.code}. API hisobi, billing yoki modelni tekshiring.") from None
    except (OSError,urllib.error.URLError):raise RuntimeError("Cloud AI bilan aloqa uzildi.") from None
def transcribe(wav):
    validate_wav(wav);quota("transcribe")
    boundary="abror"+secrets.token_hex(12)
    parts=[]
    def field(n,v):parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{n}\"\r\n\r\n{v}\r\n".encode())
    field("model",STT_MODEL)
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"speech.wav\"\r\nContent-Type: audio/wav\r\n\r\n".encode()+wav+b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    with upstream("/v1/audio/transcriptions",b"".join(parts),"multipart/form-data; boundary="+boundary) as r:
        result=json.loads(r.read(200000))
    return value(result.get("text"),1800) if result.get("text","").strip() else ""
def chat(q,role,spoken,cancel,emit):
    # Cloud has no device/files access and never invents it.
    greeting=personas.greeting_for(q,role)
    started=time.monotonic()
    answer=""
    if greeting:
        answer=greeting;emit({"type":"first_token","seconds":round(time.monotonic()-started,3)});emit({"type":"delta","text":answer})
    else:
        quota("chat")
        prompt=("You are ABROR AI, Abrorbek's personal "+personas.ASSISTANTS[role]["name"]+" assistant. "+personas.ASSISTANTS[role]["role"]+
                " Speak clear Uzbek (Latin script). Concise natural answers, 1–4 sentences unless detailed help is requested. You run on a private cloud relay, cannot inspect devices, files, camera, or current web results. Never pretend to have executed an action.")
        previous=[{"role":m["role"],"content":m["content"][:600]} for m in history()[-8:] if m.get("role") in ("user","assistant")]
        payload={"model":CHAT_MODEL,"messages":[{"role":"system","content":prompt}]+previous+[{"role":"user","content":q}],"stream":True,"max_completion_tokens":220 if spoken else 500,"store":False}
        complete=False
        with upstream("/v1/chat/completions",json.dumps(payload).encode()) as r:
            for raw in r:
                if cancel.is_set():emit({"type":"cancelled"});return
                if not raw.startswith(b"data:"):continue
                data=raw[5:].strip()
                if data==b"[DONE]":complete=True;break
                try:part=json.loads(data)["choices"][0]["delta"].get("content")
                except (ValueError,KeyError,IndexError,TypeError):continue
                if isinstance(part,str) and part:
                    if not answer:emit({"type":"first_token","seconds":round(time.monotonic()-started,3)})
                    answer+=part
                    if len(answer)>7000:raise RuntimeError("Javob juda uzun.")
                    emit({"type":"delta","text":part})
        if not complete or not answer.strip():raise RuntimeError("Cloud javobi to'liq kelmadi.")
    if cancel.is_set():emit({"type":"cancelled"});return
    with LOCK:
        v=load();rows=v.setdefault("messages",[])
        rows.extend([{"role":"user","content":q,"assistant":role},{"role":"assistant","content":answer.strip(),"assistant":role,"elapsed":round(time.monotonic()-started,2)}])
        v["messages"]=rows[-80:];save(v)
    emit({"type":"done","messages":history()})
def speech(text,role,role_voice):
    quota("speech")
    import edge_tts
    cfg=personas.ASSISTANTS[role]
    async def run():
        voice=cfg["voice"] if role_voice else "uz-UZ-MadinaNeural"
        output=bytearray()
        async for chunk in edge_tts.Communicate(text,voice,rate=cfg["rate"] if role_voice else "+0%",pitch=cfg["pitch"] if role_voice else "+0Hz").stream():
            if chunk["type"]=="audio":output.extend(chunk["data"])
            if len(output)>3_000_000:raise RuntimeError("Ovoz juda uzun.")
        if not output:raise RuntimeError("Madina ovozi mavjud emas.")
        return bytes(output)
    return asyncio.run(asyncio.wait_for(run(),timeout=50))
class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.0"
    def log_message(self,*args):pass
    def headers_safe(self,mime):
        self.send_header("Content-Type",mime);self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY")
    def reply(self,status,data,mime="application/json; charset=utf-8"):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.headers_safe(mime);self.send_header("Content-Length",str(len(data)));self.end_headers()
        try:self.wfile.write(data)
        except OSError:pass
    def do_GET(self):
        return self.reply(200,{"app":"ABROR AI 7 cloud","ready":bool(KEY and CODE)}) if self.path=="/health" else self.reply(404,{"error":"Topilmadi."})
    def do_POST(self):
        # Native application only; no browser CORS support.
        if self.headers.get("Origin"):return self.reply(403,{"error":"Native Android ilovasidan foydalaning."})
        try:
            auth=self.headers.get("Authorization","")
            token=auth.removeprefix("Bearer ") if auth.startswith("Bearer ") else ""
            s=session(token) if self.path!="/pair" else None
            n=int(self.headers.get("Content-Length","0"))
            self.connection.settimeout(20)
            if self.path=="/transcribe":
                if self.headers.get("X-Abror-Voice-Consent")!="yes":raise ValueError("Ovoz uchun rozilik kerak.")
                if self.headers.get("Content-Type","").split(";")[0]!="audio/wav":return self.reply(415,{"error":"WAV kerak."})
                if not 44<=n<=MAX_WAV:return self.reply(413,{"error":"Audio hajmi noto'g'ri."})
                data=self.rfile.read(n)
                if len(data)!=n:raise ValueError("Audio uzildi.")
                if not WORK.acquire(False):raise RuntimeError("Cloud hozir band.")
                try:return self.reply(200,{"text":transcribe(data)})
                finally:WORK.release()
            if not 0<=n<=16000:return self.reply(413,{"error":"So'rov juda katta."})
            if not self.headers.get("Content-Type","").startswith("application/json"):return self.reply(415,{"error":"JSON kerak."})
            b=json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(b,dict):raise ValueError("JSON")
            if self.path=="/pair":return self.reply(200,pair(b.get("code")))
            if self.path=="/history":return self.reply(200,{"messages":history()})
            if self.path=="/cancel":s["cancel"].set();return self.reply(200,{"accepted":True})
            if self.path=="/logout":
                s["cancel"].set()
                with LOCK:SESSIONS.pop(token,None)
                return self.reply(200,{"ok":True})
            if self.path=="/speech":
                if b.get("confirmed") is not True:raise ValueError("Madina ovozi uchun rozilik kerak.")
                t=value(b.get("text"),1200);role=personas.validate(b.get("assistant","jarvis"))
                if not WORK.acquire(False):raise RuntimeError("Cloud hozir band.")
                try:return self.reply(200,speech(t,role,b.get("role_voice") is True),"audio/mpeg")
                finally:WORK.release()
            if self.path=="/chat":
                q=value(b.get("question"),1800);role=personas.validate(b.get("assistant","jarvis"))
                if b.get("web") or b.get("attachment"):raise ValueError("Cloud relay internet qidiruvi yoki faylga ulanishni bajarmaydi.")
                if not WORK.acquire(False):raise RuntimeError("Cloud hozir band.")
                s["cancel"].clear()
                try:
                    self.send_response(200);self.headers_safe("application/x-ndjson; charset=utf-8");self.send_header("Connection","close");self.end_headers()
                    def emit(item):
                        self.wfile.write((json.dumps(item,ensure_ascii=False)+"\n").encode());self.wfile.flush()
                    try:chat(q,role,b.get("spoken") is True,s["cancel"],emit)
                    except (BrokenPipeError,ConnectionResetError):s["cancel"].set()
                    except Exception as e:
                        try:emit({"type":"error","error":str(e) if isinstance(e,(RuntimeError,ValueError)) else "Cloud xizmatida xato."})
                        except OSError:pass
                finally:WORK.release()
                return
            return self.reply(404,{"error":"Topilmadi."})
        except PermissionError as e:return self.reply(403,{"error":str(e)})
        except (ValueError,TypeError,KeyError) as e:return self.reply(400,{"error":str(e)})
        except RuntimeError as e:return self.reply(503,{"error":str(e)})
        except Exception:return self.reply(502,{"error":"Cloud xizmatida xato."})
def main():
    if not KEY or not re.fullmatch(r"[A-Za-z0-9_-]{16,80}",CODE):raise SystemExit("Set OPENAI_API_KEY and random ABROR_PAIR_CODE (16–80 chars) on the server.")
    print("ABROR AI private cloud relay ready",flush=True)
    with ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8080"))),Handler) as srv:
        srv.daemon_threads=True;srv.serve_forever()
if __name__=="__main__":main()
