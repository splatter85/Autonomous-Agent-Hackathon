// Recompute qualification from the case receipts and write only the derived audit.
import {readdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {auditReceipts} from './av15-coverage.js';

const root=path.resolve(process.argv[2]||'evidence/av15'),cases=path.join(root,'cases');
const receipts=[];
for(const name of (await readdir(cases)).filter(n=>n.endsWith('.json')).sort()){
  const receipt=JSON.parse(await readFile(path.join(cases,name),'utf8'));
  receipts.push({name,receipt});
}
const result=auditReceipts(receipts);
await writeFile(path.join(root,'cue-audit.json'),JSON.stringify(result,null,2)+'\n');
const timing=result.synchronization;
console.log('Cue audit',result.unique,'cases;',result.failures.length,'coverage findings;',timing.count,'timing pairs;',timing.outlierCount,'outside 80 ms.');
if(result.failures.length||timing.outlierCount)process.exitCode=1;
