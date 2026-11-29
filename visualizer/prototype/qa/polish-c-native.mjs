// Native requestAnimationFrame and Web Audio observation of both C stories.
import assert from 'node:assert/strict';
import {mkdir,writeFile,readFile,rename} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const out=process.argv[2];
if(!out)throw Error('Usage: node qa/polish-c-native.mjs OUTPUT [--pixel|--paper]');
const castRooms={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'};
const paperMode=process.argv.includes('--paper');
const selected=paperMode?['pixel','nexus']:process.argv.includes('--pixel')?['pixel']:Object.keys(castRooms);
const duck='duck-squeak',cart='cart-double-take';
const commit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const harnessSha256=sha(await readFile(new URL(import.meta.url)));
const cases=[];
let completed=false,failure=null;
await mkdir(out,{recursive:true});
const h=await setup();

async function configure(page,character,room,stories=true){
 await page.evaluate(([character,room,stories])=>{
  for(const [id,value] of [['idle-motion',false],['atmosphere-enabled',false],
    ['auto-rotate',false],['reduced-motion',false],['office-life',stories]]){
   const e=document.getElementById(id);
   e.checked=value;
   e.dispatchEvent(new Event('change',{bubbles:true}));
  }
  if(room!=='bright')document.querySelector('.room-picker button[data-room="'+room+'"]').click();
  if(character!=='pixel')document.querySelector('[data-character="'+character+'"]').click();
 },[character,room,stories]);
 await page.waitForFunction(([character,room])=>{
  const motion=pixelPreview.getMotion();
  return motion.character===character&&motion.room===room&&!pixelPreview.getIdle().appearanceLoading;
 },[character,room],{timeout:15000});
 if(stories){
  await page.locator('#sound-toggle').evaluate(e=>e.click());
  await page.waitForFunction(()=>pixelPreview.sound.enabled,null,{timeout:6000});
 }
}

async function startMixerCapture(page){
 await page.evaluate(()=>{
  const capture=pixelPreview.sound.createCaptureStream();
  if(!capture)throw Error('Running workshop mixer is required for native audio capture');
  try {
   const mimeType='audio/webm;codecs=opus';
   const recorder=new MediaRecorder(capture.stream,{mimeType});
   const chunks=[];
   recorder.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
   recorder.start();
   window.__storyMixer={capture,recorder,chunks,mimeType};
  }catch(error){capture.release();throw error;}
 });
}

async function stopMixerCapture(page){
 const encoded=await page.evaluate(()=>new Promise((resolve,reject)=>{
  const {capture,recorder,chunks,mimeType}=window.__storyMixer;
  recorder.onerror=event=>{capture.release();reject(event.error);};
  recorder.onstop=()=>{
   capture.release();
   delete window.__storyMixer;
   const reader=new FileReader();
   reader.onerror=()=>reject(reader.error);
   reader.onload=()=>resolve(reader.result.split(',')[1]);
   reader.readAsDataURL(new Blob(chunks,{type:mimeType}));
  };
  recorder.stop();
 }));
 return Buffer.from(encoded,'base64');
}

async function observe(page,kind){
 return page.evaluate(kind=>new Promise((resolve,reject)=>{
  const app=window.pixelPreview,svg=document.querySelector('#workstation');
  const facts=app.getState(),journal=app.getDiscoveries(),frames=[];
  const selector=kind==='duck-squeak'?'[data-desk-prop]':'[data-office-story="cart-double-take"]';
  const before=performance.now();
  let admitted=false,lastFrame,clearedAt;
  const expected=name=>kind==='duck-squeak'?name==='duck-squeak':name==='cart-roll'||name==='cart-chime';
  function sample(time){
   const desk=kind==='duck-squeak'?app.getDesk():null;
   const active=kind==='duck-squeak'?desk?.kind===kind:app.getLife().background===kind;
   const node=svg.querySelector(selector);
   if(active)admitted=true;
   if(admitted&&active&&node){
    const stage=node.getAttribute(kind==='duck-squeak'?'data-stage':'data-vehicle-phase');
    const {animationTime,renderedPose}=app.getSensory();
    const frame={time,animationTime,stage,gazeX:renderedPose.gazeX,tilt:renderedPose.tilt};
    if(desk)Object.assign(frame,{visible:desk.visible,owner:desk.owner,shape:node.querySelector('g > path')?.getAttribute('d')});
    else Object.assign(frame,{transform:node.getAttribute('transform')});
    frames.push(frame);
    lastFrame=frame;
   }
   if(admitted&&!active&&!node){
    clearedAt??=time;
    if(time-clearedAt>=240){
     const life=app.getLife();
     resolve({frames,nativeDurationMs:clearedAt-frames[0]?.time,lastFrame,clear:{desk:app.getDesk(),
       office:life.background,foreground:life.foreground,retiring:life.retiring,
       propNodes:svg.querySelectorAll('[data-desk-prop],[data-desk-prop-shadow],[data-office-story]').length},
      audio:app.sound.trace().filter(row=>expected(row.name)),
      cues:app.trace().filter(row=>row.kind==='cue'&&expected(row.name)),
      facts,journal,afterFacts:app.getState(),afterJournal:app.getDiscoveries()});
     return;
    }
   }
   if(time-before>23000||!admitted&&time-before>3500){
    reject(Error(kind+' did not complete its native visual lifecycle'));
    return;
   }
   requestAnimationFrame(sample);
  }
  const select=document.getElementById('life-kind');
  select.value=kind;
  document.getElementById('preview-life').click();
  requestAnimationFrame(sample);
 }),kind);
}

function verify(result,character,room,kind){
 const isDuck=kind===duck;
 const expected=isDuck?Array(character==='pixel'?2:1).fill(duck):['cart-roll','cart-chime','cart-roll'];
 assert.deepEqual(result.audio.map(row=>row.name),expected,character+' '+kind+' cue names');
 assert.deepEqual(result.cues.map(row=>row.id),result.audio.map(row=>row.id),character+' exact occurrence IDs');
 assert.ok(result.frames.length>100,character+' '+kind+' native lifecycle samples');
 const stageList=result.frames.map(row=>row.stage);
 const required=isDuck?['squeeze','check-room','reconsider']:['entry','stop','creep','reverse','settle','exit'];
 for(const stage of required)assert.ok(stageList.includes(stage),character+' '+kind+' rendered '+stage);
 assert.deepEqual(result.facts,result.afterFacts,character+' decorative work facts');
 assert.deepEqual(result.journal,result.afterJournal,character+' preview discovery isolation');
 assert.deepEqual(result.clear,{desk:null,office:null,foreground:null,retiring:false,propNodes:0},character+' cleanup');
 const stages=isDuck?['squeeze','reconsider']:['entry','stop','exit'];
 const reference=isDuck?result.frames.find(row=>row.stage==='prepare'&&row.shape):null;
 if(isDuck)assert.ok(reference,character+' unsqueezed visible geometry');
 return result.audio.map((audio,i)=>{
  assert.equal(audio.disposition,'played',character+' '+audio.name+' disposition');
  assert.equal(audio.room,room,character+' acoustic room');
  assert.equal(audio.robotId,character,character+' sound cast');
  const cue=result.cues[i];
  const phaseFrames=result.frames.filter(row=>row.stage===stages[i]);
  const closest=phaseFrames.reduce((best,row)=>Math.abs(row.animationTime-cue.animationMs)<Math.abs(best.animationTime-cue.animationMs)?row:best);
  const frameLagMs=closest.animationTime-cue.animationMs;
  const schedulingLagMs=audio.scheduledMs-audio.visualMs;
  assert.ok(Math.abs(frameLagMs)<=72,character+' '+audio.name+' visible phase alignment '+frameLagMs);
  assert.ok(schedulingLagMs>=0&&schedulingLagMs<=80,character+' '+audio.name+' audio scheduling '+schedulingLagMs);
  if(isDuck){
   assert.equal(closest.owner,'hand');
   assert.equal(closest.visible,true);
   assert.notEqual(closest.shape,reference.shape,character+' cue must occur during visible compression');
  }else assert.ok(closest.transform,character+' cart painted at cue');
  return {id:audio.id,name:audio.name,stage:closest.stage,frameLagMs,schedulingLagMs,animationMs:cue.animationMs};
 });
}

async function observePaper(page){
 return page.evaluate(()=>new Promise((resolve,reject)=>{
  const app=window.pixelPreview,svg=document.querySelector('#workstation');
  const intakePhases=['Reaching for the edge of the sheet','Lifting and reading the assignment','Lowering the sheet onto the work mat'];
  const frames=[],started=performance.now();
  let admitted=false;
  function sample(time){
   const m=app.getMotion(),paper=m.props.paper,held=m.held.paper;
   admitted||=m.busy;
   const {animationTime,renderedPose:pose}=app.getSensory();
   const anchors=app.getAnchors(),node=svg.querySelector('[data-prop="active-paper"]');
   const row={time,animationTime,phase:m.phase,busy:m.busy,paper:paper?.visible?paper:null,
    owner:held?.side??null,paperLayer:node.parentElement.dataset.gripLayer??null,
    spareDepth:pose.leftArmDepth,spareGrip:anchors.leftGrip,grip:anchors.rightGrip,
    elbow:anchors.rightElbow,seat:anchors.seat,shiftX:pose.shiftX,lean:pose.lean};
   if(held&&intakePhases.includes(m.phase)){
    const face=node.querySelector('[data-paper-shape="flat"]');
    const inverse=svg.getScreenCTM().inverse();
    const materialPinch=new DOMPoint(50,-31).matrixTransform(face.getScreenCTM()).matrixTransform(inverse);
    const ownershipPinch=new DOMPoint(held.point.x,held.point.y).matrixTransform(node.getScreenCTM()).matrixTransform(inverse);
    row.materialError=Math.hypot(materialPinch.x-row.grip.x,materialPinch.y-row.grip.y);
    row.ownershipError=Math.hypot(ownershipPinch.x-row.grip.x,ownershipPinch.y-row.grip.y);
   }
   frames.push(row);
   if(admitted&&!m.busy){
    const state=app.getState();
    const facts=['received','completed','dispatched','delivered','reviews'].map(key=>state[key].length);
    const events=app.trace().filter(row=>row.kind==='event'||row.kind==='paper.inspection');
    resolve({frames,facts,events,held:Object.keys(m.held),lastPhase:m.phase,placed:paper});
    return;
   }
   if(time-started>60000||!admitted&&time-started>2500){
    reject(Error('Local paper route did not complete on the native clock'));
    return;
   }
   requestAnimationFrame(sample);
  }
  const select=document.getElementById('outcome');
  select.value='local';
  select.dispatchEvent(new Event('change',{bubbles:true}));
  document.getElementById('play-cycle').click();
  requestAnimationFrame(sample);
 }));
}

async function paperCase(character,room){
 const {page,context}=await h.pageFor('current',{controlled:false,seed:.69,viewport:{width:1536,height:1100},
  recordVideo:{dir:out,size:{width:1536,height:1100}}});
 const video=page.video();
 const traceFile=character+'-paper-native-trace.json';
 let result,qualification,traceText;
 try {
  await configure(page,character,room,false);
  result=await observePaper(page);
  traceText=JSON.stringify(result,null,2)+'\n';
  await writeFile(path.join(out,traceFile),traceText);
  const contact=result.frames.filter(frame=>Number.isFinite(frame.materialError));
  assert.ok(contact.length>30,character+' held native contact frames');
  assert.deepEqual([...new Set(contact.map(frame=>frame.owner))],['right']);
  assert.deepEqual([...new Set(contact.map(frame=>frame.paperLayer))],['right']);
  assert.deepEqual([...new Set(contact.map(frame=>frame.phase))],
   ['Reaching for the edge of the sheet','Lifting and reading the assignment','Lowering the sheet onto the work mat']);
  const maxMaterialError=Math.max(...contact.map(frame=>frame.materialError));
  const maxOwnershipError=Math.max(...contact.map(frame=>frame.ownershipError));
  assert.ok(maxMaterialError<.05&&maxOwnershipError<.05,character+' continuous sheet contact tolerance');
  const switches=result.frames.flatMap((frame,i)=>{
   const previous=result.frames[i-1];
   return previous&&previous.spareDepth!==frame.spareDepth?
    [{before:previous.time,after:frame.time,from:previous.spareDepth,to:frame.spareDepth}]:[];
  });
  assert.deepEqual(switches.map(({from,to})=>[from,to]),[['front','behind'],['behind','front']]);
  assert.deepEqual(result.facts,[1,1,0,0,0],character+' local completion');
  assert.equal(result.lastPhase,'At rest');
  assert.deepEqual(result.held,[]);
  assert.deepEqual(result.placed,{visible:true,x:810,y:650,rotation:0,scale:1});
  qualification={pinchFrames:contact.length,maxMaterialError,maxOwnershipError,switches};
 } finally {await context.close();}
 const file=character+'-paper-native.webm';
 await rename(await video.path(),path.join(out,file));
 cases.push({character,room,kind:'paper-local',frames:result.frames.length,facts:result.facts,qualification,
  trace:{file:traceFile,sha256:sha(traceText)},video:{file,sha256:sha(await readFile(path.join(out,file)))}});
 console.log(character,'native paper local',qualification.pinchFrames+' contact frames');
}

try{
 for(const character of selected){
  const room=castRooms[character];
  if(paperMode){await paperCase(character,room);continue;}
  for(const kind of [duck,cart]){
   const {page,context}=await h.pageFor('current',{controlled:false,seed:.69,viewport:{width:1536,height:1100},
    recordVideo:{dir:out,size:{width:1536,height:1100}}});
   const video=page.video();
   let result,alignment,encodedAudio;
   try {
    await configure(page,character,room);
    await startMixerCapture(page);
    result=await observe(page,kind);
    encodedAudio=await stopMixerCapture(page);
    await writeFile(path.join(out,character+'-'+kind+'-trace.json'),JSON.stringify(result,null,2)+'\n');
    alignment=verify(result,character,room,kind);
   } finally {await context.close();}
   const file=character+'-'+kind+'-native.webm';
   await rename(await video.path(),path.join(out,file));
   assert.ok(encodedAudio.length>1024,character+' '+kind+' nonempty encoded mixer audio');
   const audioFile=character+'-'+kind+'-audio.webm';
   await writeFile(path.join(out,audioFile),encodedAudio);
   cases.push({character,room,kind,nativeDurationMs:result.nativeDurationMs,frames:result.frames.length,
    alignment,audio:result.audio,video:{file,sha256:sha(await readFile(path.join(out,file)))},
    encodedAudio:{file:audioFile,sha256:sha(encodedAudio),bytes:encodedAudio.length}});
   console.log(character,kind,alignment.map(row=>row.stage+': '+row.schedulingLagMs.toFixed(1)+' ms').join(', '));
  }
 }
 assert.equal(cases.length,selected.length*(paperMode?1:2));
 assert.deepEqual(h.errors,[]);
 completed=true;
}catch(error){failure=error.message;throw error;}finally{
 try {
  const method=paperMode?'Native Chromium requestAnimationFrame, full local paper route and registered sheet-to-grip checks.':
   'Native Chromium requestAnimationFrame, Web Audio scheduling trace and encoded internal mixer capture. Host speakers muted. Video and audio are separate WebM files recorded during the same run. Human audition was not part of this test.';
  await writeFile(path.join(out,paperMode?'native-paper.json':'native-stories.json'),JSON.stringify({completed,failure,
   commit,harnessSha256,method,browser:h.browser.version(),cases,sources:h.sources.current,errors:h.errors},null,2)+'\n');
 } finally {await h.close();}
}
