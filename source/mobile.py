"""Optional private phone companion. It exposes chat only, never the desktop API."""
import hmac, json, re, secrets, threading, time, urllib.parse
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import core, personas, local_stt
from voice_audio import MAX_WAV

PORT = 8765
SESSION_TTL = 8 * 60 * 60
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

class PhoneService:
    def __init__(self):
        self.code = "".join(secrets.choice(ALPHABET) for _ in range(12))
        self.sessions = {}
        self.attempts = []
        self.speech_lock=threading.BoundedSemaphore(1)
        self.stt_lock=threading.BoundedSemaphore(1)
        self.lock = threading.RLock()

    def chat_id(self):
        with core.STATE_LOCK:
            s=core.load_state()
            current=s.get("mobile_chat_id")
            if current and any(x["id"]==current for x in s["chats"]):return current
            c=core.new_chat("Telefon suhbati")
            s["chats"].insert(0,c);s["mobile_chat_id"]=c["id"]
            if not s.get("active"):s["active"]=c["id"]
            core.save_state(s);return c["id"]

    def messages(self):
        with core.STATE_LOCK:
            cid=self.chat_id()
            c=core.active_chat(core.load_state(),cid)
            clean=[]
            for m in c["messages"][-60:]:
                clean.append({k:m[k] for k in ("role","content","assistant","elapsed","first_token","speed","warning","sources","provider") if k in m})
            return clean

    def pair(self,code):
        if not isinstance(code,str) or len(code)>40:raise ValueError("Juftlash kodi noto'g'ri.")
        entered=re.sub(r"[\s-]","",code.upper())
        now=time.monotonic()
        with self.lock:
            self.attempts=[t for t in self.attempts if now-t<60]
            if len(self.attempts)>=10:raise PermissionError("Ko'p urinish. Bir daqiqa kuting.")
            self.attempts.append(now)
            if not hmac.compare_digest(entered.encode("utf-8"),self.code.encode("ascii")):raise PermissionError("Juftlash kodi noto'g'ri.")
            self.sessions={k:v for k,v in self.sessions.items() if v["expires"]>now}
            if len(self.sessions)>=5:raise PermissionError("Telefon sessiyalari limiti. Ko'prikni qayta ishga tushiring.")
            token=secrets.token_urlsafe(32)
            self.sessions[token]={"expires":now+SESSION_TTL,"job":None}
        return {"token":token,"messages":self.messages()}

    def session(self,token):
        if not token or not isinstance(token,str) or len(token)>100:raise PermissionError("Telefonda qayta juftlang.")
        with self.lock:
            s=self.sessions.get(token)
            if not s or s["expires"]<=time.monotonic():
                self.sessions.pop(token,None);raise PermissionError("Sessiya tugagan. Qayta juftlang.")
            return s

    def begin(self,token):
        with self.lock:
            s=self.session(token)
            if s["job"]:raise RuntimeError("Telefon savoli davom etmoqda.")
            job=secrets.token_hex(16);s["job"]=job;return job

    def end(self,token,job):
        with self.lock:
            s=self.sessions.get(token)
            if s and s["job"]==job:s["job"]=None

    def cancel(self,token):
        with self.lock:job=self.session(token)["job"]
        return core.cancel_job(job) if job else {"accepted":False}

