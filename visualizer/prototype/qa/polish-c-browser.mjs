// Incremental C lifecycle/source qualification using the existing audit server.
// Full action screenshots and phase census remain owned by visual-audit.mjs.
import assert from 'node:assert/strict';
import {setup} from './polish-a-review-browser.mjs';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import path from 'node:path';
const out=process.argv[2];if(!out)throw Error('Usage: node qa/polish-c-browser.mjs OUTPUT [--smoke]');
await mkdir(out,{recursive:true});
const smoke=process.argv.includes('--smoke'),h=await setup({baseline:'84c62e1db61b2fe5ac478c86b396002331c5f73c'});
const cases=[],captures=[],naturals=[],sourceGates=[],sourceInterrupts=[];
let completed=false,failure=null;
const sourceCommit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const harnessSources={};
for(const url of [new URL(import.meta.url),new URL('./polish-a-review-browser.mjs',import.meta.url)]){
 const name=path.basename(url.pathname);
 harnessSources[name]=createHash('sha256').update(await readFile(url)).digest('hex');
}
const kinds=['duck-squeak','cart-double-take'],casts=smoke?['pixel']:['pixel','nexus','atlas','aureus'];
const rooms={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'};
const durations={'duck-squeak':11100,'cart-double-take':17000};
const times={'duck-squeak':[320,1200,2200,3680,4192,5408,8704,10240],'cart-double-take':[320,3500,5600,6400,7808,9600,12224,15616]};
const advance=(p,ms)=>p.evaluate(ms=>window.__advance(ms),ms);
const click=(p,id)=>p.evaluate(id=>document.getElementById(id).click(),id);
const set=(p,id,v)=>p.evaluate(([id,v])=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}));},[id,v]);
const check=(p,id,v)=>p.evaluate(([id,v])=>{const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));},[id,v]);
async function read(p){return p.evaluate(()=>{
 const a=pixelPreview,d=a.getDesk(),l=a.getLife(),s=a.getState(),svg=document.getElementById('workstation');
 const prop=svg.querySelector('[data-desk-prop]'),grip=a.getAnchors().rightGrip;
 let contact=null;if(prop&&d?.owner==='hand'){
  const at=new DOMPoint(0,0).matrixTransform(prop.getScreenCTM()).matrixTransform(svg.getScreenCTM().inverse());
  contact=Math.hypot(at.x-grip.x,at.y-grip.y);
 }
 return {desk:d,life:l,motion:a.getMotion(),pose:a.getSensory().renderedPose,contact,
  props:svg.querySelectorAll('[data-desk-prop]').length,shadows:svg.querySelectorAll('[data-desk-prop-shadow]').length,
  vehicles:svg.querySelectorAll('[data-office-vehicle]').length,actionable:!document.getElementById('desk-object-action').hidden,
  facts:[s.received.length,s.completed.length,s.dispatched.length,s.delivered.length,s.reviews.length],
  journal:a.getDiscoveries(),time:a.getSensory().animationTime,activity:document.getElementById('activity').textContent};
 });}
