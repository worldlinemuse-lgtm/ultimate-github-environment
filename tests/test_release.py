import json, os, sys, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"native"),str(ROOT/"pages"),str(ROOT/"scripts")]
from engine import Engine, child_env, git_network_env
from build_registry import build
from manifest import manifest

class Release(unittest.TestCase):
    def test_transport(self):
        env={"HTTPS_PROXY":"https://test.invalid","no_proxy":"localhost","SSL_CERT_FILE":"ca.pem",
             "GIT_SSL_NO_VERIFY":"1","MODEL_API_KEY":"secret","GIT_ASKPASS":"bad"}
        with patch.dict(os.environ,env,clear=True):
            self.assertEqual(git_network_env(),dict(HTTPS_PROXY=env["HTTPS_PROXY"],no_proxy="localhost",SSL_CERT_FILE="ca.pem",GIT_SSL_CAINFO="ca.pem"))
            self.assertEqual(child_env(),{})
            self.assertEqual(Engine(ROOT).repo.network_error(dict(stderr="407 https://secret@proxy")), "proxy authentication")
    def test_push_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):subprocess.run(["git","-C",tmp,*args],check=True,capture_output=True)
            git("init")
            git("remote","add","origin","https://github.com/example/demo")
            git("remote","set-url","--push","origin","https://example.invalid/unexpected")
            with self.assertRaises(ValueError):Engine(tmp).repo.remote()
    def test_manifest(self):
        m=manifest(ROOT)
        self.assertEqual(set(m["files"]),set(subprocess.check_output(["git","ls-tree","-r","--name-only","-z","HEAD"],cwd=ROOT).decode().split("\0")[:-1]))
    def test_invalid_expansion(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            target=base/"expansions"/"broken"
            target.mkdir(parents=True)
            for body in ['{',json.dumps(dict(schema=1,id="broken",description="bad",inputs={},steps=[dict(id="read",tool="files.read",arguments={"not_path":"x"})]))]:
                (target/"tool.json").write_text(body)
                with self.assertRaises(ValueError):build(base,base/"public","fixture")
                self.assertFalse((base/"public").exists())
    def test_engine_expansion(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT/"demo",Path(tmp)/"demo")
            shutil.copytree(ROOT/"expansions",Path(tmp)/"expansions")
            engine=Engine(tmp)
            args={"project":"demo","script":"demo/main.gd"}
            result=engine.invoke("exp.godot_validate",args)
            self.assertEqual(result["status"],"ok",result)
            self.assertIn("AI_TOOLLAB_GODOT_READY",result["result"]["stdout"])
            (Path(tmp)/args["script"]).write_text("extends Node\nfunc broken(")
            result=engine.invoke("exp.godot_validate",args)
            self.assertEqual(result["status"],"error")
            self.assertEqual(result["step"],"check")

    def test_ultra_fallback(self):
        answer=Engine(ROOT).invoke("ultra.find",{"query":"godot"})
        self.assertFalse(answer["ultra_available"])
        self.assertIn("godot.api",[x["name"] for x in answer["data"]["matches"]])
if __name__=="__main__":unittest.main()
