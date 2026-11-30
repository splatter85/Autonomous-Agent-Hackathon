// G5/G6 matched native-RAF and DevTools measures. Run after the candidate source freezes.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {openMusicFixture} from './polish-f-music-check.mjs';

const baseline='fba1743572ec0474b24715e1e47d4daaf624acba',candidate=process.argv[2];
const out=path.resolve(process.argv[3]??'evidence/polish-g/g7-performance');
const git=(...args)=>execFileSync('git',args,{maxBuffer:32*1024*1024});
for(const pin of [baseline,candidate]){
  assert.match(pin??'',/^[a-f0-9]{40}$/,'Supply a frozen candidate commit.');
  assert.equal(git('rev-parse',pin+'^{commit}').toString().trim(),pin);
}
const sha=b=>createHash('sha256').update(b).digest('hex');
const viewport={width:1536,height:1100},order=['base','current','current','base'],scenarios=['idle','music-working','desk-pop'];
const host=await setup({baseline}),runs=[],started=new Date().toISOString(),payload={};
await mkdir(out,{recursive:true});
const metrics=async cdp=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(k=>[k.name,k.value]));
async function gc(cdp){
  await cdp.send('HeapProfiler.collectGarbage');
  return {heapBytes:(await metrics(cdp)).JSHeapUsedSize,...await cdp.send('Memory.getDOMCounters')};
}
const durationKeys=['TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration'];
const delta=(a,b,frames)=>Object.fromEntries(durationKeys.map(k=>[k,(b[k]-a[k])*1000/frames]));
async function run(version,scenario,ordinal){
  const music=scenario==='music-working',desk=scenario==='desk-pop';
  const {page,context}=music?await openMusicFixture(host,{version,viewport}):await host.pageFor(version,{controlled:false,viewport,seed:.69});
  try{
    if(!music)await page.evaluate(desk=>{
      for(const [id,v]of [['auto-rotate',false],['idle-motion',false],['office-life',desk],['atmosphere-enabled',false]]){
        const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change'));
      }
      const camera=document.getElementById('auto-cinematics');if(camera.getAttribute('aria-pressed')==='true')camera.click();
      if(desk)document.getElementById('life-kind').value='desk-pop';
    },desk);
    const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    const segments=[];
    if(desk)await page.exposeBinding('g7Counters',async(_source,mark)=>{
      const counts=await metrics(cdp);segments.push({...mark,counts});
    });
    const beforeGC=await gc(cdp),before=await metrics(cdp);
    const capture=await page.evaluate(({desk,music})=>new Promise((resolve,reject)=>{
      const gaps=[],witnesses=[],pending=[],marks=desk?[400,1700,1890,2020,2120,3500,4500,11600,12900,13400,13800]:[400,1700,3150];
      const perfCuts=[1650,2100,4500,11600];let cut=0,index=0,start,previous,maxBob=0;
      const target=desk?14000:3600;
      const owned='[data-celebration="desk-pop"],[data-desk-pop-effects],[data-desk-pop-casing],[data-desk-pop-board],[data-ceiling-impact]';
      const beforeElements=document.querySelectorAll('*').length,initialOwned=document.querySelectorAll(owned).length;
      function tick(t){
        try{
          if(start===undefined){start=t;if(desk)document.getElementById('preview-life').click();}
          else gaps.push(Number((t-previous).toFixed(3)));previous=t;
          const elapsed=t-start;
          if(music)maxBob=Math.max(maxBob,pixelPreview.getSensory().renderedPose.headBob??0);
          if(desk&&cut<perfCuts.length&&elapsed>=perfCuts[cut]){
            pending.push(window.g7Counters({requested:perfCuts[cut++],elapsed,frame:gaps.length}));
          }
          if(elapsed>=marks[index]){
            const life=pixelPreview.getLife(),shot=life.shot;
            const board=life.scoreboard??{phase:'unavailable',visible:false};
            const flash=document.querySelector('[data-pop-puff]');
            witnesses.push({elapsed,frame:gaps.length,foreground:life.foreground??null,count:life.deskPops,
              panel:board.phase,visible:board.visible,shot:shot?.fired??null,flash:flash?Number(flash.getAttribute('opacity')):0,
              trim:!!document.querySelector('[data-ceiling-impact]'),dom:document.querySelectorAll('*').length,owned:document.querySelectorAll(owned).length,
              music:pixelPreview.dj.getState().status,view:pixelPreview.getPose().view});index++;
          }
          if(elapsed<target){requestAnimationFrame(tick);return;}
          const life=pixelPreview.getLife(),finish={elements:document.querySelectorAll('*').length,owned:document.querySelectorAll(owned).length,
            count:life.deskPops,foreground:life.foreground??null,panel:life.scoreboard?.phase??'unavailable'};
          Promise.all(pending).then(()=>resolve({gaps,elapsed,witnesses,maxBob,initialOwned,beforeElements,finish}),reject);
        }catch(e){reject(e);}
      }requestAnimationFrame(tick);
    }),{desk,music});
    const after=await metrics(cdp),afterGC=await gc(cdp),perFrameMs=delta(before,after,capture.gaps.length);
    const stages={};
    if(desk){
      assert.equal(capture.initialOwned,0);assert.equal(capture.finish.owned,0);assert.equal(capture.finish.count,1);
      assert.equal(capture.finish.foreground,null);assert.ok(capture.witnesses.some(w=>w.flash>.03));assert.ok(capture.witnesses.some(w=>w.trim));
      assert.equal(capture.finish.panel,version==='current'?'absent':'unavailable');
      if(version==='current')assert.ok(capture.witnesses.some(w=>w.panel==='holding'&&w.owned>0));
      assert.equal(afterGC.jsEventListeners,beforeGC.jsEventListeners);assert.equal(afterGC.documents,beforeGC.documents);
      assert.deepEqual(segments.map(v=>v.requested),[1650,2100,4500,11600]);
      for(const [key,a,b]of [['singleEvent',segments[0],segments[1]],['heldBoard',segments[2],segments[3]]]){
        const n=b.frame-a.frame;
        stages[key]={elapsed:b.elapsed-a.elapsed,n,perFrameMs:delta(a.counts,b.counts,n),
          layouts:b.counts.LayoutCount-a.counts.LayoutCount,styleRecalculations:b.counts.RecalcStyleCount-a.counts.RecalcStyleCount,
          totalLayoutMs:(b.counts.LayoutDuration-a.counts.LayoutDuration)*1000};
      }
    }
    if(music)assert.ok(capture.maxBob>.1&&capture.witnesses.every(w=>w.music==='playing'&&w.view==='working'));
    runs.push({version,scenario,ordinal,...capture,perFrameMs,stages,beforeGC,afterGC});
  }finally{await context.close();}
}
let complete=false,failure;
try{
  for(const v of ['base','current']){const p=await host.pageFor(v,{controlled:false,viewport});await p.context.close();}
  for(const s of scenarios)for(const [i,v]of order.entries()){await run(v,s,i+1);console.log(s,v,i+1);}
  for(const [v,pin] of [['base',baseline],['current',candidate]]){
    let bytes=0;
    for(const [file,digest]of Object.entries(host.sources[v])){
      const b=git('show',pin+':'+file);assert.equal(sha(b),digest,file);bytes+=b.length;
    }
    payload[v]={servedFiles:Object.keys(host.sources[v]).length,servedBytes:bytes};
  }
  assert.deepEqual(host.errors,[]);complete=true;
}catch(e){failure=e.stack;throw e;}
finally{
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({complete,failure,started,finished:new Date().toISOString(),baseline,candidate,
    browser:host.browser.version(),host:os.hostname(),platform:process.platform,os:os.release(),cpu:os.cpus()[0]?.model,viewport,order,scenarios,
    speakerOutput:'Chromium --mute-audio; matching native DJ graph in music-working, silent decorative performance otherwise',
    runs,payload,sources:host.sources,errors:host.errors,driverSha256:sha(await readFile(new URL(import.meta.url)))},null,2)+'\n');
  await host.close();
}
