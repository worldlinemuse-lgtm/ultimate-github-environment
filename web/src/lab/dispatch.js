import {parseDataset,analyzeDataset} from './data-parse.js';
import {transformDataset,groupNumericStats} from './data-tools.js';
import {lineDiff} from './snapshot-diff.js';
import {createExpressionSession} from './expression-repl.js';

export const LAB_TOOLS=[
 {name:'lab.stats',description:'Analyze CSV or JSON rows and numeric columns.',parameters:{text:'CSV or JSON text'},available:true},
 {name:'lab.transform',description:'Filter, sort or deduplicate CSV/JSON; return up to 50 rows.',parameters:{text:'CSV or JSON text',operation:'filter-contains/filter-equals/filter-gt/filter-lt/sort-asc/sort-desc/dedupe',column:'optional column',value:'optional filter value'},available:true},
 {name:'lab.group',description:'Group numeric data; report missing values, mean and totals.',parameters:{text:'CSV or JSON text',group_column:'group column',value_column:'numeric column',missing_policy:'skip or zero (optional)'},available:true},
 {name:'lab.diff',description:'Compare two texts with a bounded line diff.',parameters:{before:'original text',after:'revised text'},available:true},
 {name:'lab.calculate',description:'Evaluate arithmetic and variable assignments in a bounded session.',parameters:{expressions:'array of arithmetic expressions, max 20'},available:true},
];
function text(value,limit=100000){
 if(typeof value!=='string'||value.length>limit)throw Error('Expected bounded text, up to '+limit+' characters');
 return value;
}
export function dispatchLab(name,a){
 if(!a||typeof a!=='object'||Array.isArray(a))throw Error('Object arguments required');
 const tool=LAB_TOOLS.find(t=>t.name===name);
 if(!tool)throw Error('Unknown Lab tool');
 for(const k of Object.keys(a))if(!Object.hasOwn(tool.parameters,k))throw Error('Unknown argument '+k);
 let result;
 if(name==='lab.calculate'){
  if(!Array.isArray(a.expressions)||a.expressions.length<1||a.expressions.length>20)throw Error('Provide 1–20 expressions');
  const session=createExpressionSession();result=a.expressions.map(x=>session.execute(text(x,200)));
 }else if(name==='lab.diff'){
  result=lineDiff(text(a.before),text(a.after),{maxOutput:8000});
 }else{
  const parsed=parseDataset(text(a.text));
  // The source parser permits many JSON columns. Bound downstream processing as well.
  if((parsed.allColumns||parsed.columns).length>50)throw Error('At most 50 columns supported');
  if(name==='lab.stats'){
   if((parsed.allColumns||parsed.columns).includes('__proto__'))throw Error('Reserved column name __proto__');
   result=analyzeDataset(parsed);
  }else if(name==='lab.group'){
   const rows=groupNumericStats(parsed,{groupColumn:text(a.group_column,200),valueColumn:text(a.value_column,200),missingPolicy:a.missing_policy??'skip'});
   result={groups:rows.length,rows:rows.slice(0,50),truncated:rows.length>50};
  }else{
   const transformed=transformDataset(parsed,{operation:a.operation,column:a.column??'',value:a.value??''});
   result={columns:transformed.columns,count:transformed.records.length,rows:transformed.records.slice(0,50),truncated:transformed.records.length>50};
  }
 }
 const encoded=JSON.stringify(result);
 if(encoded.length>16000)return {status:'error',detail:'Result too large; use a smaller dataset or text window'};
 return {status:result?.status==='omitted'?'omitted':'ok',result};
}
