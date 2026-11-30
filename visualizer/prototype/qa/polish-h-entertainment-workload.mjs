// Source-backed workload and actual audio deck transitions in a private Chromium context.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {openMusicFixture} from './polish-f-music-check.mjs';

const directory=process.argv[2];
if(!directory)throw Error('Usage: node qa/polish-h-entertainment-workload.mjs NEW_OUT [--cast-render]');
const out=path.resolve(directory);
await mkdir(out,{recursive:false});
const groups=['calm','ramp','high'];
const tracks=groups.map(id=>({id,label:'Synthetic '+id,src:'music/h-workload-'+id+'.wav'}));
const rate=8000,seconds=32;
function wave(frequency,period){
 const pcm=Buffer.alloc(44+rate*seconds*2);
 pcm.write('RIFF');pcm.writeUInt32LE(pcm.length-8,4);pcm.write('WAVEfmt ',8);
 pcm.writeUInt32LE(16,16);pcm.writeUInt16LE(1,20);pcm.writeUInt16LE(1,22);
 pcm.writeUInt32LE(rate,24);pcm.writeUInt32LE(rate*2,28);
 pcm.writeUInt16LE(2,32);pcm.writeUInt16LE(16,34);pcm.write('data',36);pcm.writeUInt32LE(pcm.length-44,40);
 for(let i=0;i<rate*seconds;i++){
  const t=i/rate,transient=(t%period);
  pcm.writeInt16LE(Math.round(9000*Math.sin(t*frequency*2*Math.PI)*Math.exp(-transient*18)),44+2*i);
 }
 return pcm;
}
const waves=new Map(groups.map((id,i)=>[id,wave(67+i*14,.6-i*.07)]));
const host=await setup();
const start=Date.now(),scope={source:'package-h-workload',run:'rehearsal',worker:'authored-worker',queue:'h-queue'};
let phase='idle',sequence=0,complete=false;
const samples=[],screenshots=[],publications=[],castRenders=[],boundaries=[];
async function captureCastMotion(){
 for(const character of ['pixel','nexus','atlas','aureus']){
  const {page,context}=await openMusicFixture(host,{character,phase:'working',kind:'bass',viewport:{width:1536,height:1000}});
  try {
   const before=await page.evaluate(()=>pixelPreview.getObservation());
   const frames=await page.evaluate(()=>new Promise(resolve=>{
    const elapsed=performance.now()+3000,rows=[];
    const frame=()=>{
     const a=pixelPreview,state=a.getSensory().renderedPose;
     rows.push({at:performance.now(),bob:state.headBob??0,view:state.view,deck:a.dj.getAudibleTrack()});
     if(performance.now()<elapsed)requestAnimationFrame(frame);
     else resolve(rows);
    };
    requestAnimationFrame(frame);
   }));
   assert.ok(frames.length>=90);
   assert.ok(frames.filter(f=>f.bob>.25&&f.deck?.trackId==='f-proof').length>=12,character+' must respond to actual playback');
   async function snapshot(label){
    const file=character+'-'+label+'.jpg';
    const signal=await page.evaluate(()=>({pose:pixelPreview.getSensory().renderedPose,deck:pixelPreview.dj.getAudibleTrack()}));
    const bytes=await page.locator('#workstation').screenshot({type:'jpeg',quality:91,path:path.join(out,file)});
    screenshots.push({label,file,character,sha256:createHash('sha256').update(bytes).digest('hex'),signal});
   }
   await page.waitForFunction(()=>pixelPreview.getSensory().renderedPose.headBob>.5);
   await snapshot('audible-bass');
   await page.evaluate(()=>{
    Object.defineProperty(document,'hidden',{configurable:true,value:true});
    document.dispatchEvent(new Event('visibilitychange'));
   });
   await page.waitForFunction(()=>!pixelPreview.dj.getAudibleTrack()&&!pixelPreview.getSensory().renderedPose.headBob);
   const hidden=await page.evaluate(()=>({deck:pixelPreview.dj.getAudibleTrack(),headBob:pixelPreview.getSensory().renderedPose.headBob??0}));
   assert.deepEqual(hidden,{deck:null,headBob:0});
   await page.evaluate(()=>{
    delete document.hidden;
    document.dispatchEvent(new Event('visibilitychange'));
   });
   await page.waitForFunction(()=>pixelPreview.dj.getAudibleTrack()!==null);
   const slider=page.locator('#music-volume');
   await slider.focus();
   await slider.press('Home');
   await page.waitForFunction(()=>!pixelPreview.dj.getAudibleTrack()&&!pixelPreview.getSensory().renderedPose.headBob);
   await snapshot('muted-clear');
   assert.deepEqual(await page.evaluate(()=>pixelPreview.getObservation()),before);
   castRenders.push({character,frames,hidden,unchangedSource:true});
   console.log(character,frames.length,'native music frames');
  }finally{await context.close();}
 }
}
try {
 if(process.argv.includes('--cast-render')){
  await captureCastMotion();
  assert.deepEqual(host.errors,[]);
  complete=true;
 }else{
 const {page,context}=await host.pageFor('current',{controlled:false,viewport:{width:1536,height:1000}});
 try {
  await page.route('**/automatic-dj.config.json',route=>route.fulfill({json:{version:1,tracks,
   groups:Object.fromEntries(groups.map(id=>[id,[id]]))}}));
  await page.route('**/music/h-workload-*.wav',route=>{
   const basename=route.request().url().match(/h-workload-(calm|ramp|high)\.wav$/)?.[1];
   return route.fulfill({contentType:'audio/wav',body:waves.get(basename)});
  });
  const producer='package-h-workload-fixture';
  await page.route('**/observation-source.json',route=>route.fulfill({json:{
   enabled:true,producer,provenance:'fixture',version:2,scope,endpoint:'/h-workload.json'}}));
  let startedWork=false,sourceInterrupted=false;
  await page.route('**/h-workload.json',route=>{
   if(sourceInterrupted)return route.fulfill({json:{profile:'interrupted-rehearsal-fixture'}});
   const generatedAt=Date.now()-30;
   const working=phase==='working';
   if(working)startedWork=true;
   const active={phase,item:working?'h-active':undefined};
   const pending=working?Array.from({length:5},(_,i)=>({submission:'s'+i,item:'item-'+i,revision:1})):[];
   const facts={received:startedWork?['h-active']:[],completed:startedWork&&!working?['h-active']:[],
    activity:active,workerQueue:{queueId:scope.queue,pending}};
   publications.push({ms:Date.now()-start,phase,sequence:++sequence,pending:pending.length});
   return route.fulfill({json:{profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',
    producer,version:2,recheckpoint:true,scope,generatedAt:new Date(generatedAt).toISOString(),
    expiresAt:new Date(generatedAt+45000).toISOString(),packets:[{kind:'snapshot',seq:sequence,facts}]}});
  });
  await page.reload({waitUntil:'networkidle'});
  await page.waitForFunction(()=>pixelPreview.getObservation()?.phase==='idle',null,{timeout:10000});
  await page.evaluate(()=>{
   for(const id of ['idle-motion','auto-rotate','office-life','atmosphere-enabled']){
    const control=document.getElementById(id);control.checked=false;control.dispatchEvent(new Event('change',{bubbles:true}));
   }
  });
  await page.locator('#music-volume').focus();
  await page.locator('#music-volume').press('End');
  async function sample(){
   const state=await page.evaluate(()=>{
    const a=pixelPreview,o=a.getObservation();
    return {phase:o.phase,pending:o.workload.pending,deck:a.dj.getAudibleTrack(),
     dj:a.dj.getState(),motion:a.getMotion().phase,source:document.querySelector('#source-mode').textContent};
   });
   const row={ms:Date.now()-start,...state};
   samples.push(row);
   return row;
  }
  async function witness(label,target,limit){
   const end=Date.now()+limit;
   while(Date.now()<end){
    const row=await sample();
    if(row.dj.target===target&&row.deck?.trackId===target&&row.dj.ownsPlayback&&row.dj.context==='running'){
     const file=label+'.jpg';
     const bytes=await page.locator('#workstation').screenshot({type:'jpeg',quality:90,path:path.join(out,file)});
     screenshots.push({label,sha256:createHash('sha256').update(bytes).digest('hex'),file,...row});
     console.log(label,row.ms,row.phase,row.pending,row.deck.trackId);
     return row;
    }
    await page.waitForTimeout(150);
   }
   throw Error('Did not reach '+label+': '+JSON.stringify(samples.at(-1)));
  }
  const first=await witness('idle-calm','calm',10000);
  assert.equal(first.phase,'idle');
  phase='working';
  const ramp=await witness('working-ramp','ramp',23000);
  assert.deepEqual([ramp.phase,ramp.pending],['working',5]);
  const high=await witness('working-high','high',52000);
  assert.deepEqual([high.phase,high.pending],['working',5]);
  phase='idle';
  const draining=await witness('idle-ramp','ramp',55000);
  assert.deepEqual([draining.phase,draining.pending],['idle',0]);
  const rested=await witness('idle-calm-return','calm',55000);
  assert.equal(rested.phase,'idle');
  assert.ok(samples.every(row=>row.dj.mode==='replay'&&/fixture/i.test(row.source)));
  assert.ok(samples.some(row=>row.dj.planned?.technique&&row.deck?.trackId!==row.dj.planned.successorId),'observed handoff before incoming deck dominated');
  sourceInterrupted=true;
  await page.waitForFunction(()=>pixelPreview.dj.getState().mode===null&&/last known/i.test(document.querySelector('#source-mode').textContent),null,{timeout:13000});
  const stale=await sample();
  assert.equal(stale.dj.target,'calm');
  assert.equal(stale.dj.pressureReason,'stale');
  assert.equal(stale.deck?.country??false,false);
  boundaries.push({cut:'fixture interruption clears workload ownership',...stale});
  sourceInterrupted=false;
  await page.waitForFunction(()=>pixelPreview.dj.getState().mode==='replay'&&pixelPreview.dj.getState().pressureReason==='idle',null,{timeout:13000});
  boundaries.push({cut:'fresh idle fixture returns',...await sample()});
  assert.deepEqual(host.errors,[]);
  complete=true;
 }finally{await context.close();}
 }
}finally{
 await writeFile(path.join(out,'report.json'),JSON.stringify({complete,browser:host.browser.version(),
  fixture:'authored source publications and generated in-memory PCM; physical output muted',
  screens:screenshots,samples,publications,castRenders,boundaries,served:host.sources.current,errors:host.errors},null,2)+'\n');
 await host.close();
}
