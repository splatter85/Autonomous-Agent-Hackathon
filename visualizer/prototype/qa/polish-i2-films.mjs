import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdir,readFile,readdir} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {runAudit} from './animation-audit/run.mjs';
import {checkSources,save} from './polish-i2-checks.mjs';
const [archive,evidence,pin,...picks]=process.argv.slice(2);
assert.ok(archive&&evidence);assert.match(pin??'',/^[0-9a-f]{40}$/);
const matrix=[
 ['bell-join','atlas','observatory'],['late-arrival','pixel','bright'],['wrong-count','nexus','study'],
 ['bell-investigate','aureus','conservatory'],['solo','atlas','observatory'],['bell-interrupt','nexus','study'],
 ['worker-answer','pixel','bright'],['work-interruption','aureus','conservatory'],
 ['solo','pixel','bright'],['solo','nexus','study'],['solo','aureus','conservatory']
].map(([story,cast,room])=>({story,cast,room,key:story+'-'+cast,seed:'.17',id:'dance.story-'+story}));
matrix.push(
 {story:'solo',cast:'nexus',room:'study',key:'solo-lark-nexus',seed:'.1',id:'dance.story-solo',design:'lark'},
 {story:'solo',cast:'aureus',room:'conservatory',key:'solo-pip-aureus',seed:'.8',id:'dance.story-solo',design:'pip'},
 {story:'plain',cast:'atlas',room:'observatory',key:'travel-cascade-cascade-atlas',seed:'.17',id:'dance.travel-cascade-cascade'}
);
const selected=matrix.filter(c=>!picks.length||picks.includes(c.key));
assert.ok(selected.length&&picks.every(k=>selected.some(c=>c.key===k)),'Unknown film key.');
await mkdir(archive,{recursive:true});await mkdir(evidence,{recursive:true});
for(const {story,cast,room,key,seed,id,design} of selected){
 const output=path.join(archive,key);
 const film=path.join(evidence,'films',key+'.mp4'),receiptDir=path.join(evidence,'receipts');
 await mkdir(receiptDir,{recursive:true});
 await runAudit([output,'--event='+id,'--cast='+cast,'--room='+room,'--seed='+seed,'--headed','--motion-only']);
 const audit=JSON.parse(await readFile(path.join(output,'audit.json'),'utf8'));
 const sources=checkSources(audit.sources,pin);
 assert.ok(audit.completed&&audit.headed&&audit.motion.length===1&&audit.motion[0].settled&&!audit.motion[0].truncated);
 const metaFile=path.join(audit.motion[0].folder,'motion.json'),meta=JSON.parse(await readFile(metaFile,'utf8'));
 assert.ok(meta.headed&&meta.performanceOptions.seed==='audit:'+seed+':0');
 const last=meta.samples.at(-1);
 assert.equal(last.dance.stageCount,0);assert.equal(last.dance.actors.length,0);assert.equal(last.effectNodes,0);
 const active=meta.samples.filter(s=>s.theater&&s.dance?.active);
 assert.ok(active.length>=20&&active.every(s=>s.room===room&&s.character===cast));
 const actual=active[Math.floor(active.length*.4)].theater;
 if(story!=='work-interruption')assert.equal(actual.variation,story);
 if(story==='solo')assert.ok(active.every(s=>s.dance.actors.length===1));
 const decoded=path.join(output,'all-frames');
 execFileSync(process.env.AUDIT_PYTHON||'python',[fileURLToPath(new URL('./animation-audit/full-motion.py',import.meta.url)),metaFile,decoded,'--viewing-copy',film],{stdio:'inherit'});
 const view=JSON.parse(await readFile(path.join(decoded,'decoded.json'),'utf8'));
 const pages=path.join(output,'compact');
 execFileSync(process.env.AUDIT_PYTHON||'python',[fileURLToPath(new URL('./animation-audit/review-pages.py',import.meta.url)),path.join(decoded,'decoded.json'),pages],{stdio:'inherit'});
 if(design)assert.deepEqual(view.contact.actors.map(a=>a.design),[design]);
 const receipt={key,cast,room,id,pin,sources,sourceClock:'Synthetic Studio 120 BPM',browser:audit.browser,headed:true,harness:audit.harness,
  scoreSeed:meta.performanceOptions.seed,variation:actual.variation,effects:actual.effects?.recipe,entryStyle:actual.entryStyle,exitStyle:actual.exitStyle,
  eventPhases:[...new Set(active.map(s=>s.theater.eventPhase).filter(Boolean))],stagePhases:[...new Set(active.map(s=>s.dance.phase))],
  raw:view.raw,rawSha256:view.sha256,frames:view.frames,contact:view.contact,encodedSeconds:view.lastPTS-view.firstPTS,
  viewingCopy:view.viewingCopy,decoded:path.join(decoded,'decoded.json'),compactPages:pages,metadata:metaFile,settled:meta.settled,
  review:'Captured and decoded. Independent review is filed separately.'};
 await save(receiptDir,key+'.json',receipt);
 console.log(key+' '+receipt.frames+' contiguous frames in '+decoded);
}
console.log((await readdir(path.join(evidence,'receipts'))).length+' capture receipts present.');
