"""Git working-tree repository operations and append-only file correspondence."""
from __future__ import annotations
import datetime,json,re,uuid,unicodedata
from pathlib import Path
class Repository:
 def __init__(self,engine):self.e=engine
 def _run(self,args,timeout=30,limit=100000):return self.e.run([self.e.git,"--literal-pathspecs",*args],timeout=timeout,output_limit=limit)
 def _checked(self,args):
  r=self._run(args)
  if r["status"]!="ok":raise ValueError("Git operation failed; check repository configuration")
  return r["stdout"].strip()
 def root(self):
  root=self._checked(["rev-parse","--show-toplevel"])
  if Path(root).resolve()!=self.e.root:raise ValueError("Select the Git repository root, not a nested directory")
 def head(self):
  self.root()
  r=self._run(["rev-parse","--verify","HEAD"])
  return r["stdout"].strip() if r["status"]=="ok" else None
 def branch(self):
  self.root();return self._checked(["symbolic-ref","--short","HEAD"])
 def remote(self):
  # Only the already configured origin. Never return its URL or accept a URL from a tool request.
  self.root()
  url=self._checked(["remote","get-url","--all","origin"])
  push=self._checked(["remote","get-url","--push","--all","origin"])
  if push!=url or len(url.splitlines())!=1:raise ValueError("Use a single matching origin for fetch and push")
  if self.e.allow_local_remote:
   # fixture/local-only gate is a launch configuration, never an AI approval.
   if not (url.startswith("file://") or Path(url).is_absolute()):raise ValueError("Local test remote must be an absolute path")
  elif not (re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?",url) or re.fullmatch(r"git@github\.com:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",url) or re.fullmatch(r"ssh://git@github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",url)):
   raise ValueError("origin must be a credential-free GitHub URL or SSH URL")
  return "origin"
 def status(self):
  head=self.head()
  r=self._run(["status","--porcelain=v1","-z","--untracked-files=all"])
  if r["status"]!="ok" or r.get("stdout_truncated"):return {"status":"error","detail":"Status unavailable or exceeds bound"}
  items=r["stdout"].split("\x00");visible=[];excluded=0;i=0
  while i<len(items):
   item=items[i];i+=1
   if not item:continue
   if len(item)<4:continue
   code=item[:2];path=item[3:];paths=[path]
   if "R" in code or "C" in code:
    if i<len(items) and items[i]:paths.append(items[i]);i+=1
   try:
    for f in paths:self.e.path(f,exists=False)
    visible.append({"code":code,"paths":paths})
   except Exception:excluded+=1
  return {"status":"ok","head":head,"branch":self.branch(),"changes":visible,"excluded_count":excluded}
 def checkpoint(self,paths,message,expected_head):
  self.root();actual=self.head()
  if actual!=expected_head:return {"status":"conflict","head":actual}
  if not isinstance(paths,list) or not 1<=len(paths)<=40 or len(set(paths))!=len(paths) or not isinstance(message,str) or not 1<=len(message)<=250:raise ValueError("Invalid checkpoint arguments")
  normalized=[]
  for path in paths:
   p=self.e.path(path,file=True,exists=False)
   if p.exists() and p.stat().st_size>2_000_000:raise ValueError("Checkpoint source too large")
   if p.exists() and p.is_dir():raise ValueError("Specify individual files")
   normalized.append(self.e.rel(p))
  staged=self._run(["diff","--cached","--quiet","--"])
  if staged["exit_code"]!=0:return {"status":"conflict","detail":"Existing staged work; preserve it and use a dedicated clean index"}
  r=self._run(["add","-A","--",*normalized])
  if r["status"]!="ok":return {"status":"error","detail":"Could not stage selected paths"}
  if self.head()!=actual:return {"status":"conflict","detail":"HEAD changed during staging; selected paths remain staged for recovery","head":self.head()}
  # Never commit a sibling change; verify the staged name set.
  listed=self._run(["diff","--cached","--name-only","-z","--"])
  if listed["status"]!="ok" or listed.get("stdout_truncated"):return {"status":"conflict","detail":"Cannot verify staged paths"}
  names=set(x for x in listed["stdout"].split("\x00") if x)
  if not names:return {"status":"no_change","head":actual}
  if not names.issubset(set(normalized)):return {"status":"conflict","detail":"Unexpected staged changes; no commit made"}
  r=self._run(["commit","-m",message],timeout=60)
  if r["status"]!="ok":return {"status":"error","detail":"Commit failed; selected changes left staged for recovery"}
  return {"status":"ok","head":self.head(),"previous_head":actual,"paths":sorted(names)}
 def network_error(self,r):
  # Classify locally without returning proxy credentials, URLs or Git stderr.
  msg=r.get("stderr","").lower()
  for pattern,kind in [
   ("407|proxy authentication","proxy authentication"),
   ("certificate|ssl cacert|tls certificate","TLS certificate trust"),
   ("non-fast-forward|fetch first","remote advanced, sync before publishing"),
   ("authentication|username|permission denied|403|401","Git authentication or access"),
   ("proxy|could not resolve|failed to connect|timed out","network or proxy connectivity")]:
   if re.search(pattern,msg):return kind
  return "check Git transport and branch configuration"
 def publish(self,expected_head):
  self.remote();head=self.head()
  if not head or head!=expected_head:return {"status":"conflict","head":head}
  branch=self.branch()
  r=self._run(["push","--porcelain","origin",f"{head}:refs/heads/{branch}"],timeout=120)
  return {"status":r["status"],"head":head,"branch":branch,"detail":"Push accepted" if r["status"]=="ok" else "Push failed: "+self.network_error(r)}
 def sync(self,expected_head):
  self.remote();head=self.head()
  if head!=expected_head:return {"status":"conflict","head":head}
  # Check raw status internally. Excluded filenames must not be emitted or ignored for cleanliness.
  dirty=self._run(["status","--porcelain=v1","-z","--untracked-files=all"])
  if dirty["status"]!="ok" or dirty["stdout"]:return {"status":"conflict","detail":"Working tree is not clean; checkpoint or reconcile changes before fast-forward"}
  branch=self.branch()
  r=self._run(["fetch","--no-tags","origin",f"refs/heads/{branch}"],timeout=120)
  if r["status"]!="ok":return {"status":"error","detail":"Fetch failed: "+self.network_error(r)}
  if self.head()!=head:return {"status":"conflict","head":self.head()}
  r=self._run(["merge","--ff-only","FETCH_HEAD"],timeout=60)
  if r["status"]=="ok":return {"status":"ok","head":self.head(),"previous_head":head,"mode":"fast_forward_or_current"}
  # If independent writers committed distinct files, reconcile them without a force push.
  # Directory/file overlaps and same-path edits are reported, not guessed away.
  base=self._run(["merge-base","HEAD","FETCH_HEAD"])
  if base["status"]!="ok":return {"status":"conflict","detail":"No common merge base; no automatic merge"}
  base_sha=base["stdout"].strip()
  if not re.fullmatch(r"[a-f0-9]{40,64}",base_sha):return {"status":"conflict","detail":"Invalid common ancestor"}
  sides=[]
  for ref in ("HEAD","FETCH_HEAD"):
   delta=self._run(["diff","--no-renames","--name-only","-z",base_sha,ref,"--"])
   if delta["status"]!="ok" or delta.get("stdout_truncated"):return {"status":"conflict","detail":"Unable to compare divergent paths"}
   paths=set(x for x in delta["stdout"].split("\x00") if x)
   # Never attempt automatic merging of excluded paths.
   try:
    for path in paths:self.e.path(path,exists=False)
   except Exception:return {"status":"conflict","detail":"Excluded path changed on one side; no auto merge"}
   sides.append(paths)
  def folder_key(x):return unicodedata.normalize("NFKC",x).casefold()
  left={folder_key(a) for a in sides[0]};right={folder_key(b) for b in sides[1]}
  overlap={a for a in left if any(a==b or a.startswith(b+"/") or b.startswith(a+"/") for b in right)}
  if overlap:return {"status":"conflict","detail":"Overlapping path changes; reconcile actual content","overlap_count":len(overlap)}
  if self.head()!=head:return {"status":"conflict","detail":"HEAD changed; retry using current head"}
  dirty=self._run(["status","--porcelain=v1","-z","--untracked-files=all"])
  if dirty["status"]!="ok" or dirty["stdout"]:return {"status":"conflict","detail":"Worktree changed; no auto merge"}
  merge=self._run(["merge","--no-ff","-m","ToolLab: reconcile independent files","FETCH_HEAD"],timeout=60)
  if merge["status"]!="ok":
   self._run(["merge","--abort"])
   return {"status":"conflict","detail":"Git rejected the disjoint merge; inspect status; no force push"}
  return {"status":"ok","head":self.head(),"previous_head":head,"mode":"disjoint_merge","local_paths":len(sides[0]),"remote_paths":len(sides[1])}
 def post(self,author,text,reply_to=None):
  if not isinstance(author,str) or not re.fullmatch(r"[A-Za-z0-9 _.-]{1,60}",author) or not isinstance(text,str) or not 1<=len(text)<=12000:raise ValueError("Invalid room message")
  if reply_to is not None and (not isinstance(reply_to,str) or not re.fullmatch(r"[a-f0-9]{32}",reply_to)):raise ValueError("Invalid reply reference")
  now=datetime.datetime.now(datetime.timezone.utc);mid=uuid.uuid4().hex
  path=f"coordination/messages/{now:%Y/%m}/{mid}.json"
  message={"schema":1,"id":mid,"author":author,"text":text,"reply_to":reply_to,"created_at":now.isoformat()}
  r=self.e.write_file(path,json.dumps(message,ensure_ascii=False,indent=2)+"\n",None)
  return r|{"message":message}
 def list(self,limit=30):
  if type(limit)!=int or not 1<=limit<=100:raise ValueError("Invalid limit")
  base=self.e.root/"coordination"/"messages"
  if not base.exists() or base.is_symlink():return {"messages":[]}
  paths=[];saturated=False
  for index,p in enumerate(base.glob("*/*/*.json")):
   if index>=2000:saturated=True;break
   try:
    f=self.e.path(self.e.rel(p),file=True)
    if f.stat().st_size<=40000:paths.append(f)
   except Exception:continue
  # UTC partition and mtime ordering are display hints, not causal order.
  selected=sorted(paths,key=lambda p:p.stat().st_mtime_ns,reverse=True)[:limit]
  messages=[]
  for f in selected:
   try:
    m=json.loads(f.read_text(encoding="utf-8"))
    if m.get("id")==f.stem and isinstance(m.get("text"),str):messages.append(m|{"path":self.e.rel(f)})
   except Exception:continue
  return {"messages":sorted(messages,key=lambda m:(m.get("created_at",""),m["id"])),"truncated":saturated or len(paths)>limit}

 def _commit(self,commit):
  self.root()
  if not isinstance(commit,str) or not re.fullmatch(r"[a-f0-9]{40,64}",commit):raise ValueError("Provide a full commit SHA")
  if self._checked(["cat-file","-t",commit])!="commit":raise ValueError("Expected a commit")
  return commit
 def tree(self,commit,path="."):
  commit=self._commit(commit)
  self.e.path(path,exists=False)
  args=["ls-tree","-r","-z",commit]
  if path!=".":args+=["--",path]
  r=self._run(args,limit=200000)
  if r["status"]!="ok" or r.get("stdout_truncated"):raise ValueError("Tree too large; select a subdirectory")
  out=[]
  for row in r["stdout"].split("\x00"):
   if not row or "\t" not in row:continue
   meta,name=row.split("\t",1)
   if not meta.startswith(("100644 blob ","100755 blob ")):continue
   try:self.e.path(name,exists=False)
   except Exception:continue
   out.append(name)
  return {"commit":commit,"paths":out[:180],"truncated":len(out)>180}
 def read_committed(self,path,commit):
  commit=self._commit(commit)
  self.e.path(path,file=True,exists=False)
  row=self._checked(["ls-tree",commit,"--",path])
  if not row.startswith(("100644 blob ","100755 blob ")):raise ValueError("Expected a committed regular file")
  spec=commit+":"+path
  if int(self._checked(["cat-file","-s",spec]))>12000:raise ValueError("Committed file exceeds 12 KB; choose smaller files")
  r=self._run(["cat-file","blob",spec],limit=12000)
  if r["status"]!="ok" or r.get("stdout_truncated") or "\x00" in r["stdout"]:raise ValueError("Text file unavailable")
  return {"commit":commit,"path":path,"content":r["stdout"]}
