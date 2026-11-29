// Interleaved B/current Chromium measurements with native and controlled clocks.
import assert from 'node:assert/strict';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const out=process.argv[2];
if(!out)throw Error('Usage: node qa/polish-c-performance.mjs OUTPUT');
const baseline='84c62e1db61b2fe5ac478c86b396002331c5f73c';
const order=['base','current','current','base'];
const scenarios=[
 {id:'idle',character:'atlas',base:null,current:null,controlledMs:6400,nativeMs:6000},
 {id:'duck',character:'pixel',base:'desk-keepsake',current:'duck-squeak',controlledMs:8000,nativeMs:7800},
 {id:'cart',character:'pixel',base:'delivery-cart',current:'cart-double-take',controlledMs:11200,nativeMs:10400},
 {id:'rain-and-cart',character:'pixel',base:'delivery-cart',current:'cart-double-take',nativeMs:10400,rain:true}
];
const commit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const harnessSha256=createHash('sha256').update(await readFile(new URL(import.meta.url))).digest('hex');
const samples=[];
let completed=false,failure=null;
await mkdir(out,{recursive:true});
const h=await setup({baseline});

const advance=(page,ms)=>page.evaluate(ms=>window.__advance(ms),ms);
const isDesk=kind=>kind==='desk-keepsake'||kind==='duck-squeak';
const metrics=async session=>Object.fromEntries((await session.send('Performance.getMetrics')).metrics.map(item=>[item.name,item.value]));
const read=page=>page.evaluate(()=>{
 const app=window.pixelPreview,life=app.getLife(),root=document.querySelector('#workstation');
 return {desk:app.getDesk()?.kind??null,office:life.background,foreground:life.foreground,retiring:life.retiring,
  duck:root.querySelectorAll('[data-desk-prop]').length,shadows:root.querySelectorAll('[data-desk-prop-shadow]').length,
  vehicles:root.querySelectorAll('[data-office-vehicle]').length,weather:root.dataset.atmosphereWeather??null,
  sound:app.sound.snapshot().context,externalMusic:app.dj.getState().volume,
  facts:app.getState(),journal:app.getDiscoveries()};
});
function activity(state,kind){
 assert.equal(state.desk,isDesk(kind)?kind:null,'matching desk admission');
 assert.equal(state.office,kind&&!isDesk(kind)?kind:null,'matching office admission');
 assert.equal(state.foreground,null);
 assert.equal(state.retiring,false);
 assert.equal(state.duck,isDesk(kind)?1:0);
 assert.equal(state.shadows,isDesk(kind)?1:0);
 assert.equal(state.vehicles,kind&&!isDesk(kind)?1:0);
}

async function prepare(page,scenario,controlled){
 await page.evaluate(({character,rain})=>{
  for(const [id,value] of [['idle-motion',false],['office-life',true],['atmosphere-enabled',!!rain],
    ['auto-rotate',false],['reduced-motion',false]]){
   const node=document.getElementById(id);
   node.checked=value;
   node.dispatchEvent(new Event('change',{bubbles:true}));
  }
  if(rain){
   const select=document.getElementById('atmosphere-weather');
   select.value='rain';
   select.dispatchEvent(new Event('change',{bubbles:true}));
   document.getElementById('sound-toggle').click();
  }
  const volume=document.getElementById('music-volume');
  volume.value='0';
  volume.dispatchEvent(new Event('input',{bubbles:true}));
  if(character!=='pixel')document.querySelector('[data-character="'+character+'"]').click();
 },scenario);
 await page.waitForFunction(character=>pixelPreview.getMotion().character===character
  &&!pixelPreview.getIdle().appearanceLoading,scenario.character,{timeout:15000,polling:45});
 if(controlled)await advance(page,320);
 if(scenario.rain)await page.waitForFunction(()=>pixelPreview.sound.snapshot().context==='running'
  &&document.querySelector('#workstation').dataset.atmosphereWeather==='rain',null,{timeout:6500});
 const state=await read(page);
 assert.equal(state.externalMusic,0);
 assert.equal(state.sound,scenario.rain?'running':'unopened');
 assert.equal(state.weather,scenario.rain?'rain':null);
 activity(state,null);
 return state;
}
async function admit(page,kind,controlled){
 if(kind){
  await page.evaluate(kind=>{
   const select=document.getElementById('life-kind');
   select.value=kind;
   if(select.value!==kind)throw Error('Unknown preview '+kind);
   document.getElementById('preview-life').click();
  },kind);
  if(controlled)await advance(page,32);
  else await page.waitForFunction(kind=>pixelPreview.getDesk()?.kind===kind||pixelPreview.getLife().background===kind,kind,{timeout:5000});
 }
 activity(await read(page),kind);
}
function nativeWindow(page,ms){
 return page.evaluate(ms=>new Promise(resolve=>{
  const times=[];
  function next(time){
   times.push(time);
   // A slower run still measures the same active section of each story.
   if(time-times[0]<ms){requestAnimationFrame(next);return;}
   const gaps=times.slice(1).map((value,i)=>value-times[i]).sort((a,b)=>a-b);
   resolve({frames:gaps.length,elapsedMs:times.at(-1)-times[0],
    p50FrameIntervalMs:gaps[Math.floor(.5*gaps.length)],
    p95FrameIntervalMs:gaps[Math.floor(.95*gaps.length)],
    maxFrameIntervalMs:gaps.at(-1),over25ms:gaps.filter(gap=>gap>25).length});
  }
  requestAnimationFrame(next);
 }),ms);
}
function deltas(before,after,frames){
 return {taskMsPerFrame:(after.TaskDuration-before.TaskDuration)*1000/frames,
  scriptMsPerFrame:(after.ScriptDuration-before.ScriptDuration)*1000/frames,
  heapDeltaBytes:after.JSHeapUsedSize-before.JSHeapUsedSize,heapBeforeBytes:before.JSHeapUsedSize,
  heapAfterBytes:after.JSHeapUsedSize,nodesDelta:after.Nodes-before.Nodes};
}
function record(sample){samples.push(sample);console.log(JSON.stringify(sample));}

