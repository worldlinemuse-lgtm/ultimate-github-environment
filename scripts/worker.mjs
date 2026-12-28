/* A named local-model worker. One dedicated checkout per worker is recommended.
 * Repo tasks are inspection requests. The remote prompt does not get write or execution tools.
 * A result is an append-only attempt; duplicate read-only work is possible if actors overlap.
 */
import {runAgent} from '../web/src/agent.js';
import {pathToFileURL} from "node:url";
import {parseArgs} from 'node:util';
import {setTimeout as sleep} from 'node:timers/promises';

const READ=new Set(['git.read','git.tree','godot.info','godot.api','lab.stats','lab.transform','lab.group','lab.diff','lab.calculate']);
async function request(url,options={}){
 const r=await fetch(url,{...options,signal:AbortSignal.timeout(135000)});
 if(!r.ok)throw Error('Native request failed ('+r.status+')');
 return r.json();
}
export async function work({origin,actor,provider,model,mode='native',publish=false,sync=false,limit=5}){
 if(!/^http:\/\/127\.0\.0\.1:\d{1,5}$/.test(origin))throw Error('Use the worker-local ToolLab loopback URL');
 if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,59}$/.test(actor)||!['local-ollama','local-lmstudio'].includes(provider)||!model||model.length>200)throw Error('Set a distinct actor and a local provider/model ID');
 if(!['native','json'].includes(mode)||!Number.isInteger(limit)||limit<1||limit>20||publish&&!sync)throw Error('Invalid worker settings');
 const session=await request(origin+'/api/session');
 async function api(endpoint,body){
  const data=await request(origin+'/api/'+endpoint,{method:'POST',headers:{'Content-Type':'application/json','X-Lab-Session':session.token},body:JSON.stringify(body)});
  return data.result;
 }
 const invoke=(name,args={})=>api('invoke',{name,arguments:args});
 const success=(r,label)=>{if(r.status!=='ok')throw Error(label+': '+(r.detail||r.status));return r;};
 async function clean(){
  const r=success(await invoke('git.status'),'git status');
  if(r.changes.length||r.excluded_count)throw Error('Worker checkout is dirty; checkpoint or reconcile first');
  return r.head;
 }
 let head=await clean();
 if(sync){head=success(await invoke('git.sync',{expected_head:head}),'Sync').head;}
 const {tasks,diagnostics}=await invoke('tasks.list',{target:actor,pending_only:true,limit});
 if(diagnostics)console.error('Task records with validation errors:',diagnostics);
 const done=[];
 for(const job of tasks){
  // Only execute durable jobs from the pinned commit. A browser draft is not a shared task.
  let committed;
  try{committed=JSON.parse((await invoke('git.read',{path:'coordination/tasks/'+job.id+'/task.json',commit:head})).content)}
  catch{continue;}
  if(!['schema','id','author','target','prompt','created_at'].every(k=>committed[k]===job[k]))continue;
  const commit=head,tools=[];
  let text,status,lastToolFailed=false;
  try{
   const result=await runAgent({history:[{role:'user',content:'Repository inspection task for '+actor+'. Inspect commit '+commit+'. Do not execute repository scripts or make changes. Report findings and evidence. Task:\n'+job.prompt}],mode,maxRounds:7,maxCalls:12,
    onEvent:event=>{if(event.type==="tool-result"){const r=event.result;lastToolFailed=Boolean(r?.error||r?.status&&!["ok","no_change"].includes(r.status));}},
    call:(messages,options)=>api('local-model',{provider,model,messages,tools:options.toolChoice==='none'?null:options.tools,max_tokens:1024}),
    execute:async ({endpoint,body})=>{
     if(endpoint==='discover'){
      const catalog=await api(endpoint,body);
      return {tools:catalog.tools.filter(t=>READ.has(t.name))};
     }
     if(endpoint==='describe'){
      if(!READ.has(body.name))throw Error('Inspection worker: unavailable tool');
      return api(endpoint,body);
     }
     if(endpoint!=='invoke'||!READ.has(body.name))throw Error('Inspection worker: unavailable tool');
     if(body.name.startsWith('git.'))body.arguments.commit=commit;
     tools.push(body.name);
     return api(endpoint,body);
    }});
   status=result.status==='final'&&result.text?.trim()&&!lastToolFailed?'completed':'failed';
   text=(result.text||'Model stopped without a final response.').slice(0,12000);
  }catch(e){
   status='failed';text='Worker inference or transport failed: '+String(e.message).slice(0,300);
  }
  if(await clean()!==commit)throw Error('Checkout revision changed during inspection');
  const result=success(await invoke('tasks.result',{task_id:job.id,task_digest:job.task_digest,actor,source_commit:commit,model,status,text,tools}),'Write result');
  head=success(await invoke('git.checkpoint',{paths:[result.path],message:'Worker '+actor+' recorded '+job.id,expected_head:head}),'Checkpoint').head;
  if(publish){
   let pushed=await invoke('git.publish',{expected_head:head});
   if(pushed.status!=='ok'){
    head=success(await invoke('git.sync',{expected_head:head}),'Reconcile result').head;
    pushed=await invoke('git.publish',{expected_head:head});
   }
   success(pushed,'Publish result; local checkpoint retained');
  }
  done.push({task_id:job.id,status,path:result.path,head});
 }
 return {actor,model,receipts:done};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 try{
  const {values}=parseArgs({options:{origin:{type:'string',default:'http://127.0.0.1:8765'},actor:{type:'string'},provider:{type:'string',default:'local-ollama'},model:{type:'string'},mode:{type:'string',default:'native'},sync:{type:'boolean'},publish:{type:'boolean'},watch:{type:'boolean'}}});
  do{console.log(JSON.stringify(await work(values)));if(values.watch)await sleep(15000);}while(values.watch);
 }catch(e){console.error(String(e.message));process.exitCode=1;}
}
