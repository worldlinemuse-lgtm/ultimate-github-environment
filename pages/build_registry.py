"""Generate only a public static metadata projection; never execute expansion recipes."""
import argparse,json,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"native"))
from extension_registry import validate
def main():
 p=argparse.ArgumentParser();p.add_argument("--root",default=str(ROOT));p.add_argument("--output",required=True);p.add_argument("--sha",required=True);a=p.parse_args()
 root=Path(a.root);out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 for file in ("index.html","style.css","registry.js"):shutil.copy2(ROOT/"pages"/file,out/file)
 expansions=[];invalid=0
 for f in sorted((root/"expansions").glob("*/tool.json"))[:150]:
  try:
   if f.is_symlink() or f.parent.is_symlink() or f.stat().st_size>40000:raise ValueError()
   m=validate(json.loads(f.read_text(encoding="utf-8")))
   if m["id"]!=f.parent.name:raise ValueError()
   expansions.append({"id":m["id"],"description":m["description"],"steps":len(m["steps"])})
  except Exception:invalid+=1
 (out/"registry.json").write_text(json.dumps({"schema":1,"source_sha":a.sha,"expansions":expansions,"invalid_count":invalid},indent=2))
 (out/".nojekyll").write_text("")
if __name__=="__main__":main()
