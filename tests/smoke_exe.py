"""Run the actual packaged Windows process and inspect its authenticated HTTP endpoints."""
import json, os, pathlib, subprocess, tempfile, time, urllib.request, re
with tempfile.TemporaryDirectory() as td:
    env=os.environ.copy();env["LOCALAPPDATA"]=td
    exe=pathlib.Path("dist/ABROR_AI_v7_FIX.exe").resolve()
    process=subprocess.Popen([str(exe),"--no-browser","--desktop-only"],env=env)
    try:
        portfile=pathlib.Path(td)/"ABROR_AI"/"v7_port.txt"
        for _ in range(180):
            if process.poll() is not None:raise RuntimeError("EXE exited unexpectedly")
            if portfile.exists():break
            time.sleep(1)
        else:raise RuntimeError("EXE did not start")
        url="http://127.0.0.1:"+portfile.read_text().strip()
        with urllib.request.urlopen(url+"/",timeout=10) as r:html=r.read().decode()
        token=re.search(r"TOKEN\s*=\s*['\"]([^'\"]+)",html).group(1)
        print("UI served correctly")
        q=urllib.request.Request(url+"/api/state",headers={"X-Abror-Token":token})
        with urllib.request.urlopen(q,timeout=10) as r:s=json.load(r)
        assert s["active"]
        request=urllib.request.Request(url+"/api/chat-stream",data=json.dumps({"id":s["active"],"question":"Salom JARVIS","assistant":"jarvis"}).encode(),headers={"X-Abror-Token":token,"Content-Type":"application/json"})
        with urllib.request.urlopen(request,timeout=15) as r:events=[json.loads(x) for x in r]
        assert events[-1]["type"]=="done"
        shutdown=urllib.request.Request(url+"/api/shutdown",data=b'{"confirmed":true}',headers={"X-Abror-Token":token,"Content-Type":"application/json"})
        urllib.request.urlopen(shutdown,timeout=10).close()
        assert process.wait(timeout=30)==0
        print("EXE HTTP and offline greeting PASS")
    finally:
        if process.poll() is None:process.terminate();process.wait(timeout=30)
