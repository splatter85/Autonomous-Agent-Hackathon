// Matched, alternating Windows runs using the same native-RAF/CDP setup as the Package E and F qualifications.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { setup } from './polish-a-review-browser.mjs';
import { openMusicFixture } from './polish-f-music-check.mjs';

const baseline='f388f7965dcf217788f050db7e75ed5bad653961',candidate=process.argv[2];
const out=path.resolve(process.argv[3]??'evidence/polish-g/performance');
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
      assert.ok(sample.maxBob>.1,'Both F and G render a bass-driven dip.');}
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
// G-only samples exercise new owners. They are not comparable F/G rows.
async function candidatePerformance(id,character){
  const {page,context}=await host.pageFor('current',{controlled:false,viewport,seed:.69});
  try{
    await page.goto(new URL('index.html?studio=1',page.url()).href,{waitUntil:'networkidle'});
    await page.waitForFunction(()=>window.visualizerStudio?.status().ready);
    const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    await page.evaluate(({id,character})=>visualizerStudio.run(id,{character,speed:1,sound:false}),{id,character});
    const beforeGC=await gc(cdp),before=await metrics(cdp);
    const sample=await page.evaluate(id=>new Promise((resolve,reject)=>{
      const gaps=[],witnesses=[];let started,previous,nextWitness=0;
      function tick(t){
        started??=t;
        if(previous!==undefined)gaps.push(Number((t-previous).toFixed(3)));
        previous=t;
        const elapsed=t-started;
        if(elapsed>=nextWitness){
          const status=visualizerStudio.status();
          const life=pixelPreview.getLife(),wardrobe=pixelPreview.getWardrobe();
          witnesses.push({elapsed,stage:life.story?.stage??null,payoff:life.story?.payoff??false,
            wardrobe:wardrobe.state,owner:wardrobe.owner,actors:document.querySelectorAll('[data-office-story-part]').length,
            hats:document.querySelectorAll('[data-cowboy-hat]').length,dom:document.querySelectorAll('*').length});
          nextWitness=elapsed+250;
          if(!status.running){
            const extras=document.querySelectorAll('[data-office-story-part],[data-cowboy-hat],[data-hat-dressing]').length;
            resolve({elapsed,gaps,witnesses,finalPhase:status.phase,extras});return;
          }
        }
        if(elapsed>26000){reject(Error(id+' did not settle'));return;}
        requestAnimationFrame(tick);
      }requestAnimationFrame(tick);
    }),id);
    const after=await metrics(cdp),afterGC=await gc(cdp);
    assert.ok(sample.gaps.length>300&&sample.extras===0);
    if(id==='office.smoke-break')assert.ok(sample.witnesses.some(w=>w.payoff&&w.actors>0));
    else for(const state of ['don','worn','doff'])assert.ok(sample.witnesses.some(w=>w.wardrobe===state&&w.hats===1));
    const perFrameMs=Object.fromEntries(['TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration'].map(k=>[k,(after[k]-before[k])*1000/sample.gaps.length]));
    runs.push({version:'current',scenario:id,character,comparison:'candidate-only silent Studio 1x',...sample,perFrameMs,beforeGC,afterGC});
  }finally{await context.close();}
}
let complete=false,failure,matchedSources;
try{
  for(const version of ['base','current']){const {context}=await host.pageFor(version,{controlled:false,viewport});await context.close();}
  for(const scenario of scenarios)for(const [i,v]of order.entries()){await native(v,scenario,i+1);console.log(scenario,v,i+1);}
  for(const [i,v]of order.entries()){await lifecycle(v,i+1);console.log('lifecycle',v,i+1);}
  matchedSources=structuredClone(host.sources);
  for(const [id,character] of [['office.smoke-break','aureus'],['office.country-hat','pixel']]){
    await candidatePerformance(id,character);console.log(id,'current only',character);
  }
  for(const [version,pin]of [['base',baseline],['current',candidate]]){
    let bytes=0,matchedBytes=0;
    for(const [name,digest]of Object.entries(host.sources[version])){const actual=git('show',pin+':'+name);assert.equal(sha(actual),digest,name);bytes+=actual.length;if(matchedSources[version][name])matchedBytes+=actual.length;}
    payload[version]={servedFiles:Object.keys(host.sources[version]).length,servedBytes:bytes,matchedFiles:Object.keys(matchedSources[version]).length,matchedBytes};
  }
  assert.deepEqual(host.errors,[]);complete=true;
}catch(e){failure=e.stack;throw e;}
finally{
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({complete,failure,started,finished:new Date().toISOString(),baseline,candidate,
    browser:host.browser.version(),host:os.hostname(),platform:process.platform,osRelease:os.release(),cpu:os.cpus()[0]?.model,viewport,
    speakerOutput:'Chromium --mute-audio; music-working plays real-time untagged synthetic PCM on both versions',order,scenarios,runs,payload,
    matchedSources,sources:host.sources,errors:host.errors,driverSha256:sha(await readFile(new URL(import.meta.url)))},null,2)+'\n');
  await host.close();
}
