"""Workspace-scoped native tool engine. No MCP and no arbitrary shell endpoint."""
from __future__ import annotations
import hashlib, json, os, re, shutil, subprocess, tempfile, threading, time, signal, unicodedata, contextlib
from repository import Repository
from extension_registry import ExpansionRegistry
from bridge import BridgeHub
from lab import run_lab
from tasks import Tasks
from pathlib import Path

MAX_FILE = 300_000
MAX_OUTPUT = 12_000
MAX_LIST = 180
TEXT_EXT = {".gd",".tscn",".tres",".godot",".cfg",".json",".md",".txt",".py",".js",".mjs",".html",".css",".xml",".yaml",".yml",".cs",".gdshader",".svg",".csv",".ps1",".psd1",".psm1",".toml",".ini",".gitignore"}
SKIP = {".git",".godot",".aitoollab","node_modules","__pycache__",".venv","venv",".ssh"}
SENSITIVE = re.compile(r"(^\.|/\.)env(?:\.|$)|(?:^|[_.\-])(?:credential|credentials|secret|secrets|password|passwords|token|tokens|apikey|privatekey)(?:[_.\-]|$)",re.I)

def prohibited(part):
    n=unicodedata.normalize("NFKC",part).casefold()
    compact=re.sub(r"[^a-z0-9]","",n)
    # Conservative filename policy: credential-like camelcase and separator variants.
    return (n in SKIP or n.startswith(".env") or n=="env" or n.endswith(".env") or n.endswith((".pem",".pfx",".key",".p12",".kdbx",".jks",".keystore",".p8")) or
        any(word in compact for word in ("credential","password","passphrase","privatekey","apikey","accesskey","authkey","authorization","bearer","sessionkey","signingkey","recoverykey","vault","accesstoken","authtoken","refreshtoken","token","clientsecret","secret","sshkey","id_rsa","idrsa","ided25519")) or
        bool(re.search(r"(^|[_.-])(?:tokens?|auth|passwd|shadow|netrc|htpasswd|npmrc|pypirc)([_.-]|$)",n)) or
        bool(re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?",n)) or n.endswith((" ",".")) and n!=".")

def sha(data): return hashlib.sha256(data).hexdigest()
def text_tail(data, cap=MAX_OUTPUT):
    if isinstance(data, bytes): data=data.decode("utf-8","replace")
    return data if len(data)<=cap else "[earlier output omitted]\n"+data[-cap:]
def child_env():
    # Do not forward API keys, auth tokens, or arbitrary environment secrets.
    keys={"PATH","HOME","USERPROFILE","SYSTEMROOT","WINDIR","COMSPEC","PATHEXT","TEMP","TMP","TMPDIR","LANG","LC_ALL","LOCALAPPDATA","APPDATA","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","DISPLAY","WAYLAND_DISPLAY","XDG_RUNTIME_DIR","LD_LIBRARY_PATH"}
    return {k:v for k,v in os.environ.items() if k.upper() in keys}

def git_network_env():
    # Allow only transport settings. Proxy URLs may contain secrets.
    keys = {"http_proxy", "https_proxy", "all_proxy", "no_proxy",
            "git_ssl_cainfo", "git_ssl_capath", "ssl_cert_file", "ssl_cert_dir"}
    env = {k:v for k,v in os.environ.items() if k.lower() in keys}
    if env.get("SSL_CERT_FILE") and not env.get("GIT_SSL_CAINFO"):
        env["GIT_SSL_CAINFO"] = env["SSL_CERT_FILE"]
    return env

class ToolError(Exception): pass

class Engine:
    def __init__(self, root, godot=None, ultra=None, allow_local_remote=False):
        self.root=Path(root).resolve(strict=True)
        if not self.root.is_dir(): raise ToolError("Workspace must be a directory")
        self.godot=self._exe(godot,("godot4","godot","Godot_v4.exe"))
        self.pwsh=self._exe(None,("pwsh","powershell.exe"))
        self.git=self._exe(None,("git",))
        self.node=self._exe(None,("node","nodejs"))
        self.ultra=Path(ultra).resolve() if ultra else None
        if self.ultra and self.ultra.is_dir(): self.ultra=self.ultra/"PowerShellUltra.psd1"
        self.mutation_lock=threading.RLock()
        self.godot_lock=threading.RLock()
        self.api_lock=threading.RLock()
        self.allow_local_remote=allow_local_remote
        self.repo=Repository(self)
        self.tasks=Tasks(self)
        self.expansions=ExpansionRegistry(self)
        self.bridge=BridgeHub()
        self.api=None
        self.api_source=None
        self.godot_version=None
        self.tools={}
        self._register()
    def _exe(self, specified, names):
        if specified:
            p=Path(specified).expanduser()
            if p.is_file(): return str(p.resolve())
            raise ToolError("Configured executable not found: "+str(specified))
        for name in names:
            v=shutil.which(name)
            if v: return v
        return None
    def path(self, raw, *, file=False, exists=True):
        if not isinstance(raw,str) or not raw or len(raw)>400 or "\x00" in raw: raise ToolError("Invalid workspace-relative path")
        # Windows syntax, alternate data streams and traversal rejected everywhere.
        if "\\" in raw or ":" in raw or raw.startswith("/") or any(p in {"",".."} for p in raw.split("/")): raise ToolError("Use a forward-slash, workspace-relative path")
        if any(prohibited(p) for p in raw.split("/")): raise ToolError("Path excluded from project tools")
        p=self.root
        for part in raw.split("/"):
            if part==".": continue
            p=p/part
            if p.is_symlink() or (hasattr(p,"is_junction") and p.is_junction()): raise ToolError("Symlinks and junctions are not followed")
        p=p.resolve(strict=False)
        if not p.is_relative_to(self.root): raise ToolError("Path outside workspace")
        if exists and not p.exists(): raise ToolError("Path does not exist")
        if file and p.exists() and not p.is_file(): raise ToolError("Expected a file")
        return p
    def project(self, raw="."):
        p=self.path(raw)
        if not p.is_dir() or not (p/"project.godot").is_file() or (p/"project.godot").is_symlink(): raise ToolError("Directory does not contain a regular project.godot")
        return p
    def rel(self,p): return p.relative_to(self.root).as_posix()
    def run(self, argv, cwd=None, timeout=60, output_limit=MAX_OUTPUT):
        start=time.monotonic()
        # Drain concurrently, keeping a fixed-size tail per stream; never spool unlimited output to disk.
        env=child_env()
        if argv and argv[0]==self.git:
            if argv[1:3] in (["--literal-pathspecs","fetch"], ["--literal-pathspecs","push"]):
                env.update(git_network_env())
            env["GIT_TERMINAL_PROMPT"]="0"
            env["GIT_SSH_COMMAND"]="ssh -o BatchMode=yes"
            if argv[1:3] in (["--literal-pathspecs","fetch"], ["--literal-pathspecs","push"]) and os.environ.get("SSH_AUTH_SOCK"):env["SSH_AUTH_SOCK"]=os.environ["SSH_AUTH_SOCK"]
        tails=[bytearray(),bytearray()];counts=[0,0];diagnostic=[False,False]
        def drain(stream,index):
            carry=b""
            try:
                while True:
                    chunk=stream.read(8192)
                    if not chunk:break
                    counts[index]+=len(chunk);tails[index].extend(chunk)
                    if len(tails[index])>output_limit:del tails[index][:-output_limit]
                    sample=carry+chunk
                    if re.search(rb"(?:SCRIPT ERROR|ERROR:|Parse Error:)",sample):diagnostic[index]=True
                    carry=sample[-80:]
            except (OSError,ValueError):pass
            finally:
                try:stream.close()
                except OSError:pass
        try:
            proc=subprocess.Popen(argv,cwd=str(cwd or self.root),stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,env=env,shell=False,start_new_session=os.name!="nt")
            threads=[threading.Thread(target=drain,args=(stream,i),daemon=True) for i,stream in enumerate((proc.stdout,proc.stderr))]
            for t in threads:t.start()
            try:code=proc.wait(timeout=timeout);status="ok" if code==0 else "error"
            except subprocess.TimeoutExpired:
                if os.name!="nt":
                    try:os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                else:proc.kill()
                code=proc.wait();status="timeout"
            for t in threads:t.join(1)
            if any(t.is_alive() for t in threads) and os.name!="nt":
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                for t in threads:t.join(.5)
            # Descendants holding pipe handles may outlive direct parent; never block indefinitely.
            def result(i):
                data=bytes(tails[i]).decode("utf-8","replace")
                return ("[earlier output omitted]\n" if counts[i]>output_limit else "")+data
            return {"status":status,"exit_code":code,"stdout":result(0),"stderr":result(1),"stdout_truncated":counts[0]>output_limit,"stderr_truncated":counts[1]>output_limit,"stdout_bytes":counts[0],"stderr_bytes":counts[1],"diagnostic_detected":any(diagnostic),"descendant_output_pending":any(t.is_alive() for t in threads),"duration_ms":round((time.monotonic()-start)*1000)}
        except OSError as e:return {"status":"error","error":str(e),"exit_code":None}
    def add(self,name,description,params,fn,requires=None):
        self.tools[name]={"name":name,"description":description,"parameters":params,"handler":fn,"requires":requires}
    def available(self,t):
        return not t["requires"] or bool({"godot":self.godot,"git":self.git,"node":self.node,"ultra":self.pwsh and self.ultra and self.ultra.is_file()}.get(t["requires"]))
    def describe(self,name):
        t=self.tools.get(name)
        if t:return {k:v for k,v in t.items() if k!="handler"}|{"available":self.available(t)}
        found,_=self.expansions.scan()
        if name in found:return self.expansion_description(name,found[name])
        raise ToolError("Unknown tool: "+str(name))
    def expansion_description(self,name,m):
        return {"name":name,"description":m["description"],"parameters":m["inputs"],"available":all(self.available(self.tools[x["tool"]]) for x in m["steps"]),"source":"file-defined expansion"}
    def discover(self,query=""):
        q=query.lower().split() if isinstance(query,str) else []
        found,errors=self.expansions.scan()
        options=[self.describe(n) for n in self.tools]+[self.expansion_description(n,m) for n,m in found.items()]
        if q: options.sort(key=lambda t:sum(x in (t["name"]+" "+t["description"]).lower() for x in q),reverse=True)
        return {"tools":options,"expansion_diagnostics":errors,"runtime":{"godot":bool(self.godot),"git":bool(self.git),"node":bool(self.node),"powershell_ultra":bool(self.pwsh and self.ultra and self.ultra.is_file())},"workspace":str(self.root)}
    def invoke(self,name,args):
        if not isinstance(name,str) or not isinstance(args,dict):raise ToolError("Tool name and object arguments required")
        if name.startswith("exp."):return self.expansions.invoke(name,args)
        t=self.tools.get(name)
        if not t:raise ToolError("Unknown tool; discover tools first")
        if not self.available(t):raise ToolError("Required runtime unavailable: "+str(t["requires"]))
        # A long Godot export only serializes Godot project operations; discovery, API, room reads and live communication continue.
        lock=(self.mutation_lock if name in {"files.write","files.patch","expansions.create","git.checkpoint","git.sync","git.publish","room.post","tasks.submit","tasks.result"} else
              self.godot_lock if name in {"godot.check","godot.import","godot.run","godot.export"} else self.api_lock if name=="godot.api" else contextlib.nullcontext())
        try:
            with lock:return t["handler"](**args)
        except TypeError as e:raise ToolError("Invalid arguments: "+str(e)) from None
    def list_files(self,path="."):
        p=self.path(path)
        if not p.is_dir(): raise ToolError("Expected a directory")
        files=[]; truncated=False
        for root, dirs, names in os.walk(p,followlinks=False):
            dirs[:]=sorted(d for d in dirs if not prohibited(d) and not (Path(root)/d).is_symlink())
            for n in sorted(names):
                try: f=self.path(self.rel(Path(root)/n),file=True)
                except ToolError: continue
                files.append({"path":self.rel(f),"bytes":f.stat().st_size,"type":f.suffix})
                if len(files)>=MAX_LIST: truncated=True;break
            if truncated:break
        return {"files":files,"truncated":truncated}
    def read_file(self,path,start=1,lines=160):
        p=self.path(path,file=True)
        if p.suffix.lower() not in TEXT_EXT and p.name!=".gitignore": raise ToolError("Not a supported source/text file")
        if type(start)!=int or type(lines)!=int or start<1 or not 1<=lines<=500: raise ToolError("Invalid line window")
        if p.stat().st_size>MAX_FILE: raise ToolError("File exceeds text read limit")
        b=p.read_bytes()
        try: s=b.decode("utf-8")
        except UnicodeDecodeError: raise ToolError("File is not UTF-8")
        all_lines=s.splitlines(True)
        if start>len(all_lines)+1: raise ToolError("Start line beyond file")
        content="".join(all_lines[start-1:start-1+lines])
        return {"path":path,"sha256":sha(b),"total_lines":len(all_lines),"start":start,"content":content[:MAX_OUTPUT],"truncated":start-1+lines<len(all_lines) or len(content)>MAX_OUTPUT}
    def write_file(self,path,content,expected_sha256=None):
        p=self.path(path,file=True,exists=False)
        if p.suffix.lower() not in TEXT_EXT and p.name!=".gitignore": raise ToolError("Not a supported project source file")
        if not isinstance(content,str):raise ToolError("Content must be text")
        b=content.encode("utf-8")
        if len(b)>MAX_FILE:raise ToolError("File exceeds write limit")
        if p.exists() and p.stat().st_size>MAX_FILE:raise ToolError("Existing source exceeds write limit")
        old=p.read_bytes() if p.exists() else None
        current=sha(old) if old is not None else None
        if expected_sha256!=current: return {"status":"conflict","path":path,"current_sha256":current,"detail":"Read latest file and reconcile before retry"}
        p.parent.mkdir(parents=True,exist_ok=True)
        # Recheck after creation, then write atomically; preserve old content for recovery.
        p=self.path(path,file=True,exists=False)
        if old is not None:
            backup=self.root/".aitoollab"/"backup"/current
            if backup.parent.is_symlink() or backup.parent.parent.is_symlink(): raise ToolError("Backup directory is a symlink")
            backup.parent.mkdir(parents=True,exist_ok=True)
            if not backup.exists(): backup.write_bytes(old)
        fd,temp=tempfile.mkstemp(prefix=".aitoollab-",dir=p.parent)
        try:
            with os.fdopen(fd,"wb") as f: f.write(b);f.flush();os.fsync(f.fileno())
            live=sha(p.read_bytes()) if p.exists() else None
            if live!=current: return {"status":"conflict","path":path,"current_sha256":live}
            os.replace(temp,p)
        finally:
            if os.path.exists(temp):os.unlink(temp)
        return {"status":"ok","path":path,"sha256":sha(b),"previous_sha256":current,"bytes":len(b)}
    def patch_file(self,path,old_text,new_text,expected_sha256):
        p=self.path(path,file=True)
        if not isinstance(old_text,str) or not old_text or not isinstance(new_text,str):raise ToolError("Patch requires nonempty exact old_text and string new_text")
        if p.stat().st_size>MAX_FILE:raise ToolError("File exceeds patch limit")
        b=p.read_bytes();current=sha(b)
        if current!=expected_sha256:return {"status":"conflict","current_sha256":current,"path":path}
        try:s=b.decode("utf-8")
        except UnicodeDecodeError:raise ToolError("File is not UTF-8")
        matches=s.count(old_text)
        if matches!=1:return {"status":"ambiguous","matches":matches,"detail":"Read latest source and supply uniquely matching text"}
        return self.write_file(path,s.replace(old_text,new_text,1),expected_sha256)
    def search_files(self,query,path="."):
        if not isinstance(query,str) or len(query)>200 or not query.strip():raise ToolError("Search needs a short query")
        hits=[]
        listing=self.list_files(path)
        for item in listing["files"]:
            try:
                p=self.path(item["path"],file=True)
                if p.suffix.lower() not in TEXT_EXT or item["bytes"]>MAX_FILE:continue
                for i,line in enumerate(p.read_text(encoding="utf-8").splitlines(),1):
                    if query.casefold() in line.casefold():
                        hits.append({"path":item["path"],"line":i,"text":line[:400]})
                        if len(hits)>=50:return {"hits":hits,"truncated":True}
            except (ToolError,OSError,UnicodeError):continue
        return {"hits":hits,"truncated":listing["truncated"]}
    def godot_info(self):
        if self.godot_version is None:self.godot_version=self.run([self.godot,"--version"],timeout=15)
        help_result=self.run([self.godot,"--help"],timeout=15,output_limit=100_000)
        opts=sorted(set(re.findall(r"--[a-z][a-z0-9-]+",help_result["stdout"])))
        return {"version":self.godot_version,"executable":self.godot,"flags":opts,"help_truncated":len(help_result["stdout"])>=100_000}
    def godot_api(self,query,limit=8):
        if not isinstance(query,str) or not query.strip() or len(query)>120 or type(limit)!=int or not 1<=limit<=20:raise ToolError("Invalid API query")
        if self.api is None:
            with tempfile.TemporaryDirectory() as tmp:
                result=self.run([self.godot,"--headless","--dump-extension-api"],cwd=tmp,timeout=90)
                p=Path(tmp)/"extension_api.json"
                if result["status"]!="ok" or not p.is_file(): return {"status":"error","detail":"Engine API dump unavailable", "process":result}
                if p.stat().st_size>80_000_000:raise ToolError("Engine API dump exceeds limit")
                self.api=json.loads(p.read_text(encoding="utf-8"))
            self.api_source=self.godot_info()["version"]["stdout"].strip()
        q=query.casefold()
        class_filter,separator,member=q.partition(".")
        if separator:q=member
        rows=[]
        for c in self.api.get("classes",[]):
            name=c.get("name",""); methods=c.get("methods",[]); props=c.get("properties",[])
            if separator and class_filter!=name.casefold():continue
            exact=not separator and q==name.casefold()
            matches=[m for m in methods if q in m.get("name","").casefold()]
            pm=[p for p in props if q in p.get("name","").casefold()]
            if exact or q in name.casefold() or matches or pm:
                rows.append((100 if exact else 50 if q in name.casefold() else 1,{"class":name,"inherits":c.get("inherits"),"methods":[{k:m[k] for k in ("name","arguments","return_value","is_static","is_const") if k in m} for m in (methods[:30] if exact else matches[:12])],"properties":(props[:25] if exact else pm[:12]),"method_count":len(methods),"property_count":len(props)}))
        rows.sort(key=lambda x:(-x[0],x[1]["class"]))
        return {"source":"installed engine extension API dump","version":self.api_source,"matches":[v for _,v in rows[:limit]],"total_matches":len(rows)}
    def godot_project(self,project="."):
        p=self.project(project)
        if (p/"project.godot").stat().st_size>MAX_FILE:raise ToolError("project.godot exceeds read limit")
        cfg=(p/"project.godot").read_text(encoding="utf-8")[:MAX_OUTPUT]
        listing=self.list_files(self.rel(p))
        return {"project":self.rel(p),"configuration":cfg,"files":listing["files"],"truncated":listing["truncated"],"native_runtime":str(self.godot)}
    @staticmethod
    def mark_godot_errors(r):
        if (r.get("diagnostic_detected") or re.search(r"(?m)^\s*(?:SCRIPT ERROR|ERROR:|Parse Error:)",r.get("stdout","")+"\n"+r.get("stderr",""))) and r["status"]=="ok":r["status"]="diagnostic_error"
        return r
    def godot_check(self,project,script):
        p=self.project(project); f=self.path(script,file=True)
        if f.suffix.lower()!=".gd" or not f.is_relative_to(p):raise ToolError("Script must be a .gd within project")
        return self.mark_godot_errors(self.run([self.godot,"--headless","--path",str(p),"--script","res://"+f.relative_to(p).as_posix(),"--check-only"],cwd=p,timeout=60))
    def godot_import(self,project="."):
        p=self.project(project)
        return self.mark_godot_errors(self.run([self.godot,"--headless","--path",str(p),"--import"],cwd=p,timeout=120))
    def godot_run(self,project=".",frames=120):
        if type(frames)!=int or not 1<=frames<=1800:raise ToolError("frames must be 1..1800")
        p=self.project(project)
        return self.mark_godot_errors(self.run([self.godot,"--headless","--path",str(p),"--quit-after",str(frames)],cwd=p,timeout=60))
    def godot_export(self,project,preset,output):
        p=self.project(project); target=self.path(output,exists=False)
        if not isinstance(preset,str) or not preset or len(preset)>100 or not target.is_relative_to(p):raise ToolError("Invalid export preset or output outside project")
        if not (p/"export_presets.cfg").exists():raise ToolError("No export_presets.cfg in project")
        # New dedicated output directory prevents overwriting the main output or companion PCK/WASM files.
        if target.parent==p or target.parent.exists() or target.exists():return {"status":"conflict","detail":"Export requires a new dedicated output directory; existing files were not touched"}
        target.parent.mkdir(parents=True,exist_ok=False)
        return self.mark_godot_errors(self.run([self.godot,"--headless","--path",str(p),"--export-release",preset,str(target)],cwd=p,timeout=180))
    def git_status(self):
        return self.repo.status()
    def git_diff(self):
        paths=self.run([self.git,"diff","--name-only","-z","HEAD","--"],timeout=15,output_limit=100_000)
        if paths["status"]!="ok":return paths
        if paths["stdout"].startswith("[earlier output omitted]"):return {"status":"error","detail":"Changed-path list too large"}
        selected=[];excluded=0
        for name in paths["stdout"].split("\x00"):
            if not name:continue
            try:
                p=self.path(name,exists=False)
                if p.suffix.lower() not in TEXT_EXT:raise ToolError("Not recognized source")
                selected.append(name)
            except ToolError:excluded+=1
        if not selected:return {"status":"ok","stdout":"","excluded_paths":excluded,"detail":"No tracked, eligible source diffs"}
        return self.run([self.git,"--literal-pathspecs","diff","--no-ext-diff","--no-textconv","HEAD","--",*selected],timeout=15)|{"excluded_paths":excluded}
    def ultra_query(self,query=""):
        if not isinstance(query,str) or len(query)>300: raise ToolError("Query too large")
        words=query.casefold().split()
        matches=[t for t in self.discover(query)["tools"] if all(
            word in (t["name"]+" "+t["description"]).casefold() for word in words)][:12]
        fallback={"source":"ToolLab native registry","matches":matches}
        if not (self.pwsh and self.ultra and self.ultra.is_file()):
            return {"status":"ok","ultra_available":False,"detail":"Ultra module unavailable","data":fallback}
        script=Path(__file__).with_name("UltraAdapter.ps1")
        result=self.run([self.pwsh,"-NoProfile","-NonInteractive","-File",str(script),"-ModulePath",str(self.ultra),"-Query",query],timeout=90)
        try:
            parsed=json.loads(result["stdout"])
            if not parsed.get("matches"):
                return {"status":result["status"],"ultra_available":True,"ultra_status":parsed.get("status"),"detail":"No Ultra matches","data":fallback}
            return {"status":result["status"],"ultra_available":True,"data":dict(parsed,source="PowerShell Ultra")}
        except ValueError:return result|{"detail":"Ultra adapter did not return machine-readable JSON"}
    def _register(self):
        self.add("files.list","List project files (bounded; excludes internal and secret paths).",{"path":"directory, optional '.'"},self.list_files)
        self.add("files.read","Read source with line window and SHA-256 for safe update.",{"path":"file","start":"optional integer","lines":"optional integer"},self.read_file)
        self.add("files.search","Search source lines for literal query.",{"query":"string","path":"optional directory"},self.search_files)
        self.add("files.write","Write/create project text atomically. Supply SHA-256 returned by read, null for new.",{"path":"file","content":"complete UTF-8 content","expected_sha256":"string or null"},self.write_file)
        self.add("files.patch","Replace one unique exact text fragment using file SHA-256, preserving untouched bytes.",{"path":"file","old_text":"exact text occurring once","new_text":"replacement","expected_sha256":"current file hash"},self.patch_file)
        self.add("godot.info","Detect real Godot version and command-line flags from installed executable.",{},self.godot_info,"godot")
        self.add("godot.api","Find installed-engine class, property or method metadata; no fabricated API.",{"query":"class or method name","limit":"optional integer"},self.godot_api,"godot")
        self.add("godot.project","Inspect project configuration and source files.",{"project":"directory, optional '.'"},self.godot_project,"godot")
        self.add("godot.check","Validate GDScript via actual Godot compiler and return diagnostics.",{"project":"directory","script":"workspace-relative .gd"},self.godot_check,"godot")
        self.add("godot.import","Headless project import; returns actual resource diagnostics.",{"project":"optional directory"},self.godot_import,"godot")
        self.add("godot.run","Headless smoke run of the main scene for a bounded frame count.",{"project":"optional directory","frames":"optional integer"},self.godot_run,"godot")
        self.add("godot.export","Export via real project preset; requires matching export templates.",{"project":"directory","preset":"name","output":"project-relative destination in workspace"},self.godot_export,"godot")
        self.add("git.status","Inspect local Git status; no network or pushes.",{},self.git_status,"git")
        self.add("git.diff","Inspect local tracked changes against HEAD.",{},self.git_diff,"git")
        self.add("ultra.find","Search PowerShell Ultra with labeled native registry fallback.",{"query":"optional search text"},self.ultra_query)
        self.add("git.checkpoint","Commit explicitly named workspace files, expected HEAD required; preserves unrelated staged work by refusing conflict.",{"paths":"array of file paths","message":"string","expected_head":"SHA or null"},self.repo.checkpoint,"git")
        self.add("git.sync","Fetch configured GitHub origin; fast-forward or reconcile disjoint file changes, report overlap.",{"expected_head":"SHA"},self.repo.sync,"git")
        self.add("git.publish","Push current branch to configured origin without force; expected HEAD required.",{"expected_head":"SHA"},self.repo.publish,"git")
        self.add("room.post","Write a uniquely named append-only message to repository coordination files.",{"author":"name","text":"message","reply_to":"optional message id"},self.repo.post)
        self.add("room.list","Read recent persisted coordination messages.",{"limit":"optional 1..100"},self.repo.list)
        self.add("expansions.create","Create a discoverable repo-file tool by composing existing typed native operations.",{"definition":"schema 1 expansion object"},self.expansions.create)
        self.add("expansions.list","List committed/local expansion files and validation diagnostics.",{},self.expansions.list)
        self.add("godot.live_clients","List recently connected native Godot editors and runtime scenes.",{},self.bridge.list_clients)
        self.add("godot.live_command","Queue snapshot/set_property/ai_response/save_scene to actual connected Godot client; await receipt.",{"client":"id","operation":"name","arguments":"object"},self.bridge.command)
        self.add("godot.events","Read actual Godot observations, AI requests and command results by cursor.",{"after":"optional integer","limit":"optional integer"},self.bridge.since)


        def lab_stats(text):return run_lab(self,"lab.stats",dict(text=text))
        def lab_transform(text,operation,column="",value=""):return run_lab(self,"lab.transform",dict(text=text,operation=operation,column=column,value=value))
        def lab_group(text,group_column,value_column,missing_policy="skip"):return run_lab(self,"lab.group",dict(text=text,group_column=group_column,value_column=value_column,missing_policy=missing_policy))
        def lab_diff(before,after):return run_lab(self,"lab.diff",dict(before=before,after=after))
        def lab_calculate(expressions):return run_lab(self,"lab.calculate",dict(expressions=expressions))
        self.add("lab.stats","Analyze CSV or JSON rows and numeric columns.",{"text":"CSV or JSON text"},lab_stats,"node")
        self.add("lab.transform","Filter, sort or deduplicate CSV/JSON; return up to 50 rows.",{"text":"CSV or JSON text","operation":"filter-contains/filter-equals/filter-gt/filter-lt/sort-asc/sort-desc/dedupe","column":"optional column","value":"optional filter value"},lab_transform,"node")
        self.add("lab.group","Group numeric data; report missing values, mean and totals.",{"text":"CSV or JSON text","group_column":"group column","value_column":"numeric column","missing_policy":"skip or zero (optional)"},lab_group,"node")
        self.add("lab.diff","Compare two texts with a bounded line diff.",{"before":"original text","after":"revised text"},lab_diff,"node")
        self.add("lab.calculate","Evaluate arithmetic and variable assignments in a bounded session.",{"expressions":"array of arithmetic expressions, max 20"},lab_calculate,"node")

        self.add("tasks.submit","Create a durable inspection task addressed to a named AI worker. Checkpoint the returned path to share it.",{"author":"actor name","target":"worker actor","prompt":"inspection task text"},self.tasks.submit)
        self.add("tasks.list","List targeted durable tasks, their state and receipt paths.",{"target":"optional worker name","pending_only":"optional bool","limit":"optional 1–50"},self.tasks.list)
        self.add("tasks.result","Append a task attempt result with matching task digest and actor.",{"task_id":"task id","task_digest":"digest from listing","actor":"target worker","source_commit":"inspected commit","model":"model ID","status":"completed or failed","text":"result text","tools":"array of tool names"},self.tasks.result)
        self.add("git.read","Read a committed UTF-8 file at a specific commit. No untracked data.",{"path":"workspace-relative path","commit":"commit SHA"},self.repo.read_committed,"git")
        self.add("git.tree","List bounded eligible committed files at a commit.",{"commit":"commit SHA","path":"optional path prefix"},self.repo.tree,"git")
