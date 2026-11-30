// Reusable full-cast ceiling-impact capture and lifecycle qualification.
// First authored in the independent reviewer's focused evidence harness.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { setup } from './polish-a-review-browser.mjs';

const output=process.argv[2];
if(!output)throw Error('Usage: node qa/desk-pop-ceiling.mjs OUTPUT');
await mkdir(output,{recursive:true});
const sourceCommit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const h=await setup();
const casts={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'};
const receipts=[];
const lifecycle=[];
let completed=false;
const digest=data=>createHash('sha256').update(data).digest('hex');
const advance=(p,ms)=>p.evaluate(ms=>window.__advance(ms),ms);
const click=(p,id)=>p.evaluate(id=>document.getElementById(id).click(),id);
const choose=(p,id,value)=>p.evaluate(([id,value])=>{
 const el=document.getElementById(id);el.value=value;
 el.dispatchEvent(new Event('change',{bubbles:true}));
},[id,value]);
const check=(p,id,checked)=>p.evaluate(([id,checked])=>{
 const el=document.getElementById(id);el.checked=checked;
 el.dispatchEvent(new Event('change',{bubbles:true}));
},[id,checked]);
const state=page=>page.evaluate(()=>{
 const a=window.pixelPreview;
 const svg=document.getElementById('workstation');
 const part=selector=>svg.querySelector(selector);
 const muzzle=part('[data-desk-pop-muzzle]'), impact=part('[data-ceiling-impact]');
 const matrix=muzzle?svg.getCTM().inverse().multiply(muzzle.getCTM()):null;
 const point=p=>matrix?{x:matrix.a*p.x+matrix.c*p.y+matrix.e,y:matrix.b*p.x+matrix.d*p.y+matrix.f}:null;
 return {
  time:a.getSensory().animationTime,life:a.getLife(),motion:a.getMotion(),pose:a.getSensory().renderedPose,
  deskPopCueTimes:a.trace().filter(f=>f.kind==='cue'&&f.name==='desk-pop').map(f=>f.animationMs),
  facts:a.getState(),discoveries:a.getDiscoveries(),anchors:a.getAnchors(),
  muzzle:point({x:0,y:0}),forward:point({x:0,y:-1}),
  flash:Number(part('[data-pop-puff]')?.getAttribute('opacity')??0),
  impact:impact?.getAttribute('transform')??null,
  impacts:svg.querySelectorAll('[data-ceiling-impact]').length,
  contact:!!part('[data-ceiling-contact]'),
  chips:[...svg.querySelectorAll('[data-ceiling-chip]')].map(n=>[n.getAttribute('transform'),n.getAttribute('opacity')]),
  dust:[...svg.querySelectorAll('[data-ceiling-dust]')].map(n=>[n.getAttribute('transform'),n.getAttribute('opacity')]),
 };
});
async function open(character){
 const fixture=await h.pageFor('current',{controlled:true,seed:.69,viewport:{width:1536,height:1100}});
 const page=fixture.page;
 if(character!=='pixel'){
  await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);
  await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{timeout:15000,polling:45});
 }
 const room=casts[character];
 if(room!=='bright'){
  await page.evaluate(r=>document.querySelector('.room-picker button[data-room="'+r+'"]').click(),room);
  await page.waitForFunction(r=>pixelPreview.getMotion().room===r,room,{timeout:15000,polling:45});
 }
 for(const id of ['idle-motion','atmosphere-enabled','auto-rotate','reduced-motion'])await check(page,id,false);
 await check(page,'office-life',true);await advance(page,64);
 return fixture;
}
async function begin(page,action){
 const before=await state(page);
 await choose(page,'life-kind',action);await click(page,'preview-life');await advance(page,32);
 const now=await state(page);
 assert.equal(now.life.foreground,action);
 return {before,start:now.time};
}
async function frameHash(page,folder,file){
 await mkdir(folder,{recursive:true});
 const bytes=await page.locator('#workstation').screenshot({type:'jpeg',quality:92,path:path.join(folder,file)});
 return {file,sha256:digest(bytes)};
}
async function study(character,action,times){
 const {page,context}=await open(character);
 try {
  const {before,start}=await begin(page,action);
  const folder=path.join(output,character,action);await mkdir(folder,{recursive:true});
  const frames=[];
  let current=0;
  for(const t of times){
   if(t>current)await advance(page,t-current);current=t;
   const actual=await state(page), filename=String(t).padStart(4,'0')+'.jpg';
   frames.push({...await frameHash(page,folder,filename),requested:t,elapsed:actual.time-start,...actual});
  }
  const final=frames.at(-1);
  assert.equal(final.life.foreground,null,character+' '+action);
  assert.deepEqual(final.discoveries,before.discoveries,character+' preview discoveries');
  assert.deepEqual(final.facts,before.facts,character+' preview work facts');
  assert.equal(final.life.deskPops-before.life.deskPops,Number(action==='desk-pop'),character+' desk-pop count');
  if(action==='desk-pop'){
   assert.ok(frames.some(f=>f.flash>.5),character+' flash');
   const first=frames.find(f=>f.impacts);
   assert.ok(first&&first.elapsed>=1978&&first.elapsed<=2016,character+' impact timing');
   assert.equal(frames.find(f=>f.requested===1952)?.impacts,0,character+' no early impact immediately before the deadline');
   assert.ok(frames.every(f=>f.impacts<=1),character+' single fallout group');
   assert.equal(frames.some(f=>f.contact),false,character+' no visible trim contact');
   const visible=nodes=>nodes.filter(([,opacity])=>Number(opacity)>0).length;
   assert.ok(frames.some(f=>visible(f.chips)>=12&&visible(f.dust)===0),character+' falling fragments first');
   assert.ok(frames.some(f=>visible(f.chips)===0&&visible(f.dust)>=10),character+' late fine dust');
   assert.ok(frames.some(f=>f.chips.length===16&&f.dust.length===38),character+' bounded artwork');
   assert.equal(final.impacts,0,character+' clean rest');
   const [x,y]=first.impact.match(/[-\d.]+/g).map(Number);
   const shooter=frames.find(f=>f.flash>.5);
   assert.equal(first.elapsed-shooter.elapsed,128,character+' actual shot-to-impact delay');
   assert.deepEqual(final.deskPopCueTimes,[shooter.time],character+' one actual cue');
   const {muzzle,forward}=shooter;
   assert.ok(forward.y<muzzle.y&&y<0,character+' offscreen origin');
   assert.ok(Math.abs(x-(muzzle.x+(forward.x-muzzle.x)*(y-muzzle.y)/(forward.y-muzzle.y)))<1,character+' projected offscreen origin');
  }
  await writeFile(path.join(folder,'receipt.json'),JSON.stringify({character,action,before,start,frames},null,2));
  receipts.push({character,action,frames:frames.length,firstImpact:frames.find(f=>f.impacts)?.impact??null});
  console.log(character,action,frames.length);
 } finally { await context.close(); }
}
try {
 for(const character of Object.keys(casts)){
  await study(character,'desk-pop',[0,512,1696,1824,1856,1920,1952,1984,2048,2176,2304,2560,2816,3136,3456,3648,4032]);
  await study(character,'thumbs',[0,384,992,1632,2304,2848]);
 }
 for(const [character,mode] of [['pixel','stop'],['pixel','work'],['nexus','work'],['atlas','work'],['aureus','work'],['pixel','reduced'],['pixel','hidden'],['pixel','cast'],['pixel','dispose']]){
  const {page,context}=await open(character);
  try{
   await begin(page,'desk-pop');await advance(page,2048);
   const active=await state(page);assert.equal(active.impacts,1,mode+' active');
   const folder=path.join(output,'lifecycle',character+'-'+mode);
   const before=await frameHash(page,folder,'before.jpg');
   if(mode==='stop')await click(page,'stop-cycle');
   if(mode==='work')await click(page,'play-cycle');
   if(mode==='reduced')await check(page,'reduced-motion',true);
   if(mode==='hidden')await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'));});
   if(mode==='cast'){
    await page.evaluate(()=>document.querySelector('[data-character="atlas"]').click());
    await page.waitForFunction(()=>pixelPreview.getMotion().character==='atlas',null,{timeout:15000,polling:45});
   }
   if(mode==='dispose')await page.evaluate(()=>pixelPreview.dispose());
   await advance(page,160);
   const ended=await state(page);
   if(mode==='work')assert.equal(ended.motion.busy,true,character+' actual work admitted');
   assert.equal(ended.impacts,0,mode+' cleared');
   assert.equal(ended.muzzle,null,mode+' prop cleared');
   assert.deepEqual(ended.deskPopCueTimes,active.deskPopCueTimes,mode+' no duplicate cue');
   const after=await frameHash(page,folder,'after.jpg');
   lifecycle.push({character,mode,cleared:true,before,after});
  } finally { await context.close(); }
 }
 {
  const {page,context}=await open('pixel');
  try{
   const {start}=await begin(page,'desk-pop');
   await advance(page,1824);
   await page.evaluate(()=>window.__advance(160,160));
   const shot=await state(page);
   const folder=path.join(output,'lifecycle','late-frame');
   const shotFrame=await frameHash(page,folder,'shot.jpg');
   assert.ok(shot.time-start>1856,'delayed shot threshold was crossed');
   assert.equal(shot.flash,1);
   assert.deepEqual(shot.deskPopCueTimes,[shot.time]);
   await advance(page,96);
   assert.equal((await state(page)).impacts,0,'impact waits for actual late shot');
   const beforeHitFrame=await frameHash(page,folder,'before-impact.jpg');
   await advance(page,32);
   const hit=await state(page);
   const hitFrame=await frameHash(page,folder,'impact.jpg');
   assert.equal(hit.impacts,1);
   assert.equal(hit.time-shot.time,128);
   lifecycle.push({mode:'late-frame',shotElapsed:shot.time-start,impactElapsed:hit.time-start,delay:hit.time-shot.time,frames:[shotFrame,beforeHitFrame,hitFrame]});
  } finally { await context.close(); }
 }
 assert.deepEqual(h.errors,[]);
 assert.equal(receipts.length,8);assert.equal(lifecycle.length,10);
 completed=true;
} finally {
 try {
 await writeFile(path.join(output,'verification.json'),JSON.stringify({completed,sourceCommit,browser:h.browser.version(),method:'controlled 32ms Chromium presentation clock with rendered phase screenshots and lifecycle fixtures; no live source or audible audition',receipts,lifecycle,errors:h.errors,servedSourceSha256:h.sources.current},null,2));
 } finally {await h.close();}
}
