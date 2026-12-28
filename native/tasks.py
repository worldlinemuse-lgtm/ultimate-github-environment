"""Repository-backed, targeted AI inspection tasks and append-only attempt receipts."""
from __future__ import annotations
import json, re, uuid, datetime, hashlib
from pathlib import Path

ID = re.compile(r"[a-f0-9]{32}")
ACTOR = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,59}")
HEAD = re.compile(r"[a-f0-9]{40,64}")

def identifier(value, pattern, label):
    if not isinstance(value,str) or not pattern.fullmatch(value):
        raise ValueError("Invalid "+label)
    return value

def string(value, limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError("Invalid text field")
    return value

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def digest(record):
    return hashlib.sha256(json.dumps(record,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

class Tasks:
    def __init__(self, engine):
        self.e=engine

    def _read(self,path):
        f=self.e.path(path,file=True)
        if f.stat().st_size>48000:
            raise ValueError("Invalid task record size")
        return json.loads(f.read_text(encoding="utf-8"))

    def _write(self,path,record):
        return self.e.write_file(path,json.dumps(record,ensure_ascii=False,indent=2)+"\n",None)

    def _load(self,task):
        identifier(task,ID,"task ID")
        path=f"coordination/tasks/{task}/task.json"
        m=self._read(path)
        if set(m)!={"schema","id","author","target","prompt","created_at"} or m["schema"]!=1 or m["id"]!=task:
            raise ValueError("Invalid task")
        identifier(m["author"],ACTOR,"author")
        identifier(m["target"],ACTOR,"target")
        string(m["prompt"],8000)
        string(m["created_at"],80)
        return m

    def submit(self,author,target,prompt):
        identifier(author,ACTOR,"author");identifier(target,ACTOR,"target");string(prompt,8000)
        task=uuid.uuid4().hex
        record=dict(schema=1,id=task,author=author,target=target,prompt=prompt,created_at=now())
        path=f"coordination/tasks/{task}/task.json"
        return self._write(path,record)|{"task":record}

    def _attempt(self,task,f):
        result=self._read(self.e.rel(f))
        if set(result)!={"schema","id","task_id","task_digest","actor","source_commit","model","status","text","created_at","tools"}:
            raise ValueError("Invalid result schema")
        if result["schema"]!=1 or "attempt-"+result["id"]!=f.stem or result["task_id"]!=task["id"] or result["task_digest"]!=digest(task) or result["actor"]!=task["target"]:
            raise ValueError("Result does not belong to task")
        identifier(result["id"],ID,"receipt id")
        if result["status"] not in ("completed","failed"):raise ValueError("Invalid status")
        identifier(result["source_commit"],HEAD,"source commit")
        string(result["created_at"],80);string(result["model"],200);string(result["text"],12000)
        self._tools(result["tools"])
        return result

    @staticmethod
    def _tools(tools):
        if not isinstance(tools,list) or len(tools)>22 or any(not isinstance(x,str) or not re.fullmatch(r"[a-zA-Z_.-]{1,80}",x) for x in tools):
            raise ValueError("Invalid tool names")

    def list(self,target=None,pending_only=False,limit=20):
        if target is not None:identifier(target,ACTOR,"target")
        if type(pending_only)!=bool or type(limit)!=int or not 1<=limit<=50:raise ValueError("Invalid task listing arguments")
        base=self.e.path("coordination/tasks",exists=False)
        if not base.exists():return {"tasks":[],"diagnostics":0,"truncated":False}
        tasks=[];errors=0
        dirs=sorted(base.iterdir())
        for folder in dirs[:2000]:
            if not ID.fullmatch(folder.name):continue
            try:
                task=self._load(folder.name)
                if target is not None and task["target"]!=target:continue
                attempts=[]
                for file in list(folder.glob("attempt-*.json"))[:100]:
                    try:attempts.append(self._attempt(task,file))
                    except Exception:errors+=1
                completed=any(x["status"]=="completed" for x in attempts)
                if pending_only and (completed or attempts):continue
                task|={"task_digest":digest(task),"state":"completed" if completed else "failed" if attempts else "pending","attempts":len(attempts)}
                # Full results can be read through ordinary repository files. Return only bounded summaries.
                task["receipts"]=[{"id":x["id"],"status":x["status"],"path":f"coordination/tasks/{task['id']}/attempt-{x['id']}.json"} for x in sorted(attempts,key=lambda x:x["created_at"])[-5:]]
                tasks.append(task)
            except Exception:errors+=1
        tasks.sort(key=lambda x:(x["created_at"],x["id"]))
        return {"tasks":tasks[:limit],"diagnostics":errors,"truncated":len(dirs)>2000 or len(tasks)>limit}

    def result(self,task_id,task_digest,actor,source_commit,model,status,text,tools):
        task=self._load(task_id)
        if task_digest!=digest(task) or actor!=task["target"]:raise ValueError("Task changed or actor differs from target")
        identifier(source_commit,HEAD,"source commit")
        string(model,200);string(text,12000);self._tools(tools)
        if status not in ("completed","failed"):raise ValueError("Invalid result status")
        receipt=uuid.uuid4().hex
        record=dict(schema=1,id=receipt,task_id=task_id,task_digest=task_digest,actor=actor,source_commit=source_commit,model=model,status=status,text=text,tools=tools,created_at=now())
        path=f"coordination/tasks/{task_id}/attempt-{receipt}.json"
        return self._write(path,record)|{"receipt_id":receipt}
