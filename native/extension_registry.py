"""File-defined, composable tools. Manifest validation is not code execution."""
from __future__ import annotations
import json,re,inspect
from pathlib import Path
ID=re.compile(r"^[a-z][a-z0-9_-]{0,47}$")
SAFE={"files.list","files.read","files.search","files.write","files.patch","godot.info","godot.api","godot.project","godot.check","godot.import","godot.run","godot.export","git.status","git.diff","room.post","room.list","godot.live_clients","godot.live_command","godot.events"}
SAFE.update({"lab.stats","lab.transform","lab.group","lab.diff","lab.calculate"})
TYPES={"string":str,"integer":int,"boolean":bool,"object":dict,"array":list,"number":(int,float),"null":type(None)}
def validate(m):
 if not isinstance(m,dict) or set(m)!={"schema","id","description","inputs","steps"} or m["schema"]!=1:raise ValueError("Expansion must have schema=1, id, description, inputs, steps")
 if not isinstance(m["id"],str) or not ID.fullmatch(m["id"]):raise ValueError("Invalid expansion id")
 if not isinstance(m["description"],str) or not 1<=len(m["description"])<=500:raise ValueError("Invalid description")
 if not isinstance(m["inputs"],dict) or len(m["inputs"])>12:raise ValueError("Invalid input definitions")
 for k,t in m["inputs"].items():
  if not ID.fullmatch(k) or t not in TYPES:raise ValueError("Invalid input key/type")
 if not isinstance(m["steps"],list) or not 1<=len(m["steps"])<=8:raise ValueError("Expansion requires 1..8 steps")
 seen=set()
 def ref(x,depth=0):
  if depth>12:raise ValueError("Expansion too deeply nested")
  if isinstance(x,dict):
   if "$input" in x or "$step" in x:
    if set(x)=={"$input"} and isinstance(x["$input"],str) and x["$input"] in m["inputs"]:return
    if set(x)=={"$step"} and isinstance(x["$step"],str) and x["$step"].split(".")[0] in seen:return
    raise ValueError("Unknown or forward reference")
   for v in x.values():ref(v,depth+1)
  elif isinstance(x,list):
   for v in x:ref(v,depth+1)
 for s in m["steps"]:
  if not isinstance(s,dict) or set(s)!={"id","tool","arguments"} or not isinstance(s["id"],str) or not ID.fullmatch(s["id"]) or s["id"] in seen or s["tool"] not in SAFE or not isinstance(s["arguments"],dict):raise ValueError("Invalid expansion step")
  ref(s["arguments"]);seen.add(s["id"])
 if len(json.dumps(m))>40000:raise ValueError("Expansion definition too large")
 return m
def resolve(x,inputs,results):
 if isinstance(x,dict):
  if set(x)=={"$input"}:return inputs[x["$input"]]
  if set(x)=={"$step"}:
   keys=x["$step"].split(".");v=results[keys[0]]
   for k in keys[1:]:
    if isinstance(v,dict) and k in v:v=v[k]
    elif isinstance(v,list) and k.isdigit() and int(k)<len(v):v=v[int(k)]
    else:raise ValueError("Step result path missing: "+x["$step"])
   return v
  return {k:resolve(v,inputs,results) for k,v in x.items()}
 if isinstance(x,list):return [resolve(v,inputs,results) for v in x]
 return x
def check_calls(m, engine):
 # Check every invocation without running user code or mutating the project.
 for step in m["steps"]:
  handler=engine.tools[step["tool"]]["handler"]
  try:inspect.signature(handler).bind(**step["arguments"])
  except TypeError as exc:raise ValueError(step["id"]+": "+str(exc)) from None

class ExpansionRegistry:
 def __init__(self,engine):self.engine=engine
 def scan(self):
  root=self.engine.root/"expansions";found={};errors=[]
  if not root.exists():return found,errors
  if root.is_symlink() or not root.is_dir():return found,[{"error":"Expansion directory invalid"}]
  entries=sorted(root.iterdir())
  if len(entries)>150:errors.append({"error":"Expansion directory limit exceeded"})
  for p in entries[:150]:
   if not ID.fullmatch(p.name):
    errors.append({"error":"Invalid expansion directory name"})
    continue
   try:
    path=self.engine.path("expansions/"+p.name+"/tool.json",file=True)
    if path.stat().st_size>40000:raise ValueError("Manifest oversized")
    m=validate(json.loads(path.read_text(encoding="utf-8")))
    if m["id"]!=p.name:raise ValueError("Manifest ID differs from directory")
    check_calls(m,self.engine)
    found["exp."+m["id"]]=m
   except Exception as e:errors.append({"id":p.name,"error":str(e)[:200]})
  return found,errors
 def create(self,definition):
  m=validate(definition);check_calls(m,self.engine);path="expansions/"+m["id"]+"/tool.json"
  r=self.engine.write_file(path,json.dumps(m,indent=2)+"\n",None)
  return r|{"tool":"exp."+m["id"]}
 def list(self):
  found,errors=self.scan();return {"names":list(found),"diagnostics":errors}
 def invoke(self,name,args):
  found,_=self.scan();m=found.get(name)
  if not m:raise ValueError("Expansion not present")
  if not isinstance(args,dict) or set(args)!=set(m["inputs"]):raise ValueError("Expansion arguments do not match declared inputs")
  for k,t in m["inputs"].items():
   if not isinstance(args[k],TYPES[t]) or (t in ("integer","number") and isinstance(args[k],bool)):raise ValueError("Input type mismatch: "+k)
  results={}
  for step in m["steps"]:
   try:r=self.engine.invoke(step["tool"],resolve(step["arguments"],args,results))
   except Exception as e:return {"status":"error","step":step["id"],"error":str(e)[:500],"prior_steps":list(results)}
   results[step["id"]]=r
   if isinstance(r,dict) and r.get("status") not in (None,"ok","queued","duplicate"):return {"status":"error","step":step["id"],"receipt":r,"prior_steps":list(results)}
  return {"status":"ok","steps":list(results),"result":results[m["steps"][-1]["id"]]}
