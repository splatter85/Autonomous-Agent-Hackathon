// Matched, alternating Windows runs using the same native-RAF/CDP setup as the Package E qualification.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { setup } from './polish-a-review-browser.mjs';
import { openMusicFixture } from './polish-f-music-check.mjs';

const baseline='ed7107de5d7f3f5db958f51934bb4f55f0b716b4',candidate=process.argv[2];
const out=path.resolve(process.argv[3]??'evidence/polish-f/performance');
const git=(...args)=>execFileSync('git',args,{maxBuffer:32*1024*1024});
for(const pin of [baseline,candidate]) {
  assert.match(pin??'',/^[a-f0-9]{40}$/,'Provide the exact candidate commit.');
  assert.equal(git('rev-parse',pin+'^{commit}').toString().trim(),pin);
}
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const viewport={width:1536,height:1100}, order=['base','current','current','base'];
const scenarios=['idle','passer','coffee','birthday','music-working'];
const started=new Date().toISOString(),host=await setup({baseline}),runs=[],payload={};
await mkdir(out,{recursive:true});
const metrics=async cdp=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
async function gc(cdp){
  await cdp.send('HeapProfiler.collectGarbage');
  return {heapBytes:(await metrics(cdp)).JSHeapUsedSize,...await cdp.send('Memory.getDOMCounters')};
}
async function prepare(page,scenario){
  await page.evaluate(s=>{
    for(const [id,val] of [['auto-rotate',false],['idle-motion',false],['office-life',s!=='idle'],['atmosphere-enabled',false]]){
      const e=document.getElementById(id);e.checked=val;e.dispatchEvent(new Event('change'));
    }
    const cam=document.getElementById('auto-cinematics');if(cam.getAttribute('aria-pressed')==='true')cam.click();
    if(s!=='idle')document.getElementById('life-kind').value=s;
  },scenario);
}
async function native(version,scenario,ordinal){
  const isMusic=scenario==='music-working';
  const {page,context}=isMusic?await openMusicFixture(host,{version,viewport}):await host.pageFor(version,{controlled:false,viewport,seed:.69});
  try{
    if(!isMusic)await prepare(page,scenario);
    const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    const beforeGC=await gc(cdp),before=await metrics(cdp);
    const sample=await page.evaluate(s=>new Promise(resolve=>{
      const gaps=[],witnesses=[];let start,previous,maxBob=0;
      const marks=[400,1700,3150];let index=0;
      function tick(t){
        if(start===undefined){start=t;if(!['idle','music-working'].includes(s))document.getElementById('preview-life').click();}
        else gaps.push(Number((t-previous).toFixed(3)));
        previous=t;
        if(s==='music-working')maxBob=Math.max(maxBob,pixelPreview.getSensory().renderedPose.headBob??0);
        if(t-start>=marks[index]){
          witnesses.push({elapsed:t-start,background:pixelPreview.getLife().background,extras:document.querySelectorAll('[data-office-extra]').length,
            dj:pixelPreview.dj.getState().status,view:pixelPreview.getPose().view,dom:document.querySelectorAll('*').length});
          index++;
        }
        if(t-start<3600)requestAnimationFrame(tick);else resolve({gaps,elapsed:t-start,witnesses,maxBob});
      }
      requestAnimationFrame(tick);
    }),scenario);
    const after=await metrics(cdp),afterGC=await gc(cdp);
    if(isMusic){assert.ok(sample.witnesses.every(w=>w.dj==='playing'&&w.view==='working'));
      assert.equal(sample.maxBob>.1,version==='current');}
    else if(scenario!=='idle')assert.ok(sample.witnesses.every(w=>w.background===scenario&&w.extras>0));
    assert.ok(sample.gaps.length>30);
    const perFrameMs=Object.fromEntries(['TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration'].map(k=>[k,(after[k]-before[k])*1000/sample.gaps.length]));
    runs.push({version,scenario,ordinal,...sample,perFrameMs,beforeGC,afterGC});
  }finally{await context.close();}
}
async function lifecycle(version,ordinal){
  const {page,context}=await host.pageFor(version,{controlled:true,viewport,seed:.69});
  try{
    await prepare(page,'passer');const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    const beforeGC=await gc(cdp);
    const states=await page.evaluate(async()=>{
      const count=()=>({actors:document.querySelectorAll('[data-office-extra]').length,dom:document.querySelectorAll('*').length});
      const rows=[];
      for(const [scene,duration] of [['passer',7600],['coffee',23000],['birthday',42000]]){
        document.getElementById('life-kind').value=scene;document.getElementById('preview-life').click();
        await window.__advance(160,40);const during=count();
        await window.__advance(duration+240,40);
        rows.push({scene,during,after:count(),ended:pixelPreview.getLife().background===null});
      }
      return rows;
    });
    assert.ok(states.every(s=>s.during.actors>0&&s.after.actors===0&&s.ended));
    const afterGC=await gc(cdp);runs.push({version,scenario:'lifecycle',ordinal,beforeGC,afterGC,states});
  }finally{await context.close();}
}
let complete=false,failure;
try{
  for(const version of ['base','current']){const {context}=await host.pageFor(version,{controlled:false,viewport});await context.close();}
  for(const scenario of scenarios)for(const [i,v]of order.entries()){await native(v,scenario,i+1);console.log(scenario,v,i+1);}
  for(const [i,v]of order.entries()){await lifecycle(v,i+1);console.log('lifecycle',v,i+1);}
  for(const [version,pin]of [['base',baseline],['current',candidate]]){
    let bytes=0;
    for(const [name,digest]of Object.entries(host.sources[version])){const actual=git('show',pin+':'+name);assert.equal(sha(actual),digest,name);bytes+=actual.length;}
    payload[version]={servedFiles:Object.keys(host.sources[version]).length,servedBytes:bytes};
  }
  assert.deepEqual(host.errors,[]);complete=true;
}catch(e){failure=e.stack;throw e;}
finally{
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({complete,failure,started,finished:new Date().toISOString(),baseline,candidate,
    browser:host.browser.version(),host:os.hostname(),platform:process.platform,osRelease:os.release(),cpu:os.cpus()[0]?.model,viewport,
    speakerOutput:'Chromium --mute-audio; music-working plays real-time untagged synthetic PCM on both versions',order,scenarios,runs,payload,
    sources:host.sources,errors:host.errors,driverSha256:sha(await readFile(new URL(import.meta.url)))},null,2)+'\n');
  await host.close();
}
