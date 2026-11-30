// Actual Chromium rendering through the existing Studio and clock harness.
import {installDanceWitness} from '../polish-i-render-observation.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
const hash=b=>createHash('sha256').update(b).digest('hex');
const advance=(page,ms)=>page.evaluate(ms=>window.__advance(ms,32,true),ms);
export async function observe(page){
 return page.evaluate(()=>{
  const a=pixelPreview,s=visualizerStudio.status(),m=a.getMotion(),l=a.getLife(),d=a.getDesk();
  const anchors=a.getAnchors(),svg=document.querySelector('#workstation'),box=svg.getBoundingClientRect(),ctm=svg.getScreenCTM();
  const project=p=>p&&{x:ctm.a*p.x+ctm.c*p.y+ctm.e-box.x,y:ctm.b*p.x+ctm.d*p.y+ctm.f-box.y};
  const grips=Object.fromEntries(['left','right'].map(side=>[side,project(anchors[side+'Grip'])]));
  const attaches=a.getAttachments(),receive=a.getReceiving().active;
  const transientNodes=svg.querySelectorAll('[data-desk-pop-board],[data-office-story-part],[data-office-vehicle],[data-receiving-email],[data-courier],[data-colleague],[data-popper-confetti],[data-celebration],[data-hat-dressing],[data-desk-pop-effects],[data-desk-pop-casing],[data-ceiling-impact]').length;
  const performanceRoot=svg.querySelector('[data-music-performance]');
  const effectNodes=svg.querySelectorAll('[data-performance-effects],[data-performance-effects-front],[data-stage-fixture],[data-stage-beam],[data-stage-pool],[data-floor-fog]');
  const theater=performanceRoot?{variation:performanceRoot.dataset.variation,entryStyle:performanceRoot.dataset.entryStyle,
   exitStyle:performanceRoot.dataset.exitStyle,eventPhase:performanceRoot.dataset.eventPhase,
   bell:performanceRoot.querySelector('[data-dance-bell]')?.getAttribute('display')==='inline',
   bellBox:performanceRoot.querySelector('[data-dance-bell]')?.getBoundingClientRect().toJSON()??null,
   effects:s.performance?.effects??null,event:s.performance?.event??null,
   workerCue:s.performance?.workerCue??null}:null;
  return {theater,effectNodes:effectNodes.length,phase:s.phase,running:s.running,error:s.error,runError:window.__auditRunError,time:a.getSensory().animationTime,
   dance:window.__danceAudit?.read() ?? null,
   eventElapsedMs:s.performance?.elapsedMs??s.deskPop?.elapsedMs??s.story?.elapsedMs??s.wardrobe?.elapsedMs??l.occurrence?.elapsedMs??null,
   character:s.character,room:s.room,source:s.source,
   body:a.getSensory().renderedPose,held:m.held,props:m.props,grips,attachments:attaches,
   facePoints:[project(attaches.crown),project(attaches.mouth)].filter(Boolean),
   viewBox:svg.getAttribute('viewBox'),width:box.width,height:box.height,
   workPhase:m.phase,desk:d?.stage??null,wardrobe:a.getWardrobe(),story:l.story,shot:s.deskPop,
   receiving:receive&&{route:receive.route,phase:receive.phase,stage:receive.stage,variant:receive.variant},
   camera:a.getCamera(),life:{foreground:l.foreground,background:l.background,reaction:l.reaction,pending:l.pending,retiring:l.retiring,scoreboard:l.scoreboard},
   transientNodes,facts:['received','completed','dispatched','delivered','reviews'].map(k=>a.getState()[k].length)};
 });
}
const key=f=>JSON.stringify([f.phase,f.workPhase,f.desk,Object.entries(f.held).map(([k,v])=>[k,v.side]),
 f.dance?.phase,f.dance?.formation,f.theater?.eventPhase,f.story?.stage,f.wardrobe?.state,f.receiving?.phase,f.shot?.scoreboard?.phase,f.camera?.phase]);