async function measure(mode,version,scenario){
 const controlled=mode==='controlled',kind=scenario[version];
 const {page,context}=await h.pageFor(version,{controlled,seed:.69,viewport:{width:1536,height:1100}});
 try{
  const initial=await prepare(page,scenario,controlled);
  const cdp=await context.newCDPSession(page);
  await cdp.send('Performance.enable');
  await admit(page,kind,controlled);
  const before=await metrics(cdp),start=performance.now();
  let timing;
  if(controlled){
   await advance(page,scenario.controlledMs);
   timing={frames:Math.ceil(scenario.controlledMs/32),elapsedMs:scenario.controlledMs};
  }else timing=await nativeWindow(page,scenario.nativeMs);
  const wallMsPerFrame=(performance.now()-start)/timing.frames;
  const after=await metrics(cdp);
  const endState=await read(page);
  activity(endState,kind);
  assert.equal(endState.weather,initial.weather,'measured weather remained set');
  assert.deepEqual(endState.facts,initial.facts);
  assert.deepEqual(endState.journal,initial.journal);
  if(scenario.rain)assert.ok(await page.evaluate(()=>pixelPreview.sound.trace().some(row=>row.name==='cart-roll'&&row.disposition==='played')),'peak active cart sound');
  record({version,mode,scenario:scenario.id,character:scenario.character,kind,
   rain:scenario.rain===true,...timing,wallMsPerFrame,...deltas(before,after,timing.frames)});
 }finally{await context.close();}
}

async function sustain(version){
 const {page,context}=await h.pageFor(version,{controlled:true,seed:.69});
 try{
  const initial=await prepare(page,{character:'pixel'},true);
  const cdp=await context.newCDPSession(page);
  await cdp.send('Performance.enable');
  await cdp.send('HeapProfiler.collectGarbage');
  const before=await metrics(cdp),beforeDom=await cdp.send('Memory.getDOMCounters');
  const kinds=scenarios.slice(1,3).map(scenario=>scenario[version]);
  const durations=[12000,17856];
  let frames=0;
  for(let round=0;round<6;round++)for(let i=0;i<kinds.length;i++){
   await admit(page,kinds[i],true);
   await advance(page,durations[i]);
   frames+=1+Math.ceil(durations[i]/32);
   const endState=await read(page);
   activity(endState,null);
   assert.deepEqual(endState.facts,initial.facts);
   assert.deepEqual(endState.journal,initial.journal);
  }
  const after=await metrics(cdp);
  await cdp.send('HeapProfiler.collectGarbage');
  const collected=await metrics(cdp),afterDom=await cdp.send('Memory.getDOMCounters');
  record({version,mode:'controlled-sustained',scenario:'six-rounds',character:'pixel',
   kinds,frames,elapsedMs:frames*32,completedStories:12,...deltas(before,after,frames),
   postCollectionHeapDeltaBytes:collected.JSHeapUsedSize-before.JSHeapUsedSize,beforeDom,afterDom});
 }finally{await context.close();}
}

try{
 for(const mode of ['controlled','native']){
  for(const scenario of scenarios){
   if(mode==='controlled'&&!scenario.controlledMs)continue;
   for(const version of order)await measure(mode,version,scenario);
  }
 }
 for(const version of order)await sustain(version);
 assert.deepEqual(h.errors,[]);
 assert.equal(samples.length,32);
 completed=true;
}catch(error){failure=error.message;throw error;}finally{
 try{
  await writeFile(path.join(out,'performance.json'),JSON.stringify({completed,failure,baseline,commit,harnessSha256,
   method:'Sequential interleaved B/current/current/B. Controlled animation advances in 32 ms steps with sound off. Native intervals use independent Chromium requestAnimationFrame callbacks; the native rain scenario enables the application sound graph with output muted and music off. Short-window CDP task/script/heap and bounded post-GC lifecycle measurements.',
   browser:h.browser.version(),samples,sources:h.sources,errors:h.errors},null,2)+'\n');
 }finally{await h.close();}
}
