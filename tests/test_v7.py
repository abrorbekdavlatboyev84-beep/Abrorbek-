"""Local regression tests; no real Ollama/Internet requests."""
import sys, tempfile, unittest, json, threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"source"))
import core, extras, smart, personas

REPEATED="Python dasturlash tilida o'zgaruvchilardan foydalanish kerak, shuningdek o'zgaruvchilarning tushunilishi kerak."
GOOD="## Python nima?\nPython — dasturlash tili.\n\n**Misol:**\n"+chr(96)*3+"python\nprint('Salom')\n"+chr(96)*3
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        data=Path(self.tmp.name)
        self.p1=patch.object(core,"DATA",data);self.p1.start();self.addCleanup(self.p1.stop)
        self.p2=patch.object(core,"STATE_FILE",data/"state_v7.json");self.p2.start();self.addCleanup(self.p2.stop)
        legacy={"chats":[{"id":"abc","title":"V3 suhbat","messages":[{"role":"user","content":"old"},{"role":"assistant","content":"\n".join(f"{i}. {REPEATED}" for i in range(1,8))}]}],"active":"abc","memories":[{"text":"SECRET-MEMORY","id":"mem"}],"tasks":[{"id":"task","title":"SECRET-TASK","done":False}],"prefs":{"memory":True,"voice":"uz-UZ-MadinaNeural"},"model":"qwen3:1.7b"}
        self.original=json.dumps(legacy)
        (data/"state_v5.json").write_text(self.original)
        core.state()
    def test_migration(self):
        self.assertEqual(core.state()["prefs"]["profile"],"flow")
        self.assertEqual(core.state()["prefs"]["voice"],"uz-UZ-MadinaNeural")
        core.update_state("new",{})
        self.assertEqual((core.DATA/"state_v5.json").read_text(),self.original)
        self.assertEqual(len(core.state()["chats"]),2)
    def test_loop_and_retry(self):
        core.update_state("prefs",{"profile":"eco"})
        calls=[];events=[]
        def fake(path,payload,emit):
            calls.append(payload)
            if len(calls)==1:
                for i in range(1,8):emit({"message":{"content":f"{i}. {REPEATED}\n"}})
            else:emit({"message":{"content":GOOD}})
            emit({"done":True})
        with patch.object(core,"stream_ollama",side_effect=fake):
            r=core.ask({"question":"Python nima?"},events.append)
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[0]["keep_alive"],0)
        self.assertEqual(calls[0]["options"]["num_ctx"],2048)
        self.assertGreater(calls[1]["options"]["repeat_penalty"],calls[0]["options"]["repeat_penalty"])
        self.assertFalse(calls[0]["think"])
        self.assertFalse(any(m["content"].startswith("1. ") for m in calls[0]["messages"]))
        self.assertEqual(core.active_chat(r)["messages"][-1]["content"],GOOD)
        self.assertTrue(any(e["type"]=="replace" for e in events))
    def test_persistent_loop(self):
        def fake(path,payload,emit):
            for i in range(1,8):emit({"message":{"content":f"{i}. {REPEATED}\n"}})
            emit({"done":True})
        with patch.object(core,"stream_ollama",side_effect=fake):
            r=core.ask({"question":"Python nima?"})
        msg=core.active_chat(r)["messages"][-1]
        self.assertEqual(msg["quality"],"repetition")
        self.assertEqual(msg["content"].count(REPEATED),1)
        self.assertTrue(msg["warning"])
    def test_cloud_privacy(self):
        calls=[]
        def fake(path,payload,emit):
            calls.append(payload);emit({"message":{"content":"Salom!"},"done":True})
        with patch.object(core,"stream_ollama",side_effect=fake):
            with self.assertRaises(ValueError):core.ask({"question":"Q","cloud":True})
            with self.assertRaises(ValueError):core.ask({"question":"Q","cloud":True,"cloud_confirmed":True,"attachment":{"name":"private","text":"secret"}})
            r=core.ask({"question":"Reja tuz","cloud":True,"cloud_confirmed":True})
        self.assertEqual(len(calls),1)
        self.assertEqual(len(calls[0]["messages"]),2)
        self.assertNotIn("SECRET",json.dumps(calls))
        self.assertNotIn("options",calls[0])
        self.assertEqual(core.active_chat(r)["messages"][-1]["engine"],"cloud")
    def test_cancel(self):
        job="cancel-test-0001";events=[]
        before=core.STATE_FILE.read_bytes()
        def fake(path,payload,emit):
            emit({"message":{"content":"Partial..."}})
            self.assertTrue(core.cancel_job(job)["accepted"])
            emit({"message":{"content":"Not saved"},"done":True})
        with patch.object(core,"stream_ollama",side_effect=fake):
            core.ask({"question":"Python nima?","job":job},events.append)
        self.assertEqual(events[-1]["type"],"cancelled")
        self.assertEqual(core.STATE_FILE.read_bytes(),before)
        self.assertFalse(core.cancel_job(job)["accepted"])
        self.assertFalse(core.AI_LOCK.locked())
    def test_good_distinct_content(self):
        self.assertIsNone(core.loop_cut(GOOD))
        self.assertIsNone(core.loop_cut("1. Turli gaplardan iborat matn.\n2. Ikkinchisi boshqa mazmunga ega."))
        self.assertIsNotNone(core.loop_cut(("Bu sakkizdan ortiq so'zli aynan shu takroriy gap namunasidir. ")*3))
    def test_ram_unload(self):
        with patch.object(core,"ollama",return_value={"done":True}) as call:
            core.unload()
        self.assertEqual(call.call_args.args[1]["keep_alive"],0)
    def test_file(self):
        name,mime,content=extras.make_file({"title":"Test","format":"docx","content":"Salom, Abrorbek!"})
        import base64
        r=core.extract_file(name,base64.b64encode(content).decode())
        self.assertIn("Salom, Abrorbek!",r["text"])
    def test_safe_calculation_and_offline(self):
        self.assertEqual(smart.calculate("(125+75)/4"),"50")
        self.assertEqual(smart.calculate("15% i 240"),"36")
        for exp in ("__import__('os').system('whoami')","2**9999999","[x for x in range(1000)]","1/0","100**100"):
            with self.assertRaises(ValueError):smart.calculate(exp)
        with patch.object(core,"stream_ollama",side_effect=AssertionError("Model must not be called")):
            r=core.ask({"question":"Hisobla: 10*12"})
            self.assertIn("120",core.active_chat(r)["messages"][-1]["content"])
            self.assertEqual(core.active_chat(r)["messages"][-1]["engine"],"offline")
            r=core.ask({"question":"Vazifalarim"})
            self.assertIn("SECRET-TASK",core.active_chat(r)["messages"][-1]["content"])
    def test_library_and_privacy(self):
        core.update_state("doc-add",{"name":"Fizika.pdf","text":"Elektronika darsi. Om qonuni: U = I * R."})
        core.update_state("doc-add",{"name":"Python.docx","text":"Python dasturlash tili va o'zgaruvchilar."})
        s=core.state()
        self.assertEqual(len(s["documents"]),2)
        self.assertNotIn("text",core.public_state(s)["documents"][0])
        self.assertEqual(core.doc_read(s["documents"][0]["id"])["name"],"Fizika.pdf")
        with self.assertRaises(ValueError):core.update_state("doc-add",{"name":"copy","text":"Elektronika darsi. Om qonuni: U = I * R."})
        hits=core.doc_search({"query":"Om qonuni"})["hits"]
        self.assertEqual(hits[0]["name"],"Fizika.pdf")
        with self.assertRaises(ValueError):core.ask({"question":"Om qonuni","library":True,"cloud":True,"cloud_confirmed":True})
        with self.assertRaises(ValueError):core.ask({"question":"Om qonuni","library":True,"web":True})
        calls=[]
        def fake(path,payload,emit):
            calls.append(payload);emit({"message":{"content":"Om qonuni [H1]."},"done":True,"eval_count":4,"eval_duration":2000000000})
        with patch.object(core,"stream_ollama",side_effect=fake):
            events=[];r=core.ask({"question":"Om qonuni","library":True},events.append)
        self.assertIn("U = I * R",calls[0]["messages"][0]["content"])
        self.assertNotIn("text",events[-1]["state"]["documents"][0])
        answer=core.active_chat(r)["messages"][-1]
        self.assertEqual(answer["documents"][0]["name"],"Fizika.pdf")
        self.assertEqual(answer["speed"],2.0)
        with patch.object(core,"stream_ollama",side_effect=AssertionError("No document hit: no model")):
            r=core.ask({"question":"Qwertyuiopz","library":True})
            self.assertIn("topilmadi",core.active_chat(r)["messages"][-1]["content"])
        core.update_state("doc-delete",{"id":s["documents"][0]["id"]})
        self.assertEqual(len(core.state()["documents"]),1)
    def test_backup_merge(self):
        core.update_state("doc-add",{"name":"test.txt","text":"test hujjati"})
        core.update_state("remember",{"text":"Eslab qolish"})
        b=core.backup()
        core.update_state("forget",{"id":core.state()["memories"][-1]["id"]})
        core.update_state("doc-delete",{"id":core.state()["documents"][0]["id"]})
        with self.assertRaises(ValueError):core.restore_backup({"backup":b})
        r=core.restore_backup({"backup":b,"confirmed":True})
        self.assertEqual(r["imported"],{"chats":0,"memories":1,"tasks":0,"documents":1})
        r=core.restore_backup({"backup":b,"confirmed":True})
        self.assertEqual(r["imported"]["documents"],0)
        self.assertEqual(r["imported"]["memories"],0)
        invalid={"format":"ABROR_AI_V4_BACKUP","state":{"memories":[{"id":"new","text":"valid"},{"id":"bad","text":""}]}}
        before=core.STATE_FILE.read_bytes()
        with self.assertRaises(ValueError):core.restore_backup({"backup":invalid,"confirmed":True})
        self.assertEqual(before,core.STATE_FILE.read_bytes())
    def test_styles(self):
        core.update_state("prefs",{"style":"code"})
        calls=[]
        def fake(path,payload,emit):
            calls.append(payload);emit({"message":{"content":"Misol"},"done":True})
        with patch.object(core,"stream_ollama",side_effect=fake):
            r=core.ask({"question":"C++ da misol yoz"})
        self.assertIn(smart.STYLES["code"],calls[0]["messages"][0]["content"])
        self.assertEqual(core.active_chat(r)["messages"][-1]["style"],"code")
    def test_transport_cancellation(self):
        import time
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        waiting=threading.Event();release=threading.Event()
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200);self.send_header("Content-Type","application/x-ndjson");self.end_headers()
                waiting.set();release.wait(5)
        srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);threading.Thread(target=srv.serve_forever,daemon=True).start()
        events=[];errors=[]
        def run():
            try:core.ask({"question":"Test savol","job":"test-cancel-v4"},events.append)
            except Exception as exc:errors.append(exc)
        try:
            with patch.object(core,"OLLAMA",f"http://127.0.0.1:{srv.server_port}"):
                t=threading.Thread(target=run,daemon=True);t.start()
                self.assertTrue(waiting.wait(2));t0=time.monotonic()
                self.assertTrue(core.cancel_job("test-cancel-v4")["accepted"])
                t.join(1.5)
                self.assertFalse(t.is_alive())
                self.assertLess(time.monotonic()-t0,1.5)
                self.assertEqual(errors,[])
                self.assertEqual(events[-1]["type"],"cancelled")
        finally:release.set();srv.shutdown();srv.server_close()
    def test_persona_roles_and_offline(self):
        for key in personas.ASSISTANTS:
            with patch.object(core,"stream_ollama",side_effect=AssertionError("Offline greeting does not need model")):
                r=core.ask({"question":"Salom","assistant":key})
            m=core.active_chat(r)["messages"][-1]
            self.assertEqual(m["assistant"],key)
            self.assertEqual(m["content"],personas.ASSISTANTS[key]["greeting"])
        with patch.object(extras,"sys_metrics",return_value={"cpu":12,"ram_total":8*1024**3,"ram_used":6*1024**3,"disk_free":10*1024**3}):
            r=core.ask({"question":"tizimni tekshir","assistant":"friday"})
        m=core.active_chat(r)["messages"][-1]
        self.assertIn("6.0 GB / 8.0 GB",m["content"]);self.assertIn("12%",m["content"]);self.assertEqual(m["engine"],"offline")
        with self.assertRaises(ValueError):core.ask({"question":"hi","assistant":"fake"})
        calls=[]
        def fake(path,payload,emit):calls.append(payload);emit({"message":{"content":"Texnik javob."},"done":True})
        with patch.object(core,"stream_ollama",side_effect=fake):
            core.ask({"question":"Python xatoni tushuntir","assistant":"friday"})
        self.assertIn("FRIDAY",calls[0]["messages"][0]["content"])
        self.assertIn("Technical assistant",calls[0]["messages"][0]["content"])
    def test_vision_local_and_consent(self):
        image="/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAQABADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDjaKKK9Q8c/9k="
        with self.assertRaises(ValueError):core.vision_ask({"image":image})
        with self.assertRaises(ValueError):core.vision_ask({"image":image,"confirmed":True,"cloud":True})
        with self.assertRaises(ValueError):core.vision_ask({"image":"not base64","confirmed":True})
        calls=[];events=[]
        def fake(path,payload,emit):
            calls.append(payload);emit({"message":{"content":"A blue square."},"done":True})
        with patch.object(core,"status",return_value={"connected":True,"models":[personas.VISION_MODEL]}),patch.object(core,"ollama",return_value={"models":[]}),patch.object(core,"stream_ollama",side_effect=fake):
            r=core.vision_ask({"question":"What is visible?","image":image,"confirmed":True},events.append)
        self.assertEqual(calls[0]["model"],personas.VISION_MODEL);self.assertEqual(calls[0]["keep_alive"],0)
        self.assertEqual(calls[0]["messages"][0]["images"],[image])
        m=core.active_chat(r)["messages"][-1];self.assertEqual(m["assistant"],"edith");self.assertEqual(m["engine"],"vision")
        self.assertNotIn(image,core.STATE_FILE.read_text());self.assertEqual(events[-1]["type"],"done")
    def test_vision_install_missing(self):
        image="/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAQABADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDjaKKK9Q8c/9k="
        with patch.object(core,"status",return_value={"connected":True,"models":[]}),patch.object(core,"stream_ollama",side_effect=AssertionError("Model not installed")):
            with self.assertRaises(RuntimeError):core.vision_ask({"image":image,"confirmed":True})
        self.assertFalse(core.AI_LOCK.locked())
    def test_flow_memory_guard_and_warm(self):
        low={"ram_total":8*1024**3,"ram_used":7.3*1024**3}
        high={"ram_total":8*1024**3,"ram_used":4.2*1024**3}
        with patch.object(extras,"sys_metrics",return_value=low):
            self.assertEqual(core.keep_alive_for("flow","qwen3:1.7b"),0)
            with self.assertRaises(ValueError):core.warm_model()
        with patch.object(extras,"sys_metrics",return_value=high):
            self.assertEqual(core.keep_alive_for("flow","qwen3:1.7b"),"120s")
            self.assertEqual(core.keep_alive_for("eco","qwen3:1.7b"),0)
            self.assertEqual(core.keep_alive_for("flow","qwen3:4b-instruct"),0)
            with patch.object(core,"status",return_value={"connected":True,"models":["qwen3:1.7b"]}),patch.object(core,"ollama",return_value={"done":True}) as call:
                core.warm_model()
                self.assertEqual(call.call_args.args[0],"/api/generate")
                self.assertEqual(call.call_args.args[1]["keep_alive"],"120s")
                self.assertNotIn("prompt",call.call_args.args[1])
        self.assertFalse(core.AI_LOCK.locked())
    def test_flow_chat_real_history_and_metrics(self):
        calls=[];events=[]
        def fake(path,payload,emit):
            calls.append(payload)
            emit({"message":{"content":"Python tilida ro'yxatlar mavjud."}})
            emit({"done":True,"load_duration":500000000,"eval_count":10,"eval_duration":2000000000,"prompt_eval_count":86})
        with patch.object(core,"stream_ollama",side_effect=fake),patch.object(extras,"sys_metrics",return_value={"ram_total":8*1024**3,"ram_used":4*1024**3}):
            core.ask({"question":"Python ro'yxati nima?","assistant":"jarvis"})
            r=core.ask({"question":"Bunga misol ber","assistant":"friday","spoken":True},events.append)
        self.assertEqual(calls[-1]["keep_alive"],"120s")
        self.assertIn("Python ro'yxati nima?",[m["content"] for m in calls[-1]["messages"]])
        self.assertIn("JARVIS",calls[-1]["messages"][-2]["content"])
        m=core.active_chat(r)["messages"][-1]
        self.assertEqual(m["load_seconds"],.5);self.assertEqual(m["prompt_tokens"],86)
        self.assertEqual(m["speed"],5);self.assertTrue(m["warm"])
        self.assertGreaterEqual(m["first_token"],0)
        self.assertLess(next(i for i,e in enumerate(events) if e["type"]=="first_token"),next(i for i,e in enumerate(events) if e["type"]=="delta"))
    def test_flow_offline_conversation(self):
        with patch.object(core,"stream_ollama",side_effect=AssertionError("No inference needed")):
            r=core.ask({"question":"qandaysan"})
            self.assertIn("Abrorbek",core.active_chat(r)["messages"][-1]["content"])
            r=core.ask({"question":"oldingi savolim nima"})
            self.assertIn("qandaysan",core.active_chat(r)["messages"][-1]["content"])
            r=core.ask({"question":"oxirgi javobni takrorla"})
            self.assertIn("qandaysan",core.active_chat(r)["messages"][-1]["content"])
    def test_flow_adaptive_limits(self):
        normal=core.request_options("flow",False,0,"talk",False,"Salom")
        spoken=core.request_options("flow",False,0,"talk",True,"Salom")
        detail=core.request_options("flow",False,0,"talk",False,"Batafsil tushuntir")
        self.assertLess(spoken["num_predict"],normal["num_predict"])
        self.assertGreater(detail["num_predict"],normal["num_predict"])
        self.assertEqual(normal["num_ctx"],2048)
        self.assertEqual(core.request_options("flow",True,0)["num_ctx"],3072)
    def test_flow_history_bounded_and_privacy(self):
        pairs=[]
        for i in range(9):
            pairs.extend([{"role":"user","content":"Question "+str(i)+" "+("x"*300)},{"role":"assistant","content":"Answer "+str(i)+" "+("y"*900),"assistant":"jarvis"}])
        pairs.extend([{"role":"user","content":"PRIVATE","file":"private.docx"},{"role":"assistant","content":"PRIVATE-ANSWER"}])
        history=core.conversation_history(pairs,"flow","Answer","friday")
        self.assertLessEqual(sum(len(m["content"]) for m in history),1700)
        self.assertNotIn("PRIVATE",json.dumps(history));self.assertIn("Question 8",json.dumps(history))
        self.assertEqual(history[0]["role"],"user")
    def test_flow_http_api(self):
        import main, urllib.request, urllib.error
        from http.server import ThreadingHTTPServer
        with ThreadingHTTPServer(("127.0.0.1",0),main.Handler) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            base=f"http://127.0.0.1:{server.server_port}"
            try:
                with urllib.request.urlopen(base+"/health",timeout=2) as r:self.assertEqual(json.load(r)["app"],"ABROR AI 7.0")
                def post(path,data,token=True):
                    headers={"Content-Type":"application/json"}
                    if token:headers["X-Abror-Token"]=main.TOKEN
                    req=urllib.request.Request(base+path,json.dumps(data).encode(),headers)
                    return urllib.request.urlopen(req,timeout=3)
                with self.assertRaises(urllib.error.HTTPError) as ex:post("/api/warm",{},False)
                self.assertEqual(ex.exception.code,403)
                with patch.object(core,"warm_model",return_value={"message":"Tayyor"}) as warm:
                    with post("/api/warm",{}) as r:self.assertEqual(json.load(r)["message"],"Tayyor")
                    warm.assert_called_once()
                with post("/api/chat-stream",{"question":"rahmat","assistant":"jarvis"}) as r:
                    events=[json.loads(line) for line in r]
                self.assertEqual(events[-1]["type"],"done")
                self.assertTrue(any(e["type"]=="first_token" for e in events))
                self.assertIn("Arzimaydi",next(e["text"] for e in events if e["type"]=="delta"))
            finally:server.shutdown();thread.join(2)
    def test_phone_pairing_privacy_and_chat(self):
        import mobile, urllib.request, urllib.error
        with mobile.create_server(0) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            base=f"http://127.0.0.1:{server.server_port}"
            def post(path,data,token="",origin=None,host=None):
                headers={"Content-Type":"application/json"}
                if token:headers["Authorization"]="Bearer "+token
                if origin:headers["Origin"]=origin
                if host:headers["Host"]=host
                req=urllib.request.Request(base+path,json.dumps(data).encode(),headers)
                return urllib.request.urlopen(req,timeout=4)
            try:
                with urllib.request.urlopen(base+"/",timeout=2) as r:self.assertIn(b"JARVIS Mobile",r.read())
                with self.assertRaises(urllib.error.HTTPError) as e:post("/history",{})
                self.assertEqual(e.exception.code,403)
                with self.assertRaises(urllib.error.HTTPError) as e:post("/pair",{"code":"INVALID"})
                self.assertEqual(e.exception.code,403)
                with self.assertRaises(urllib.error.HTTPError) as e:post("/pair",{"code":server.service.code},origin="https://unrelated.example")
                self.assertEqual(e.exception.code,403)
                with post("/pair",{"code":server.service.code},origin="https://laptop.private.ts.net:8443",host="laptop.private.ts.net:8443") as r:pair=json.load(r)
                token=pair["token"];self.assertEqual(pair["messages"],[])
                self.assertEqual(core.state()["active"],"abc")
                self.assertNotIn("SECRET",json.dumps(pair))
                with self.assertRaises(urllib.error.HTTPError) as e:post("/api/app",{"key":"notepad"},token)
                self.assertEqual(e.exception.code,404)
                with self.assertRaises(urllib.error.HTTPError) as e:post("/speech",{"text":"hi"},token)
                self.assertEqual(e.exception.code,400)
                with self.assertRaises(urllib.error.HTTPError) as e:post("/chat",{"question":"news","web":True},token)
                self.assertEqual(e.exception.code,400)
                with post("/chat",{"question":"Salom","assistant":"jarvis"},token) as r:items=[json.loads(line) for line in r]
                self.assertEqual(items[-1]["type"],"done")
                self.assertNotIn("state",items[-1]);self.assertEqual(len(items[-1]["messages"]),2)
                self.assertNotIn("SECRET",json.dumps(items))
                self.assertEqual(core.active_chat(core.state(),"abc")["messages"][0]["content"],"old")
                with post("/logout",{},token) as r:self.assertTrue(json.load(r)["ok"])
                with self.assertRaises(urllib.error.HTTPError) as e:post("/history",{},token)
                self.assertEqual(e.exception.code,403)
            finally:server.shutdown();t.join(2)
if __name__=="__main__":unittest.main(verbosity=2)
