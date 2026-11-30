// Package H ordinary viewer. All source publications are local, explicitly tagged fixtures.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from './polish-a-review-browser.mjs';

const rooms={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'};
const quietSeeds={pixel:.17,nexus:.39,atlas:.61,aureus:.83};
const stage=page=>page.locator('#workstation');
const advance=(page,ms,step=32)=>page.evaluate(([ms,step])=>window.__advance(ms,step),[ms,step]);
const click=(page,id)=>page.evaluate(id=>document.getElementById(id).click(),id);
const choose=(page,id,value)=>page.evaluate(([id,value])=>{
  const input=document.getElementById(id);input.value=value;input.dispatchEvent(new Event('change',{bubbles:true}));
},[id,value]);
const check=(page,id,value)=>page.evaluate(([id,value])=>{
  const input=document.getElementById(id);input.checked=value;input.dispatchEvent(new Event('change',{bubbles:true}));
},[id,value]);
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');

async function read(page){
  return page.evaluate(()=>{
    const a=pixelPreview, motion=a.getMotion(), state=a.getState(), life=a.getLife(), atmosphere=a.getAtmosphere(), camera=a.getCamera();
    const svg=document.getElementById('workstation');
    const label=id=>document.getElementById(id).textContent;
    const action=document.getElementById('desk-object-action');
    return {
      motion:{...motion,props:Object.keys(motion.props).filter(key=>motion.props[key].visible)},
      time:a.getSensory().animationTime,behavior:a.getSensory().behavior,
      idle:a.getIdle(),desk:a.getDesk(),life,atmosphere,camera,receiving:a.getReceiving(),
      discoveries:a.getDiscoveries().entries,entertainment:a.getEntertainment(),
      observation:a.getObservation(),facts:['received','completed','dispatched','delivered','reviews'].map(key=>state[key].length),
      status:label('source-status'),activity:label('activity'),canInteract:!action.hidden,
      queue:{active:state.activeItem,pending:state.queued,phase:state.phase,canAdmit:!document.getElementById('demo-intake').disabled},
      vehicles:[...svg.querySelectorAll('[data-office-vehicle]')].map(node=>({
        kind:node.getAttribute('data-office-vehicle'),stage:node.getAttribute('data-vehicle-phase')
      })),
      atmosphereOn:svg.dataset.atmosphere??null,
      transient:Object.fromEntries(['data-desk-prop','data-office-vehicle','data-office-story-part','data-courier-actor'].map(key=>[key,svg.querySelectorAll('['+key+']').length]))
    };
  });
}
async function waitFor(page,predicate,{ms=9000,step=64,clock=32,label='transition'}={}){
  for(let at=0;at<ms;at+=step){
    const state=await read(page);
    if(predicate(state))return state;
    await advance(page,step,clock);
  }
  throw Error('Did not observe '+label+': '+JSON.stringify(await read(page)));
}
async function configure(page,character){
  if(character!=='pixel'){
    await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);
    await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{polling:40});
  }
  const room=rooms[character];
  if(room!=='bright'){
    await page.evaluate(r=>document.querySelector('.room-picker [data-room="'+r+'"]').click(),room);
    await page.waitForFunction(r=>pixelPreview.getMotion().room===r,room,{polling:40});
  }
  for(const [id,value] of [['idle-motion',true],['auto-rotate',false],['office-life',true],['atmosphere-enabled',true],['reduced-motion',false]])
    await check(page,id,value);
  await choose(page,'atmosphere-time','auto');await choose(page,'atmosphere-weather','auto');
}
async function shot(page,out,id,state,{wholePage=false}={}){
  const file=id+'.jpg';
  const target=wholePage?page:stage(page);
  const bytes=await target.screenshot({path:path.join(out,file),type:'jpeg',quality:89});
  return {file,digest:sha(bytes),state:state??await read(page)};
}

