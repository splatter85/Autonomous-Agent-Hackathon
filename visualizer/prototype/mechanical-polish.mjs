// Fixed-camera mechanical polish. The caller owns the factual sequence and the hands.
import {routePoint} from './motion.js';
const clamp=(n,a=0,b=1)=>Math.max(a,Math.min(b,n));
const tau=2*Math.PI;
// The fixed surface origin doubles as the rubber face's ink contact.
export const STAMP_REST=Object.freeze({x:889,y:644,rotation:0,scale:1});
export const STAMP_GRIP=Object.freeze({x:0,y:-34});
export const STAMP_INK_TRAVEL=2.7;
export const STAMP_MARK=Object.freeze({x:32,y:20});
// Exactly monotonic, with a gentle accelerating middle and braked ends.
export function travelProgress(time){
 const t=clamp(time);
 if(t===0||t===1)return t;
 return t-.078*Math.sin(tau*t);
}
export function travelTime(distance){
 if(distance<=0)return 0;if(distance>=1)return 1;
 let lo=0,hi=1;
 for(let i=0;i<32;i++){const mid=(lo+hi)/2;if(travelProgress(mid)<distance)lo=mid;else hi=mid;}
 return (lo+hi)/2;
}
export function capsulePose(route,time,{reduced=false}={}){
 const progress=reduced?clamp(time):travelProgress(time);
 const p=routePoint(route,progress);
 if(!p)return null;
 if(reduced||progress===0||progress===1)return {...p,progress};
 const before=routePoint(route,Math.max(0,progress-.018)),after=routePoint(route,Math.min(1,progress+.018));
 const tangent=Math.atan2(after.y-before.y,after.x-before.x)*180/Math.PI;
 const recoil=2.2*Math.sin(progress*10*Math.PI)*Math.sin(Math.PI*progress);
 return {...p,rotation:tangent+recoil,progress};
}
// The preprinted form contains generic prompts, never actual task contents.
const rows=[
 [[-3,-18],[0,-15],[3,-12],[7,-18],[10,-21]],
 [[13,-18],[16,-15],[19,-12],[22,-18],[25,-21]],
 [[-3,-7],[4,-4],[11,-6],[18,-3],[25,-4]]
];
export function documentStroke(row,index){
 const point=rows[row]?.[index];
 if(!point)throw RangeError('Unknown generic document stroke');
 return {x:point[0],y:point[1]};
}
// Sonny fills the existing two boxes, then writes a short note below the rules.
// Coordinates are relative to the flat paper. The same path drives both the
// pen and the presentation ink in Studio and during observed activity.
const marks=[
 [[-4,-17],[0,-13],[7,-22]],
 [[15,-17],[19,-13],[26,-22]],
 [[-7,12],[-6,6],[-6,10],[-3,6],[0,6],[1,9],[0,12]],
 [[4,10],[5,7],[8,6],[11,7],[11,10],[9,12],[6,12],[4,10]],
 [[17,3],[15,10],[16,12],[19,11]],
 [[13,7],[20,7]],
 [[22,9],[27,8],[28,6],[25,6],[22,8],[22,11],[25,12],[29,11]]
];
export const SONNY_PEN_ROTATION=132;
export const SONNY_WRIST_ROTATION=29;

const legs=[];
let duration=0;
for(const [mark,points] of marks.entries()){
 if(mark){
  const from=marks[mark-1].at(-1),to=points[0];
  const ms=145+5*Math.hypot(to[0]-from[0],to[1]-from[1]);
  legs.push({from,to,mark:null,start:duration,ms});duration+=ms;
 }
 for(let i=1;i<points.length;i++){
  const from=points[i-1],to=points[i];
  const ms=46+17*Math.hypot(to[0]-from[0],to[1]-from[1]);
  legs.push({from,to,mark,start:duration,ms});duration+=ms;
 }
}
const last=marks.at(-1).at(-1),clear=[last[0]+2,last[1]-11];
legs.push({from:last,to:clear,mark:null,start:duration,ms:185,lift:0});
export const SONNY_WRITING_DURATION=duration+185;
const point=([x,y])=>({x,y});