class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.0"
    def log_message(self,*args):pass
    @property
    def service(self):return self.server.service
    def host_ok(self):
        host=self.headers.get("Host","").lower()
        return bool(re.fullmatch(r"(?:127\.0\.0\.1|localhost)(?::\d{1,5})?",host) or re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.ts\.net(?::\d{1,5})?",host))
    def origin_ok(self):
        origin=self.headers.get("Origin")
        if not origin:return True  # Authorization is a bearer header, never a cookie.
        host=self.headers.get("Host","").lower()
        if origin.lower()==("https://"+host) and host.split(":")[0].endswith(".ts.net"):return True
        if host.startswith(("127.0.0.1","localhost")):
            # Some local reverse proxies rewrite Host. Only private HTTPS naming is accepted.
            return origin.lower()=="http://"+host or bool(re.fullmatch(r"https://[a-z0-9][a-z0-9.-]*\.ts\.net(?::\d{1,5})?",origin.lower()))
        return False
    def headers_safe(self,mime):
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Permissions-Policy","microphone=(self), camera=(), geolocation=()")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; worker-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
    def reply(self,code,data,mime="application/json; charset=utf-8"):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code);self.headers_safe(mime);self.send_header("Content-Length",str(len(data)));self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_GET(self):
        if not self.host_ok():return self.reply(403,{"error":"Ruxsat yo'q."})
        files={"/":("mobile.html","text/html; charset=utf-8"),"/manifest.webmanifest":("mobile.webmanifest","application/manifest+json"),"/sw.js":("mobile_sw.js","application/javascript"),"/icon-192.png":("mobile_192.png","image/png"),"/icon-512.png":("mobile_512.png","image/png")}
        if self.path not in files:return self.reply(404,{"error":"Topilmadi."})
        name,mime=files[self.path]
        return self.reply(200,Path(__file__).with_name(name).read_bytes(),mime)
    def do_POST(self):
        if not self.host_ok() or not self.origin_ok():return self.reply(403,{"error":"Ruxsat yo'q."})
        try:
            if self.path=="/transcribe":
                auth=self.headers.get("Authorization","")
                token=auth.removeprefix("Bearer ") if auth.startswith("Bearer ") else ""
                self.service.session(token)
                if self.headers.get("X-Abror-Voice-Consent")!="yes":raise ValueError("Ovoz yuborish uchun rozilik kerak.")
                if self.headers.get("Content-Type","").split(";")[0]!="audio/wav":return self.reply(415,{"error":"WAV kerak."})
                n=int(self.headers.get("Content-Length","0"))
                if not 44<=n<=MAX_WAV:return self.reply(413,{"error":"Audio hajmi noto'g'ri."})
                self.connection.settimeout(15)
                data=self.rfile.read(n)
                if len(data)!=n:raise ValueError("Audio to'liq kelmadi.")
                if not self.service.stt_lock.acquire(False):raise RuntimeError("Ovoz tanish band.")
                try:
                    if not core.AI_LOCK.acquire(False):raise RuntimeError("AI hozir javob tayyorlamoqda.")
                    try:out=local_stt.transcribe(data)
                    finally:core.AI_LOCK.release()
                finally:self.service.stt_lock.release()
                return self.reply(200,{"text":out})
            n=int(self.headers.get("Content-Length","0"))
            if n<0 or n>16000:return self.reply(413,{"error":"So'rov juda katta."})
            if not self.headers.get("Content-Type","").startswith("application/json"):return self.reply(415,{"error":"JSON kerak."})
            self.connection.settimeout(15)
            body=json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body,dict):raise ValueError("JSON noto'g'ri.")
            if self.path=="/pair":return self.reply(200,self.service.pair(body.get("code")))
            auth=self.headers.get("Authorization","")
            token=auth.removeprefix("Bearer ") if auth.startswith("Bearer ") else ""
            self.service.session(token)
            if self.path=="/history":return self.reply(200,{"messages":self.service.messages()})
            if self.path=="/logout":
                self.service.cancel(token)
                with self.service.lock:self.service.sessions.pop(token,None)
                return self.reply(200,{"ok":True})
            if self.path=="/cancel":return self.reply(200,self.service.cancel(token))
            if self.path=="/speech":
                if body.get("confirmed") is not True:raise ValueError("Onlayn ovoz uchun rozilik kerak.")
                role=personas.validate(body.get("assistant","jarvis"))
                text=core.text_value(body.get("text"),1200,"Ovozli matn")
                voice=personas.ASSISTANTS[role]["voice"] if body.get("role_voice") is True else "uz-UZ-MadinaNeural"
                if not self.service.speech_lock.acquire(False):raise RuntimeError("Ovoz xizmati hozir band.")
                try:return self.reply(200,core.speech({"text":text,"assistant":role,"voice":voice,"role_voice":body.get("role_voice") is True,"confirmed":True}),"audio/mpeg")
                finally:self.service.speech_lock.release()
            if self.path=="/chat":
                q=core.text_value(body.get("question"),1800,"Savol")
                role=personas.validate(body.get("assistant","jarvis"))
                web=body.get("web") is True
                if web and body.get("web_confirmed") is not True:raise ValueError("Internet uchun rozilik kerak.")
                cid=self.service.chat_id()
                job=self.service.begin(token)
                self.send_response(200);self.headers_safe("application/x-ndjson; charset=utf-8");self.send_header("Connection","close");self.end_headers();self.close_connection=True
                self.connection.settimeout(90)
                def emit(item):
                    # Never forward desktop state or arbitrary files. Only dedicated phone messages.
                    if item.get("type")=="done":item={"type":"done","messages":self.service.messages()}
                    if item.get("type") in ("status","delta","replace","first_token","cancelled","done","sources"):
                        self.wfile.write((json.dumps(item,ensure_ascii=False)+"\n").encode());self.wfile.flush()
                try:core.ask({"id":cid,"question":q,"assistant":role,"spoken":body.get("spoken") is True,"job":job,"web":web},emit)
                except (BrokenPipeError,ConnectionResetError,TimeoutError):core.cancel_job(job)
                except Exception as e:
                    try:emit({"type":"status","text":str(e)});self.wfile.write((json.dumps({"type":"error","error":str(e)},ensure_ascii=False)+"\n").encode());self.wfile.flush()
                    except OSError:pass
                finally:self.service.end(token,job)
                return
            return self.reply(404,{"error":"Topilmadi."})
        except PermissionError as e:return self.reply(403,{"error":str(e)})
        except (ValueError,TypeError,KeyError) as e:return self.reply(400,{"error":str(e)})
        except Exception as e:return self.reply(502,{"error":str(e)})

def create_server(port=PORT):
    server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    server.daemon_threads=True
    server.service=PhoneService()
    return server
