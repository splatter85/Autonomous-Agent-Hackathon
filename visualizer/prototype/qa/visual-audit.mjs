// Repeatable screenshot evidence, not an automated claim of visual correctness.
// Runs the assembled app, using its public controls and a deterministic presentation clock.
import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import path from 'node:path';
import assert from 'node:assert/strict';
const out=process.argv[2];if(!out)throw Error('Usage: node qa/visual-audit.mjs OUTPUT [--quick] [--step=32|64|96] [--strict-depth] [--cast=pixel,nexus,atlas,aureus] [--action=work-split,...]');
const quick=process.argv.includes('--quick');
const step=Number(process.argv.find(a=>a.startsWith('--step='))?.slice(7)??96);
assert.ok([32,64,96].includes(step),'Capture step must be 32, 64 or 96 ms');
const sampleLimit=Math.ceil(180000/step);
const allCast=['pixel','nexus','atlas','aureus'];
const castArg=process.argv.find(a=>a.startsWith('--cast='))?.slice(7);
const cast=castArg?castArg.split(','):allCast;
assert.ok(cast.length&&cast.every(c=>allCast.includes(c)),'Unknown cast filter');
const actionArg=process.argv.find(a=>a.startsWith('--action='))?.slice(9);
const selected=actionArg===undefined?null:new Set(actionArg.split(','));
const strictDepth=process.argv.includes('--strict-depth');
const includes=a=>!selected||selected.has(a);
const rooms={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'};
const expected={dispatch:[1,1,1,1,0],local:[1,1,0,0,0],review:[1,0,0,0,1],split:[1,1,1,1,1]};
const outcomes=quick&&!selected?['split','local','review']:Object.keys(expected);
const extras={thumbs:2800,hat:8200,popper:3400,blower:3800,fireworks:4800,'desk-pop':4000,passer:7600,coffee:23000,birthday:42000,'desk-top':11200,'desk-keepsake':11200,'wrist-check':3400,cleaner:14000,'delivery-cart':14500};
const allActions=[...Object.keys(expected).map(o=>'work-'+o),'idle',...Object.keys(extras).map(k=>'decor-'+k)];
assert.ok(!selected||(selected.size>0&&[...selected].every(a=>allActions.includes(a))),'Unknown action filter');
const expectedCases=cast.length*(selected?selected.size:outcomes.length+1+Object.keys(extras).length);
let completed=false,failure=null;
const commit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const sha=b=>createHash('sha256').update(b).digest('hex');
await mkdir(out,{recursive:true});const h=await setup(),cases=[],started=Date.now();
const advance=(p,ms)=>p.evaluate(ms=>window.__advance(ms),ms);
const click=(p,id)=>p.evaluate(id=>document.getElementById(id).click(),id);
const choose=(p,id,v)=>p.evaluate(([id,v])=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}));},[id,v]);
const check=(p,id,v)=>p.evaluate(([id,v])=>{const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));},[id,v]);
const read=p=>p.evaluate(()=>{
 const a=pixelPreview,m=a.getMotion(),s=a.getState(),svg=document.getElementById('workstation');
 const anchor=a.getAnchors(),pose=a.getSensory().renderedPose;
 const props={};for(const [k,v]of Object.entries(m.props))if(v.visible)props[k]=v;
 const links=[...svg.querySelectorAll('[data-link-extension]')].map(n=>({side:n.getAttribute('data-arm'),extension:Number(n.getAttribute('data-link-extension'))}));
 const owned=Object.fromEntries(Object.entries(m.held).map(([k,v])=>[k,{side:v.side,point:v.point,rotation:v.rotation}]));
 const contacts={};for(const [k,v]of Object.entries(owned)){const p=props[k],g=anchor[v.side+'Grip'];if(p&&g&&v.point){const a=p.rotation*Math.PI/180,scale=p.scale??1;contacts[k]=Math.hypot(p.x+scale*(v.point.x*Math.cos(a)-v.point.y*Math.sin(a))-g.x,p.y+scale*(v.point.x*Math.sin(a)+v.point.y*Math.cos(a))-g.y);}}
 return {phase:m.phase,busy:m.busy,time:a.getSensory().animationTime,pose,anchors:anchor,held:owned,props,links,contacts,desk:a.getDesk(),life:a.getLife(),facts:[s.received.length,s.completed.length,s.dispatched.length,s.delivered.length,s.reviews.length]};
});
async function open(character){
 const {page,context}=await h.pageFor('current',{controlled:true,seed:.69,viewport:{width:1536,height:1100}});
 if(character!=='pixel'){await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{polling:50,timeout:15000});}
 if(rooms[character]!=='bright'){await page.evaluate(c=>document.querySelector('.room-picker button[data-room="'+c+'"]').click(),rooms[character]);await page.waitForFunction(c=>pixelPreview.getMotion().room===c,rooms[character],{polling:50,timeout:15000});}
 for(const id of ['idle-motion','office-life','atmosphere-enabled','auto-rotate','reduced-motion'])await check(page,id,false);
 await advance(page,96);return {page,context};
}
async function beginWork(p,outcome){await click(p,'reset-preview');await advance(p,96);await choose(p,'outcome',outcome);await click(p,'play-cycle');}
const ownerKey=f=>JSON.stringify(Object.entries(f.held).map(([k,v])=>[k,v.side]));
const depthKey=f=>JSON.stringify(['left','right'].map(side=>f.pose?.[side+'ArmDepth']??'front'));
function plan(trace){
 const groups=[];for(let i=0;i<trace.length;i++){const t=trace[i];if(groups.at(-1)?.phase!==t.phase)groups.push({phase:t.phase,start:i,end:i});else groups.at(-1).end=i;}
 const captures=new Map();
 const add=(i,label)=>{if(i<0||i>=trace.length)return;const arr=captures.get(i)??[];arr.push(label);captures.set(i,arr);};
 for(const g of groups){for(const [fraction,label]of [[.12,'entry'],[.5,'middle'],[.88,'exit']])add(Math.round(g.start+(g.end-g.start)*fraction),label);}
 for(let i=1;i<trace.length;i++){
  if(ownerKey(trace[i])!==ownerKey(trace[i-1])){add(i-1,'before-grip-change');add(i,'after-grip-change');}
  if(depthKey(trace[i])!==depthKey(trace[i-1])){add(i-1,'before-depth-change');add(i,'after-depth-change');}
 }
 add(0,'start');add(trace.length-1,'settled');
 return [...captures].sort((a,b)=>a[0]-b[0]).map(([index,reasons])=>({index,reasons}));
}
async function shot(p,folder,index,meta,reasons){
 const file=String(index).padStart(4,'0')+'.jpg';
 const bytes=await p.locator('#workstation').screenshot({path:path.join(folder,file),type:'jpeg',quality:90});
 return {file,sha256:sha(bytes),reasons,...meta};
}
async function work(character,outcome){
 const folder=path.join(out,character,'work-'+outcome);await mkdir(folder,{recursive:true});
 let p=await open(character),trace=[];
 try{await beginWork(p.page,outcome);for(let i=0;i<sampleLimit;i++){await advance(p.page,step);const f=await read(p.page);trace.push(f);if(!f.busy)break;}}finally{await p.context.close();}
 assert.deepEqual(trace.at(-1).facts,expected[outcome],character+' '+outcome);assert.equal(trace.at(-1).busy,false);
 const targets=plan(trace),frames=[];let replayPhaseDifferences=0,replayOwnershipDifferences=0,replayDepthDifferences=0;
 p=await open(character);
 try{await beginWork(p.page,outcome);const scheduled=new Map(targets.map(t=>[t.index,t.reasons]));let previous=null;
  for(let index=0;index<sampleLimit;index++){
   await advance(p.page,step);const f=await read(p.page),reasons=[...(scheduled.get(index)??[])];
   if(trace[index]){if(trace[index].phase!==f.phase){replayPhaseDifferences++;if(scheduled.has(index))reasons.push('planned-phase-differs');}if(ownerKey(trace[index])!==ownerKey(f)){replayOwnershipDifferences++;if(scheduled.has(index))reasons.push('planned-ownership-differs');}if(depthKey(trace[index])!==depthKey(f)){replayDepthDifferences++;if(scheduled.has(index))reasons.push('planned-depth-differs');}}
   if(!previous||f.phase!==previous.phase)reasons.push('actual-phase-entry');
   if(previous&&ownerKey(f)!==ownerKey(previous))reasons.push('actual-grip-change');
   if(previous&&depthKey(f)!==depthKey(previous))reasons.push('actual-depth-change');
   if(!f.busy)reasons.push('actual-settled');
   if(reasons.length)frames.push(await shot(p.page,folder,index,f,reasons));
   previous=f;if(!f.busy){assert.deepEqual(f.facts,expected[outcome]);break;}
  }
  assert.equal(frames.at(-1).busy,false);
  const covered=new Set(frames.map(f=>f.phase));
  for(const f of trace)assert.ok(covered.has(f.phase),'missing phase: '+f.phase);
 }finally{await p.context.close();}
 const info={character,room:rooms[character],action:'work-'+outcome,traceSamples:trace.length,stepMs:step,replayPhaseDifferences,replayOwnershipDifferences,replayDepthDifferences,depthEvidenceQualified:replayDepthDifferences===0,frames,finalFacts:trace.at(-1).facts};
 await writeFile(path.join(folder,'receipt.json'),JSON.stringify(info,null,2));cases.push({character,action:info.action,frames:frames.length,traceSamples:trace.length});console.log(character,info.action,frames.length,'frames');
 if(strictDepth)assert.equal(replayDepthDifferences,0,character+' '+outcome+' depth census/replay diverged; do not treat planned boundaries as adjacent evidence');
}
async function decoration(character,kind,duration){
 const folder=path.join(out,character,'decor-'+kind);await mkdir(folder,{recursive:true});
 const {page,context}=await open(character),frames=[];
 try{
  await check(page,'office-life',true);await choose(page,'life-kind',kind);await click(page,'preview-life');await advance(page,96);
  const initial=await read(page);assert.ok(initial.desk?.kind===kind||initial.life.foreground===kind||initial.life.background===kind,character+' '+kind+' not admitted');
  const fractions=quick?[.12,.36,.58,.82,1.06]:[.06,.18,.32,.46,.60,.74,.88,1.06];let elapsed=0;
  for(let i=0;i<fractions.length;i++){const t=Math.round(duration*fractions[i]/32)*32;await advance(page,t-elapsed);elapsed=t;frames.push(await shot(page,folder,i,await read(page),['elapsed-'+t]));}
  assert.deepEqual(frames.at(-1).facts,initial.facts);
 }finally{await context.close();}
 await writeFile(path.join(folder,'receipt.json'),JSON.stringify({character,room:rooms[character],action:'decor-'+kind,frames},null,2));cases.push({character,action:'decor-'+kind,frames:frames.length});console.log(character,'decor-'+kind,frames.length,'frames');
}
async function idle(character){
 const folder=path.join(out,character,'idle');await mkdir(folder,{recursive:true});
 const {page,context}=await open(character),frames=[];
 try{
  await check(page,'reduced-motion',true);await beginWork(page,'local');for(let i=0;i<40;i++){await advance(page,1000);if(await page.evaluate(()=>pixelPreview.getIdle().eligible))break;}
  assert.equal(await page.evaluate(()=>pixelPreview.getIdle().eligible),true);
  await check(page,'reduced-motion',false);await check(page,'idle-motion',true);
  const times=[0,4,6,9,12,16,20,26,32,34,36,38,40,45,55,65,70,78,85,90,98,105,110,120,135,145];let last=0;
  for(let i=0;i<times.length;i++){await advance(page,(times[i]-last)*1000);last=times[i];frames.push(await shot(page,folder,i,await read(page),['idle-'+last+'s']));}
 }finally{await context.close();}
 await writeFile(path.join(folder,'receipt.json'),JSON.stringify({character,room:rooms[character],action:'idle',frames},null,2));cases.push({character,action:'idle',frames:frames.length});console.log(character,'idle',frames.length,'frames');
}
try{
 for(const character of cast){
  for(const outcome of outcomes)if(includes('work-'+outcome))await work(character,outcome);
  if(includes('idle'))await idle(character);
  for(const [kind,duration]of Object.entries(extras))if(includes('decor-'+kind))await decoration(character,kind,duration);
 }
 assert.deepEqual(h.errors,[]);assert.equal(cases.length,expectedCases);completed=true;
}catch(error){failure=error.message;throw error;}finally{
 try {
 await writeFile(path.join(out,'audit.json'),JSON.stringify({completed,failure,strictDepth,expectedCases,commit,method:step+'ms phase census then same-cadence controlled-clock replay with actual phase/grip/depth change captures; real Chromium screenshots; original scene; no live source',browser:h.browser.version(),quick,cast,selectedActions:selected?[...selected]:null,elapsedMs:Date.now()-started,cases,sources:h.sources,errors:h.errors,reviewStatus:'UNREVIEWED'},null,2));
 } finally {await h.close();}
}
