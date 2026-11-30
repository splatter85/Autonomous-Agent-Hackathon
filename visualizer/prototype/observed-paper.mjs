import {intakeSheetPose} from './scene.js';
import {smoothstep,WRITING_PEN_ROTATION} from './motion.js';
import {SONNY_PEN_ROTATION,sonnyWriting} from './mechanical-polish.mjs';

const PRINT_MS=950, HANDOFF_MS=1800, PEN_PICKUP_MS=620, DISPATCH_MS=5400;
const MIN_WRITING_MS=PEN_PICKUP_MS+700;
const MAX_PRESENTATIONS=8, PEN_RETURN_MS=480;
const mix=(from,to,t)=>from+(to-from)*t;
const currentQueue=view=>view?.quality.workerQueue==='current'&&Array.isArray(view.pending);
const isActive=view=>view?.quality.activity==='current'&&['working','reviewing'].includes(view.phase)&&view.activeItem!=null;
const pendingItems=view=>currentQueue(view)?view.pending.map(entry=>entry.item):[];
const completedItems=view=>view?.quality.completed==='current'&&Array.isArray(view.completedItems)?view.completedItems:null;

function writingSample(anchors,workTime,character,penRotation){
 const mat={...anchors.writing,rotation:0};
 const pickup=smoothstep(Math.min(1,workTime/PEN_PICKUP_MS));
 if(character==='nexus'){
  // Cosmetic ink represents the pose, never the worker's actual document.
  const writing=sonnyWriting(workTime-PEN_PICKUP_MS);
  const tip={x:mat.x+writing.nib.x,y:mat.y+writing.nib.y};
  const pen={x:mix(anchors.restingPen.x,tip.x,pickup),
   y:mix(anchors.restingPen.y,tip.y,pickup)-15*Math.sin(Math.PI*pickup),
   rotation:mix(anchors.restingPen.rotation,SONNY_PEN_ROTATION,pickup)};
  return {stage:'writing',paper:mat,pen,pickup,ink:pickup===1?writing.ink:[],
   inkMark:pickup===1?writing.mark:null,nibBeat:pickup===1&&writing.down?writing.mark:null};
 }
 const cycle=Math.max(0,workTime-PEN_PICKUP_MS)/1550;
 const row=Math.floor(cycle)%3,beat=cycle%1;
 const stroke=Math.min(1,beat/.79),lift=smoothstep(Math.max(0,(beat-.79)/.21));
 const tipX=mat.x-26+50*(stroke-lift);
 const tipY=mat.y-22+8*row+2.5*Math.sin(stroke*8*Math.PI)-9*Math.sin(lift*Math.PI);
 const pen={x:mix(anchors.restingPen.x,tipX,pickup),y:mix(anchors.restingPen.y,tipY,pickup),
  rotation:mix(anchors.restingPen.rotation,penRotation,pickup)};
 const ink=[];
 for(let line=0;line<=Math.min(2,Math.floor(cycle));line++){
  const extent=cycle>=line+1?1:Math.min(1,(cycle-line)/.79);
  if(!extent)continue;
  const count=Math.ceil(extent*32);
  ink.push(Array.from({length:count+1},(_,i)=>{
   const x=Math.min(i/32,extent);
   return {x:-26+50*x,y:-22+8*line+2.5*Math.sin(x*8*Math.PI)};
  }));
 }
 const nibBeat=pickup===1&&beat<.79&&cycle<3?4*Math.floor(cycle)+Math.min(3,Math.floor(stroke*4)):null;
 return {stage:'writing',paper:mat,pen,pickup,ink,nibBeat};
}

/** Transient presentation of a single physical sheet. An order may arrive,
 * start and finish while its capsule is still on the way. Keep those observed
 * facts on the same item until its visible sheet reaches the completed tube.
 * None of these presentation times are work timestamps or publication facts. */
