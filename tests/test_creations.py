"""Run real project smoke tests for repository creations."""
import sys, tempfile, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"native"))
from engine import Engine
base=ROOT/"creations"
projects=sorted(base.rglob("project.godot")) if base.exists() else []
for project in projects:
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/"project"
        shutil.copytree(project.parent,dest,ignore=shutil.ignore_patterns(".godot",".aitoollab"),symlinks=True)
        engine=Engine(dest)
        for script in sorted(dest.rglob("*.gd")):
            assert not script.is_symlink()
            result=engine.godot_check(".",script.relative_to(dest).as_posix())
            assert result["status"]=="ok",result
        result=engine.godot_run(".",3)
        assert result["status"]=="ok",result
        print("PASS creation",project.parent.relative_to(ROOT))
