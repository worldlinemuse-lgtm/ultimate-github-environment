/* Runs the production JS agent loop against a live local server and a real Godot binary.
   Scripted model replies supply a deliberately deterministic tool sequence. */
import {runAgent} from '../web/src/agent.js';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const origin=process.argv[2];
const session=await (await fetch(origin+'/api/session')).json();
const headers={'Content-Type':'application/json','X-Lab-Session':session.token};
async function execute({endpoint,body}){
 const response=await fetch(origin+'/api/'+endpoint,{method:'POST',headers,body:JSON.stringify(body)});
 const data=await response.json();
 if(!response.ok)throw Error(data.error);
 return data.result;
}
let round=0,actual=[],events=[];
const good=fs.readFileSync(new URL('../demo/main.gd',import.meta.url),'utf8');
const tool=(n,a)=>({text:'',toolCalls:[{id:'call'+round,name:n,arguments:JSON.stringify(a)}]});
const invoke=(name,args)=>tool('invoke_tool',{name,arguments_json:JSON.stringify(args)});
const response=await runAgent({history:[{role:'user',content:'Find and repair the Godot error.'}],execute:async d=>{const r=await execute(d);actual.push({tool:d.body.name||d.endpoint,result:r});return r;},onEvent:e=>events.push(e.type),call:async m=>{
 round++;let last=m.at(-1);let r=last.role==='tool'?JSON.parse(last.content):null;
 switch(round){
 case 1:return tool('discover_tools',{query:'Godot'});
 case 2:assert(r.tools.some(t=>t.name==='godot.check'&&t.available));return invoke('godot.api',{query:'Node3D.get_position',limit:1});
 case 3:assert.equal(r.matches[0].methods[0].name,'get_position');return invoke('godot.check',{project:'.',script:'main.gd'});
 case 4:assert.notEqual(r.status,'ok');return invoke('files.read',{path:'main.gd'});
 case 5:return invoke('files.write',{path:'main.gd',content:good,expected_sha256:r.sha256});
 case 6:assert.equal(r.status,'ok');return invoke('godot.check',{project:'.',script:'main.gd'});
 case 7:assert.equal(r.status,'ok');return invoke('godot.run',{project:'.',frames:3});
 default:assert(r.stdout.includes('AI_TOOLLAB_GODOT_READY'));return {text:'Verified repair and headless scene execution.',toolCalls:[]};
 }
}});
assert.equal(response.status,'final');
assert.equal(actual.length,7);
fs.writeFileSync(new URL('../evidence/agent-native-integration.json',import.meta.url),JSON.stringify({provider:'scripted model fixture; no live inference',rounds:round,actual_operations:actual.length,response,receipts:actual,events},null,2));
console.log('PASS: 8 scripted model replies, 7 actual native operations, real engine API query, parse error diagnosed, source fixed, validation passed, headless execution passed.');
