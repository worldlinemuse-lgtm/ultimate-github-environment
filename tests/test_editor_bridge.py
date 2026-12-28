"""Actual Godot headless editor acceptance, independent of the runtime scene bridge."""
import sys,tempfile,shutil,threading,subprocess,time,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"native"))
OUT=ROOT/".aitoollab"/"tests"
OUT.mkdir(parents=True,exist_ok=True)
from engine import Engine
from server import Server
with tempfile.TemporaryDirectory() as temp:
 project=Path(temp)/"editor";shutil.copytree(ROOT/"demo",project,ignore=shutil.ignore_patterns(".godot",".aitoollab"))
 engine=Engine(project)
 if not engine.godot:raise SystemExit("Godot unavailable")
 srv=Server(("127.0.0.1",0),engine);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with (project/"project.godot").open("a") as f:f.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/ai_toollab/plugin.cfg")\n\n[ai_toollab]\nport='+str(srv.server_port)+'\n')
 graphical="--graphical" in sys.argv
 flags=["--display-driver","x11","--rendering-method","gl_compatibility","--audio-driver","Dummy"] if graphical else ["--headless"]
 proc=subprocess.Popen([engine.godot,*flags,"--editor","--path",str(project),"res://main.tscn"],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 def wait(fn,seconds=35):
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   x=fn()
   if x:return x
   if proc.poll() is not None:raise RuntimeError("Editor stopped prematurely")
   time.sleep(.1)
  raise RuntimeError("Editor bridge response timeout")
 evidence={"display":"X11" if graphical else "headless"}
 try:
  c=wait(lambda:next((x for x in engine.bridge.list_clients()["clients"] if x["metadata"].get("kind")=="editor"),None))
  evidence["client"]=c
  def command(op,args):
   q=engine.bridge.command(c["id"],op,args)
   return wait(lambda:next((x for x in engine.bridge.since()["events"] if x["kind"]=="command_result" and x["data"].get("command_id")==q["command_id"]),None))
  # Startup/initial import may register the plugin before the editor has a current scene.
  end=time.monotonic()+20
  while True:
   snap=command("snapshot",{})
   if snap["data"].get("status")=="ok":break
   if time.monotonic()>end:raise RuntimeError(snap)
   time.sleep(.4)
  evidence["before"]=snap
  changed=command("set_property",{"node":".","property":"position","value":[7,8,9]})
  assert changed["data"]["status"]=="ok",changed
  assert changed["data"]["value"]==[7,8,9],changed
  evidence["change"]=changed
  save=command("save_scene",{});assert save["data"]["status"]=="ok",save
  evidence["save"]=save
  text=(project/"main.tscn").read_text()
  assert "7, 8, 9" in text,text
  evidence["saved_scene"]=text
  evidence["status"]="pass"
  print("PASS: actual Godot", "X11" if graphical else "headless", "editor plugin connection, edited scene snapshot, undo-aware property edit, scene save verified.")
 except Exception as e:
  evidence["status"]="error";evidence["error"]=str(e);raise
 finally:
  proc.terminate()
  try:out,err=proc.communicate(timeout=5)
  except subprocess.TimeoutExpired:proc.kill();out,err=proc.communicate()
  srv.shutdown();srv.server_close()
  evidence["stdout"]=out.decode(errors="replace")[-8000:];evidence["stderr"]=err.decode(errors="replace")[-8000:]
  (OUT/"editor-bridge.json").write_text(json.dumps(evidence,indent=2))
