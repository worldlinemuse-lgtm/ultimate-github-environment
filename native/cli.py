"""Direct JSON channel for shells and other native clients. No HTTP required."""
import argparse,json,sys
from engine import Engine,ToolError
def main():
 p=argparse.ArgumentParser();p.add_argument("--workspace",required=True);p.add_argument("--godot");p.add_argument("--ultra");p.add_argument("--allow-local-remote",action="store_true");p.add_argument("operation",choices=("discover","describe","invoke"));a=p.parse_args()
 try:
  raw=sys.stdin.read(650001)
  if len(raw)>650000:raise ToolError("Request too large")
  req=json.loads(raw or "{}")
  if not isinstance(req,dict):raise ToolError("Expected JSON object")
  e=Engine(a.workspace,a.godot,a.ultra,a.allow_local_remote)
  if a.operation=="discover":r=e.discover(req.get("query",""))
  elif a.operation=="describe":r=e.describe(req.get("name",""))
  else:r=e.invoke(req.get("name",""),req.get("arguments",{}))
  print(json.dumps({"result":r},ensure_ascii=True));return 0
 except (ToolError,OSError,ValueError,TypeError) as e:
  print(json.dumps({"error":str(e)},ensure_ascii=True));return 1
if __name__=="__main__":sys.exit(main())
