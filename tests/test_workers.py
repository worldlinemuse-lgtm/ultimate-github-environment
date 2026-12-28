"""Two independent workers, two model fixtures, real Git exchange through a bare remote."""
import sys, subprocess, json, tempfile, threading, shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"native"))
import server
from engine import Engine
from server import Server

def git(cwd,*args):
    return subprocess.check_output(["git","-C",str(cwd),*args],stderr=subprocess.DEVNULL,text=True).strip()

class Model(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        model=body["model"]
        messages=body["messages"]
        history=[x for x in messages if x["role"]=="tool"]
        if model=="gamma-fixture" and history:
            answer={"content":"Unable to complete the tool call."}
        elif len(history)>=2:
            receipt=json.loads(history[-1]["content"])
            assert receipt["result"]==[42],receipt
            answer={"content":model+" inspected arithmetic; result 42."}
        elif len(history)==1:
            assert "unavailable tool" in json.loads(history[-1]["content"])["error"]
            answer={"tool_calls":[{"id":"math","function":{"name":"invoke_tool","arguments":json.dumps({"name":"lab.calculate","arguments_json":json.dumps({"expressions":["6*7"]})})}}]}
        else:
            answer={"tool_calls":[{"id":"forbidden","function":{"name":"invoke_tool","arguments":json.dumps({"name":"files.write","arguments_json":json.dumps({"path":"should-not-exist.txt","content":"bad"})})}}]}
        data=json.dumps({"model":model,"choices":[{"message":answer}]}).encode()
        self.send_response(200);self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1",0),Model) as fixture:
    base=Path(tmp);origin=base/"remote.git";origin.mkdir();git(origin,"init","--bare","--initial-branch=main")
    seed=base/"seed";seed.mkdir();git(seed,"init","-b","main")
    def identity(p):
        git(p,"config","user.name","Worker fixture");git(p,"config","user.email","worker@example.invalid")
    identity(seed)
    (seed/".gitignore").write_text(".aitoollab/\n")
    (seed/"hello.txt").write_text("42\n")
    git(seed,"add",".");git(seed,"commit","-m","initial")
    git(seed,"remote","add","origin",str(origin));git(seed,"push","origin","main")
    for actor in ("alpha","beta","gamma"):
        r=Engine(seed,allow_local_remote=True).invoke("tasks.submit",dict(author="test",target=actor,prompt="Independently calculate 6*7"))
        assert r["status"]=="ok"
    git(seed,"add","coordination");git(seed,"commit","-m","three tasks");git(seed,"push","origin","main")
    server.LOCAL_PROVIDERS["local-ollama"]=f"http://127.0.0.1:{fixture.server_port}/v1/chat/completions"
    threading.Thread(target=fixture.serve_forever,daemon=True).start()
    # Clone all workers before any writes a receipt.
    for actor in ("alpha","beta","gamma"):
        git(base,"clone",str(origin),actor);identity(base/actor)
    for actor in ("alpha","beta","gamma"):
        engine=Engine(base/actor,allow_local_remote=True)
        with Server(("127.0.0.1",0),engine) as host:
            threading.Thread(target=host.serve_forever,daemon=True).start()
            command=["node",str(ROOT/"scripts/worker.mjs"),"--origin",host.origin,"--actor",actor,"--model",actor+"-fixture","--sync","--publish"]
            try:
                r=subprocess.run(command,capture_output=True,text=True,check=True,timeout=60)
                assert json.loads(r.stdout)["receipts"][0]["status"]==("failed" if actor=="gamma" else "completed"),r.stdout
                again=subprocess.check_output(command,text=True,timeout=60)
                assert json.loads(again)["receipts"]==[],again
            finally:host.shutdown()
    git(seed,"pull","--ff-only","origin","main")
    tasks=Engine(seed).invoke("tasks.list",{})["tasks"]
    assert not (seed/"should-not-exist.txt").exists()
    assert len(tasks)==3 and all(t["state"]==("failed" if t["target"]=="gamma" else "completed") for t in tasks),tasks
    for t in tasks:
        data=json.loads((seed/t["receipts"][0]["path"]).read_text())
        assert data["model"]==t["target"]+"-fixture"
        if t["target"]=="gamma":
            assert data["tools"]==[] and "Unable" in data["text"]
        else:
            assert data["tools"]==["lab.calculate"]
            assert "result 42" in data["text"]
    fixture.shutdown()
    print("PASS two successful named workers and one failed worker, independent scripted model identities, real tools and Git-published results, no repeat on restart")
