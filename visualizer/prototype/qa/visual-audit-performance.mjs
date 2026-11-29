// Bounded incremental render measurements against the published Package A.
import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import path from 'node:path';
import assert from 'node:assert/strict';
const baseline='131a18320923a142a9b9e89d87d1c3b8784120ee';
const out=process.argv[2];if(!out)throw Error('Usage: node qa/visual-audit-performance.mjs OUTPUT');
await mkdir(out,{recursive:true});
const sourceCommit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const h=await setup({baseline}),samples=[];
let completed=false;
const scenarios=[
 {kind:'idle',character:'atlas',ms:9600,frames:300},
 {kind:'desk-pop',character:'atlas',ms:6400,frames:300},
 {kind:'passer',character:'pixel',ms:9600,frames:480},
 {kind:'cleaner',character:'pixel',ms:16000,frames:600},
 {kind:'delivery-cart',character:'pixel',ms:16000,frames:600}
];
async function open(version,scenario,controlled){
 const f=await h.pageFor(version,{controlled,seed:.69});
 const {page}=f;
 if(scenario.character!=='pixel'){
  await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),scenario.character);
  await page.waitForFunction(c=>pixelPreview.getMotion().character===c,scenario.character,{timeout:15000,polling:45});
 }
 await page.evaluate(idle=>{
  for(const [id,value] of [['idle-motion',idle],['office-life',true],['atmosphere-enabled',false],['auto-rotate',false],['reduced-motion',false]]){
   const e=document.getElementById(id);e.checked=value;e.dispatchEvent(new Event('change',{bubbles:true}));
  }
 },scenario.kind==='idle');
 if(controlled)await page.evaluate(()=>window.__advance(320));
 return f;
}
async function trigger(page,version,kind){
 const absent=version==='base'&&['cleaner','delivery-cart'].includes(kind);
 if(kind==='idle'||absent)return;
 await page.evaluate(kind=>{document.getElementById('life-kind').value=kind;document.getElementById('preview-life').click();},kind);
}
async function admit(page,version,scenario,controlled){
 await trigger(page,version,scenario.kind);
 const absent=version==='base'&&['cleaner','delivery-cart'].includes(scenario.kind);
 const key=['passer','cleaner','delivery-cart'].includes(scenario.kind)?'background':'foreground';
 if(scenario.kind!=='idle'&&!absent){
  if(controlled)await page.evaluate(()=>window.__advance(32));
  else await page.waitForFunction(([key,kind])=>pixelPreview.getLife()[key]===kind,[key,scenario.kind],{timeout:6000});
  assert.equal(await page.evaluate(key=>pixelPreview.getLife()[key],key),scenario.kind,'measured action must be admitted');
 }else{
  const life=await page.evaluate(()=>pixelPreview.getLife());assert.equal(life.foreground,null);assert.equal(life.background,null);
 }
}
const metrics=async cdp=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
try {
 for(const mode of ['controlled','native'])for(const version of ['base','current','current','base'])for(const scenario of scenarios){
  const {page,context}=await open(version,scenario,mode==='controlled');
  try{
   const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
   await admit(page,version,scenario,mode==='controlled');
   const before=await metrics(cdp),start=Date.now();
   let timing;
   if(mode==='controlled'){
    await page.evaluate(ms=>window.__advance(ms),scenario.ms);
    timing={frames:Math.ceil(scenario.ms/32),elapsedMs:scenario.ms};
    assert.equal(await page.evaluate(()=>pixelPreview.getLife().foreground),null);
    assert.equal(await page.evaluate(()=>pixelPreview.getLife().background),null);
   }else{
    timing=await page.evaluate(count=>new Promise(resolve=>{
     const times=[];function next(t){times.push(t);if(times.length<=count)requestAnimationFrame(next);else{
      const gaps=times.slice(1).map((x,i)=>x-times[i]).sort((a,b)=>a-b);
      resolve({frames:gaps.length,elapsedMs:times.at(-1)-times[0],p50FrameIntervalMs:gaps[Math.floor(gaps.length*.5)],p95FrameIntervalMs:gaps[Math.floor(gaps.length*.95)],over25ms:gaps.filter(x=>x>25).length});
     }}requestAnimationFrame(next);
    }),scenario.frames);
   }
   const after=await metrics(cdp);
   const sample={version,mode,kind:scenario.kind,character:scenario.character,baselineActivity:version==='base'&&['cleaner','delivery-cart'].includes(scenario.kind)?'idle (feature absent in A)':scenario.kind,...timing,wallMsPerFrame:(Date.now()-start)/timing.frames,taskMsPerFrame:(after.TaskDuration-before.TaskDuration)*1000/timing.frames,scriptMsPerFrame:(after.ScriptDuration-before.ScriptDuration)*1000/timing.frames,heapDelta:after.JSHeapUsedSize-before.JSHeapUsedSize};
   samples.push(sample);console.log(JSON.stringify(sample));
  }finally{await context.close();}
 }
 assert.deepEqual(h.errors,[]);assert.equal(samples.length,40);completed=true;
}finally{
 try {
 await writeFile(path.join(out,'performance.json'),JSON.stringify({completed,baseline,sourceCommit,method:'sequential interleaved base/current/current/base; two runs per version/scenario in controlled and native clocks; native vehicle intervals sample active motion; sound disabled; no CPU-percent or leak-free claim; vehicle baseline is idle because A lacks those features',browser:h.browser.version(),samples,sources:h.sources,errors:h.errors},null,2)+'\n');
 } finally {await h.close();}
}