async function launch(page,c){
 await page.evaluate(c=>{
  window.__auditRunError=null;
  window.__auditRun=visualizerStudio.run(c.id,{character:c.character,room:c.room,sound:false,speed:1,...c.performanceOptions})
   .catch(e=>{window.__auditRunError=e.message;});
 },c);
 await page.waitForFunction(()=>!visualizerStudio.status().phase.startsWith('Loading'),null,{polling:30,timeout:20000});
 await page.waitForLoadState('networkidle');
}
async function open(h,c,{native=false,recordVideo}={}){
 const p=await h.pageFor('current',{controlled:!native,seed:c.seed,entry:'index.html?studio=1',
  viewport:{width:1536,height:1000},recordVideo});
 try{
 await p.page.waitForFunction(()=>visualizerStudio?.status().ready,null,{polling:30});
 const dance=c.id.startsWith('dance.');
 if(dance)await p.page.evaluate(installDanceWitness);
 const baseline=await observe(p.page);
 if(native&&dance)await p.page.evaluate(seeded=>{
  window.__danceAudit.start();
  if(!seeded)return;
  const canvas=document.createElement('canvas');canvas.width=590;canvas.height=18;
  Object.assign(canvas.style,{position:'fixed',left:'0',top:'0',zIndex:2147483647,pointerEvents:'none'});
  canvas.setAttribute('aria-hidden','true');document.body.append(canvas);
  const ctx=canvas.getContext('2d');
  function stamp(){
   const s=window.pixelPreview.getMusicPerformance();
   ctx.fillStyle='#17221f';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.fillStyle='white';ctx.font='13px monospace';
   const beat=Number.isFinite(s.scoreBeat)?s.scoreBeat.toFixed(2):'-';
   ctx.fillText('QA  '+Math.round(s.elapsedMs??0)+' ms  beat '+beat+'  '+(s.variation??'')+'  '+(s.event?.phase??s.phase??''),4,14);
   requestAnimationFrame(stamp);
  }
  stamp();
 },c.seededTake);
 await launch(p.page,c);
 const applied=await observe(p.page);
 if(applied.room!==c.room)throw Error('Rendered room '+applied.room+' does not match requested '+c.room+'.');
 if(!native&&!c.seededTake)for(let i=0;i<c.take;i++){
  await advance(p.page,c.profile.duration);
  const prior=await observe(p.page);if(prior.error||prior.runError)throw Error(prior.error||prior.runError);
  await launch(p.page,c);
 }
 return {...p,baseline};
 }catch(error){await p.context.close();throw error;}
}
export async function captureCase(h,c,out){
 const folder=path.join(out,c.character,c.id+(c.take?'-take'+c.take:'' )+'-'+c.room);
 await mkdir(folder,{recursive:true});
 const {page,context,baseline}=await open(h,c);
 const frames=[],trace=[],seenDanceMarks=new Set();let lastKey=null,lastSaved=-Infinity,elapsed=0,completed=false;
 const profile=c.profile,targets=profile.points.map(x=>({...x})),start=(await observe(page)).time;
 const snapshot=async(f,reasons)=>{
  const file=String(frames.length).padStart(4,'0')+'.png';
  const bytes=await page.locator('#workstation').screenshot({path:path.join(folder,file),animations:'allow'});
  frames.push({...f,file,sha256:hash(bytes),elapsedMs:Math.round(f.time-start),reasons});
  lastSaved=elapsed;
 };
 try{
  let f=await observe(page);await snapshot(f,['Start / anticipation']);
  while(elapsed<profile.duration){
   const occurrenceElapsed=f.eventElapsedMs??elapsed;
   const remaining=targets.find(x=>!x.done&&x.ms>occurrenceElapsed)?.ms??Infinity;
   const stride=Math.max(1,Math.min(profile.stepMs,remaining-occurrenceElapsed,profile.duration-elapsed));
   await advance(page,stride);
   f=await observe(page);elapsed=Math.round(f.time-start);
   if(f.error||f.runError)throw Error(f.error||f.runError);
   const stateKey=key(f),reasons=[];
   if(lastKey!==stateKey)reasons.push('Observed phase / ownership boundary');
   if(f.dance?.active&&Number.isFinite(f.dance.scoreBeat)){
    const end=f.dance.totalBeats;
    const marks=[[3.5,'Travelling feet'],[7.5,'Arrival and weight transfer'],[8.5,'First gesture'],
     [9,'Opposite shoulder'],[13.5,'Partner response'],[16.5,'Formation in transit'],
     [20,'Second formation'],[end-8,'Finale lands'],[end-6,'Exit begins'],[end-3,'Exit travel']];
    for(const [beat,label] of marks)if(f.dance.scoreBeat>=beat&&!seenDanceMarks.has(label)){
     seenDanceMarks.add(label);reasons.push(label+' [target beat '+beat+'; observed '+f.dance.scoreBeat.toFixed(2)+']');
    }
   }
   for(const target of targets)if(!target.done&&(f.eventElapsedMs??elapsed)>=target.ms){
    target.done=true;reasons.push(target.label+' [target '+target.ms+'ms; observed '+Math.round(f.eventElapsedMs??elapsed)+'ms]');
   }
   if(f.running&&elapsed-lastSaved>=2500&&!profile.staticCase)reasons.push('Continuous movement');
   if(!f.running&&elapsed>=256)reasons.push(profile.staticCase?'Applied static appearance':'Settled / recovery');
   trace.push({ms:elapsed,eventElapsedMs:f.eventElapsedMs,phase:f.phase,workPhase:f.workPhase,key:stateKey});
   if(reasons.length){
    if(frames.length>=320)throw Error('Frame budget exceeded; narrow the event before claiming phase coverage.');
    await snapshot(f,reasons);
   }
   lastKey=stateKey;
   if(!f.running&&elapsed>=256){completed=true;break;}
  }
  if(profile.staticCase||c.row.action==='environment')completed=true;
  if(!completed)throw Error('Case did not settle before '+profile.duration+' ms: '+f.phase);
  if(frames.at(-1)?.elapsedMs!==elapsed)await snapshot(f,['End of observation']);
  await page.evaluate(()=>visualizerStudio.command('stop'));
  await advance(page,384);
  const stopped=await observe(page);
  await snapshot(stopped,['Public Stop / cleared scene']);
  const retained=stopped.running||Object.keys(stopped.held).length||stopped.receiving||stopped.story||stopped.desk||stopped.life.retiring||stopped.camera.phase!=='wide'||
   stopped.life.foreground||stopped.life.background||stopped.life.reaction||stopped.life.pending||
   stopped.life.scoreboard?.phase&&stopped.life.scoreboard.phase!=='absent'||
   stopped.wardrobe?.state&&stopped.wardrobe.state!=='absent';
  if(retained||stopped.dance?.active||stopped.dance?.stageCount||stopped.effectNodes||stopped.transientNodes!==baseline.transientNodes)throw Error('Retained event ownership/artwork after Stop.');
  const receipt={version:2,completed:true,reviewStatus:'UNREVIEWED',character:c.character,room:c.room,
   action:c.id,label:c.label,category:c.category,sourceRef:c.source,sourceMode:'synthetic-only',
   seed:c.seed,take:c.take,performanceOptions:c.performanceOptions??null,warmupOccurrences:c.seededTake?0:c.take,method:'Single continuous exact-step controlled clock; actual Chromium raster screenshots; target and observed occurrence time retained',
   closeup:profile.closeup,frames,trace,cleanup:{running:stopped.running,held:stopped.held,life:stopped.life,
    wardrobe:stopped.wardrobe,transientNodes:stopped.transientNodes,baselineTransientNodes:baseline.transientNodes,camera:stopped.camera}};
  await writeFile(path.join(folder,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');
  return {id:c.id,character:c.character,room:c.room,take:c.take,frames:frames.length,folder,
   observedMs:elapsed,completed:true};
 }catch(error){
  await writeFile(path.join(folder,'receipt.json'),JSON.stringify({completed:false,character:c.character,room:c.room,
   action:c.id,category:c.category,closeup:profile.closeup,error:error.message,frames,trace},null,2)+'\n');
  throw error;
 }finally{await context.close();}
}
export async function recordCase(h,c,out){
 // The historical mode records a representative first occurrence. Explicit dance
 // seeds identify a rehearsable score directly, including its take number.
 const nativeCase=c.seededTake?c:{...c,take:0,seed:0.17};
 const folder=path.join(out,'motion',c.character+'-'+c.id+'-'+c.room+'-take'+nativeCase.take);
 await mkdir(folder,{recursive:true});
 const {page,context}=await open(h,nativeCase,{native:true,recordVideo:{dir:folder,size:{width:1536,height:1000}}});
 const samples=[],start=Date.now();
 try{
  const duration=c.id==='dance.worker-working'?c.profile.duration:Math.min(c.profile.duration,46000);let settled=false;
  while(Date.now()-start<duration){
   const f=await observe(page);samples.push({wallMs:Date.now()-start,...f});
   if(f.error||f.runError)throw Error(f.error||f.runError);
   if(!f.running&&Date.now()-start>500){settled=true;break;}
   await page.waitForTimeout(250);
  }
  const danceFrames=await page.evaluate(()=>window.__danceAudit?.finish()??null);
  if(danceFrames){
   if(!settled)throw Error('Native dance capture ended before the Studio occurrence settled.');
   const file=path.join(folder,'painted-frames.json');
   await writeFile(file,JSON.stringify({method:'Private requestAnimationFrame witness of composed SVG screen geometry and production transport',frames:danceFrames})+'\n');
  }
  const video=page.video();await context.close();
  const videoPath=await video.path(),receipt={version:1,id:c.id,character:c.character,
   room:c.room,take:nativeCase.take,seed:nativeCase.seed,headed:h.headed,requestedTake:c.take,requestedSeed:c.seed,
   variationScope:c.seededTake?'Explicit score seed and take in the first Studio occurrence.':'Native recording is representative take zero; controlled stills separately honor requested warmup takes.',source:'synthetic-only',method:'Native requestAnimationFrame and wall time; actual browser recording',
   elapsedMs:Date.now()-start,settled,truncated:!settled,maxDurationMs:duration,
   performanceOptions:c.performanceOptions??null,paintedFrames:danceFrames?{file:'painted-frames.json',count:danceFrames.length}:null,
   video:path.basename(videoPath),samples,reviewStatus:'UNREVIEWED'};
  await writeFile(path.join(folder,'motion.json'),JSON.stringify(receipt,null,2)+'\n');
  return {id:c.id,character:c.character,room:c.room,folder,video:videoPath,samples:samples.length,settled,truncated:!settled};
 }catch(error){await context.close();throw error;}
}
