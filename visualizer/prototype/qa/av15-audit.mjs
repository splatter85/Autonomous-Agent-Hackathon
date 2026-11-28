// Read original browser receipts without re-running or modifying them.
import {readdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {cueCoverage} from './av15-probe.js';
const root=path.resolve(process.argv[2]||'evidence/av15'),cases=path.join(root,'cases');
const rows=[];
for(const name of (await readdir(cases)).filter(n=>n.endsWith('.json')).sort()){
  const r=JSON.parse(await readFile(path.join(cases,name),'utf8'));
  const positions=r.distinctAtlasLensPositions||{};
  const check=[...new Set([...(r.failures||[]),...cueCoverage(r,r.cues||[])])];
  if(r.robot==='atlas'&&!r.reduced&&(positions.inbound<2||(['dispatch','split'].includes(r.outcome)&&positions.outbound<2)||(r.outcome!=='review'&&positions.writing<2)))check.push('Atlas tracked optic did not vary');
  rows.push({name,check,sync:r.sync||[]});
}
const pairs=rows.flatMap(r=>r.sync.map(c=>({case:r.name,...c}))),outliers=pairs.filter(p=>Math.abs(p.deltaMs)>80);
const population=new Set(rows.map(r=>r.name));
const result={unique:population.size,failures:rows.filter(r=>r.check.length).map(({name,check})=>({name,check})),
  method:'Original Chrome case traces and independent rAF-visible markers. Delta = audio scheduler timestamp minus observed visible frame timestamp in milliseconds; target absolute difference <=80 ms. These clocks do not measure physical speaker latency.',
  synchronization:{count:pairs.length,maxAbsMs:pairs.length?Math.max(...pairs.map(p=>Math.abs(p.deltaMs))):null,outlierCount:outliers.length,outliers}};
await writeFile(path.join(root,'cue-audit.json'),JSON.stringify(result,null,2)+'\n');
console.log('Cue audit',result.unique,'cases;',result.failures.length,'coverage findings;',pairs.length,'timing pairs;',outliers.length,'outside 80 ms.');
if(result.unique!==64||result.failures.length||!pairs.length||outliers.length)process.exitCode=1;
