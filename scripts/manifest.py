"""Emit a fresh inventory of a commit. Never include untracked working files."""
import argparse, json, subprocess
from pathlib import Path

def manifest(root, ref="HEAD"):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root)
    sha = git("rev-parse", "--verify", "--end-of-options", ref+"^{commit}").decode().strip()
    files = {}
    for entry in git("ls-tree", "-r", "-z", sha).split(b"\0"):
        if entry:
            meta, name = entry.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            files[name.decode("utf-8","surrogateescape")] = dict(mode=mode,type=kind,oid=oid)
    return dict(schema=1, source_sha=sha, files=files)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="HEAD")
    args = parser.parse_args()
    print(json.dumps(manifest(Path.cwd(),args.ref),indent=2))
