"""Build public files from an explicit allowlist. Never execute expansion steps."""
import argparse, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"native"))
from engine import Engine

ASSETS = ["styles.css", "provider-guides.js", *("src/"+name+".js" for name in
          ["agent","app","bounded-response","core","model-request-settings","provider-api"])]

ASSETS += ["src/lab/"+name+".js" for name in ("data-parse","data-tools","snapshot-diff","expression-repl","dispatch")]

def build(root, out, sha):
    engine = Engine(root)
    found, errors = engine.expansions.scan()
    if errors:
        raise ValueError("Invalid expansion registry "+json.dumps(errors))
    if out.exists() and any(out.iterdir()):
        raise ValueError("Use an empty site output directory")
    out.mkdir(parents=True, exist_ok=True)
    for name in ASSETS:
        dest = out/name
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(ROOT/"web"/name, dest)
    html = (ROOT/"web/index.html").read_text(encoding="utf-8")
    (out/"index.html").write_text(html.replace("<body>",'<body data-pages="true">'), encoding="utf-8")
    for name in ["style.css","registry.js"]:
        shutil.copyfile(ROOT/"pages"/name,out/name)
    shutil.copyfile(ROOT/"pages/index.html",out/"registry.html")
    expansions = [dict(id=m["id"],description=m["description"],steps=len(m["steps"])) for m in found.values()]
    tools = [dict(t,available=False) for t in engine.discover()["tools"]]
    registry = dict(schema=1,source_sha=sha,expansions=expansions,invalid_count=0,tools=tools)
    (out/"registry.json").write_text(json.dumps(registry,indent=2))
    (out/".nojekyll").touch()

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--sha", required=True)
    a = p.parse_args()
    build(a.root, a.output, a.sha)