async function nativeSession(host,out){
  const videoDir=path.join(out,'video');await mkdir(videoDir,{recursive:true});
  const {context,page}=await host.pageFor('current',{controlled:false,viewport:{width:1366,height:945},
    recordVideo:{dir:videoDir,size:{width:1366,height:945}},seed:.69,idle:true});
  const video=page.video(), landmarks=[];
  let elapsed=0;
  const start=Date.now();
  async function at(ms,label,action){
    await page.waitForTimeout(Math.max(0,ms-(Date.now()-start)));
    if(action)await action();
    elapsed=Date.now()-start;
    landmarks.push({label,wallMs:elapsed,...await shot(page,out,'native-'+landmarks.length)});
  }
  try{
    await at(0,'ordinary viewer boot',()=>configure(page,'pixel'));
    await at(12000,'manual interactive top',async()=>{await choose(page,'life-kind','desk-top');await click(page,'preview-life');});
    await at(19000,'work interrupts prop',async()=>{await choose(page,'outcome','local');await click(page,'play-cycle');});
    await at(43000,'pause during work',()=>click(page,'pause-cycle'));
    await at(46000,'resume work',()=>click(page,'pause-cycle'));
    await at(65000,'settled local result');
    await at(75000,'switch from auto atmosphere to off',()=>check(page,'atmosphere-enabled',false));
    await at(85000,'settled viewer with atmosphere off');
    await at(90000,'end of uninterrupted real-time recording');
  }finally{
    await context.close();
  }
  const file=path.relative(out,await video.path());
  return {elapsedMs:elapsed,recording:{file,digest:sha(await readFile(path.join(out,file)))},landmarks};
}


async function quietRehearsal(host,out,character){
  const seed=quietSeeds[character];
  const {context,page}=await host.pageFor('current',{controlled:true,seed,randomSequence:true,idle:true});
  try{
    await configure(page,character);
    await choose(page,'outcome','local');await click(page,'play-cycle');
    const initial=await waitFor(page,s=>!s.motion.busy&&s.idle.eligible,
      {ms:60000,step:128,label:'settled explicit idle after an ordinary local task'});
    const captures=[await shot(page,out,character+'-quiet-start',initial)];
    const scenes=[], hit=new Set(), idleKinds=new Set();
    for(let at=0;at<1200000;at+=2200){
      await advance(page,2200,50);
      const state=await read(page);
      const kind=state.motion.phase.startsWith('Idle')?state.motion.phase:null;
      if(kind&&!idleKinds.has(kind)){
        idleKinds.add(kind);
        captures.push(await shot(page,out,character+'-idle-'+idleKinds.size,state));
      }
      const events=[
        state.desk&&['inspect','play'].includes(state.desk.stage)?['desk',state.desk.kind,state.desk.id]:null,
        state.life.background&&state.life.occurrence?.progress>.12?['office',state.life.background,state.life.occurrence.id]:null,
        state.life.foreground&&state.life.occurrence?['foreground',state.life.foreground,state.life.occurrence.id]:null,
        state.atmosphere?.event?.progress>.16?['window',state.atmosphere.event.id,state.atmosphere.event.serial]:null
      ].filter(Boolean);
      for(const [channel,kind,id] of events){
        const key=channel+'|'+kind+'|'+(id??'unspecified');
        if(hit.has(key))continue;
        hit.add(key);scenes.push({channel,kind,id,time:state.time});
        if(scenes.length<=14)captures.push(await shot(page,out,character+'-quiet-'+scenes.length,state));
      }
    }
    const final=await read(page);
    assert.ok(final.time-initial.time>=1200000);
    assert.deepEqual(final.facts,initial.facts);
    assert.equal(final.motion.character,character);assert.equal(final.observation,null);
    assert.ok(idleKinds.size>=2,'expected ordinary idle variation');
    await check(page,'atmosphere-enabled',false);await advance(page,256);
    const off=await read(page);
    assert.equal(off.atmosphereOn,null);
    captures.push(await shot(page,out,character+'-atmosphere-off',off));
    return {character,room:rooms[character],seed,randomSequence:true,durationMs:final.time-initial.time,
      idleKinds:[...idleKinds],scenes,captures,
      discoveryCounts:Object.fromEntries(Object.entries(final.discoveries).map(([id,entry])=>[id,entry.count])),directorSelections:final.entertainment.serial};
  }finally{await context.close();}
}

