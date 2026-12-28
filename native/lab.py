"""Call the same pure Lab functions used in the browser, without evaluating source supplied by a model."""
import json
import tempfile
from pathlib import Path

def run_lab(engine,name,args):
    body=json.dumps(dict(name=name,args=args),ensure_ascii=False)
    if len(body.encode("utf-8"))>240000:
        raise ValueError("Lab request exceeds limit")
    script=Path(__file__).resolve().parents[1]/"web/src/lab/cli.mjs"
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"input.json"
        path.write_text(body,encoding="utf-8")
        receipt=engine.run([engine.node,str(script),str(path)],cwd=tmp,timeout=10,output_limit=80000)
        if receipt["status"]!="ok" or receipt.get("stdout_truncated"):
            return {"status":"error","detail":"Lab process failed or exceeded output limit"}
        return json.loads(receipt["stdout"])
