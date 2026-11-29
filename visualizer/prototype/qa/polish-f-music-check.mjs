// Windows Chromium, fresh browser contexts. All music and observation data are synthetic and served in memory.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { setup } from './polish-a-review-browser.mjs';

const out = path.resolve(process.argv[2] ?? 'evidence/polish-f/music');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const rate = 16000, duration = 48;
const intervals = [.42, .62, .48, .56, .43, .68, .51];
const onsets = [];
for (let t = .32, i = 0; t < duration - .4; t += intervals[i++ % intervals.length]) onsets.push(t);
function wav(kind) {
  const buffer = Buffer.alloc(44 + rate * duration * 2);
  buffer.write('RIFF'); buffer.writeUInt32LE(buffer.length - 8, 4); buffer.write('WAVEfmt ', 8);
  buffer.writeUInt32LE(16, 16); buffer.writeUInt16LE(1, 20); buffer.writeUInt16LE(1, 22);
  buffer.writeUInt32LE(rate, 24); buffer.writeUInt32LE(rate * 2, 28);
  buffer.writeUInt16LE(2, 32); buffer.writeUInt16LE(16, 34); buffer.write('data', 36);
  buffer.writeUInt32LE(buffer.length - 44, 40);
  let hit = -1;
  for (let i = 0; i < rate * duration; i++) {
    const t = i / rate;
    if (t >= onsets[hit + 1]) hit++;
    const age = hit < 0 ? 5 : t - onsets[hit];
    const transient = Math.min(1, age / .006) * Math.exp(-age * 22);
    const bass = kind === 'steady' ? .30 : kind === 'bass' ? .73 * transient : 0;
    const upper = kind === 'treble' ? .73 * transient : .014;
    buffer.writeInt16LE(Math.round(32767 * (bass * Math.sin(2*Math.PI*76*t) + upper * Math.sin(2*Math.PI*1500*t))), 44 + i*2);
  }
  return buffer;
}

