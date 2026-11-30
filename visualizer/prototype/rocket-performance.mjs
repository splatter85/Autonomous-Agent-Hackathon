// Fictional, decorative one-rocket performance; no work-state ownership.
import {makePlan,sampleArm} from './office-stories.mjs';
import {smoothstep} from './motion.js';
const NS='http://www.w3.org/2000/svg',clamp=t=>Math.max(0,Math.min(1,t));
const ease=(t,a,b)=>smoothstep(clamp((t-a)/(b-a)));
export const ROCKET_MS=4800,LAUNCH_MS=2800,REPORT_MS=3300;
const add=(p,tag,attrs={})=>{const e=p.ownerDocument.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));p.append(e);return e;};
const show=(e,b)=>e.setAttribute('display',b?'inline':'none');
const at=(x,y,angle=0)=>({x,y,angle});
const place=(e,p,point,rotation=0)=>{if(e.parentNode!==p)p.append(e);e.setAttribute('transform','translate('+point.x+' '+point.y+') rotate('+rotation+')');};
const stageAt=t=>t<790?'Retrieve props':t<1300?'Raise props':t<1750?'Ignition effect':t<LAUNCH_MS?'Anticipation':t<REPORT_MS?'Rocket flies':t<3800?'Sharp report':'Return to rest';
const rightPath=[[0,'rest'],[350,'clear'],[650,'storage'],[790,'storage'],[1300,'ready'],[2050,'ready'],[2650,'launch'],[3400,'launch'],[4200,'clear'],[4650,'rest']];
const leftPath=[[0,'rest'],[350,'clear'],[650,'storage'],[790,'storage'],[1300,'light'],[1750,'light'],[2100,'clear'],[2500,'storage'],[2700,'storage'],[3200,'rest']];
export function createRocketPerformance({scene,onCue=()=>{},cancelCues=()=>{}}){
 let s=null;
 function cancel(){if(!s)return;for(const n of [s.rocket,s.lighter,s.effects])n.remove();cancelCues(s.prefix);s=null;}
 function begin({id,character,start,basePose,attachments,resolveContact}){
  if(s||!Number.isFinite(start)||!attachments?.right?.grip||!attachments?.left?.grip||!attachments?.right?.layer||!attachments?.left?.layer||typeof resolveContact!=='function')return false;
  const low=character==='atlas'||character==='aureus',x=low?843:810,y=low?503:482;
  const mark={pixel:[898,443,70],nexus:[945,412,110],atlas:[962,466,125],aureus:[940,455,125]}[character]??[898,443,70];
  const right=makePlan('right',{clear:at(900,486),storage:at(903,573),ready:at(x,y,low?125:45),launch:at(...mark)},basePose,attachments,resolveContact);
  const left=makePlan('left',{clear:at(673,488),storage:at(641,577),light:at(x-27,y+34,low?-75:110)},basePose,attachments,resolveContact);
  if(!right||!left)return false;
  const rocket=add(scene.storageLayer,'g',{'data-celebration':'fireworks','data-rocket':'','data-hand-owned':'right',display:'none'});
  add(rocket,'path',{d:'M0 0 L0 34',stroke:'#c49c6a','stroke-width':3,'stroke-linecap':'round'});
  add(rocket,'rect',{x:-7,y:-47,width:14,height:42,rx:2,fill:'#bd4842',stroke:'#572b29','stroke-width':1.5});
  add(rocket,'path',{d:'M-9 -47 L0 -60 L9 -47Z',fill:'#e0b762',stroke:'#6e4f34','stroke-width':1.3});
  add(rocket,'path',{d:'M-6 -40 L6 -29 M-6 -23 L6 -12',stroke:'#f5cf83','stroke-width':3});
  const lighter=add(scene.storageLayer,'g',{'data-rocket-lighter':'','data-hand-owned':'left',display:'none'});
  add(lighter,'rect',{x:-9,y:-16,width:18,height:32,rx:3,fill:'#b68d52',stroke:'#443a32','stroke-width':1.6});
  add(lighter,'rect',{x:-9,y:-23,width:18,height:9,rx:2,fill:'#646a6c',stroke:'#33383a','stroke-width':1.2});
  const flame=add(lighter,'path',{d:'M0 -23 Q-13 -32 0 -47 Q10 -33 0 -23Z',fill:'#ffae4e',stroke:'#ffe7a0','stroke-width':1.5,opacity:0});
  const effects=add(scene.propsLayer,'g',{'data-rocket-effects':'','pointer-events':'none'});
  const trail=add(effects,'path',{d:'',fill:'none',stroke:'#d9cbb7','stroke-width':5,'stroke-linecap':'round',opacity:0});
  const plume=add(effects,'g',{'data-rocket-smoke':'',opacity:0});
  for(const [cx,cy,r] of [[-7,3,10],[7,-4,11],[0,0,14]])add(plume,'circle',{cx,cy,r,fill:'#d9cabe',opacity:.38});
  const burst=add(effects,'g',{'data-firework-burst':'0',opacity:0});
  const core=add(burst,'circle',{r:11,fill:'#fff9e6',stroke:'#ffb54d','stroke-width':3});
  for(let i=0;i<12;i++){const a=i*Math.PI/6,r=25+(i%3)*5;add(burst,'path',{d:'M'+(Math.cos(a)*7)+' '+(Math.sin(a)*7)+' L'+(Math.cos(a)*r)+' '+(Math.sin(a)*r),fill:'none',stroke:i%3===0?'#f3a448':'#fff1c5','stroke-width':2.9,'stroke-linecap':'round'});}
  for(let i=0;i<7;i++){const a=i*Math.PI*2/7;add(burst,'circle',{cx:Math.cos(a)*38,cy:Math.sin(a)*38,r:1.9,fill:'#ffc469'});}
  const spark=add(effects,'circle',{r:3,fill:'#fff3af',opacity:0});
  s={id,character,start,right,left,rocket,lighter,flame,effects,trail,plume,burst,core,spark,t:0,origin:null,cued:false,lit:false,prefix:'rocket-'+id+'-'};
  return true;
 }
 function sample(time){
  if(!s)return {pose:{},stage:null};
  const t=s.t=Math.max(s.t,time-s.start);
  if(t>=ROCKET_MS){cancel();return {pose:{},stage:null};}
  const r=ease(t,650,1000)*(1-ease(t,LAUNCH_MS,LAUNCH_MS+180));
  const l=ease(t,650,1000)*(1-ease(t,2400,2700));
  const stage=stageAt(t);
  return {stage,pose:{...sampleArm('right',s.right,rightPath,t),...sampleArm('left',s.left,leftPath,t),rightGrip:'capsule',leftGrip:'pen',rightGripAmount:r,leftGripAmount:l,rightArmDepth:'front',leftArmDepth:'front',gazeX:.12+.62*ease(t,LAUNCH_MS,REPORT_MS),gazeY:-.76*ease(t,LAUNCH_MS,REPORT_MS),...(s.character==='aureus'?{}:{expression:t>=REPORT_MS?'delighted':'focused'})}};
 }
 function updateContacts(a){
  if(!s)return;
  if(!a?.right?.layer||!a?.left?.layer||![a.right.grip?.x,a.right.grip?.y,a.left.grip?.x,a.left.grip?.y].every(Number.isFinite)){cancel();return;}
  const t=s.t,r=a.right.grip,l=a.left.grip;
  show(s.rocket,t>=790&&t<REPORT_MS);show(s.lighter,t>=790&&t<2700);
  place(s.lighter,a.left.layer,l,30);
  s.flame.setAttribute('opacity',t>=1400&&t<1750?1:0);
  if(!s.lit&&t>=1400&&t<1550){s.lit=true;onCue('office-lighter',{id:s.prefix+'light',x:l.x,decorative:true,intensity:.55});if(!s)return;}
  if(t<LAUNCH_MS){
   place(s.rocket,a.right.layer,r,0);
   s.spark.setAttribute('cx',r.x-7);s.spark.setAttribute('cy',r.y-12);
   s.spark.setAttribute('opacity',t>=1550?(0.55+0.45*Math.sin(t*.035)**2):0);
  }else{
   if(!s.origin)s.origin={x:r.x,y:r.y};
   if(!s.cued&&t<LAUNCH_MS+120){s.cued=true;onCue('fireworks',{id:s.prefix+'flight',x:s.origin.x,decorative:true,intensity:1});if(!s)return;}
   s.spark.setAttribute('opacity',0);
   const u=clamp((t-LAUNCH_MS)/(REPORT_MS-LAUNCH_MS)),x=s.origin.x+85*u,y=s.origin.y-250*u;
   place(s.rocket,s.effects,at(x,y),16*u);
   s.trail.setAttribute('d','M'+s.origin.x+' '+(s.origin.y-6)+' Q'+(s.origin.x+30*u)+' '+(s.origin.y-70*u)+' '+x+' '+(y+12));
   s.trail.setAttribute('opacity',.65*(1-ease(t,REPORT_MS,REPORT_MS+500)));
   const b=clamp((t-REPORT_MS)/500);
   s.burst.setAttribute('transform','translate('+(s.origin.x+85)+' '+(s.origin.y-250)+' ) scale('+(.68+.85*b)+')');
   s.plume.setAttribute('transform','translate('+(s.origin.x+85+13*b)+' '+(s.origin.y-250+9*b)+' ) scale('+(.5+1.3*b)+')');
   s.plume.setAttribute('opacity',t>=REPORT_MS?(1-b)*.55:0);
   s.burst.setAttribute('opacity',t>=REPORT_MS?1-b:0);
   s.core.setAttribute('opacity',1-ease(t,REPORT_MS,REPORT_MS+140));
  }
 }
 function snapshot(){return s?{id:s.id,elapsedMs:s.t,stage:stageAt(s.t),launched:!!s.origin,reported:!!s.origin&&s.t>=REPORT_MS}:null;}
 return {begin,sample,updateContacts,snapshot,cancel,dispose:cancel};
}
