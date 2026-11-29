import {setup,checkpoint} from './polish-a-review-browser.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
// Run alone to compare pre-event callback cost and native frame cadence.
const output=process.argv[2];
if(!output)throw Error('Pass an output directory for the performance receipt');
await mkdir(output,{recursive:true});
const h=await setup();
try {
 const samples=[];
 const versions=['base','current','current','base','base','current'];
 for(const version of versions){
  for(const controlled of [true,false]){
   const {context,page}=await h.pageFor(version,{controlled});
   const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
   const metrics=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
   if(controlled)await page.evaluate(()=>window.__advance(640));
   else await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
   const before=await metrics();
   const run=await page.evaluate(async controlled=>{
    if(controlled){
     const started=performance.now();await window.__advance(9600);return {frames:300,elapsedMs:performance.now()-started};
    }
    const times=[];await new Promise(done=>{function next(t){times.push(t);if(times.length===121)done();else requestAnimationFrame(next)} requestAnimationFrame(next);});
    const gaps=times.slice(1).map((t,i)=>t-times[i]).sort((a,b)=>a-b);
    return {frames:gaps.length,elapsedMs:times.at(-1)-times[0],p95FrameIntervalMs:gaps[Math.floor(gaps.length*.95)],over25ms:gaps.filter(t=>t>25).length};
   },controlled);
   const after=await metrics();
   const sample={version,mode:controlled?'controlled-32ms':'native-RAF',...run,wallMsPerFrame:run.elapsedMs/run.frames,mainThreadTaskMsPerFrame:(after.TaskDuration-before.TaskDuration)*1000/run.frames,scriptMsPerFrame:(after.ScriptDuration-before.ScriptDuration)*1000/run.frames};
   assert.equal(await page.evaluate(()=>pixelPreview.getEntertainment().serial),0);
   samples.push(sample);console.log(JSON.stringify(sample));
   await context.close();
  }
 }
 assert.deepEqual(h.errors,[]);
 const out={checkpoint,chromium:h.browser.version(),samples,sources:h.sources,errors:h.errors};
 const filename=path.join(output,'frame-comparison.json');
 await writeFile(filename,JSON.stringify(out,null,2)+'\n');console.log(filename);
}finally{await h.close()}
