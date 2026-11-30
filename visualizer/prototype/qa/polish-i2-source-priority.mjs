// Independent ordinary source-boundary regression; private decoded audio/publications.
// Before mode witnesses the historical defect. After mode requires atomic cleanup.
import assert from 'node:assert/strict';
import {mkdir,readdir,writeFile,readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {createMusicPerformance} from '../music-performance.mjs';
const [destination,expectation='after']=process.argv.slice(2);
assert(destination&&['before','after'].includes(expectation));
const out=path.resolve(destination);await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const hz=12000,seconds=58,bpm=117,origin=.173,period=60/bpm;
const wave=Buffer.alloc(44+hz*seconds*2);
wave.write('RIFF');wave.writeUInt32LE(wave.length-8,4);wave.write('WAVEfmt ',8);wave.writeUInt32LE(16,16);
wave.writeUInt16LE(1,20);wave.writeUInt16LE(1,22);wave.writeUInt32LE(hz,24);wave.writeUInt32LE(hz*2,28);
wave.writeUInt16LE(2,32);wave.writeUInt16LE(16,34);wave.write('data',36);wave.writeUInt32LE(wave.length-44,40);
for(let i=0;i<hz*seconds;i++){
 const t=i/hz,beat=Math.floor((t-origin)/period),age=beat<0?10:t-origin-beat*period,off=age-period/2;
 const value=.64*Math.exp(-age*24)*Math.sin(2*Math.PI*68*age)+(off<0?0:.072*Math.exp(-off*44)*Math.sin(2*Math.PI*1700*t))+.043*Math.sin(2*Math.PI*220*t)+.027*Math.sin(2*Math.PI*329*t);
 wave.writeInt16LE(Math.round(32767*value),44+i*2);
}
let seed;
for(let s=1;s<10000&&!seed;s++){
 const engine=createMusicPerformance({seed:s});
 for(let now=0;now<16000;now+=40){
  const state=engine.step({trackId:'fixture',deckId:'one',genre:'boy-band',position:now/1000,beat:now/1000*bpm/60,bpm,confidence:1,playing:true},
   {eligible:true,scope:'one',now,elapsedNow:now});
  if(state.active){if(state.variation.startsWith('bell-')&&state.effects.recipe!=='none')seed=s;break;}
 }
}
assert(seed,'Find a deterministic ordinary Bell + lights admission without any production override');
const sha=x=>createHash('sha256').update(x).digest('hex');
const host=await setup({headed:true}),results=[];
let failure;
try{
 for(const mode of ['active-item','queue-intake','outbound']){
  const dir=path.join(out,mode);await mkdir(dir);
  const scope={source:'i2-priority-fixture',run:mode,worker:'fixture-worker',queue:'private-queue'};
  const facts={received:['A','B'],completed:[],reviews:[],dispatched:[],delivered:[],director:false,continuity:false,
    activity:{phase:'working',item:'A'},workerQueue:{queueId:scope.queue,pending:[]}};
  let trigger=false,applied=false,seq=0;
  const {context,page}=await host.pageFor('current',{controlled:false,seed:(seed+.25)/4294967295,
   viewport:{width:1536,height:1000},recordVideo:{dir,size:{width:1536,height:1000}}});
  const config={version:1,tracks:[{id:'fixture',label:'Authored reliable rhythm',src:'music/i2-priority.wav'}],
    groups:{calm:['fixture'],ramp:['fixture'],high:['fixture']},'boy-band':{tracks:['fixture'],during:['calm','ramp','high']}};
  const inspect=()=>page.evaluate(()=>{
   const p=pixelPreview.getMusicPerformance(),o=pixelPreview.getObservation(),deck=pixelPreview.dj.getPerformancePlayback();
   return {wall:performance.now(),active:p.active,reason:p.reason,scoreBeat:p.scoreBeat,variation:p.variation,effects:p.effects?.recipe,
    cue:p.workerCue,deckId:deck?.deckId,trackId:deck?.trackId,
    nodes:document.querySelectorAll('[data-music-performance],[data-performance-effects],[data-performance-effects-front],[data-dance-bell],[data-dance-slot]').length,
    source:{phase:o?.phase,item:o?.activeItem,received:o?.received,completed:o?.completed,pending:o?.workload?.pending,dispatched:o?.dispatched},
    worker:p.worker};
  });
  try{
   await page.route('**/automatic-dj.config.json',r=>r.fulfill({json:config}));
   await page.route('**/music/i2-priority.wav',r=>r.fulfill({contentType:'audio/wav',body:wave}));
   await page.route('**/observation-source.json',r=>r.fulfill({json:{enabled:true,version:2,producer:'i2-priority-qa',provenance:'fixture',endpoint:'/i2-priority-cut.json',scope}}));
   await page.route('**/i2-priority-cut.json',r=>{
    let packets;
    if(trigger&&!applied&&mode==='queue-intake'){
     const entry={submission:'pending-B',item:'B',revision:1};
     packets=[{kind:'event',seq:++seq,type:'queue.enter',queueKind:'worker',queueId:scope.queue,...entry}];
     facts.workerQueue.pending=[entry];applied=true;
    }else if(trigger&&!applied&&mode==='outbound'){
     packets=[{kind:'event',seq:++seq,type:'dispatched',item:'A',transfer:'transfer-A'}];
     facts.dispatched=['transfer-A'];applied=true;
    }else{
     if(trigger&&!applied){facts.activity={phase:'working',item:'B'};applied=true;}
     packets=[{kind:'snapshot',seq:++seq,facts:structuredClone(facts)}];
    }
    // Cues require one accepted event. A snapshot+event catch-up deliberately
    // emits no transient cue in the canonical source reducer.
    const now=Date.now()-5;
    return r.fulfill({json:{profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',version:2,producer:'i2-priority-qa',scope,
     recheckpoint:packets[0].kind==='snapshot',generatedAt:new Date(now).toISOString(),expiresAt:new Date(now+45000).toISOString(),packets}});
   });
   await page.reload({waitUntil:'networkidle'});
   await page.waitForFunction(()=>pixelPreview.getObservation()?.activeItem==='A');
   await page.evaluate(()=>{
    for(const [id,value] of [['idle-motion',false],['auto-rotate',false],['office-life',true],['atmosphere-enabled',false]]){
     const input=document.getElementById(id);input.checked=value;input.dispatchEvent(new Event('change',{bubbles:true}));
    }
   });
   const slider=page.locator('#music-volume');await slider.focus();await slider.press('End');
   await page.waitForFunction(()=>{const p=pixelPreview.getMusicPerformance();return p.active&&p.scoreBeat>9&&p.scoreBeat<15},null,{timeout:40000});
   const admitted=await inspect();
   assert(admitted.variation.startsWith('bell-')&&admitted.effects!=='none');
   await page.waitForTimeout(2100);
   const heartbeat=await inspect();assert(heartbeat.active&&heartbeat.deckId===admitted.deckId,'Same-item heartbeat must retain performance');
   await page.locator('#workstation').screenshot({path:path.join(dir,'before.png')});
   trigger=true;
   await page.waitForFunction(mode=>{const o=pixelPreview.getObservation();return mode==='active-item'?o?.activeItem==='B':mode==='queue-intake'?o?.workload?.pending===1:o?.dispatched.includes('transfer-A')},mode,{timeout:10000});
   await page.waitForTimeout(120);
   const after=await inspect();
   await page.locator('#workstation').screenshot({path:path.join(dir,'after.png')});
   assert.equal(after.source.received,2);assert.equal(after.source.completed,0);
   assert.equal(after.deckId,admitted.deckId,'Work must not stop or replace actual audio');
   if(expectation==='after'){assert.equal(after.active,false);assert.equal(after.nodes,0);}
   else {assert.equal(after.active,true);assert(after.nodes>0);}
   results.push({mode,admitted,heartbeat,after,expected:expectation,passed:true});
   console.log(JSON.stringify({mode,expectation,passed:true,activeAfter:after.active,nodesAfter:after.nodes}));
  }finally{const video=page.video();await context.close();await writeFile(path.join(dir,'video.json'),JSON.stringify({file:await video.path()},null,2));}
 }
}catch(error){failure={message:error.message,stack:error.stack};}
const report={complete:!failure,expectation,headed:host.headed,browser:host.browser.version(),seed,fixture:{bpm,origin,seconds,sha256:sha(wave)},
 sourceHead:execFileSync('git',['rev-parse','HEAD']).toString().trim(),sources:host.sources.current,
 driverSha256:sha(await readFile(new URL(import.meta.url))),pageErrors:host.errors,results,failure};
await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');await host.close();
if(failure)throw Error(failure.message);assert.deepEqual(host.errors,[]);
