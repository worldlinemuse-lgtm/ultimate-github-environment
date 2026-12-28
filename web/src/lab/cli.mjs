import {readFileSync} from 'node:fs';
import {dispatchLab} from './dispatch.js';
try{
 const {name,args}=JSON.parse(readFileSync(process.argv[2],'utf8'));
 console.log(JSON.stringify(dispatchLab(name,args)));
}catch(error){
 console.log(JSON.stringify({status:'error',detail:String(error.message).slice(0,300)}));
}