async function workAndProps(host,out){
  const {context,page}=await host.pageFor('current',{controlled:true,seed:.69,idle:true});
  const captures=[];
  try{
    await configure(page,'pixel');
    await check(page,'atmosphere-enabled',false);
    await advance(page,22000,50);
    await choose(page,'life-kind','desk-top');await click(page,'preview-life');
    const playing=await waitFor(page,s=>s.canInteract,{ms:11000,label:'interactive top'});
    captures.push(await shot(page,out,'combined-top-before',playing));
    await click(page,'desk-object-action');await advance(page,320);
    const tapped=await read(page);
    assert.equal(tapped.desk?.kind,'desk-top');assert.equal(tapped.canInteract,false);
    assert.equal(await page.evaluate(()=>pixelPreview.trace().filter(e=>e.kind==='desk.interact').length),1);
    captures.push(await shot(page,out,'combined-top-tap',tapped));
    await choose(page,'outcome','local');await check(page,'auto-rotate',true);await click(page,'play-cycle');
    const immediate=await read(page);
    assert.equal(immediate.motion.busy,true);
    assert.equal(immediate.canInteract,false);
    captures.push(await shot(page,out,'combined-work-admitted',immediate));
    const closeup=await waitFor(page,s=>s.motion.busy&&s.camera.phase==='hold',
      {ms:41000,step:96,label:'ordinary receiving or work closeup'});
    assert.match(closeup.camera.shot,/^(receiving|pen-work)/);
    captures.push(await shot(page,out,'combined-work-closeup',closeup));
    await click(page,'pause-cycle');
    const paused=await read(page);
    assert.equal(paused.motion.paused,true);assert.equal(paused.camera.phase,'wide');
    captures.push(await shot(page,out,'combined-camera-interrupted',paused));
    await advance(page,256);await click(page,'pause-cycle');
    const writing=await waitFor(page,s=>s.motion.phase.startsWith('Writing'),
      {ms:41000,step:96,label:'ordinary landed nib'});
    assert.equal(writing.desk,null);assert.equal(writing.transient['data-desk-prop'],0);
    captures.push(await shot(page,out,'combined-writing-after-resume',writing));
    const final=await waitFor(page,s=>!s.motion.busy&&s.motion.character!=='pixel',
      {ms:65000,step:96,label:'settled cycle and cast rotation'});
    assert.deepEqual(final.facts,[1,1,0,0,0]);assert.deepEqual(final.motion.held,{});
    captures.push(await shot(page,out,'combined-rotated-after-release',final));
    return captures;
  }finally{await context.close();}
}


async function keepsakeInteraction(host,out){
  const {context,page}=await host.pageFor('current',{controlled:true,seed:.69,idle:true});
  try{
    await configure(page,'nexus');
    await choose(page,'life-kind','desk-keepsake');await click(page,'preview-life');
    const inspect=await waitFor(page,s=>s.canInteract&&s.desk?.owner==='hand',
      {ms:10000,label:'accessible keepsake inspection'});
    assert.equal(inspect.desk.stage,'inspect');
    const before=await shot(page,out,'combined-keepsake-before',inspect);
    await click(page,'desk-object-action');await advance(page,320);
    const reaction=await read(page);
    assert.equal(reaction.desk?.id,inspect.desk.id);
    assert.equal(reaction.desk.owner,'hand');
    assert.equal(reaction.canInteract,false);
    assert.equal(await page.evaluate(()=>pixelPreview.trace().filter(e=>e.kind==='desk.interact').length),1);
    const tapped=await shot(page,out,'combined-keepsake-tap',reaction);
    const settled=await waitFor(page,s=>s.desk===null,{ms:14000,step:96,label:'keepsake returned to storage'});
    assert.equal(settled.transient['data-desk-prop'],0);
    assert.deepEqual(settled.facts,inspect.facts);
    return [before,tapped,await shot(page,out,'combined-keepsake-stowed',settled)];
  }finally{await context.close();}
}

