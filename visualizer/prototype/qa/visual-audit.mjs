// Repeatable screenshot evidence, not an automated claim of visual correctness.
// Runs the assembled app, using its public controls and a deterministic presentation clock.
import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import path from 'node:path';
import assert from 'node:assert/strict';
const comprehensive=process.argv.some(a=>a==='--full'||a==='--inventory-only'||a==='--motion'||a==='--motion-only'||a.startsWith('--event=')||a.startsWith('--category=')||a.startsWith('--modules='));
if(comprehensive){await (await import('./animation-audit/run.mjs')).runAudit(process.argv.slice(2));}else{
const out=process.argv[2];if(!out)throw Error('Usage: node qa/visual-audit.mjs OUTPUT [--quick] [--step=32|64|96] [--strict-depth] [--recurring] [--cast=pixel,nexus,atlas,aureus] [--action=work-split,...]');
const quick=process.argv.includes('--quick');
const recurring=process.argv.includes('--recurring');
const recurringActions=['decor-duck-squeak','decor-cart-double-take'];
const step=Number(process.argv.find(a=>a.startsWith('--step='))?.slice(7)??(recurring?32:96));
assert.ok([32,64,96].includes(step),'Capture step must be 32, 64 or 96 ms');
const sampleLimit=Math.ceil(180000/step);
const allCast=['pixel','nexus','atlas','aureus'];
const castArg=process.argv.find(a=>a.startsWith('--cast='))?.slice(7);
const cast=castArg?castArg.split(','):allCast;
assert.ok(cast.length&&cast.every(c=>allCast.includes(c)),'Unknown cast filter');
const actionArg=process.argv.find(a=>a.startsWith('--action='))?.slice(9);
const selected=actionArg===undefined?(recurring?new Set(recurringActions):null):new Set(actionArg.split(','));
const strictDepth=process.argv.includes('--strict-depth');
const includes=a=>!selected||selected.has(a);
const rooms={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'};
const expected={dispatch:[1,1,1,1,0],local:[1,1,0,0,0],review:[1,0,0,0,1],split:[1,1,1,1,1]};
const outcomes=quick&&!selected?['split','local','review']:Object.keys(expected);
const extras={thumbs:2800,hat:8200,popper:3400,blower:3800,fireworks:4800,'desk-pop':4000,passer:7600,coffee:23000,birthday:42000,'desk-top':11200,'desk-keepsake':11200,'wrist-check':3400,cleaner:14000,'delivery-cart':14500,'duck-squeak':11200,'cart-double-take':17000};
const allActions=[...Object.keys(expected).map(o=>'work-'+o),'idle',...Object.keys(extras).map(k=>'decor-'+k)];
assert.ok(!selected||(selected.size>0&&[...selected].every(a=>allActions.includes(a))),'Unknown action filter');
assert.ok(!recurring||[...selected].every(a=>recurringActions.includes(a)),'Recurring captures support the duck and cart stories');
const expectedCases=cast.length*(selected?selected.size:outcomes.length+1+Object.keys(extras).length);
let completed=false,failure=null;
const commit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const sha=b=>createHash('sha256').update(b).digest('hex');
await mkdir(out,{recursive:true});const h=await setup(),cases=[],started=Date.now();
const advance=(p,ms)=>p.evaluate(ms=>window.__advance(ms),ms);
const click=(p,id)=>p.evaluate(id=>document.getElementById(id).click(),id);
const choose=(p,id,v)=>p.evaluate(([id,v])=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}));},[id,v]);
const check=(p,id,v)=>p.evaluate(([id,v])=>{const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));},[id,v]);
const read=(p,kind)=>p.evaluate(kind=>{
 const a=pixelPreview,m=a.getMotion(),s=a.getState(),svg=document.getElementById('workstation');
 const anchor=a.getAnchors(),pose=a.getSensory().renderedPose;
 const props={};for(const [k,v]of Object.entries(m.props))if(v.visible)props[k]=v;
 const links=[...svg.querySelectorAll('[data-link-extension]')].map(n=>({side:n.getAttribute('data-arm'),extension:Number(n.getAttribute('data-link-extension'))}));
 const owned=Object.fromEntries(Object.entries(m.held).map(([k,v])=>[k,{side:v.side,point:v.point,rotation:v.rotation}]));
 const contacts={};for(const [k,v]of Object.entries(owned)){const p=props[k],g=anchor[v.side+'Grip'];if(p&&g&&v.point){const a=p.rotation*Math.PI/180,scale=p.scale??1;contacts[k]=Math.hypot(p.x+scale*(v.point.x*Math.cos(a)-v.point.y*Math.sin(a))-g.x,p.y+scale*(v.point.x*Math.sin(a)+v.point.y*Math.cos(a))-g.y);}}
 const desk=a.getDesk(),life=a.getLife();
 const frame={phase:m.phase,busy:m.busy,time:a.getSensory().animationTime,pose,anchors:anchor,held:owned,props,links,contacts,desk,life,facts:[s.received.length,s.completed.length,s.dispatched.length,s.delivered.length,s.reviews.length]};
 if(!kind)return frame;
 const celebration=svg.querySelector('[data-celebration="'+kind+'"]');
 const vehicle=kind==='cart-double-take'
  ?svg.querySelector('[data-office-story="'+kind+'"]'):svg.querySelector('[data-office-vehicle="'+kind+'"]');
 const visible=node=>Boolean(node&&node.getAttribute('display')!=='none');
 const drawn=visible(celebration);
 const flash=Number(celebration?.querySelector('[data-pop-puff]')?.getAttribute('opacity'))>0;
 const fallout=svg.querySelector('[data-ceiling-impact]');
 const falling=selector=>[...(fallout?.querySelectorAll(selector)??[])].some(node=>Number(node.getAttribute('opacity'))>0);
 const task=life.backgroundTask?.kind===kind?life.backgroundTask:null;
 const owner=(desk?.kind===kind?desk.owner:null)??(drawn?celebration.getAttribute('data-hand-owned'):null);
 const active=desk?.kind===kind||life.foreground===kind||life.background===kind;
 const phase=(desk?.kind===kind?desk.stage:null)??task?.phase??vehicle?.getAttribute('data-vehicle-phase')
  ??(kind==='desk-pop'&&active?(flash?'flash':falling('[data-ceiling-dust]')?'drifting dust':falling('[data-ceiling-chip]')?'falling fragments':life.deskPops?'after shot':'before shot'):null)
  ??(owner==='head'?'on crown':drawn?'prop visible':active?kind:'At rest');
 frame.phase=phase;
 const vehicleTransform=vehicle?.transform.baseVal;
 const vehiclePosition=vehicleTransform?.numberOfItems?vehicleTransform.getItem(0).matrix:null;
 frame.decoration={active,owner,depth:desk?.kind===kind?desk.depth:null,variant:(desk?.kind===kind?desk.variant:task?.variant)??null,
  payoff:Boolean(desk?.kind===kind?desk.payoff:task?.payoff),visible:(desk?.kind===kind?desk.visible:task?.visible)??(celebration?drawn:null),
  position:desk?.kind===kind?desk.position:vehiclePosition?{x:vehiclePosition.e,y:vehiclePosition.f}:null,
  cues:a.trace().filter(e=>e.kind==='cue').map(e=>e.name)};
 return frame;
},kind);
async function open(character,seed=.69){
 const {page,context}=await h.pageFor('current',{controlled:true,seed,viewport:{width:1536,height:1100}});
 if(character!=='pixel'){await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{polling:50,timeout:15000});}
 if(rooms[character]!=='bright'){await page.evaluate(c=>document.querySelector('.room-picker button[data-room="'+c+'"]').click(),rooms[character]);await page.waitForFunction(c=>pixelPreview.getMotion().room===c,rooms[character],{polling:50,timeout:15000});}
 for(const id of ['idle-motion','office-life','atmosphere-enabled','auto-rotate','reduced-motion'])await check(page,id,false);
 await advance(page,96);return {page,context};
}
async function beginWork(p,outcome){await click(p,'reset-preview');await advance(p,96);await choose(p,'outcome',outcome);await click(p,'play-cycle');}
const ownerKey=f=>JSON.stringify([Object.entries(f.held).map(([k,v])=>[k,v.side]),f.decoration?.owner??null]);
const depthKey=f=>JSON.stringify([f.pose?.leftArmDepth??'front',f.pose?.rightArmDepth??'front',f.decoration?.depth??null]);
const decorKey=f=>JSON.stringify([f.decoration?.payoff,f.decoration?.visible,f.decoration?.cues]);
function plan(trace){
 const groups=[];for(let i=0;i<trace.length;i++){const t=trace[i];if(groups.at(-1)?.phase!==t.phase)groups.push({phase:t.phase,start:i,end:i});else groups.at(-1).end=i;}
 const captures=new Map();
 const add=(i,label)=>{if(i<0||i>=trace.length)return;const arr=captures.get(i)??[];arr.push(label);captures.set(i,arr);};
 for(const g of groups){for(const [fraction,label]of [[.12,'entry'],[.5,'middle'],[.88,'exit']])add(Math.round(g.start+(g.end-g.start)*fraction),label);}
 for(let i=1;i<trace.length;i++){
  if(trace[i].phase!==trace[i-1].phase){add(i-1,'before-phase-change');add(i,'after-phase-change');}
  if(ownerKey(trace[i])!==ownerKey(trace[i-1])){add(i-1,'before-grip-change');add(i,'after-grip-change');}
  if(depthKey(trace[i])!==depthKey(trace[i-1])){add(i-1,'before-depth-change');add(i,'after-depth-change');}
  if(decorKey(trace[i])!==decorKey(trace[i-1])){add(i-1,'before-effect-change');add(i,'after-effect-change');}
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
const naturalState=(p,kind)=>p.evaluate(kind=>{
 const a=pixelPreview,desk=a.getDesk(),life=a.getLife(),task=desk?.kind===kind?desk:life.backgroundTask;
 return {time:a.getSensory().animationTime,nextAt:a.getEntertainment().nextAt,task:task?.kind===kind?task:null,
  count:a.getDiscoveries().entries[kind]?.count??0};
},kind);
async function seekNatural(page,kind,{before}={}){
 let state=await naturalState(page,kind),previous=null;
 const limit=state.time+1200000;
 while(state.time<limit){
  if(state.time===before)return {state,previous};
  if(state.task){assert.equal(state.task.preview,false);return {state,previous};}
  // Fast-forward empty time, keeping the final steps before admission
  // at the same cadence used to capture the live choreography.
  const room=Math.floor(((state.nextAt??state.time)-state.time-3*step)/step)*step;
  const stride=Math.min(8192,Math.max(step,room),before===undefined?Infinity:before-state.time);
  assert.ok(stride>0,kind+' missed the sampled pre-admission frame');
  previous=stride===step?await read(page,kind):null;
  await advance(page,stride);
  state=await naturalState(page,kind);
 }
 throw Error(kind+' did not recur within the simulated wait');
}
async function decoration(character,kind,duration){
 const action='decor-'+kind+(recurring?'-v1':'');
 const folder=path.join(out,character,action);await mkdir(folder,{recursive:true});
 const trace=[],frames=[];
 let secondStart=null,encounters=null;
 async function sample(visit,replay=false){
  const seed=recurring?(kind==='duck-squeak'?.925:.999):.69;
  const {page,context}=await open(character,seed);
  try{
   await check(page,'office-life',true);
   let rest;
   if(recurring){
    const first=(await seekNatural(page,kind)).state;
    assert.equal(first.task.variant,0);assert.equal(first.count,0);
    await advance(page,duration+64);
    const completedFirst=await naturalState(page,kind);
    assert.equal(completedFirst.count,1,kind+' first natural payoff was not recorded');
    assert.equal(completedFirst.task,null);
    if(replay){
     const ready=(await seekNatural(page,kind,{before:secondStart-step})).state;
     assert.equal(ready.time,secondStart-step);assert.equal(ready.task,null);
     rest=await read(page,kind);
    }else{
     const {state:second,previous}=await seekNatural(page,kind);
     assert.equal(second.task.variant,1);assert.equal(second.count,1);
     assert.ok(previous&&previous.time===second.time-step,kind+' missing adjacent pre-admission sample');
     assert.notEqual(second.task.id,first.task.id);
     secondStart=second.time;rest=previous;
     encounters={first:{id:first.task.id,start:first.time,variant:0},second:{id:second.task.id,start:secondStart,variant:1}};
    }
   }else{
    await choose(page,'life-kind',kind);rest=await read(page,kind);
   }
   const cueCount=rest.decoration.cues.length;
   rest.decoration.cues=[];
   await visit(page,0,rest,null);
   if(!recurring)await click(page,'preview-life');
   let admitted=false,previous=rest;
   for(let index=1;index<=Math.ceil((duration+2400)/step);index++){
    if(!recurring||replay||index>1)await advance(page,step);
    const frame=await read(page,kind);admitted||=frame.decoration.active;
    frame.decoration.cues=frame.decoration.cues.slice(cueCount);
    if(recurring&&index===1){
     assert.equal(frame.time,secondStart);assert.equal(frame.decoration.variant,1);
    }
    await visit(page,index,frame,previous);
    assert.deepEqual(frame.facts,rest.facts,character+' '+kind+' changed work facts');
    if(admitted&&!frame.decoration.active){
     if(recurring)assert.equal((await naturalState(page,kind)).count,2,kind+' second natural payoff was not recorded');
     return;
    }
    previous=frame;
   }
   throw Error(character+' '+kind+(admitted?' did not settle':' not admitted'));
  }finally{await context.close();}
 }
 await sample((_page,_index,frame)=>trace.push(frame));
 const key=f=>JSON.stringify([f.phase,ownerKey(f),depthKey(f),decorKey(f)]);
 const scheduled=new Map(plan(trace).map(t=>[t.index,t.reasons]));
 // Keep timed review points for legacy gestures whose native phase data is sparse.
 const fractions=quick?[.12,.36,.58,.82]:[.06,.18,.32,.46,.60,.74,.88];
 for(const fraction of fractions){
  const index=Math.min(trace.length-1,Math.round(duration*fraction/step));
  scheduled.set(index,[...(scheduled.get(index)??[]),'visual sampling point']);
 }
 const differences=[];
 let replaySamples=0;
 await sample(async(page,index,frame,previous)=>{
  replaySamples++;
  const reasons=[...(scheduled.get(index)??[])];
  if(!trace[index]||key(frame)!==key(trace[index])){differences.push(index);if(reasons.length)reasons.push('census differs');}
  if(previous&&frame.phase!==previous.phase)reasons.push('actual-phase-entry');
  if(previous&&ownerKey(frame)!==ownerKey(previous))reasons.push('actual-grip-change');
  if(previous&&depthKey(frame)!==depthKey(previous))reasons.push('actual-depth-change');
  if(previous&&decorKey(frame)!==decorKey(previous))reasons.push('actual-effect-change');
  if(previous?.decoration.active&&!frame.decoration.active)reasons.push('actual-settled');
  if(reasons.length)frames.push(await shot(page,folder,index,frame,reasons));
 },true);
 const boundaryEvidenceQualified=differences.length===0&&replaySamples===trace.length;
 const info={character,room:rooms[character],action,stepMs:step,traceSamples:trace.length,replaySamples,
  admission:recurring?'natural recurrence':'manual preview',encounters,
  replayDifferences:differences,boundaryEvidenceQualified,frames};
 await writeFile(path.join(folder,'receipt.json'),JSON.stringify(info,null,2));
 if(strictDepth||kind==='duck-squeak'||kind==='cart-double-take'){
  assert.ok(boundaryEvidenceQualified,character+' '+kind+' census/replay diverged; do not treat planned boundaries as adjacent evidence');
 }
 cases.push({character,action:info.action,frames:frames.length,traceSamples:trace.length});
 console.log(character,info.action,frames.length,'frames');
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
 await writeFile(path.join(out,'audit.json'),JSON.stringify({completed,failure,strictDepth,recurring,expectedCases,commit,method:step+'ms phase census then same-cadence controlled-clock replay with actual phase/grip/depth change captures; real Chromium screenshots; original scene; no live source',browser:h.browser.version(),quick,cast,selectedActions:selected?[...selected]:null,elapsedMs:Date.now()-started,cases,sources:h.sources,errors:h.errors,reviewStatus:'UNREVIEWED'},null,2));
 } finally {await h.close();}
}

} // Preserve the original legacy command line and historical capture path.