const scope = { source:'f-music-fixture', run:'isolated', worker:'worker', queue:'desk' };
function sourceCut(phase) {
  const facts = { received:[], completed:[], reviews:[], dispatched:[], delivered:[], director:false,
    continuity:false, workerQueue:{queueId:'desk',pending:[]}, activity:{phase} };
  if (phase === 'unknown') delete facts.activity;
  if (phase === 'working') { facts.received = ['fixture-item']; facts.activity.item = 'fixture-item'; }
  const at = Date.now() - 10;
  return { profile:'agent-visualizer.observation-publication.v1', provenance:'fixture', producer:'f-music-proof',
    version:2, scope, recheckpoint:true, generatedAt:new Date(at).toISOString(), expiresAt:new Date(at+45000).toISOString(),
    packets:[{kind:'snapshot',seq:1,facts}] };
}
function installAudioWitness() {
  const original = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function(at,offset,...rest) {
    if (this.buffer?.duration === 48) window.musicFixtureDeck = {context:this.context,at,offset:offset??0};
    return Reflect.apply(original,this,arguments);
  };
}
const blobs = new Map(['bass','treble','steady'].map(kind=>[kind,wav(kind)]));
export async function openMusicFixture(host,{character='pixel',phase='working',kind='bass',studio=false,version='current',viewport={width:1440,height:1050}}={}) {
  const {page,context} = await host.pageFor(version,{controlled:false,idle:true,viewport});
  await page.addInitScript(installAudioWitness);
  let sourceLoads=0,musicLoads=0;
  await page.route('**/observation-source.json',route=>{
    sourceLoads++;
    return route.fulfill({json:phase==='demo-work'?{enabled:false}:{enabled:true,version:2,producer:'f-music-proof',provenance:'fixture',endpoint:'/f-proof.json',scope}});
  });
  await page.route('**/f-proof.json',route=>route.fulfill({json:sourceCut(phase)}));
  await page.route('**/automatic-dj.config.json',route=>{
    musicLoads++;
    return route.fulfill({json:{version:1,tracks:[{id:'f-proof',label:'Synthetic '+kind,src:'music/f-proof.wav'}],
      groups:{calm:['f-proof'],ramp:['f-proof'],high:['f-proof']}}});
  });
  await page.route('**/music/f-proof.wav',route=>route.fulfill({contentType:'audio/wav',body:blobs.get(kind)}));
  const production = new URL(page.url());
  if (studio) production.searchParams.set('studio','1');
  await page.goto(production.href,{waitUntil:'networkidle'});
  if (studio) {
    await page.waitForFunction(()=>window.visualizerStudio?.status().ready);
    assert.deepEqual([sourceLoads,musicLoads],[0,0]);
    return {context,page};
  }
  if(phase==='demo-work')await page.waitForFunction(()=>window.pixelPreview?.getMotion().character);
  else await page.waitForFunction(value=>window.pixelPreview?.getObservation()?.phase===value,phase==='unknown'?null:phase);
  await page.evaluate(character=>{
    for(const [id,val] of [['auto-rotate',false],['idle-motion',true],['atmosphere-enabled',false],['working-personality',true]]){
      const e=document.getElementById(id);e.checked=val;e.dispatchEvent(new Event('change'));
    }
    if(pixelPreview.getMotion().character!==character)document.querySelector('[data-character="'+character+'"]').click();
  },character);
  await page.waitForFunction(id=>pixelPreview.getMotion().character===id,character);
  const slider = page.locator('#music-volume');
  await slider.focus(); await slider.press('End');
  await page.waitForFunction(()=>pixelPreview.dj.getState().status==='playing' && window.musicFixtureDeck);
  assert.equal(await page.evaluate(()=>pixelPreview.dj.getBeatPhase()),null,'fixture has no beat grid');
  return {context,page};
}
async function sample(page,milliseconds) {
  return page.evaluate(ms=>new Promise(resolve=>{
    const samples=[],start=performance.now();
    const character=pixelPreview.getMotion().character;
    const selector=character==='pixel'?'[data-part="pixel-head"]':character==='atlas'?'[data-cast-part="moving-lens"]':'[data-cast="'+character+'"] [data-cast-part="head"]';
    const part=document.querySelector(selector);
    if(!part)throw new Error('Missing registered head '+selector);
    function frame(){
      const deck=window.musicFixtureDeck;
      const time=deck.context.currentTime-deck.at+deck.offset;
      const pose=pixelPreview.getSensory().renderedPose;
      const motion=pixelPreview.getMotion();
      let gripError=null;
      if(motion.held.pen){
        const h=motion.held.pen,p=motion.props.pen,g=pixelPreview.getAnchors()[h.side+'Grip'];
        const a=p.rotation*Math.PI/180,dx=p.scale*(Math.cos(a)*h.point.x-Math.sin(a)*h.point.y),dy=p.scale*(Math.sin(a)*h.point.x+Math.cos(a)*h.point.y);
        gripError=Math.hypot(p.x+dx-g.x,p.y+dy-g.y);
      }
      samples.push({time,bob:pose.headBob??0,transform:part.getAttribute('transform'),view:pose.view,
        phase:motion.phase,gripError});
      if(performance.now()-start<ms)requestAnimationFrame(frame);else resolve(samples);
    }
    requestAnimationFrame(frame);
  }),milliseconds);
}
function peaksFor(samples) {
  const peaks=[];
  for(let i=1;i<samples.length-1;i++){
    const {bob,time,transform}=samples[i];
    if(bob>.18&&bob>=samples[i-1].bob&&bob>samples[i+1].bob&&(!peaks.length||time-peaks.at(-1).time>.18)){
      const onset=onsets.findLast(t=>t<=time+.01);
      peaks.push({time,bob,lagMs:Math.round((time-onset)*1000),transform});
    }
  }
  return peaks;
}
async function main() {
const host = await setup(),receipts=[];
await mkdir(out,{recursive:true});
async function runCase(settings) {
  const {page,context}=await openMusicFixture(host,settings);
  try{
    const before=await page.evaluate(()=>pixelPreview.getObservation());
    const frames=await sample(page,settings.phase==='idle'?3100:3300);
    const peaks=peaksFor(frames);
    const actual=new Set(frames.map(frame=>frame.transform)).size;
    if(settings.kind==='bass'){
      assert.ok(peaks.length>=2,JSON.stringify({settings,peaks,highest:Math.max(...frames.map(f=>f.bob))}));
      assert.ok(peaks.every(p=>p.lagMs>=0&&p.lagMs<=190),'peak outside physical onset window '+JSON.stringify(peaks));
      assert.ok(actual>=5,'registered head transform must move');
    }else assert.equal(Math.max(...frames.map(f=>f.bob)),0,'control must have no beat-triggered motion');
    assert.deepEqual(await page.evaluate(()=>pixelPreview.getObservation()),before);
    const quiet=frames.find(f=>f.bob===0);
    const summary={...settings,frames:frames.length,fixtureSha256:sha(blobs.get(settings.kind)),peaks,registeredTransforms:actual,
      quietTransform:quiet?.transform,sourcePhase:before.phase,untagged:true};
    if(settings.kind==='bass'&&settings.character==='pixel'&&settings.phase==='working'){
      await page.locator('#animation-lab > summary').click();
      const check=page.locator('#reduced-motion');
      await check.check(); const reduced=await sample(page,900); assert.ok(reduced.every(f=>!f.bob));
      await check.uncheck(); const resumed=await sample(page,1800); assert.ok(peaksFor(resumed).length);
      for(const [state,positive] of [['down',true],['rest',false]]){
        await page.waitForFunction(positive=>positive?pixelPreview.getSensory().renderedPose.headBob>.48:!pixelPreview.getSensory().renderedPose.headBob,positive);
        const file='pixel-working-'+state+'.jpg';
        const bytes=await page.locator('#workstation').screenshot({type:'jpeg',quality:89,path:path.join(out,file)});
        (summary.captures??=[]).push({file,sha256:sha(bytes)});
      }
      await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));});
      const hidden=await sample(page,650);assert.ok(hidden.every(f=>!f.bob));summary.hiddenEventFrames=hidden.length;
      await page.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));});
      const slider=page.locator('#music-volume');await slider.focus();await slider.press('Home');
      const muted=await sample(page,700);assert.ok(muted.every(f=>!f.bob));summary.reducedFrames=reduced.length;summary.mutedFrames=muted.length;
    }
    receipts.push(summary);console.log(settings,peaks.map(p=>p.lagMs));
  }finally{await context.close();}
}
let complete=false;
try{
  for(const character of ['pixel','nexus','atlas','aureus'])await runCase({character,phase:'working',kind:'bass'});
  await runCase({character:'pixel',phase:'idle',kind:'bass'});
  for(const kind of ['treble','steady'])await runCase({character:'pixel',phase:'working',kind});
  const unknown=await openMusicFixture(host,{phase:'unknown'});
  try {
    const frames=await sample(unknown.page,1700);
    assert.ok(frames.every(f=>!f.bob));
    assert.equal(await unknown.page.evaluate(()=>pixelPreview.getObservation().phase),null);
    receipts.push({phase:'unknown-source',frames:frames.length,bob:0});
  }finally{await unknown.context.close();}
  const demo=await openMusicFixture(host,{phase:'demo-work'});
  try{
    await demo.page.locator('#animation-lab > summary').click();
    await demo.page.evaluate(()=>{document.getElementById('long-work').checked=true;document.getElementById('play-cycle').click();});
    await demo.page.waitForFunction(()=>pixelPreview.getMotion().phase==='Writing with the nib on the paper',null,{timeout:60000});
    const frames=await sample(demo.page,2500),peaks=peaksFor(frames);
    assert.ok(peaks.length>=2);
    const work=frames.filter(f=>f.bob>.05);
    assert.ok(work.every(f=>f.view==='working'&&f.phase==='Writing with the nib on the paper'&&f.gripError!==null&&f.gripError<.01));
    await demo.page.locator('#stop-cycle').click();
    const stopped=await sample(demo.page,800);assert.ok(stopped.every(f=>!f.bob));
    await demo.page.locator('#reset-preview').click();
    const resetBob=await demo.page.evaluate(()=>pixelPreview.getSensory().renderedPose.headBob??0);assert.equal(resetBob,0);
    receipts.push({phase:'demo-writing',frames:frames.length,peaks,maxPenGripError:Math.max(...work.map(f=>f.gripError)),stoppedFrames:stopped.length,resetBob});
  }finally{await demo.context.close();}
  const {context}=await openMusicFixture(host,{studio:true});await context.close();
  assert.deepEqual(host.errors,[]);complete=true;
}finally{
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({complete,platform:process.platform,browser:host.browser.version(),
    speakerOutput:'muted at Chromium launch',studioMusicAndSourceRequests:complete?0:null,
    graph:'real-time Web Audio, untagged in-memory PCM, pose and SVG head samples on native animation frames',
    onsets,receipts,errors:host.errors,served:host.sources.current,driverSha256:sha(await readFile(new URL(import.meta.url)))},null,2)+'\n');
  await host.close();
}

}
if(path.resolve(process.argv[1])===fileURLToPath(import.meta.url))await main();