async function vehicleRetirement(host,out){
  const {context,page}=await host.pageFor('current',{controlled:true,seed:.61,idle:true});
  try{
    await configure(page,'atlas');
    await choose(page,'life-kind','delivery-cart');await click(page,'preview-life');
    await advance(page,7100);
    const active=await read(page);
    assert.equal(active.life.background,'delivery-cart');
    assert.equal(active.vehicles[0]?.kind,'delivery-cart');
    const before=await shot(page,out,'combined-vehicle-before',active);
    await choose(page,'outcome','local');await click(page,'play-cycle');
    const leaving=await read(page);
    assert.equal(leaving.motion.busy,true);
    assert.equal(leaving.life.background,null);
    assert.equal(leaving.life.retiring,true);
    assert.equal(leaving.vehicles[0]?.stage,'interrupted-egress');
    await advance(page,320);
    const moving=await read(page);
    assert.equal(moving.vehicles[0]?.stage,'interrupted-egress');
    const egress=await shot(page,out,'combined-vehicle-egress',moving);
    await advance(page,2200);
    const cleared=await read(page);
    assert.equal(cleared.life.retiring,false);
    assert.deepEqual(cleared.vehicles,[]);
    assert.equal(cleared.motion.busy,true);
    assert.equal(cleared.observation,null);
    return [before,egress,await shot(page,out,'combined-vehicle-cleared',cleared)];
  }finally{await context.close();}
}

async function writingPace(host,out){
  const {context,page}=await host.pageFor('current',{controlled:true,seed:.69,idle:true});
  const captures=[];
  try{
    await configure(page,'pixel');
    await choose(page,'outcome','local');await check(page,'long-work',true);await click(page,'play-cycle');
    const writing=s=>s.motion.phase.startsWith('Writing');
    // At 32 ms, both the ordinary and loaded 125 ms nib strokes occupy four
    // rendered ticks. Use a 16 ms clock to distinguish their real pacing.
    const seek=(predicate,options)=>waitFor(page,predicate,{step:96,clock:16,...options});
    const baseline=await seek(writing,{ms:35000,label:'baseline long-work writing'});
    assert.deepEqual(baseline.queue.pending,[]);
    captures.push(await shot(page,out,'combined-workload-baseline',baseline));
    for(const count of [1,2]){
      await seek(s=>s.queue.canAdmit,{ms:12000,label:'ordinary overlap admission '+count});
      await click(page,'demo-intake');
      const pending=await seek(s=>s.queue.pending.length===count,
        {ms:12000,label:'accepted queued receipt '+count});
      assert.equal(pending.queue.active,baseline.queue.active);
      assert.ok(pending.motion.props.includes('paper'));
      captures.push(await shot(page,out,'combined-workload-pending-'+count,pending));
    }
    const accelerated=await seek(s=>writing(s)&&s.idle.pressure>.25,
      {ms:20000,label:'writing with two queued assignments'});
    assert.equal(accelerated.queue.pending.length,2);
    assert.equal(accelerated.queue.active,baseline.queue.active);
    captures.push(await shot(page,out,'combined-workload-accelerated',accelerated));
    const final=await seek(s=>!s.motion.busy,{ms:65000,label:'settled long-work result'});
    assert.deepEqual(final.facts,[3,1,0,0,0]);
    assert.deepEqual(final.queue.pending,accelerated.queue.pending);
    assert.ok(final.idle.pressure<accelerated.idle.pressure);
    captures.push(await shot(page,out,'combined-workload-settled',final));
    const writingPhases=await page.evaluate(()=>{
      const phases=pixelPreview.trace().filter(row=>row.kind==='phase');
      return phases.flatMap((row,i)=>row.phase.startsWith('Writing')&&phases[i+1]
        ?[{start:row.animationMs,durationMs:phases[i+1].animationMs-row.animationMs}]:[]);
    });
    const first=writingPhases[0],loaded=writingPhases.filter(row=>row.start>accelerated.time);
    assert.ok(first&&loaded.length&&loaded.some(row=>row.durationMs<first.durationMs),
      'Two pending assignments accelerate a later painted writing pass: '+JSON.stringify({writingPhases,pressureAt:accelerated.time}));
    return {captures,writingPhases,scope:'Two real queued demonstration receipts. The current work settles and retains pending items for a later work-start event.'};
  }finally{await context.close();}
}

