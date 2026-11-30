import {SCENE_ANCHORS, getPaperRollContact} from './scene.js';
import {smoothstep} from './motion.js';
import {capsulePose} from './mechanical-polish.mjs';

const clamp=n=>Math.max(0,Math.min(1,n));
const ramp=(time,start,end)=>clamp((time-start)/(end-start));
const pose=(point,rotation=0,visible=true)=>({x:point.x,y:point.y,rotation,scale:1,visible});
const offset=(point,x,y)=>({x:point.x+x,y:point.y+y});
const contact=(point,angle,grip)=>({...point,angle,grip});

function move(from,to,amount,lift=0){
 const t=smoothstep(amount);
 return {x:from.x+(to.x-from.x)*t,y:from.y+(to.y-from.y)*t-lift*Math.sin(Math.PI*t)};
}

// The caller decides when a finished report is eligible for physical output.
// These poses reuse the page, winding edge, carrier and tube from the work demo.
export function observedDispatchFrame(progress,anchors=SCENE_ANCHORS){
 const t=clamp(Number.isFinite(progress)?progress:0);
 const mat=anchors.writing, storage=anchors.capsuleStorage, pack=anchors.capsulePacking;
 const lid=offset(pack,-30,0), aligned=offset(lid,-31,0), rest=anchors.capRest;
 const leftHome=offset(mat,-34,10), rightHome=anchors.restingPen;
 const roll=smoothstep(ramp(t,.30,.43)), loaded=smoothstep(ramp(t,.52,.61));
 const outletProgress=t<.85?null:ramp(t,.85,1);
 const phase=t<.17?'retrieve':t<.30?'uncap':t<.43?'roll':t<.52?'align':
  t<.61?'insert':t<.75?'cap':t<.85?'carry':t<1?'outlet':'finished';

 let page=mat;
 if(t>=.43)page=move(mat,aligned,ramp(t,.43,.52),19);
 if(t>=.52)page={x:aligned.x+(pack.x-aligned.x)*loaded,y:lid.y};
 const paper=pose(page,0,loaded<1);

 // The open rim faces left. Once loaded the paper remains visible through
 // the carrier window. The host paints the shell above the moving sheet.
 let center=move(storage,pack,ramp(t,.07,.16),17);
 const exitAngle=capsulePose(anchors.outboundRoute,0).rotation;
 let angle=0;
 if(t>=.75){
  const carry=ramp(t,.75,.85);
  center=move(pack,anchors.outlet,carry,21);
  angle=exitAngle*smoothstep(carry);
 }
 if(outletProgress!==null){
  const flight=capsulePose(anchors.outboundRoute,outletProgress);
  center=flight;angle=flight.rotation;
 }
 const capsule=pose(center,angle,t<1);
 const open=t>=.17&&t<.75;
 const freeCap=t<.68?move(lid,rest,ramp(t,.17,.24),20):move(rest,lid,ramp(t,.68,.75),20);
 const cap=pose(freeCap,0,open);

 let leftContact=null,rightContact=null;
 if(t<.85){
  const radians=angle*Math.PI/180;
  const support=offset(center,14*Math.cos(radians),14*Math.sin(radians));
  const point=t<.07?move(rightHome,support,ramp(t,0,.07),12):support;
  rightContact=contact(point,15+angle,t<.07?'open':'capsule');
 }
 const turn=getPaperRollContact(roll),winding=offset(page,turn.x,turn.y);
 if(t<.17)leftContact=contact(move(leftHome,lid,ramp(t,.07,.17),17),-16,'open');
 else if(t<.24)leftContact=contact(freeCap,-16,'capsule');
 else if(t<.30)leftContact=contact(move(rest,winding,ramp(t,.24,.30),12),0,'open');
 else if(t<.61)leftContact=contact({x:Math.min(winding.x,lid.x-3),y:winding.y},0,'sheet');
 else if(t<.68)leftContact=contact(move(offset(lid,-3,0),rest,ramp(t,.61,.68),10),-16,'open');
 else if(t<.75)leftContact=contact(freeCap,-16,'capsule');
 else if(t<.85)leftContact=contact(move(lid,leftHome,ramp(t,.75,.85),12),0,'open');

 return {phase,paper,capsule,cap,roll,loaded,open,outletProgress,leftContact,rightContact};
}
