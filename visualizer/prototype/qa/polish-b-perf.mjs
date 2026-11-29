import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
const baseline='131a18320923a142a9b9e89d87d1c3b8784120ee';
const out=process.argv[2];if(!out)throw Error('output directory required');
await mkdir(out,{recursive:true});const h=await setup({baseline}),samples=[];
const preview=(p,k)=>p.evaluate(k=>{document.getElementById('life-kind').value=k;document.getElementById('preview-life').click()},k);
try{
 for(const version of ['base','current','current','base']){
  const {page,context}=await h.pageFor(version,{controlled:true});
  const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
  const metrics=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
  await page.evaluate(()=>window.__advance(320));
  const before=await metrics(),start=Date.now();
  const kinds=version==='base'?['passer','passer','passer']:['passer','cleaner','delivery-cart'];
  // Three rounds, 45 simulated seconds each: repeated mounts, visible motion, cleanup.
  for(let round=0;round<3;round++)for(const k of kinds){
   await preview(page,k);await page.evaluate(()=>window.__advance(15000));
   assert.equal(await page.evaluate(()=>pixelPreview.getLife().background),null);
  }
  const after=await metrics(),frames=9*Math.ceil(15000/32),sample={version,mode:'controlled-active',simulatedMs:135000,frames,wallMsPerFrame:(Date.now()-start)/frames,taskMsPerFrame:(after.TaskDuration-before.TaskDuration)*1000/frames,scriptMsPerFrame:(after.ScriptDuration-before.ScriptDuration)*1000/frames,heapDelta:after.JSHeapUsedSize-before.JSHeapUsedSize};
  samples.push(sample);console.log(JSON.stringify(sample));await context.close();
 }
 for(const version of ['base','current']){
  const {page,context}=await h.pageFor(version,{controlled:false});
  const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
  const metrics=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
  await preview(page,'passer');
  const before=await metrics();
  const run=await page.evaluate(()=>new Promise(resolve=>{const times=[];function next(t){times.push(t);if(times.length<451)requestAnimationFrame(next);else {const gaps=times.slice(1).map((x,i)=>x-times[i]).sort((a,b)=>a-b);resolve({frames:gaps.length,elapsedMs:times.at(-1)-times[0],p95FrameIntervalMs:gaps[Math.floor(gaps.length*.95)],over25ms:gaps.filter(x=>x>25).length});}}requestAnimationFrame(next);}));
  const after=await metrics(),sample={version,mode:'native-matched-passer',...run,taskMsPerFrame:(after.TaskDuration-before.TaskDuration)*1000/run.frames,scriptMsPerFrame:(after.ScriptDuration-before.ScriptDuration)*1000/run.frames,heapDelta:after.JSHeapUsedSize-before.JSHeapUsedSize};
  samples.push(sample);console.log(JSON.stringify(sample));await context.close();
 }
 assert.deepEqual(h.errors,[]);
 await writeFile(path.join(out,'performance.json'),JSON.stringify({baseline,method:'sequential controlled active rounds and matched native passer; muted host; no claim of CPU percentage',browser:h.browser.version(),samples,sources:h.sources,errors:h.errors},null,2)+'\n');
}finally{await h.close();}