export function createObservedPaper(anchors){
 let prior=null,front=null,sourceScope=null;
 const jobs=new Map(),receipts=new Map(),finished=[];

 function reset(view=null){
  prior=view;front=null;jobs.clear();receipts.clear();finished.length=0;
  if(isActive(view)){
   const job=admit(view.activeItem,view.phase==='working'?'writing':'settled');
   job.working=view.phase==='working';job.reviewing=view.phase==='reviewing';job.witnessed=false;
  }
 }
 function admit(item,stage,index=0,required=false){
  let job=jobs.get(item);
  if(job)return job;
  if(jobs.size>=MAX_PRESENTATIONS){
   // Coalesce optional queued printing before a witnessed active or completed
   // sheet. Source counts and the complete Work listing are unaffected.
   const spare=[...jobs.values()].find(other=>other.item!==front&&!other.working&&!other.complete);
   if(!spare||(stage==='print'&&!required))return null;
   jobs.delete(spare.item);
  }
  job={item,stage,index,at:null,working:false,reviewing:false,complete:false,completedAt:null,witnessed:true,
   matAfterPrint:false,nativePause:null,lastFrame:null,cues:new Set()};
  jobs.set(item,job);
  return job;
 }
 function deliveryStarted(item){
  // No source work is made from a receipt. The token makes late callbacks
  // from a hidden tab, expired source or previous run harmless.
  const token={waiting:true};
  receipts.set(item,token);
  if(receipts.size>128)receipts.delete(receipts.keys().next().value);
  return token;
 }
 function deliveryEnded(item,token,completed){
  if(receipts.get(item)!==token)return;
  if(completed)token.waiting=false;
  else receipts.delete(item);
 }
 function resumeMotion(job,time){
  if(job.nativePause===null)return;
  if(job.at!==null)job.at=time-job.nativePause;
  job.nativePause=null;
 }

 function accept(view,time,continuedFrom){
  const last=prior;
  if(!last||view.quality.activity!=='current'||last.quality.activity!=='current'||
     view.cursor<last.cursor||(view.cursor>last.cursor+1&&continuedFrom!==last.cursor)){
   reset(view);return;
  }
  if(view.phase==='stopped.owner'||view.phase==='stopped'){
   reset(view);return;
  }
  const pending=pendingItems(view),oldPending=pendingItems(last);
  const active=isActive(view)?view.activeItem:null;
  const nowDone=completedItems(view),wasDone=completedItems(last);
  const added=nowDone&&wasDone?nowDone.filter(id=>!wasDone.includes(id)):[];
  if(view.cursor>last.cursor&&currentQueue(last)&&currentQueue(view)){
   pending.forEach((id,index)=>{if(!oldPending.includes(id))admit(id,'print',index);});
  }
  for(const id of added){
   // A closure can be the first positive order evidence for a captured
   // input. Let its own carrier arrive and print; a missed working interval
   // supplies no pen strokes. A bare newly witnessed closure starts at the mat.
   const job=jobs.get(id)??admit(id,receipts.has(id)?'print':'dispatch',0,true);
   if(job&&!job.complete){
    if(job.nativePause!==null){
     // A settled Worker hand is not a new writing interval. A sheet already
     // moving can finish its grip before dispatch without inventing pen strokes.
     if(job.stage==='writing'){job.stage='settled';job.at=null;}
     job.working=false;resumeMotion(job,time);
    }
    job.complete=true;job.waiting=false;job.completedAt=time;
   }
  }
  if(active!==null&&!nowDone?.includes(active)){
   const working=view.phase==='working';
   const pickup=working&&currentQueue(last)&&currentQueue(view)&&oldPending.includes(active)&&!pending.includes(active);
   let job=jobs.get(active);
   if(!job){
    const stage=receipts.has(active)?'print':!working?'settled':pickup?'handoff':'writing';
    job=admit(active,stage,pickup?oldPending.length-1:0,true);
   }
   if(job){
    job.waiting=false;
    resumeMotion(job,time);
    if(!working){
     // A reviewing role proves a settled inspection, not that the original
     // carrier already emptied or that the Worker wrote a completed report.
     if(!['print','tray','handoff'].includes(job.stage)){job.stage='settled';job.at=null;}
     job.matAfterPrint=false;
    }
    else if(job.stage==='print'&&receipts.has(active)){
     // Preserve the specific carrier's order even if the newest queue cut
     // still lists the active item. No pickup is inferred from that overlap.
     if(currentQueue(view))job.matAfterPrint=pending.includes(active);
    }
    else if(job.stage==='settled'||(['print','tray'].includes(job.stage)&&pending.includes(active))){
     // The current source still lists this item in the queue. It does not
     // support a witnessed tray removal; show the ongoing work at the mat.
     job.stage='writing';job.at=null;
     job.matAfterPrint=false;
    }else if(pickup&&job.stage==='print'){
     job.matAfterPrint=false;
    }
    job.working=working;
    job.reviewing=!working;
   }
  }
  for(const [id,job] of jobs){
   if(job.complete&&nowDone===null){jobs.delete(id);continue;}
   if(job.complete||id===active)continue;
   if(view.phase==='assigned'&&view.activeItem===id&&job.working){
    if(['handoff','writing'].includes(job.stage)){
     // The same admitted item is still assigned, but its native-turn proof
     // temporarily dropped. Park the known sheet, not the previous turn clock.
     job.nativePause??=job.lastFrame?.stage===job.stage?job.lastFrame.elapsed:0;
    }else{
     job.working=false;
    }
    continue;
   }
   if(view.activeItem===id&&String(view.phase).startsWith('waiting')){
    // Waiting is a real pause, not a different order. Keep its receipt and
    // known work identity, without replaying a pickup seen before the pause.
    job.waiting=true;
    job.nativePause=null;
    job.lastFrame=null;
    if(job.stage==='handoff')job.stage='writing';
    if(job.stage==='writing')job.at=null;
    continue;
   }
   if(!pending.includes(id)||job.working||job.reviewing){jobs.delete(id);receipts.delete(id);}
  }
  prior=view;
 }

 function observe(view,{status,animate,time,continuedFrom=null,paperCuts}){
  if(status!=='current'||!view||view.quality.activity!=='current'){
   reset();return;
  }
  const scope=view.scope;
  const scopeKey=scope?JSON.stringify([scope.source,scope.run,scope.worker,scope.queue]):null;
  if(sourceScope!==scopeKey){sourceScope=scopeKey;reset(view);return;}
  if(!animate){reset(view);return;}
  if(paperCuts?.length){
   if(!prior||continuedFrom!==prior.cursor||paperCuts.some((cut,index)=>cut.cursor!==prior.cursor+index+1)){
    reset(view);return;
   }
   // A gap or lost prefix has no paperCuts. An owner stop inside a valid
   // batch still cancels all earlier motion before the final cut is shown.
   for(const cut of paperCuts)accept(cut,time,prior?.cursor);
  }else if(paperCuts&&continuedFrom===null&&prior?.cursor!==view.cursor){
   reset(view);
  }else accept(view,time,continuedFrom);
 }
 function select(){
  const current=jobs.get(front);
  if(current&&!current.waiting&&current.stage!=='tray')return current;
  const candidates=[...jobs.values()].filter(j=>!j.waiting);
  const job=candidates.find(j=>j.complete||j.working||j.reviewing||j.stage==='settled')??
   candidates.find(j=>j.stage==='print'&&!receipts.get(j.item)?.waiting)??(current?.waiting?null:current);
  front=job?.item??null;
  return job;
 }
 function sample(time,{animate=true,character,penRotation=WRITING_PEN_ROTATION}={}){
  const mat={...anchors.writing,rotation:0};
  if(!animate){
   reset(prior);
   return isActive(prior)?{stage:'settled',paper:mat}:{stage:'empty'};
  }
  // A single frame can span a phase boundary. Only advance an item through
  // stages for which we already have evidence; working otherwise lasts until close.
  for(let transitions=0;transitions<MAX_PRESENTATIONS+5;transitions++){
   const job=select();
   if(!job)return {stage:'empty'};
   const item=job.item;
   if(job.stage==='print'&&receipts.get(item)?.waiting)return {stage:'empty'};
   job.at??=time;
   const age=Math.max(0,time-job.at);
   if(job.stage==='print'){
    if(age<PRINT_MS)return {stage:'print',item,paper:intakeSheetPose(anchors.intake,job.index,age/PRINT_MS)};
    if(job.matAfterPrint&&job.working){
     job.stage='writing';job.at=time;
    }else{
     job.stage='tray';job.at+=PRINT_MS;
    }
   }
   if(job.stage==='tray'){
    if(!job.working&&!job.reviewing&&!job.complete)return {stage:'tray',item,paper:intakeSheetPose(anchors.intake,job.index)};
    job.stage='handoff';job.at=time;
   }
   if(job.stage==='handoff'){
    const elapsed=job.nativePause??Math.max(0,time-job.at);
    if(elapsed<HANDOFF_MS){
     const reach=smoothstep(Math.min(1,elapsed/460));
     const travel=smoothstep(Math.max(0,(elapsed-460)/(HANDOFF_MS-460)));
     const start=intakeSheetPose(anchors.intake,job.index);
     const paper=travel===0?start:{x:mix(start.x,mat.x,travel),y:mix(start.y,mat.y,travel)-76*Math.sin(Math.PI*travel),
      rotation:-14*Math.sin(Math.PI*travel),tray:1-travel};
     job.lastFrame={stage:'handoff',elapsed};
     return {stage:'handoff',item,paper,reach,travel};
    }
    job.stage=job.working?'writing':job.complete?'dispatch':'settled';job.at+=HANDOFF_MS;
   }
   if(job.stage==='settled'&&!job.complete)return {stage:'settled',paper:mat};
   if(job.stage==='writing'){
    const workTime=Math.max(0,time-job.at);
    if(job.nativePause!==null){
     const {ink,inkMark}=writingSample(anchors,job.nativePause,character,penRotation);
     return {stage:'settled',item,paper:mat,ink,inkMark,parked:true};
    }
    if(!job.complete||workTime<MIN_WRITING_MS){
     job.lastFrame={stage:'writing',elapsed:workTime};
     return {...writingSample(anchors,workTime,character,penRotation),item};
    }
    const end=Math.max(job.completedAt,job.at+MIN_WRITING_MS);
    job.finalWriting=writingSample(anchors,end-job.at,character,penRotation);
    job.stage='return-pen';job.at=end;
   }
   if(job.stage==='return-pen'){
    const t=smoothstep(Math.max(0,Math.min(1,(time-job.at)/PEN_RETURN_MS)));
    if(t<1){
     const {pen,ink,inkMark}=job.finalWriting;
     return {stage:'return-pen',item,paper:mat,ink,inkMark,pickup:1-t,
      pen:{x:mix(pen.x,anchors.restingPen.x,t),y:mix(pen.y,anchors.restingPen.y,t)-12*Math.sin(Math.PI*t),
       rotation:mix(pen.rotation,anchors.restingPen.rotation,t)}};
    }
    job.stage='dispatch';job.at+=PEN_RETURN_MS;
   }
   if(job.stage==='settled'){job.stage='dispatch';job.at=time;}
   if(job.stage==='dispatch'){
    const progress=Math.min(1,Math.max(0,(time-job.at)/DISPATCH_MS));
    if(progress<1)return {stage:'dispatch',item,progress};
    // This edge is reached ONLY by natural outlet travel. A STOP, stale
    // snapshot or hidden/reduced-motion reset must never create a celebration.
    finished.push(item);if(finished.length>MAX_PRESENTATIONS)finished.shift();
    jobs.delete(item);receipts.delete(item);front=null;
   }
  }
  return {stage:'empty'};
 }
 function visiblePendingCount(){
  const pending=pendingItems(prior);
  return pending.filter(id=>{
   const job=jobs.get(id);
   return !job||(job.stage!=='print'&&!(job.stage==='tray'&&id===front));
  }).length;
 }
 function takeCue(item,key){
  const job=jobs.get(item);
  if(!job||(!job.witnessed&&!(job.complete&&key.startsWith('output-')))||job.cues.has(key))return false;
  job.cues.add(key);return true;
 }
 return {observe,sample,deliveryStarted,deliveryEnded,visiblePendingCount,takeCue,
  takeFinished:()=>finished.splice(0)};
}