async function fixtureSequence(host,out){
  const {context,page}=await host.pageFor('current',{controlled:true,seed:.76});
  const scope={source:'polish-h-fixture',run:'session',worker:'fixture-worker',queue:'fixture-reviews'};
  const producer='polish-h-qa',captures=[];
  const facts={received:[],completed:[],dispatched:[],delivered:[],reviews:[],workerQueue:{queueId:'fixture-pending',pending:[]},
    activity:{phase:'idle'},director:false,continuity:false};
  let packet={kind:'snapshot',seq:1,facts};
  let unavailable=false,stamp=null;
  const publish=(kind,body)=>{
    packet={kind,seq:packet.seq+1,...body};
    stamp=null;
    return packet.seq;
  };
  const observe=(seq,phase)=>page.waitForFunction(({seq,phase})=>{
    const observation=pixelPreview.getObservation();
    return observation?.cursor>=seq&&observation.phase===phase&&observation.quality.activity==='current';
  },{seq,phase},{polling:40,timeout:9000});
  try{
    await page.route('**/observation-source.json',route=>route.fulfill({contentType:'application/json',
      json:{enabled:true,version:2,provenance:'fixture',endpoint:'/polish-h-observations.json',producer,scope}}));
    await page.route('**/polish-h-observations.json',route=>{
      if(unavailable)return route.abort('failed');
      stamp??=Date.now();
      return route.fulfill({contentType:'application/json',json:{profile:'agent-visualizer.observation-publication.v1',
        provenance:'fixture',producer,version:2,scope,recheckpoint:false,generatedAt:new Date(stamp).toISOString(),
        expiresAt:new Date(stamp+60000).toISOString(),packets:[packet]}});
    });
    await page.reload({waitUntil:'networkidle'});await observe(1,'idle');
    await configure(page,'nexus');await advance(page,256);
    const idle=await read(page);
    assert.match(idle.status,/Observation fixture.*Current/);assert.equal(idle.receiving.active,null);
    captures.push(await shot(page,out,'fixture-initial-idle',idle,{wholePage:true}));
    const received=publish('event',{type:'received',item:'fixture-paper',capture:{source:'mailpit',receivedAt:new Date().toISOString()}});
    await observe(received,'idle');
    const delivery=await waitFor(page,s=>s.receiving.active?.progress>.38,{ms:7000,label:'fixture email handling'});
    assert.equal(delivery.receiving.active.mode,'fixture');assert.equal(delivery.receiving.active.route,'email');
    captures.push(await shot(page,out,'fixture-receiving',delivery,{wholePage:true}));
    unavailable=true;
    await page.waitForFunction(()=>document.getElementById('source-status').textContent.includes('Last known'),null,{polling:40,timeout:9000});
    const stale=await read(page);
    assert.equal(stale.receiving.active,null);assert.deepEqual(stale.facts,[0,0,0,0,0]);
    captures.push(await shot(page,out,'fixture-interrupted-stale',stale,{wholePage:true}));
    const waiting=publish('snapshot',{facts:{...facts,received:['fixture-paper'],
      activity:{phase:'waiting.input',item:'fixture-paper'}}});
    unavailable=false;await observe(waiting,'waiting.input');await advance(page,45000,50);
    const wait=await read(page);
    assert.equal(wait.receiving.active,null);assert.equal(wait.observation.received,1);
    assert.match(wait.activity,/Waiting for input/);assert.equal(wait.desk,null);
    assert.equal(wait.idle.eligible,false);
    captures.push(await shot(page,out,'fixture-reconnected-waiting',wait,{wholePage:true}));
    const working=publish('event',{type:'activity',value:{phase:'working',item:'fixture-paper'}});
    await observe(working,'working');await advance(page,800);
    const work=await read(page);
    assert.equal(work.observation.activeItem,'fixture-paper');assert.equal(work.receiving.active,null);
    assert.deepEqual(work.facts,[0,0,0,0,0]);
    captures.push(await shot(page,out,'fixture-current-working',work,{wholePage:true}));
    const settled=publish('event',{type:'activity',value:{phase:'idle'}});
    await observe(settled,'idle');await advance(page,2800);
    const resumed=await read(page);
    assert.equal(resumed.idle.eligible,true);assert.equal(resumed.receiving.active,null);
    captures.push(await shot(page,out,'fixture-back-at-idle',resumed,{wholePage:true}));
    return {scope,captures,waitingGlance:'Producer-only by design. Fixture verifies the waiting status and quiet desk.'};
  }finally{await context.close();}
}

