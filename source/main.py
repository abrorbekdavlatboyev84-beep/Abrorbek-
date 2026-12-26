"""ABROR AI v7.0 — local desktop interface, streaming HTTP API."""
import argparse, json, secrets, sys, threading, webbrowser, zipfile, base64, os, subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import core, extras, mobile, desktop_voice, local_stt, shutil, time, tempfile
TOKEN=secrets.token_urlsafe(32)
PHONE=None
PHONE_ERROR=""
def read_interface():
    path=Path(__file__).with_name("interface.html")
    if path.is_file():return path.read_text(encoding="utf-8")
    with zipfile.ZipFile(sys.argv[0]) as z:return z.read("interface.html").decode("utf-8")
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def headers_common(self,mime):
        self.send_header("Content-Type",mime);self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY");self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'none'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
    def reply(self,code,payload,mime="application/json; charset=utf-8"):
        data=payload if isinstance(payload,bytes) else json.dumps(payload,ensure_ascii=False).encode("utf-8")
        self.send_response(code);self.headers_common(mime);self.send_header("Content-Length",str(len(data)));self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass
    def stream(self,func):
        self.send_response(200);self.headers_common("application/x-ndjson; charset=utf-8");self.send_header("Connection","close");self.end_headers()
        self.close_connection=True
        def emit(item):
            self.wfile.write((json.dumps(item,ensure_ascii=False)+"\n").encode("utf-8"));self.wfile.flush()
        try:
            func(emit)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:
            try:emit({"type":"error","error":str(e)})
            except (BrokenPipeError,ConnectionResetError):pass
    def host(self):return f"127.0.0.1:{self.server.server_port}"
    def allowed(self):
        return self.headers.get("Host")==self.host() and self.headers.get("X-Abror-Token")==TOKEN and self.headers.get("Origin","http://"+self.host())=="http://"+self.host()
    def phone_status(self):
        code=PHONE.service.code if PHONE else ""
        return {"ready":bool(PHONE),"code":"-".join(code[i:i+4] for i in range(0,len(code),4)), "error":PHONE_ERROR}
    def do_GET(self):
        if self.headers.get("Host")!=self.host():return self.reply(403,{"error":"Ruxsat yo'q."})
        if self.path=="/":return self.reply(200,read_interface().replace("__TOKEN__",TOKEN).encode("utf-8"),"text/html; charset=utf-8")
        if self.path=="/health":return self.reply(200,{"app":"ABROR AI 7.0"})
        if not self.allowed():return self.reply(403,{"error":"Ruxsat yo'q."})
        try:
            if self.path=="/api/state":return self.reply(200,core.public_state(core.state()))
            if self.path=="/api/diagnostics":return self.reply(200,core.diagnostics())
            if self.path=="/api/backup":return self.reply(200,core.backup())
            if self.path=="/api/status":return self.reply(200,core.status())
            if self.path=="/api/phone":return self.reply(200,self.phone_status())
            if self.path=="/api/metrics":return self.reply(200,extras.sys_metrics())
            return self.reply(404,{"error":"Topilmadi."})
        except Exception as e:return self.reply(500,{"error":str(e)})
    def do_POST(self):
        if not self.allowed():return self.reply(403,{"error":"Ruxsat yo'q."})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<0 or size>15_100_000:return self.reply(413,{"error":"Fayl yoki so'rov juda katta."})
            body=json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(body,dict):raise ValueError("JSON noto'g'ri.")
            if self.path=="/api/cancel":return self.reply(200,core.cancel_job(body.get("job")))
            if self.path=="/api/unload":return self.reply(200,core.unload())
            if self.path=="/api/warm":return self.reply(200,core.warm_model())
            if self.path=="/api/vision-stream":return self.stream(lambda emit:core.vision_ask(body,emit))
            if self.path=="/api/chat-stream":return self.stream(lambda emit:core.ask(body,emit))
            if self.path=="/api/chat":return self.reply(200,core.public_state(core.ask(body)))
            if self.path=="/api/state":return self.reply(200,core.public_state(core.update_state(body.get("action"),body)))
            if self.path=="/api/doc":return self.reply(200,core.doc_read(body.get("id")))
            if self.path=="/api/doc-search":return self.reply(200,core.doc_search(body))
            if self.path=="/api/restore":return self.reply(200,core.restore_backup(body))
            if self.path=="/api/file":return self.reply(200,core.extract_file(body.get("name"),body.get("data")))
            if self.path=="/api/create-file":
                name,mime,data=extras.make_file(body)
                return self.reply(200,{"name":name,"mime":mime,"data":base64.b64encode(data).decode("ascii")})
            if self.path=="/api/search":return self.reply(200,core.web_search(body.get("query")))
            if self.path=="/api/pull-stream":return self.stream(lambda emit:core.pull_stream(body.get("model"),emit))
            if self.path=="/api/pull":return self.reply(200,core.pull(body.get("model")))
            if self.path=="/api/speech":return self.reply(200,core.speech(body),"audio/mpeg")
            if self.path=="/api/transcribe":return self.reply(200,desktop_voice.transcribe(body))
            if self.path=="/api/ollama-start":
                if body.get("confirmed") is not True:raise ValueError("Rozilik kerak.")
                return self.reply(200,core.start_ollama())
            if self.path=="/api/stt-setup":
                if body.get("confirmed") is not True:raise ValueError("Rozilik kerak.")
                return self.reply(200,local_stt.prepare())
            if self.path=="/api/app":
                if body.get("confirmed") is not True:raise ValueError("Tasdiqlash kerak.")
                return self.reply(200,core.launch_app(body.get("key")))
            if self.path=="/api/shutdown":
                if body.get("confirmed") is not True:raise ValueError("Tasdiqlash kerak.")
                self.reply(200,{"ok":True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
            return self.reply(404,{"error":"Topilmadi."})
        except (ValueError,TypeError,KeyError,zipfile.BadZipFile) as e:return self.reply(400,{"error":str(e)})
        except Exception as e:return self.reply(502,{"error":str(e)})
def open_window(url,browser=False):
    if os.name=="nt" and not browser:
        roots=[os.environ.get(k) for k in ("LOCALAPPDATA","ProgramFiles","ProgramFiles(x86)")]
        for relative in ("Google/Chrome/Application/chrome.exe","Microsoft/Edge/Application/msedge.exe"):
            for root in roots:
                if root:
                    path=Path(root)/relative
                    if path.is_file():
                        try:subprocess.Popen([str(path),"--app="+url],shell=False);return
                        except OSError:pass
    webbrowser.open(url)
class SingleInstance:
    """The OS releases the lock on exit, including after a crash."""
    def __enter__(self):
        core.DATA.mkdir(parents=True,exist_ok=True)
        self.file=open(core.DATA/"v7.lock","a+b")
        self.file.seek(0,2)
        if self.file.tell()==0:self.file.write(b"0");self.file.flush()
        self.file.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.file,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.acquired=True
        except OSError:self.acquired=False
        return self
    def __exit__(self,*args):self.file.close()
def main():
    global PHONE,PHONE_ERROR
    parser=argparse.ArgumentParser();parser.add_argument("--no-browser",action="store_true");parser.add_argument("--browser",action="store_true");parser.add_argument("--mobile",action="store_true");parser.add_argument("--desktop-only",action="store_true");parser.add_argument("--self-test",action="store_true");args=parser.parse_args()
    if args.self_test:
        return self_test()
    with SingleInstance() as lock:
        info=core.DATA/"v7_port.txt"
        if not lock.acquired:
            if args.mobile:print("Close ABROR AI v7 first, then run START_PHONE.bat.",flush=True);return
            print("ABROR AI v7.0 is already running.",flush=True)
            try:
                port=int(info.read_text())
                if 1024<=port<=65535:
                    url=f"http://127.0.0.1:{port}/"
                    # Only reopen a known V7 localhost service.
                    import urllib.request
                    with urllib.request.urlopen(url+"health",timeout=3) as r:
                        if json.load(r).get("app")=="ABROR AI 7.0" and not args.no_browser:open_window(url,args.browser)
            except Exception:print("Close the existing terminal window and retry.",flush=True)
            return
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as srv:
            url=f"http://127.0.0.1:{srv.server_port}/";info.write_text(str(srv.server_port))
            print("ABROR AI v7.0\nOpen: "+url+"\nClose this terminal or use Chiqish to stop.",flush=True)
            phone=None
            if not args.desktop_only:
                try:
                    phone=mobile.create_server();PHONE=phone
                    threading.Thread(target=phone.serve_forever,daemon=True).start()
                    code=phone.service.code
                    print("PRIVATE PHONE BRIDGE: http://127.0.0.1:8765",flush=True)
                    print("Pairing code: "+ "-".join(code[i:i+4] for i in range(0,len(code),4)),flush=True)
                    print("Keep this terminal open. See TELEFON.txt for private HTTPS connection.",flush=True)
                except OSError as exc:
                    PHONE_ERROR=str(exc);print("Phone bridge could not start: "+str(exc),flush=True)
            if not args.no_browser:threading.Timer(.5,lambda:open_window(url,args.browser)).start()
            try:srv.serve_forever()
            except KeyboardInterrupt:pass
            finally:
                if phone:phone.shutdown();phone.server_close()
                PHONE=None
                try:info.unlink()
                except OSError:pass
def self_test():
    """Isolated checks: bundled runtime/assets/dependencies, no external service."""
    import edge_tts, reportlab, pypdf, faster_whisper
    assert "<html" in read_interface()
    with tempfile.TemporaryDirectory() as td:
        core.DATA=Path(td);core.STATE_FILE=core.DATA/"state_v7.json"
        s=core.state()
        result=core.ask({"id":s["active"],"question":"Salom, JARVIS","assistant":"jarvis"})
        assert core.active_chat(result)["messages"][-1]["role"]=="assistant"
        n,m,b=extras.make_file({"format":"docx","title":"Sinov","content":"Salom"});assert b.startswith(b"PK")
    print("ABROR AI V7 FIX: bundled self-test PASS",flush=True)
if __name__=="__main__":main()
