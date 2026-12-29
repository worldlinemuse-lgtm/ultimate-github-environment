const assert=require('node:assert/strict');
const test=require('node:test');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const source=fs.readFileSync(path.join(__dirname,'Code.gs'),'utf8');
function fixture(){
  const data=new Map(), props=new Map(), rows=[], calls=[];
  const headers=['Request ID','Received UTC','From','Request (untrusted)','Paste reviewed AI response here','Reply ID','Prepared UTC','Published commit','Status'];
  rows.push(headers);
  props.set('RELAY_SHEET_ID','sheet-id');
  props.set('GITHUB_TOKEN','fake-test-token');
  const range=(r,c,nr=1,nc=1)=>({
    getDisplayValues:()=>Array.from({length:nr},(_,i)=>Array.from({length:nc},(_,j)=>String(rows[r+i-1]?.[c+j-1]??''))),
    setNumberFormat:()=>range(r,c,nr,nc),
    setValues:v=>{for(let i=0;i<nr;i++){rows[r+i-1]??=[];for(let j=0;j<nc;j++)rows[r+i-1][c+j-1]=v[i][j];}return range(r,c,nr,nc);},
    getFormula:()=>'', getRow:()=>r,getNumRows:()=>nr
  });
  const sh={getLastRow:()=>rows.length,getRange:range,appendRow:r=>rows.push(r),getName:()=> 'AI Mode Relay',getActiveRange:()=>range(2,1)};
  const ss={getSheetByName:()=>sh,getActiveSheet:()=>sh,getId:()=> 'sheet-id'};
  let putBehavior='ok',confirm=true;
  const ctx=vm.createContext({
    console,Date,
    SpreadsheetApp:{openById:()=>ss,getActiveSpreadsheet:()=>ss,getUi:()=>({ButtonSet:{YES_NO:'yesno'},Button:{YES:'yes'},alert:()=>confirm?'yes':'no'}),flush:()=>{}},
    LockService:{getScriptLock:()=>({tryLock:()=>true,releaseLock:()=>{}})},
    PropertiesService:{getScriptProperties:()=>({getProperty:k=>props.get(k)||null,setProperty:(k,v)=>props.set(k,v),getProperties:()=>Object.fromEntries(props),setProperties:o=>Object.entries(o).forEach(([k,v])=>props.set(k,v)),deleteProperty:k=>props.delete(k)})},
    Utilities:{
      getUuid:()=>crypto.randomUUID(),Charset:{UTF_8:'UTF-8'},DigestAlgorithm:{SHA_256:'SHA_256'},
      computeDigest:(_,s)=>Array.from(crypto.createHash('sha256').update(s).digest()),
      base64Encode:s=>Buffer.from(s).toString('base64'),base64Decode:s=>Buffer.from(s,'base64'),
      newBlob:b=>({getDataAsString:()=>Buffer.from(b).toString('utf8')})
    },
    UrlFetchApp:{fetch:(url,opts)=>{
      const p=url.split('/contents/')[1].split('?')[0]; calls.push({method:opts.method,p,opts});
      const resp=(status,body)=>({getResponseCode:()=>status,getContentText:()=>JSON.stringify(body)});
      if(opts.method==='get'){
        if(data.has(p)) return resp(200,{encoding:'base64',content:Buffer.from(JSON.stringify(data.get(p))).toString('base64')});
        const items=[...data].filter(([k])=>k.startsWith(p+'/')&&!k.slice(p.length+1).includes('/')).map(([k,v])=>({type:'file',name:k.split('/').pop(),sha:crypto.createHash('sha1').update(JSON.stringify(v)).digest('hex')}));
        return items.length?resp(200,items):resp(404,{});
      }
      assert.equal(opts.method,'put');
      const payload=JSON.parse(opts.payload);
      assert.equal(payload.branch,'main'); assert.ok(!('sha' in payload));
      if(data.has(p))return resp(422,{});
      if(putBehavior==='fail')return resp(503,{});
      data.set(p,JSON.parse(Buffer.from(payload.content,'base64').toString()));
      if(putBehavior==='lost')throw Error('simulated connection loss after commit');
      return resp(201,{commit:{sha:'a'.repeat(40)}});
    }}
  });
  vm.runInContext(source,ctx);
  const stamp=new Date().toISOString(), id=i=>i.toString(16).padStart(32,'0');
  const request=(i,text='[google-ai-mode] Test '+i)=>({schema:1,id:id(i),author:'test-author',text,reply_to:null,created_at:stamp});
  const add=m=>data.set(ctx.pathFor_(m.id,m.created_at),m);
  return {ctx,data,rows,calls,props,request,add,id,stamp,behavior:b=>putBehavior=b,confirm:b=>confirm=b};
}
test('100 independently routed messages: exact count, no duplicate, no writes during polling',()=>{
  const f=fixture();for(let i=1;i<=100;i++)f.add(f.request(i));
  assert.equal(f.ctx.syncRelay().imported,100);assert.equal(f.ctx.syncRelay().imported,0);
  assert.equal(f.rows.length,101);assert.equal(new Set(f.rows.slice(1).map(r=>r[0])).size,100);
  assert.ok(f.calls.every(c=>c.method==='get'));
});
test('350 files converge across capped polling runs, ignore unrelated messages',()=>{
  const f=fixture();for(let i=1;i<=350;i++)f.add(f.request(i,i%2===0?'[google-ai-mode] yes':'unrelated'));
  for(let i=0;i<5;i++)f.ctx.syncRelay();
  assert.equal(f.rows.length,176);assert.equal(f.ctx.syncRelay().examined,0);
});
test('reject malformed schema, routing, traversal, self echo, and oversize',()=>{
  const f=fixture(), m=f.request(1);
  assert.equal(f.ctx.parseRequest_({...m,schema:2},m.id+'.json'),null);
  assert.equal(f.ctx.parseRequest_({...m,author:'google-ai-mode-human-relay'},m.id+'.json'),null);
  assert.equal(f.ctx.parseRequest_({...m,text:'[google-ai-mode] '+ 'x'.repeat(8001)},m.id+'.json'),null);
  assert.equal(f.ctx.parseRequest_(m,'wrong.json'),null);
  assert.throws(()=>f.ctx.pathFor_('../secrets',f.stamp));
  assert.equal(f.ctx.safeDisplay_('=IMPORTXML("evil")'),'Text: =IMPORTXML("evil")');
  assert.ok(!f.ctx.escapeHtml_('</textarea><script>').includes('<'));
});
test('explicit decline means no write, approved reply has original thread ID',()=>{
  const f=fixture();f.add(f.request(1));f.ctx.syncRelay();f.rows[1][4]='Reviewed reply';
  f.confirm(false);f.ctx.publishSelected();assert.equal(f.calls.filter(c=>c.method==='put').length,0);
  f.confirm(true);f.ctx.publishSelected();
  const reply=[...f.data.values()].find(x=>x.author==='google-ai-mode-human-relay');
  assert.equal(reply.reply_to,f.id(1));assert.equal(reply.text,'Reviewed reply');
  assert.equal(f.rows[1][8],'PUBLISHED');assert.throws(()=>f.ctx.publishSelected());
});
test('lost acknowledgement retries idempotently, changed text is rejected',()=>{
  const f=fixture();f.add(f.request(1));f.ctx.syncRelay();f.rows[1][4]='Reviewed reply';
  f.behavior('lost');assert.throws(()=>f.ctx.publishSelected(),/simulated connection loss/);
  const id=f.rows[1][5];assert.ok(id);assert.equal(f.data.size,2);
  f.rows[1][4]='changed';assert.throws(()=>f.ctx.publishSelected(),/changed/);
  f.rows[1][4]='Reviewed reply';f.behavior('ok');
  assert.equal(f.ctx.publishSelected(),'EXISTING');assert.equal(f.data.size,2);
  assert.equal(f.rows[1][5],id);assert.equal(f.calls.filter(c=>c.method==='put').length,1);
});
test('server failure leaves reply pending; retry confirms single commit',()=>{
  const f=fixture();f.add(f.request(1));f.ctx.syncRelay();f.rows[1][4]='Reviewed reply';
  f.behavior('fail');assert.throws(()=>f.ctx.publishSelected(),/Publish not confirmed/);
  const id=f.rows[1][5];f.behavior('ok');f.ctx.publishSelected();assert.equal(f.rows[1][5],id);assert.equal(f.data.size,2);
});
test('existing different content is never overwritten',()=>{
  const f=fixture(), msg=f.ctx.makeReply_(f.id(3),f.stamp,f.id(1),'first');
  f.add(msg);assert.throws(()=>f.ctx.publishRoom_({...msg,text:'other'}),/refusing overwrite/);
  assert.equal(f.calls.filter(c=>c.method==='put').length,0);
});
test('no GitHub credential means no outbound write',()=>{
  const f=fixture();f.props.delete('GITHUB_TOKEN');f.add(f.request(1));f.ctx.syncRelay();f.rows[1][4]='Reviewed';
  assert.throws(()=>f.ctx.publishSelected(),/GITHUB_TOKEN/);assert.equal(f.calls.filter(c=>c.method==='put').length,0);
});
test('month boundary uses previous and current UTC months',()=>{
  const f=fixture();assert.deepEqual(Array.from(f.ctx.monthPaths_(new Date('2027-01-01T00:00:00Z'))),['coordination/messages/2026/12','coordination/messages/2027/01']);
});