async function controlledSessions(host,out,receipt,{transitionsOnly,sourceOnly}){
  if(!sourceOnly){
    receipt.workAndProps=await workAndProps(host,out);
    receipt.keepsake=await keepsakeInteraction(host,out);
    receipt.vehicle=await vehicleRetirement(host,out);
    receipt.workload=await writingPace(host,out);
  }
  receipt.source=await fixtureSequence(host,out);
  if(!transitionsOnly&&!sourceOnly){
    for(const character of Object.keys(rooms))receipt.rendered.push(await quietRehearsal(host,out,character));
    assert.ok(receipt.rendered.some(row=>row.directorSelections>0),'expected some natural entertainment across representative rooms');
  }
}
function capturedCases(sessions){
  const cases=[];
  function add(id,captures){
    if(captures.length)cases.push({id,status:'captured',files:captures.map(capture=>capture.file)});
  }
  const work=sessions.workAndProps??[];
  const source=sessions.source?.captures??[];
  const select=(rows,...names)=>rows.filter(row=>names.some(name=>row.file===name+'.jpg'));
  add('combined.prop-interaction',[...select(work,'combined-top-before','combined-top-tap'),...(sessions.keepsake??[])]);
  add('combined.vehicle-retire',sessions.vehicle??[]);
  add('combined.workload-pace',sessions.workload?.captures??[]);
  const pace=cases.find(row=>row.id==='combined.workload-pace');
  if(pace)pace.scope=sessions.workload.scope;
  add('combined.work-interruption',select(work,'combined-top-tap','combined-work-admitted','combined-writing-after-resume'));
  add('combined.rotation',select(work,'combined-writing-after-resume','combined-rotated-after-release'));
  add('combined.camera-interruption',select(work,'combined-work-closeup','combined-camera-interrupted'));
  add('combined.source-interruption',select(source,'fixture-receiving','fixture-interrupted-stale','fixture-reconnected-waiting'));
  add('combined.source-waiting',select(source,'fixture-initial-idle','fixture-reconnected-waiting','fixture-current-working','fixture-back-at-idle'));
  add('worker.waiting',select(source,'fixture-reconnected-waiting'));
  const waiting=cases.find(row=>row.id==='worker.waiting');
  if(waiting)Object.assign(waiting,{status:'fixture-only',sourceHandlingStatus:'captured',
    producerGlanceQualified:false,scope:sessions.source.waitingGlance});
  add('combined.atmosphere-off',sessions.rendered.flatMap(row=>row.captures.filter(capture=>capture.file.endsWith('atmosphere-off.jpg'))));
  return cases;
}

export async function runSessionAudit(out,{native=false,nativeOnly=false,transitionsOnly=false,sourceOnly=false}={}){
  await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[],'Choose a new output directory');
  const host=await setup(),receipt={browser:host.browser.version(),completed:false,sessions:{rendered:[]},native:null};
  try{
    if(native)receipt.native=await nativeSession(host,out);
    if(!nativeOnly)await controlledSessions(host,out,receipt.sessions,{transitionsOnly,sourceOnly});
    assert.deepEqual(host.errors,[]);
    receipt.completed=true;
    return receipt;
  }finally{
    receipt.cases=capturedCases(receipt.sessions);
    receipt.sources=host.sources;receipt.errors=host.errors;
    await writeFile(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');await host.close();
  }
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [directory,...flags]=process.argv.slice(2);
  if(!directory)throw Error('Usage: node qa/polish-h-session-review.mjs EMPTY_OUTPUT [--quick|--native-only|--transitions-only|--source-only]');
  const transitionsOnly=flags.includes('--transitions-only'),sourceOnly=flags.includes('--source-only');
  await runSessionAudit(path.resolve(directory),{native:!flags.includes('--quick')&&!transitionsOnly&&!sourceOnly,
    nativeOnly:flags.includes('--native-only'),transitionsOnly,sourceOnly});
}