const task=(s,k)=>k==='duck-squeak'?s.desk:s.life.backgroundTask;
async function shot(p,name,state){
 const file=name+'.jpg',bytes=await p.locator('#workstation').screenshot({path:path.join(out,file),type:'jpeg',quality:90});
 captures.push({file,sha256:createHash('sha256').update(bytes).digest('hex'),state});
}
async function configure(p,cast){
 for(const id of ['idle-motion','auto-rotate','atmosphere-enabled','reduced-motion'])await check(p,id,false);
 await check(p,'office-life',true);
 if(cast!=='pixel'){await p.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),cast);await p.waitForFunction(c=>pixelPreview.getMotion().character===c,cast,{polling:40});}
 if(rooms[cast]!=='bright'){await p.evaluate(r=>document.querySelector('.room-picker [data-room="'+r+'"]').click(),rooms[cast]);await p.waitForFunction(r=>pixelPreview.getMotion().room===r,rooms[cast],{polling:40});}
 await advance(p,96);
}
async function open(cast='pixel',seed=.69){const f=await h.pageFor('current',{controlled:true,seed});await configure(f.page,cast);return f;}
async function preview(p,kind){
 await set(p,'life-kind',kind);await click(p,'preview-life');await advance(p,32);
 const s=await read(p);assert.ok(kind==='duck-squeak'?s.desk?.kind===kind:s.life.background===kind,kind+' admitted');
 return s;
}
function clean(s){assert.equal(s.desk,null);assert.equal(s.props,0);assert.equal(s.shadows,0);assert.equal(s.life.background,null);assert.equal(s.life.retiring,false);assert.equal(s.vehicles,0);}
async function interruptAt(cast,kind,ms){
 const {page:p,context}=await open(cast);
 try{
  await preview(p,kind);await advance(p,ms);
  const before=await read(p);assert.ok(task(before,kind),kind+' active at '+ms);
  if(before.contact!==null)assert.ok(before.contact<.15,'rendered prop registration');
  assert.equal(before.actionable,false,'authored gag does not expose interactive input');
  await shot(p,`${cast}-${kind}-${ms}-before`,before);
  const cuesBefore=await p.evaluate(()=>pixelPreview.trace().filter(e=>e.name==='duck-squeak').length);
  await set(p,'outcome','local');await click(p,'play-cycle');
  const immediate=await read(p);assert.equal(immediate.motion.busy,true,'work starts before any further animation tick');
  assert.ok(!immediate.desk||immediate.desk.interrupted,'no decorative continuation after work admission');
  await advance(p,2496);const after=await read(p);clean(after);assert.equal(after.motion.busy,true);
  assert.equal(await p.evaluate(()=>pixelPreview.trace().filter(e=>e.name==='duck-squeak').length),cuesBefore,'no deferred squeak');
  assert.deepEqual(after.journal.entries,before.journal.entries,'preview/interruption cannot advance recurrence');
  await shot(p,`${cast}-${kind}-${ms}-after`,after);
  cases.push({check:'work-interruption',cast,kind,requestedMs:ms,actualPhase:task(before,kind).stage??task(before,kind).phase,immediateBusy:immediate.motion.busy,contact:before.contact});
 }finally{await context.close();}
}
async function boundaries(kind){
 for(const boundary of ['stop','reset','hidden','reduced','cast','room','dispose','pause-during-stow','office-off']){
  const {page:p,context}=await open('atlas');
  try{
   await preview(p,kind);await advance(p,kind==='duck-squeak'?4480:7808);
   if(boundary==='stop')await click(p,'stop-cycle');
   else if(boundary==='reset')await click(p,'reset-preview');
   else if(boundary==='hidden')await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));});
   else if(boundary==='reduced')await check(p,'reduced-motion',true);
   else if(boundary==='cast'){await p.evaluate(()=>document.querySelector('[data-character="aureus"]').click());await p.waitForFunction(()=>pixelPreview.getMotion().character==='aureus',null,{polling:40});}
   else if(boundary==='room'){await p.evaluate(()=>document.querySelector('.room-picker [data-room="study"]').click());await p.waitForFunction(()=>pixelPreview.getMotion().room==='study',null,{polling:40});}
   else if(boundary==='dispose')await p.evaluate(()=>{pixelPreview.dispose();pixelPreview.dispose();});
   else if(boundary==='office-off')await check(p,'office-life',false);
   else {await set(p,'outcome','local');await click(p,'play-cycle');await click(p,'pause-cycle');}
   await advance(p,2304);let after=await read(p);clean(after);
   await shot(p,`${kind}-${boundary}`,after);
   if(boundary==='hidden'){await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:false});document.dispatchEvent(new Event('visibilitychange'));});}
   if(boundary==='reduced')await check(p,'reduced-motion',false);
   if(boundary==='pause-during-stow')await click(p,'pause-cycle');
   if(boundary!=='dispose'){await advance(p,2048);after=await read(p);assert.equal(after.desk,null);assert.notEqual(after.life.background,kind);}
   cases.push({check:'lifecycle',kind,boundary,clean:true});
  }finally{await context.close();}
 }
}
async function nextNatural(p,kind,oldId){
 for(let t=0;t<1200000;t+=512){
  await advance(p,512);const s=await read(p),a=task(s,kind);
  if(a?.kind===kind&&a.id!==oldId){assert.equal(a.preview,false);return s;}
 }
 throw Error('No natural '+kind+' within bounded simulated wait');
}
async function recurring(kind){
 const {page:p,context}=await open('pixel',kind==='duck-squeak'?.925:.999);
 try{
  const initial=await read(p),first=await nextNatural(p,kind),one=task(first,kind);
  assert.equal(one.variant,0);assert.equal(first.journal.entries[kind],undefined);
  await advance(p,durations[kind]+64);const after=await read(p);
  assert.equal(after.journal.entries[kind]?.count,1);assert.deepEqual(after.facts,initial.facts);
  await p.reload({waitUntil:'networkidle'});await p.waitForFunction(()=>!!window.pixelPreview,null,{polling:40});await configure(p,'pixel');
  assert.equal((await read(p)).journal.entries[kind].count,1,'journal reload preserves recurrence');
  const second=await nextNatural(p,kind),two=task(second,kind);assert.equal(two.variant,1);
  await advance(p,durations[kind]+64);assert.equal((await read(p)).journal.entries[kind].count,2);
  await click(p,'reset-preview');await preview(p,kind);await advance(p,durations[kind]+64);
  assert.equal((await read(p)).journal.entries[kind].count,2,'preview does not advance recurrence');
  naturals.push({kind,first:{id:one.id,variant:one.variant},second:{id:two.id,variant:two.variant},persistedCount:2});
 }finally{await context.close();}
}
async function sourceAuthority(kind,initialBlock){
 const {page:p,context}=await open('pixel',kind==='duck-squeak'?.925:.999);
 const scope={source:'polish-c-fixture',run:'authority',worker:'fixture-worker',queue:'fixture-queue'};
 let sequence=1,facts={received:[],completed:[],dispatched:[],delivered:[],reviews:[],workerQueue:{queueId:'fixture-queue',pending:[]},activity:{phase:'idle'},director:false,continuity:false};
 const source={enabled:true,version:2,producer:'polish-c-qa',provenance:'fixture',endpoint:'/observed-comedy.json',scope};
 try{
  await p.route('**/observation-source.json',r=>r.fulfill({contentType:'application/json',body:JSON.stringify(source)}));
  await p.route('**/observed-comedy.json',r=>{const now=Date.now();return r.fulfill({contentType:'application/json',body:JSON.stringify({profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',producer:'polish-c-qa',version:2,scope,recheckpoint:true,generatedAt:new Date(now-5).toISOString(),expiresAt:new Date(now+240000).toISOString(),packets:[{kind:'snapshot',seq:sequence,facts}]})});});
  await p.reload({waitUntil:'networkidle'});await p.waitForFunction(()=>pixelPreview.getObservation()?.phase==='idle',null,{polling:40});await configure(p,'pixel');
  const demoState=await p.evaluate(()=>pixelPreview.getState());
  await nextNatural(p,kind);await advance(p,kind==='duck-squeak'?3904:6656);
  const before=await read(p),active=task(before,kind);
  assert.ok(active?.kind===kind&&active.payoff===false,'natural scene active before payoff');
  facts={...facts,...(initialBlock==='role'?{director:true}:{reviews:['active-only-review']})};
  sequence++;
  await p.waitForFunction(({seq,block})=>{
   const observation=pixelPreview.getObservation();
   return observation?.cursor>=seq&&(block==='role'?observation.director===true:observation.reviewCount===1);
  },{seq:sequence,block:initialBlock},{polling:40,timeout:6000});
  const immediate=await read(p);
  assert.equal(immediate.time,before.time,'source callback checked before any requestAnimationFrame advance');
  assert.equal(immediate.journal.entries[kind],undefined,'interrupted natural scene never qualified');
  if(kind==='duck-squeak')assert.ok(immediate.desk?.interrupted,'duck has entered bounded stow at source acceptance');
  else {
   assert.equal(immediate.life.background,null,'cart cancels within accepted source callback');
   assert.equal(immediate.life.pending,null);
   assert.equal(immediate.life.reaction,null);
   assert.equal(immediate.vehicles,0);
  }
  await advance(p,1024);
  const settled=await read(p);clean(settled);
  assert.deepEqual(settled.journal.entries,before.journal.entries,'no recurrence from pre-payoff work-source loss');
  assert.deepEqual(await p.evaluate(()=>pixelPreview.getState()),demoState,'source and decoration leave authored reducer alone');
  sourceInterrupts.push({kind,block:initialBlock,phase:active.stage??active.phase,acceptedAt:immediate.time,
   nextFrameElapsed:immediate.time-before.time,clean:true});
  if(initialBlock==='review')return;
  for(const [label,patch]of [['role',{director:true}],['review',{director:false,reviews:['r1']}],['active-work',{reviews:[],received:['job1'],activity:{phase:'working',item:'job1'}}]]){
   facts={...facts,...patch};sequence++;
   await p.waitForFunction(seq=>pixelPreview.getObservation()?.cursor>=seq,sequence,{polling:40,timeout:6000});
   await advance(p,210000);const s=await read(p);assert.equal(s.desk,null);assert.notEqual(s.life.background,'cart-double-take');
   assert.deepEqual(await p.evaluate(()=>pixelPreview.getState()),demoState,'decorative viewer does not rewrite authored work reducer');
   sourceGates.push({kind,label,observation:await p.evaluate(()=>pixelPreview.getObservation())});
  }
 }finally{await context.close();}
}
try{
 for(const cast of casts)for(const kind of kinds)for(const ms of (smoke?[times[kind][4]]:times[kind]))await interruptAt(cast,kind,ms);
 if(!smoke)for(const kind of kinds){await boundaries(kind);await recurring(kind);await sourceAuthority(kind,'role');await sourceAuthority(kind,'review');}
 assert.deepEqual(h.errors,[]);completed=true;
}catch(e){failure=e.message;throw e;}finally{
 await writeFile(path.join(out,'receipt.json'),JSON.stringify({completed,failure,sourceCommit,harnessSources,method:'Actual assembled Chromium; 32ms controlled presentation clock; work and accepted source cancellation checked before next animation tick; synthetic hidden state; authored source fixtures only; no live ETHOS or human listening claim',browser:h.browser.version(),cases,captures,naturals,sourceGates,sourceInterrupts,sources:h.sources,errors:h.errors},null,2)+'\n');
 await h.close();
}
console.log(JSON.stringify({completed,checks:cases.length,captures:captures.length,naturals:naturals.length,sourceGates:sourceGates.length,sourceInterrupts:sourceInterrupts.length}));
