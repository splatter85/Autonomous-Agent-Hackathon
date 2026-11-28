// Recompute qualification from an explicitly selected, immutable evidence input.
import {readdir,readFile,realpath,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {auditReceipts,validRun} from './av15-coverage.js';

const [directory,...flags]=process.argv.slice(2);
const historical=flags.includes('--historical'), write=flags.includes('--write');
if(!directory || directory.startsWith('--') || new Set(flags).size!==flags.length ||
   flags.some(flag=>!['--historical','--write'].includes(flag)) || (historical&&write))
  throw Error('Usage: node qa/av15-audit.mjs DIRECTORY [--historical | --write]');
const root=await realpath(directory),cases=path.join(root,'cases');
if(path.basename(root).toLowerCase()==='av15' && !historical)
  throw Error('The historical AV15 archive requires --historical and is read-only');
const manifest=historical?null:JSON.parse(await readFile(path.join(root,'run-manifest.json'),'utf8'));
if(manifest && (!validRun(manifest.run) || !manifest.cases ||
   Object.keys(manifest.cases).length!==64))
  throw Error('Missing or incomplete 64-case qualification manifest');

const receipts=[];
for(const name of (await readdir(cases)).filter(n=>n.endsWith('.json')).sort()){
  const bytes=await readFile(path.join(cases,name));
  if(manifest && manifest.cases[name]!==createHash('sha256').update(bytes).digest('hex'))
    throw Error('Case hash does not match the selected run: '+name);
  receipts.push({name,receipt:JSON.parse(bytes.toString('utf8'))});
}
const result=auditReceipts(receipts,{historical,run:manifest?.run});
if(write)await writeFile(path.join(root,'cue-audit.json'),JSON.stringify(result,null,2)+'\n',{flag:'wx'});
const timing=result.synchronization;
console.log(historical?'Historical cue audit':'Cue audit',result.unique,'cases;',result.failures.length,
  'coverage findings;',timing.count,'timing pairs;',timing.outlierCount,'outside 80 ms.');
if(result.failures.length||timing.outlierCount)process.exitCode=1;
