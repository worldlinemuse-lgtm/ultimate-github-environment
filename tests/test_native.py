import json, shutil, tempfile, unittest, sys, threading, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"native"))
OUT=ROOT/".aitoollab"/"tests"
OUT.mkdir(parents=True,exist_ok=True)
from engine import Engine, ToolError, sha
from server import Server

class NativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/"demo"
        shutil.copytree(ROOT/"demo",self.root,ignore=shutil.ignore_patterns(".godot",".aitoollab"))
        self.e=Engine(self.root)
    def tearDown(self):self.tmp.cleanup()
    def test_discovery(self):
        d=self.e.discover()
        self.assertIn("godot.api",[x["name"] for x in d["tools"]])
        self.assertEqual(len(d["tools"]),len(set(t["name"] for t in d["tools"])))
    def test_paths_conflicts_and_backup(self):
        r=self.e.read_file("main.gd")
        self.assertEqual(r["sha256"],sha((self.root/"main.gd").read_bytes()))
        old=(self.root/"main.gd").read_bytes()
        for p in ["../outside","/etc/passwd","C:/a","a\\b",".git/config",".env","auth_token.txt"]:
            with self.assertRaises(ToolError):self.e.path(p,exists=False)
        self.assertEqual(self.e.write_file("main.gd","bad","0"*64)["status"],"conflict")
        self.assertEqual((self.root/"main.gd").read_bytes(),old)
        w=self.e.write_file("main.gd","extends Node3D\n",r["sha256"])
        self.assertEqual(w["status"],"ok")
        self.assertEqual((self.root/".aitoollab"/"backup"/r["sha256"]).read_bytes(),old)
        self.assertEqual(self.e.write_file("main.gd","stale",r["sha256"])["status"],"conflict")
        self.assertEqual(self.e.write_file("new.gd","extends Node\n")["status"],"ok")
        self.assertEqual(self.e.write_file("new.gd","different")["status"],"conflict")
        r=self.e.read_file("new.gd")
        self.assertEqual(self.e.patch_file("new.gd","not present","x",r["sha256"])["status"],"ambiguous")
        self.assertEqual(self.e.patch_file("new.gd","extends Node","extends Node3D",r["sha256"])["status"],"ok")
        self.assertIn("Node3D",(self.root/"new.gd").read_text())
    def test_no_symlink(self):
        try:(self.root/"link.gd").symlink_to(ROOT/"demo"/"main.gd")
        except OSError:self.skipTest("symlink unavailable")
        with self.assertRaises(ToolError):self.e.read_file("link.gd")
    def test_real_godot_repair(self):
        if not self.e.godot:self.skipTest("Godot not installed")
        evidence={"godot":self.e.godot_info()}
        api=self.e.godot_api("Node3D",1)
        self.assertEqual(api["matches"][0]["class"],"Node3D")
        self.assertIn("--check-only",evidence["godot"]["flags"])
        self.assertIn("get_position",[x["name"] for x in api["matches"][0]["methods"]])
        evidence["api_sample"]=api
        good=(self.root/"main.gd").read_text()
        r=self.e.read_file("main.gd")
        self.e.write_file("main.gd",'extends Node3D\nfunc _ready() -> void:\n\tprint("BROKEN"\n',r["sha256"])
        evidence["broken"]=self.e.godot_check(".","main.gd")
        self.assertNotEqual(evidence["broken"]["status"],"ok")
        read=self.e.read_file("main.gd")
        evidence["repair"]=self.e.write_file("main.gd",good,read["sha256"])
        self.assertEqual(evidence["repair"]["status"],"ok")
        evidence["validated"]=self.e.godot_check(".","main.gd")
        self.assertEqual(evidence["validated"]["status"],"ok")
        evidence["run"]=self.e.godot_run(".",3)
        self.assertEqual(evidence["run"]["status"],"ok")
        self.assertIn("AI_TOOLLAB_GODOT_READY",evidence["run"]["stdout"])
        (OUT/"godot-native-repair.json").write_text(json.dumps(evidence,indent=2))
    def test_http_session(self):
        srv=Server(("127.0.0.1",0),self.e);threading.Thread(target=srv.serve_forever,daemon=True).start()
        try:
            with urllib.request.urlopen(srv.origin+"/api/session") as r:token=json.load(r)["token"]
            def request(t,origin=None):
                headers={"Content-Type":"application/json","X-Lab-Session":t}
                if origin:headers["Origin"]=origin
                req=urllib.request.Request(srv.origin+"/api/discover",data=b"{}",headers=headers,method="POST")
                return urllib.request.urlopen(req)
            with request(token) as r:self.assertIn("tools",json.load(r)["result"])
            for t,o in [("wrong",None),(token,"https://unrelated.example")]:
                with self.assertRaises(urllib.error.HTTPError) as cm:request(t,o)
                self.assertEqual(cm.exception.code,403)
        finally:srv.shutdown();srv.server_close()
if __name__=="__main__":unittest.main(verbosity=2)
