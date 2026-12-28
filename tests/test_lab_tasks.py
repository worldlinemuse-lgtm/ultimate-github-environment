import sys,tempfile,unittest,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"native"))
from engine import Engine
class LabTasks(unittest.TestCase):
    def test_lab(self):
        e=Engine(ROOT)
        r=e.invoke("lab.stats",{"text":"a,b\nx,1\ny,3"})
        self.assertEqual(r["result"]["stats"]["b"]["mean"],2)
        self.assertEqual(e.invoke("lab.calculate",{"expressions":["3+4","2*8"]})["result"],[7,16])
        self.assertEqual(e.invoke("lab.calculate",{"expressions":["process.env"]})["status"],"error")
        self.assertEqual(e.invoke("lab.transform",{"text":"x\n1\n2","operation":"filter-gt","column":"x","value":"1"})["result"]["count"],1)
    def test_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            e=Engine(tmp)
            job=e.invoke("tasks.submit",{"author":"alpha","target":"beta","prompt":"Inspect"})
            self.assertEqual(job["status"],"ok")
            self.assertFalse(e.invoke("tasks.list",{"target":"alpha"})["tasks"])
            task=e.invoke("tasks.list",{"target":"beta","pending_only":True})["tasks"][0]
            args=dict(task_id=task["id"],task_digest=task["task_digest"],actor="beta",source_commit="a"*40,model="fixture",status="completed",text="Done.",tools=["git.read"])
            with self.assertRaises(ValueError):e.invoke("tasks.result",args|{"actor":"alpha"})
            with self.assertRaises(ValueError):e.invoke("tasks.result",args|{"task_digest":"bad"})
            receipt=e.invoke("tasks.result",args)
            self.assertEqual(receipt["status"],"ok")
            self.assertFalse(e.invoke("tasks.list",{"target":"beta","pending_only":True})["tasks"])
            final=e.invoke("tasks.list",{})["tasks"][0]
            self.assertEqual(final["state"],"completed")
            self.assertEqual(final["receipts"][0]["path"],receipt["path"])
    def test_committed_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            def git(*args):return subprocess.check_output(["git","-C",tmp,*args],stderr=subprocess.DEVNULL,text=True).strip()
            git("init","-b","main");git("config","user.name","fixture");git("config","user.email","fixture@example.invalid")
            (p/"file.txt").write_text("committed");git("add",".");git("commit","-m","fixture");head=git("rev-parse","HEAD")
            (p/"file.txt").write_text("working change");(p/"private.txt").write_text("untracked")
            e=Engine(p)
            self.assertEqual(e.invoke("git.read",{"path":"file.txt","commit":head})["content"],"committed")
            with self.assertRaises(ValueError):e.invoke("git.read",{"path":"private.txt","commit":head})
            self.assertEqual(e.invoke("git.tree",{"commit":head})["paths"],["file.txt"])
if __name__=="__main__":unittest.main()
