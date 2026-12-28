"""R2 regression proof: real Git commits and sync, composed tools, concurrent reads, real Godot bridge."""
import sys,json,tempfile,unittest,threading,time,subprocess,os,shutil,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"native"))
OUT=ROOT/".aitoollab"/"tests"
OUT.mkdir(parents=True,exist_ok=True)
from engine import Engine,ToolError
from server import Server
from extension_registry import validate
from bridge import BridgeError
EVIDENCE={}
def git(path,*args):
 r=subprocess.run(["git","-C",str(path),*args],capture_output=True,text=True,check=True);return r.stdout.strip()
def setup_git(path):
 git(path,"init","-b","main");git(path,"config","user.name","ToolLab fixture");git(path,"config","user.email","fixture@example.invalid")
 (path/".gitignore").write_text(".aitoollab/\n.godot/\n");git(path,"add","-A");git(path,"commit","-m","fixture init")
class R2(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name)/"project";shutil.copytree(ROOT/"demo",self.root,ignore=shutil.ignore_patterns(".godot",".aitoollab"));self.e=Engine(self.root,allow_local_remote=True)
 def tearDown(self):self.t.cleanup()
 def test_sensitive_listing_and_git_status(self):
  setup_git(self.root)
  names=["apiKey.json","myPassword.txt","bearerToken.json","AUTH_TOKEN.txt","client-secret.json","prod.env","id_ed25519","privateKey.json",".netrc","CredentialsBackup.txt"]
  for n in names:
   (self.root/n).write_text("not a real secret")
   with self.assertRaises(ToolError):self.e.read_file(n)
  (self.root/"normal.txt").write_text("visible")
  status=self.e.git_status()
  data=json.dumps(status)
  for n in names:self.assertNotIn(n,data)
  self.assertGreaterEqual(status["excluded_count"],len(names))
  self.assertIn("normal.txt",data)
  self.assertNotIn("apiKey.json",json.dumps(self.e.list_files()))
  EVIDENCE["sensitive_status"]={"excluded_count":status["excluded_count"],"tested_names":len(names)}
 def test_export_guard(self):
  if not self.e.godot:self.skipTest("Godot unavailable")
  (self.root/"export_presets.cfg").write_text("[preset.0]\nname=\"Web\"\n")
  (self.root/"build").mkdir();f=self.root/"build"/"index.html";f.write_text("keep")
  r=self.e.invoke("godot.export",{"project":".","preset":"Web","output":"build/index.html"})
  self.assertEqual(r["status"],"conflict");self.assertEqual(f.read_text(),"keep")
  EVIDENCE["export_overwrite"]=r
 def test_bounded_child_output(self):
  r=self.e.run([sys.executable,"-c","import sys;sys.stdout.write('x'*2000000);sys.stderr.write('y'*2000000)"],output_limit=4096,timeout=5)
  self.assertEqual(r["status"],"ok");self.assertEqual(r["stdout_bytes"],2000000);self.assertEqual(r["stderr_bytes"],2000000)
  self.assertLess(len(r["stdout"]),4200);self.assertLess(len(r["stderr"]),4200);self.assertTrue(r["stdout_truncated"])
  EVIDENCE["child_output"]={k:v for k,v in r.items() if k not in ("stdout","stderr")}
 def test_independent_operation_concurrency(self):
  if not self.e.godot:self.skipTest("Godot unavailable")
  started=threading.Event();done=threading.Event()
  def long_export(**kw):started.set();time.sleep(.9);done.set();return {"status":"ok"}
  self.e.tools["godot.export"]["handler"]=long_export
  t=threading.Thread(target=lambda:self.e.invoke("godot.export",{}));t.start()
  self.assertTrue(started.wait(2));a=time.monotonic();r=self.e.invoke("files.read",{"path":"main.gd"});elapsed=time.monotonic()-a
  self.assertFalse(done.is_set());self.assertLess(elapsed,.4);t.join()
  EVIDENCE["concurrency"]={"synthetic_long_export_seconds":.9,"parallel_read_seconds":round(elapsed,6),"read_before_export_completed":True}
 def test_expansion_create_run_and_invalid(self):
  m={"schema":1,"id":"read_and_patch","description":"Read current source and patch unique text","inputs":{"path":"string","old":"string","new":"string"},"steps":[{"id":"read","tool":"files.read","arguments":{"path":{"$input":"path"}}},{"id":"patch","tool":"files.patch","arguments":{"path":{"$input":"path"},"old_text":{"$input":"old"},"new_text":{"$input":"new"},"expected_sha256":{"$step":"read.sha256"}}}]}
  r=self.e.invoke("expansions.create",{"definition":m});self.assertEqual(r["status"],"ok");self.assertIn("exp.read_and_patch",[x["name"] for x in self.e.discover()["tools"]])
  r=self.e.invoke("exp.read_and_patch",{"path":"main.gd","old":"AI_TOOLLAB_GODOT_READY","new":"EXPANSION_WORKED"})
  self.assertEqual(r["status"],"ok");self.assertIn("EXPANSION_WORKED",(self.root/"main.gd").read_text())
  # Prove new instance automatically discovers persisted definition; no Python code registration.
  self.assertEqual(Engine(self.root).describe("exp.read_and_patch")["source"],"file-defined expansion")
  bad=m|{"id":"bad","steps":[{"id":"bad","tool":"arbitrary.shell","arguments":{}}]}
  with self.assertRaises(ValueError):validate(bad)
  EVIDENCE["expansion"]={"definition":m,"result":r}
 def test_git_publish_sync_and_room(self):
  setup_git(self.root)
  remote=Path(self.t.name)/"origin.git";subprocess.run(["git","init","--bare","--initial-branch=main",str(remote)],check=True,capture_output=True)
  git(self.root,"remote","add","origin",str(remote))
  head=self.e.repo.head();self.assertEqual(self.e.invoke("git.publish",{"expected_head":head})["status"],"ok")
  other=Path(self.t.name)/"other";subprocess.run(["git","clone",str(remote),str(other)],capture_output=True,check=True)
  git(other,"config","user.name","Other fixture");git(other,"config","user.email","other@example.invalid")
  post=self.e.invoke("room.post",{"author":"AI-A","text":"Source-grounded test result"})
  checkpoint=self.e.invoke("git.checkpoint",{"paths":[post["path"]],"message":"append room message","expected_head":head});self.assertEqual(checkpoint["status"],"ok")
  self.assertEqual(self.e.invoke("git.publish",{"expected_head":checkpoint["head"]})["status"],"ok")
  e2=Engine(other,allow_local_remote=True);sync=e2.invoke("git.sync",{"expected_head":e2.repo.head()});self.assertEqual(sync["status"],"ok")
  r=e2.invoke("room.list",{});self.assertEqual(r["messages"][0]["id"],post["message"]["id"])
  # R2 persists an expansion through Git and discovers it on a different clone.
  m={"schema":1,"id":"room_reader","description":"read shared messages","inputs":{},"steps":[{"id":"read","tool":"room.list","arguments":{}}]}
  x=e2.invoke("expansions.create",{"definition":m});cp=e2.invoke("git.checkpoint",{"paths":[x["path"]],"message":"new expansion","expected_head":sync["head"]})
  self.assertEqual(cp["status"],"ok");self.assertEqual(e2.invoke("git.publish",{"expected_head":cp["head"]})["status"],"ok")
  sync2=self.e.invoke("git.sync",{"expected_head":checkpoint["head"]})
  self.assertEqual(sync2["status"],"ok")
  self.assertEqual(self.e.invoke("exp.room_reader",{})["result"]["messages"][0]["id"],post["message"]["id"])
  self.assertEqual(self.e.invoke("git.publish",{"expected_head":"not-head"})["status"],"conflict")
  # Two writers start from the same head, independent files; stale remote update must be rejected without force.
  a=self.e.invoke("room.post",{"author":"AI-A","text":"parallel A"})
  b=e2.invoke("room.post",{"author":"AI-B","text":"parallel B"})
  ca=self.e.invoke("git.checkpoint",{"paths":[a["path"]],"message":"parallel A","expected_head":sync2["head"]})
  cb=e2.invoke("git.checkpoint",{"paths":[b["path"]],"message":"parallel B","expected_head":cp["head"]})
  self.assertEqual(ca["status"],"ok");self.assertEqual(cb["status"],"ok")
  self.assertEqual(self.e.invoke("git.publish",{"expected_head":ca["head"]})["status"],"ok")
  self.assertNotEqual(e2.invoke("git.publish",{"expected_head":cb["head"]})["status"],"ok")
  self.assertEqual(git(remote,"rev-parse","refs/heads/main"),ca["head"])
  reconciled=e2.invoke("git.sync",{"expected_head":cb["head"]})
  self.assertEqual(reconciled["status"],"ok")
  self.assertEqual(reconciled["mode"],"disjoint_merge")
  self.assertEqual(e2.invoke("git.publish",{"expected_head":reconciled["head"]})["status"],"ok")
  lastsync=self.e.invoke("git.sync",{"expected_head":ca["head"]})
  self.assertEqual(lastsync["status"],"ok")
  ids={m["id"] for m in self.e.invoke("room.list",{"limit":30})["messages"]}
  self.assertTrue({a["message"]["id"],b["message"]["id"]}.issubset(ids))
  # An overlapping actual file change must not be silently overwritten.
  p1=self.root/"main.gd";p2=other/"main.gd"
  p1.write_text(p1.read_text()+"\n# writer A\n");p2.write_text(p2.read_text()+"\n# writer B\n")
  h=self.e.repo.head();h2=e2.repo.head()
  x=self.e.invoke("git.checkpoint",{"paths":["main.gd"],"message":"overlap A","expected_head":h})
  y=e2.invoke("git.checkpoint",{"paths":["main.gd"],"message":"overlap B","expected_head":h2})
  self.assertEqual(self.e.invoke("git.publish",{"expected_head":x["head"]})["status"],"ok")
  overlap=e2.invoke("git.sync",{"expected_head":y["head"]})
  self.assertEqual(overlap["status"],"conflict");self.assertGreaterEqual(overlap["overlap_count"],1)
  self.assertIn("writer B",p2.read_text());self.assertNotIn("writer A",p2.read_text())



  EVIDENCE["git_roundtrip"]={"transport":"real local Git bare remote; no live GitHub account","room_commit":checkpoint,"first_sync":sync,"expansion_commit":cp,"second_sync":sync2,"non_fast_forward_rejected":True,"disjoint_reconciliation":reconciled,"both_parallel_messages_preserved":True,"overlap_conflict_preserved":overlap}
 def test_bridge_queue_semantics(self):
  b=self.e.bridge;b.poll("test")
  r=b.event("test","request_ai",{"prompt":"inspect scene"},"request-1")
  self.assertEqual(b.event("test","request_ai",{"prompt":"inspect scene"},"request-1")["status"],"duplicate")
  q=b.command("test","snapshot",{})
  self.assertEqual(b.poll("test")["commands"][0]["id"],q["command_id"])
  b.event("test","command_result",{"command_id":q["command_id"],"status":"ok"},"response")
  self.assertEqual(b.poll("test")["commands"],[])
  with self.assertRaises(BridgeError):b.command("test","arbitrary_script",{})
 def test_real_godot_bidirectional(self):
  if not self.e.godot:self.skipTest("Godot unavailable")
  srv=Server(("127.0.0.1",0),self.e);threading.Thread(target=srv.serve_forever,daemon=True).start()
  env=os.environ.copy();env["TOOLLAB_PORT"]=str(srv.server_port)
  proc=subprocess.Popen([self.e.godot,"--headless","--path",str(self.root),"res://live_demo.tscn"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  def wait_for(fn,seconds=8):
   end=time.monotonic()+seconds
   while time.monotonic()<end:
    v=fn()
    if v:return v
    if proc.poll() is not None:raise AssertionError("Godot stopped early")
    time.sleep(.07)
   raise AssertionError("Timed out waiting for actual Godot bridge response")
  try:
   c=wait_for(lambda:next(iter(self.e.bridge.list_clients()["clients"]),None))
   client=c["id"]
   initial=wait_for(lambda:next((x for x in self.e.bridge.since()["events"] if x["kind"]=="request_ai"),None))
   self.assertIn("originated inside Godot",initial["data"]["prompt"])
   def command(op,args):
    r=self.e.invoke("godot.live_command",{"client":client,"operation":op,"arguments":args})
    return wait_for(lambda:next((x for x in self.e.bridge.since()["events"] if x["kind"]=="command_result" and x["data"]["command_id"]==r["command_id"]),None))
   snap=command("snapshot",{})
   change=command("set_property",{"node":".","property":"position","value":[3,4,5]})
   self.assertEqual(change["data"]["value"],[3,4,5])
   after=command("snapshot",{})
   self.assertEqual(after["data"]["nodes"][0]["position"],[3,4,5])
   reply=command("ai_response",{"text":"Scripted AI fixture confirms actual live position."})
   self.assertEqual(reply["data"]["status"],"ok")
   EVIDENCE["godot_bidirectional"]={"runtime":"real Godot","AI_response":"scripted fixture","inbound_request":initial,"before":snap,"change":change,"after":after,"response_ack":reply}
  finally:
   proc.terminate()
   try:out,err=proc.communicate(timeout=5)
   except subprocess.TimeoutExpired:proc.kill();out,err=proc.communicate()
   srv.shutdown();srv.server_close()
   EVIDENCE["godot_bridge_process"]={"stdout":out.decode(errors="replace")[-6000:],"stderr":err.decode(errors="replace")[-6000:]}
if __name__=="__main__":
 try:
  result=unittest.main(verbosity=2,exit=False).result
 finally:(OUT/"r2-validation.json").write_text(json.dumps(EVIDENCE,indent=2))
 sys.exit(0 if result.wasSuccessful() else 1)