// When the nib is lifted, ink retains the complete previous mark. Derive
// completed segments from elapsed time so missed frames cannot erase a stroke.
export function sonnyWriting(elapsed){
 const time=Math.max(0,elapsed);
 const current=legs.find(leg=>time<leg.start+leg.ms);
 const ink=[];
 for(const leg of legs){
  if(leg.start>time)break;
  if(leg.mark===null)continue;
  const stroke=ink[leg.mark]??=[point(leg.from)];
  const progress=Math.min(1,(time-leg.start)/leg.ms);
  stroke.push({x:leg.from[0]+(leg.to[0]-leg.from[0])*progress,
   y:leg.from[1]+(leg.to[1]-leg.from[1])*progress});
 }
 if(!current)return {nib:point(clear),down:false,ink,mark:null};
 const {from,to,mark,start,ms,lift=11}=current;
 const progress=(time-start)/ms;
 const nib={x:from[0]+(to[0]-from[0])*progress,
  y:from[1]+(to[1]-from[1])*progress-(mark===null?lift*Math.sin(Math.PI*progress):0)};
 return {nib,down:mark!==null,ink,mark};
}


export function stampContact(paper){
 if(!paper?.visible||paper.rotation!==0||paper.scale!==1)return null;
 return {x:paper.x+STAMP_MARK.x,y:paper.y+STAMP_MARK.y};
}
export function stampImpression(paper,stamp,tolerance=3){
 const target=stampContact(paper);
 if(!target||!stamp?.visible||stamp.rotation!==0||stamp.scale!==1)return null;
 if(Math.hypot(stamp.x-target.x,stamp.y-target.y)>tolerance)return null;
 return {x:stamp.x-paper.x,y:stamp.y-paper.y};
}
const ns='http://www.w3.org/2000/svg';
function add(parent,tag,attrs={},text){
 const el=parent.ownerDocument.createElementNS(ns,tag);
 for(const [key,v] of Object.entries(attrs))el.setAttribute(key,String(v));
 if(text!==undefined)el.textContent=text;
 parent.append(el);return el;
}
export function drawStampInkPad(parent){
 // Separate stationary ink case: a low brass frame, inset felt and a
 // narrow engraved front, all visible even with the stamp resting on top.
 add(parent,'ellipse',{cx:.8,cy:9,rx:25.4,ry:6.9,fill:'#30251e',opacity:.46});
 add(parent,'path',{d:'M-24 -5 H24 L24 7 Q24 11 19 12 H-19 Q-24 11 -24 7Z',
  fill:'#4a2923',stroke:'#35231d','stroke-width':1.2});
 add(parent,'path',{d:'M-24 -5 Q-23 -9 -19 -9 H18 Q23 -9 24 -5 L23 3 Q22 6 18 6 H-18 Q-23 6 -24 2Z',
  fill:'#b99867',stroke:'#553c26','stroke-width':1.2});
 add(parent,'path',{'data-stamp-ink-surface':true,d:'M-21 -5 Q-20 -6.5 -17 -6.5 H17 Q21 -6.5 21 -4 V1 Q20 3 17 3 H-17 Q-21 3 -21 0Z',
  fill:'#342c36',stroke:'#714f4d','stroke-width':.7});
 add(parent,'path',{d:'M-18 -4.7 H17 M-18 -2.3 H18 M-17 .3 H17',fill:'none',stroke:'#82747b','stroke-width':.55,opacity:.60});
 add(parent,'path',{d:'M-21.5 5.3 Q-20 7 -17 7 H18 Q21 7 22.4 4.8',fill:'none',stroke:'#e1c99b','stroke-width':.8});
 add(parent,'text',{x:0,y:10,'font-size':4.8,'font-family':'Arial, sans-serif','font-weight':700,
  'text-anchor':'middle','letter-spacing':1,fill:'#dfbf91'},'INK');
}
export function drawStamp(parent,{wood="#a36f3c",pad="#43352e",base="#997654"}={}){
 // Local origin is the centre of the pad on the desk/paper; pinch is on its handle.
 add(parent,'ellipse',{cx:1,cy:2,rx:21,ry:6,fill:'#30291f',opacity:.27});
 add(parent,'rect',{x:-20,y:-9,width:40,height:10,rx:3,fill:pad,stroke:'#271d17','stroke-width':1});
 add(parent,'path',{d:'M-17 -2.1 H17 M-16 -4.9 H16',fill:'none',stroke:'#c6a681','stroke-width':.63,
  opacity:.52,'stroke-linecap':'round'});
 add(parent,'ellipse',{cx:0,cy:-9,rx:19.5,ry:4.8,fill:base,stroke:'#523c2a','stroke-width':.9});
 add(parent,'path',{d:'M-8 -9 L-7 -33 Q-8 -40 0 -42 Q8 -40 7 -33 L8 -9Z',fill:wood,stroke:'#55351d','stroke-width':1});
 add(parent,'path',{d:'M-5.3 -29 Q-4.7 -17 -6 -11 M-1.2 -28 Q1 -19 -.8 -14 M3.8 -28 Q5.5 -22 4.6 -14',
  fill:'none',stroke:'#d4a879','stroke-width':.6,opacity:.62,'stroke-linecap':'round'});
 add(parent,'rect',{x:-13,y:-39,width:26,height:10,rx:4.5,fill:wood,stroke:'#49301e','stroke-width':1});
 add(parent,'path',{d:'M-10 -37 H8 M-10 -31 Q0 -29 10 -31 M-16 -10 H-9 M10 -10 H15',fill:'none',
  stroke:'#efd19a','stroke-width':.82,opacity:.76,'stroke-linecap':'round'});
}
export function drawGenericForm(parent){
 const g=add(parent,'g',{'data-document-form':'generic'});
 add(g,'path',{d:'M-47 -16 H-16 M-50 -1 H-19 M-52 18 H-18',fill:'none',
  stroke:'#85765e','stroke-width':.78,opacity:.65});
 add(g,'path',{d:'M-49 -9 H-17 M-51 4 H-17 M-53 14 H-16',stroke:'#6f6f61','stroke-width':1.1,
  'stroke-linecap':'round',opacity:.75,fill:'none'});
 add(g,'path',{d:'M-8 -24 H11 V-10 H-8Z M12 -24 H30 V-10 H12Z',stroke:'#6d877b','stroke-width':.9,
  fill:'#8cac98','fill-opacity':.09});
 add(g,'path',{d:'M-8 -9 V2 H28 M-8 -4 H28 M-8 15 H28',stroke:'#8d927f','stroke-width':.7,
  opacity:.58,fill:'none'});
 add(g,'text',{x:-46,y:-22,fill:'#495c55','font-size':5.1,'font-weight':650,'letter-spacing':.39},'WORK SHEET');
 return g;
}
export function createImpression(parent){
 const g=add(parent,'g',{'data-document-stamp':'none',display:'none','pointer-events':'none'});
 const outline=add(g,'rect',{x:-18,y:-5,width:36,height:10,rx:1.3,fill:'none','stroke-width':1.15});
 const inkBreak=add(g,'path',{d:'M-15.1 -3.1 H-11.8 M11.7 2.9 H14.9',fill:'none','stroke-width':.7,opacity:.63});
 const word=add(g,'text',{x:0,y:2.65,'font-size':7.25,'font-family':'Arial, sans-serif','font-weight':750,'text-anchor':'middle','letter-spacing':.65});
 return (type,position=STAMP_MARK)=>{
  const valid=type==='done'||type==='review';
  g.setAttribute('data-document-stamp',valid?type:'none');
  g.setAttribute('display',valid?'inline':'none');
  if(!valid)return;
  const color=type==='done'?'#3e7560':'#a44e40';
  g.setAttribute('transform','translate('+position.x+' '+position.y+')');
  outline.setAttribute('stroke',color);inkBreak.setAttribute('stroke',color);word.setAttribute('fill',color);
  word.textContent=type==='done'?'DONE':'REVIEW';
 };
}
export function createMechanicalEffects({tubeLayer,fixtureLayer,anchors}){
 const families={};
 for(const kind of ['intake','outlet']){
  const route=kind==='intake'?anchors.intakeRoute:anchors.outboundRoute;
  const flow=add(tubeLayer,'g',{'data-mechanical-flow':kind,display:'none'});
  const rings=Array.from({length:4},()=>add(flow,'ellipse',{rx:5,ry:23,fill:'none',stroke:'#d2f8f2','stroke-width':1.8}));
  const mist=Array.from({length:7},()=>add(flow,'circle',{r:1.8,fill:'#c3ebe8'}));
  const at=kind==='intake'?{x:276,y:423,rotation:24}:{x:1152,y:478,rotation:-39};
  const valve=add(fixtureLayer,'g',{'data-mechanical-valve':kind,transform:'translate('+at.x+' '+at.y+') rotate('+at.rotation+')',display:'none'});
  // Two small opposed catches move away from the fixed rim, never cover a hand.
  const jaws=[-1,1].map(side=>add(valve,'g',{'data-catch-side':side}));
  for(const jaw of jaws){
   add(jaw,'rect',{x:-7,y:-2,width:14,height:4,rx:1.6,fill:'#b18b56',stroke:'#68482f','stroke-width':.6});
   add(jaw,'path',{d:'M-5 -1 H5',stroke:'#f6d7a3','stroke-width':.8});
  }
  const puff=add(fixtureLayer,'g',{'data-mechanical-vent':kind,display:'none','pointer-events':'none'});
  const particles=Array.from({length:5},()=>add(puff,'ellipse',{rx:5,ry:2.5,fill:'#d4eee9',opacity:0}));
  families[kind]={route,flow,rings,mist,valve,jaws,at,puff,particles,ventStart:null};
 }
 function valveAt(f,openness){
  f.valve.setAttribute('display','inline');
  f.jaws.forEach((jaw,i)=>jaw.setAttribute('transform','translate(0 '+((i?1:-1)*(12+openness*7))+')'));
 }
 function travel(kind,progress,reduced=false){
  const f=families[kind];if(!f)return;
  if(reduced||progress>=1){f.flow.setAttribute('display','none');f.valve.setAttribute('display','none');return;}
  f.flow.setAttribute('display','inline');
  for(let i=0;i<f.rings.length;i++){
   const q=progress-.07-i*.063,el=f.rings[i];
   el.setAttribute('display',q>=0?'inline':'none');
   if(q<0)continue;
   const pos=routePoint(f.route,q);
   el.setAttribute('transform','translate('+pos.x+' '+pos.y+') rotate('+pos.rotation+')');
   el.setAttribute('opacity',String(.39-i*.07));
  }
  for(let i=0;i<f.mist.length;i++){
   const q=progress-.045-i*.028,el=f.mist[i];
   el.setAttribute('display',q>=0?'inline':'none');
   if(q<0)continue;
   const pos=routePoint(f.route,q),a=pos.rotation*Math.PI/180,offset=Math.sin(i*2.3+progress*9)*15;
   el.setAttribute('cx',pos.x-Math.sin(a)*offset);el.setAttribute('cy',pos.y+Math.cos(a)*offset);
   el.setAttribute('opacity',String(.15-i*.012));
  }
  if(kind==='intake'&&progress>.76)valveAt(f,clamp((progress-.76)/.14));
  else if(kind==='outlet'&&progress<.25)valveAt(f,1-clamp(progress/.25));
  else f.valve.setAttribute('display','none');
 }
 function vent(kind,time,reduced=false){
  if(reduced)return;
  const f=families[kind];if(f)f.ventStart=time;
 }
 function tick(time,reduced=false){
  if(reduced){clear();return;}
  for(const f of Object.values(families)){
   const t=f.ventStart===null?2:(time-f.ventStart)/530;
   f.puff.setAttribute('display',t>=0&&t<1?'inline':'none');
   if(t<0||t>=1){f.ventStart=null;continue;}
   f.particles.forEach((el,i)=>{
    const spread=(i-2)*7,dx=(i-2)*9*t;
    el.setAttribute('cx',f.at.x+spread+dx);
    el.setAttribute('cy',f.at.y-10-23*t-i*1.4);
    el.setAttribute('rx',String(4+t*9));el.setAttribute('ry',String(2+t*4));
    el.setAttribute('opacity',String(.27*Math.sin(Math.PI*t)*(1-i*.09)));
   });
  }
 }
 function clear(){
  for(const f of Object.values(families)){f.ventStart=null;for(const el of [f.flow,f.valve,f.puff])el.setAttribute('display','none');}
 }
 function dispose(){clear();for(const f of Object.values(families))for(const el of [f.flow,f.valve,f.puff])el.remove();}
 return {travel,vent,tick,clear,dispose};
}
