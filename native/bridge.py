"""Bounded local, bidirectional Godot transport. Events are data, not executable code."""
from __future__ import annotations
import collections, json, re, threading, time, uuid
class BridgeError(ValueError): pass
class BridgeHub:
    def __init__(self):
        self.lock=threading.RLock();self.clients={};self.events=collections.deque(maxlen=256);self.commands={};self.seq=0
    def _id(self,x):
        if not isinstance(x,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",x):raise BridgeError("Invalid client identifier")
        return x
    def _data(self,x,limit=18000):
        if not isinstance(x,dict) or len(json.dumps(x,ensure_ascii=False))>limit:raise BridgeError("Invalid/oversized bridge data")
        return x
    def _prune(self):
        now=time.monotonic()
        for c in list(self.clients):
            if now-self.clients[c]["seen"]>120:
                self.clients.pop(c);self.commands.pop(c,None)
        for c in list(self.commands):
            self.commands[c]=[x for x in self.commands[c] if now-x["queued"]<120]
    def poll(self,client,metadata=None):
        client=self._id(client);metadata=self._data(metadata or {},2000)
        with self.lock:
            self._prune()
            if client not in self.clients and len(self.clients)>=32:raise BridgeError("Client capacity reached")
            self.clients[client]={"seen":time.monotonic(),"metadata":metadata}
            return {"commands":[{k:v for k,v in x.items() if k!="queued"} for x in self.commands.get(client,[])[:12]]}
    def event(self,client,kind,data,event_id=None):
        client=self._id(client);data=self._data(data)
        if kind not in {"request_ai","command_result","observation","online","ai_response"}:raise BridgeError("Unknown event kind")
        if event_id is not None:self._id(event_id)
        if kind=="request_ai" and (not isinstance(data.get("prompt"),str) or not 1<=len(data["prompt"])<=6000):raise BridgeError("request_ai requires prompt")
        with self.lock:
            self._prune()
            if client not in self.clients:raise BridgeError("Client must poll first")
            if event_id:
                for event in self.events:
                    if event["client"]==client and event["id"]==event_id:return {"status":"duplicate","seq":event["seq"]}
            if kind=="command_result":
                cid=data.get("command_id")
                pending=self.commands.get(client,[])
                if not any(x["id"]==cid for x in pending):raise BridgeError("Unknown or expired command")
                self.commands[client]=[x for x in pending if x["id"]!=cid]
            self.seq+=1
            event={"seq":self.seq,"id":event_id or uuid.uuid4().hex,"client":client,"kind":kind,"data":data,"time":time.time()}
            self.events.append(event)
            return {"status":"ok","seq":self.seq}
    def list_clients(self):
        with self.lock:
            self._prune();return {"clients":[{"id":k,"metadata":v["metadata"],"age_seconds":round(time.monotonic()-v["seen"],2)} for k,v in self.clients.items()]}
    def since(self,after=0,limit=50):
        if type(after)!=int or after<0 or type(limit)!=int or not 1<=limit<=50:raise BridgeError("Invalid event cursor")
        with self.lock:
            oldest=self.events[0]["seq"] if self.events else self.seq+1
            ev=[e for e in self.events if e["seq"]>after][:limit]
            return {"events":ev,"next":ev[-1]["seq"] if ev else max(after,self.seq),"missed":after<oldest-1}
    def command(self,client,operation,arguments):
        client=self._id(client);arguments=self._data(arguments,12000)
        if operation not in {"snapshot","set_property","ai_response","save_scene"}:raise BridgeError("Unsupported live operation")
        if operation=="set_property":
            if set(arguments)!={"node","property","value"}:raise BridgeError("set_property requires node/property/value")
            n=arguments["node"];p=arguments["property"]
            if not isinstance(n,str) or not n or len(n)>240 or n.startswith("/") or ".." in n.split("/") or ":" in n:raise BridgeError("Node must be relative to scene root")
            if p not in {"position","rotation","rotation_degrees","scale","visible","text"}:raise BridgeError("Unsupported live property")
        if operation=="ai_response" and (not isinstance(arguments.get("text"),str) or len(arguments["text"])>10000):raise BridgeError("Invalid AI response")
        with self.lock:
            self._prune()
            if client not in self.clients:raise BridgeError("Godot client not connected")
            if len(self.commands.get(client,[]))>=32:raise BridgeError("Client command queue full")
            cid=uuid.uuid4().hex
            self.commands.setdefault(client,[]).append({"id":cid,"operation":operation,"arguments":arguments,"queued":time.monotonic()})
            return {"status":"queued","command_id":cid,"detail":"Await actual command_result event; not yet applied"}
