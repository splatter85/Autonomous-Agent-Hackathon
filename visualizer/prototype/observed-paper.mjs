import {smoothstep,WRITING_PEN_ROTATION} from './motion.js';
import {SONNY_PEN_ROTATION,sonnyWriting} from './mechanical-polish.mjs';

const HANDOFF_MS=1800;
const PEN_PICKUP_MS=620;
const mix=(from,to,t)=>from+(to-from)*t;
const currentQueue=view=>view?.quality.activity==='current'&&view.quality.workerQueue==='current';

// A live handoff is presentation of two consecutive accepted cuts. An attach,
// a gap, and a return from stale data each establish a new visual baseline.
export function createObservedPaper(anchors){
 let previous=null,item=null,working=false,handoff=null,writingAt=null;

 function observe(view,{status,animate,time}){
  const current=status==='current'&&view?.quality.activity==='current';
  const next=current&&['working','reviewing'].includes(view.phase)?view.activeItem:null;
  const nextWorking=next!==null&&view.phase==='working';
  if(next!==item||!nextWorking||!animate){handoff=null;writingAt=null;}
  if(handoff&&!currentQueue(view)){handoff=null;writingAt=null;}
  if(next!==null&&animate&&view.phase==='working'&&currentQueue(view)&&previous&&
     previous.activeItem!==next&&view.cursor===previous.cursor+1&&
     previous.pending.some(entry=>entry.item===next)&&!view.pending.some(entry=>entry.item===next)){
   const top=Math.min(7,previous.pending.length-1);
   const rotation=anchors.intake.rotation;
   const angle=rotation*Math.PI/180,x=(top%2)*3.5,y=-top*3.6;
   handoff={time,start:{x:anchors.intake.x+x*Math.cos(angle)-y*Math.sin(angle),
     y:anchors.intake.y+x*Math.sin(angle)+y*Math.cos(angle),rotation}};
   writingAt=time+HANDOFF_MS;
  }
  item=next;
  working=nextWorking;
  previous=current&&currentQueue(view)?view:null;
 }

 function sample(time,{animate=true,character,penRotation=WRITING_PEN_ROTATION}={}){
  if(!animate){handoff=null;writingAt=null;}
  if(item===null)return {stage:'empty'};
  const mat={...anchors.writing,rotation:0};
  if(!working||!animate)return {stage:'settled',paper:mat};
  if(handoff&&time<writingAt){
   const elapsed=Math.max(0,time-handoff.time);
   const reach=smoothstep(Math.min(1,elapsed/460));
   const travel=smoothstep(Math.max(0,(elapsed-460)/(HANDOFF_MS-460)));
   const {start}=handoff;
   const paper={x:mix(start.x,mat.x,travel),y:mix(start.y,mat.y,travel)-76*Math.sin(Math.PI*travel),
    rotation:mix(start.rotation,0,travel)-14*Math.sin(Math.PI*travel)};
   return {stage:'handoff',paper,reach,travel};
  }
  handoff=null;
  writingAt??=time;
  const workTime=time-writingAt;
  const pickup=smoothstep(Math.min(1,workTime/PEN_PICKUP_MS));
  if(character==='nexus'){
   // This cosmetic ink represents only the pose, never the worker's actual document.
   const writing=sonnyWriting(workTime-PEN_PICKUP_MS);
   const tip={x:mat.x+writing.nib.x,y:mat.y+writing.nib.y};
   const pen={x:mix(anchors.restingPen.x,tip.x,pickup),
    y:mix(anchors.restingPen.y,tip.y,pickup)-15*Math.sin(Math.PI*pickup),
    rotation:mix(anchors.restingPen.rotation,SONNY_PEN_ROTATION,pickup)};
   return {stage:'writing',paper:mat,pen,pickup,ink:pickup===1?writing.ink:[],
    inkMark:pickup===1?writing.mark:null};
  }
  const cycle=Math.max(0,workTime-PEN_PICKUP_MS)/1550;
  const row=Math.floor(cycle)%3,beat=cycle%1;
  const stroke=Math.min(1,beat/.79),lift=smoothstep(Math.max(0,(beat-.79)/.21));
  const tipX=mat.x-26+50*(stroke-lift);
  const tipY=mat.y-22+8*row+2.5*Math.sin(stroke*8*Math.PI)-9*Math.sin(lift*Math.PI);
  const pen={x:mix(anchors.restingPen.x,tipX,pickup),y:mix(anchors.restingPen.y,tipY,pickup),
   rotation:mix(anchors.restingPen.rotation,penRotation,pickup)};
  return {stage:'writing',paper:mat,pen,pickup};
 }

 return {observe,sample};
}
