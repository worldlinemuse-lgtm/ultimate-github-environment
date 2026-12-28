import assert from 'node:assert/strict';
import {decodeCall,runAgent,TOOLS,parseTextCall} from '../web/src/agent.js';
import {buildRequest,TOOL_CAPABLE_PROVIDERS,plainConversationWindow} from '../web/src/provider-api.js';
import {PROVIDERS} from '../web/src/core.js';
assert.equal(PROVIDERS.length,8);
assert.equal(plainConversationWindow([{role:'system',content:'keep'},...Array.from({length:30},()=>({role:'user',content:'x'}))])[0].content,'keep');
assert.equal(TOOLS.length,3);
assert.throws(()=>decodeCall({name:'invoke_tool',arguments:'{"name":"x","arguments_json":"[]"}'}));
assert.throws(()=>decodeCall({name:'discover_tools',arguments:'{"unknown":true}'}));
assert.equal(decodeCall({name:'invoke_tool',arguments:JSON.stringify({name:'files.list',arguments_json:'{}'})}).body.name,'files.list');
assert.equal(buildRequest('openrouter',{model:'openrouter/free',key:'fake',attested:true},[{role:'user',content:'test'}],{tools:TOOLS}).body.model,'openrouter/free');
assert.throws(()=>buildRequest('openrouter',{model:'paid',key:'fake',attested:true},[{role:'user',content:'test'}]));
let n=0,executed=0;
let result=await runAgent({history:[{role:'user',content:'inspect'}],call:async (m)=>{n++;if(n===1)return {text:'',toolCalls:[{id:'1',name:'invoke_tool',arguments:JSON.stringify({name:'godot.info',arguments_json:'{}'})}]};assert(m.some(x=>x.role==='tool'&&x.content.includes('real fixture')));return {text:'done',toolCalls:[]};},execute:async d=>{executed++;assert.equal(d.body.name,'godot.info');return {version:'real fixture'};}});
assert.equal(result.status,'final');assert.equal(executed,1);
n=0;result=await runAgent({history:[{role:'user',content:'inspect'}],mode:'json',call:async m=>++n===1?{text:'{"tool":"discover_tools","arguments":{}}'}:{text:'complete'},execute:async d=>{assert.equal(d.endpoint,'discover');return {tools:[]};}});assert.equal(result.text,'complete');
console.log('Agent/provider tests passed: 8 routes, 3 discovery tools, validation, native and JSON loops, OpenRouter free-route constraint.');

let rounds=0;
await runAgent({history:[],execute:async()=>({tools:Array.from({length:150},(_,i)=>({name:'exp.'+i,description:'x'.repeat(500),available:true}))}),call:async messages=>{
 if(!rounds++)return {toolCalls:[{id:'catalog',name:'discover_tools',arguments:'{}'}]};
 const result=JSON.parse(messages.at(-1).content);
 assert.equal(result.total,150);
 assert.equal(result.tools[0].name,'exp.0');
 return {text:'done'};
}});
