"""Loopback-only local web workbench. No third-party server or MCP."""
from __future__ import annotations
import argparse, hmac, json, mimetypes, os, secrets, sys, threading, webbrowser, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from engine import Engine, ToolError

WEB=Path(__file__).resolve().parent.parent/"web"
LOCAL_PROVIDERS={"local-ollama":"http://127.0.0.1:11434/v1/chat/completions","local-lmstudio":"http://127.0.0.1:1234/v1/chat/completions"}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def local_model(req):
    url=LOCAL_PROVIDERS.get(req.get("provider"))
    model=req.get("model")
    messages=req.get("messages")
    tools=req.get("tools")
    cap=req.get("max_tokens",512)
    if not url or not isinstance(model,str) or not 1<=len(model)<=200 or not isinstance(messages,list) or not 1<=len(messages)<=100 or cap not in (128,256,512,1024):raise ToolError("Invalid local model request")
    if tools is not None and (not isinstance(tools,list) or not 1<=len(tools)<=3):raise ToolError("Invalid tool definitions")
    body={"model":model,"messages":messages,"max_tokens":cap,"stream":False}
    if tools:body["tools"]=tools;body["tool_choice"]="auto"
    request=urllib.request.Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"},method="POST")
    # No proxy and no external redirects; fixed loopback destinations only.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(request,timeout=90) as resp:raw=resp.read(1_048_577)
    except (urllib.error.URLError,TimeoutError) as e:raise ToolError("Local model server unavailable: "+str(e)) from None
    if len(raw)>1_048_576:raise ToolError("Local response too large")
    payload=json.loads(raw)
    try:message=payload["choices"][0]["message"]
    except (KeyError,IndexError,TypeError):raise ToolError("Local server returned no model message")
    calls=[]
    for i,c in enumerate(message.get("tool_calls") or []):
        if i>=16:break
        f=c.get("function") or {}
        if not isinstance(f.get("name"),str):continue
        a=f.get("arguments",{})
        calls.append({"id":str(c.get("id") or f"local_{i}"),"name":f["name"],"arguments":a if isinstance(a,str) else json.dumps(a)})
    return {"text":str(message.get("content") or ""),"toolCalls":calls,"usage":payload.get("usage"),"model":payload.get("model",model)}
class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self, addr, engine):
        super().__init__(addr,Handler);self.engine=engine;self.token=secrets.token_urlsafe(32)
        self.origin=f"http://127.0.0.1:{self.server_port}"
class Handler(BaseHTTPRequestHandler):
    server_version="AIToolLab/2"
    def log_message(self,*args): pass
    def send_bytes(self,code,data,mime):
        self.send_response(code);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer");self.send_header("Cross-Origin-Resource-Policy","same-origin")
        # Browser provider connections only to fixed lab provider domains, never arbitrary scripts.
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self' https://api.groq.com https://openrouter.ai https://api.mistral.ai https://ollama.com https://router.huggingface.co https://api.aionlabs.ai https://generativelanguage.googleapis.com https://api.cloudflare.com; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass
    def reply(self,code,val):self.send_bytes(code,json.dumps(val,ensure_ascii=False).encode("utf-8"),"application/json; charset=utf-8")
    def host_ok(self):return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}" and self.headers.get("Origin",self.server.origin)==self.server.origin
    def do_GET(self):
        if not self.host_ok():return self.reply(403,{"error":"Loopback origin required"})
        path=urlsplit(self.path).path
        if path=="/api/session":
            if self.headers.get("Sec-Fetch-Site") not in (None,"same-origin","none"):return self.reply(403,{"error":"Same origin required"})
            return self.reply(200,{"token":self.server.token,"workspace":str(self.server.engine.root),"runtime":self.server.engine.discover()["runtime"]})
        file=WEB/("index.html" if path=="/" else path.lstrip("/"))
        if not file.resolve().is_relative_to(WEB) or not file.is_file():return self.reply(404,{"error":"Not found"})
        mime=mimetypes.guess_type(file)[0] or "application/octet-stream"
        if file.suffix==".js":mime="text/javascript"
        return self.send_bytes(200,file.read_bytes(),mime)
    def do_POST(self):
        if not self.host_ok() or not hmac.compare_digest(self.headers.get("X-Lab-Session",""),self.server.token):return self.reply(403,{"error":"Local session required"})
        try:
            if self.headers.get("Content-Type","").split(";")[0]!="application/json": raise ToolError("Expected JSON")
            length=int(self.headers.get("Content-Length","0"))
            if not 1<=length<=650_000:raise ToolError("Invalid request size")
            req=json.loads(self.rfile.read(length))
            if not isinstance(req,dict):raise ToolError("Expected object")
            if self.path=="/api/discover":result=self.server.engine.discover(req.get("query",""))
            elif self.path=="/api/describe":result=self.server.engine.describe(req.get("name",""))
            elif self.path=="/api/invoke":result=self.server.engine.invoke(req.get("name",""),req.get("arguments",{}))
            elif self.path=="/api/local-model":result=local_model(req)
            elif self.path=="/api/bridge/poll":result=self.server.engine.bridge.poll(req.get("client"),req.get("metadata"))
            elif self.path=="/api/bridge/event":result=self.server.engine.bridge.event(req.get("client"),req.get("kind"),req.get("data"),req.get("event_id"))
            elif self.path=="/api/bridge/events":result=self.server.engine.bridge.since(req.get("after",0),req.get("limit",50))
            else:return self.reply(404,{"error":"Unknown API"})
            return self.reply(200,{"result":result})
        except (ToolError,ValueError,TypeError,OSError) as e:return self.reply(400,{"error":str(e)[:1500]})
        except Exception:return self.reply(500,{"error":"Native operation failed unexpectedly; inspect local runtime."})
def main():
    p=argparse.ArgumentParser();p.add_argument("--workspace",required=True);p.add_argument("--godot");p.add_argument("--ultra");p.add_argument("--port",type=int,default=8765);p.add_argument("--no-browser",action="store_true");p.add_argument("--allow-local-remote",action="store_true",help="Use a local bare Git remote for development testing")
    a=p.parse_args();engine=Engine(a.workspace,a.godot,a.ultra,a.allow_local_remote)
    with Server(("127.0.0.1",a.port),engine) as srv:
        print(f"AI ToolLab: {srv.origin}\nWorkspace: {engine.root}",flush=True)
        if not a.no_browser:threading.Timer(.5,lambda:webbrowser.open(srv.origin)).start()
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
if __name__=="__main__":main()
