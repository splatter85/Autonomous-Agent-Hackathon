import {propAtGrip,smoothstep} from './motion.js';
import {ceilingAim,ceilingHit,CEILING_IMPACT_DELAY_MS,mountCeilingImpact} from './ceiling-impact.mjs';

export const DESK_POP_DURATION_MS=4000;
export const DESK_POP_SHOT_MS=1850;
const NS='http://www.w3.org/2000/svg';
const clamp=x=>Math.max(0,Math.min(1,x));
const mix=(a,b,t)=>a+(b-a)*t;
const ramp=(t,a,b)=>smoothstep(clamp((t-a)/(b-a)));
const point=p=>Number.isFinite(p?.x)&&Number.isFinite(p?.y);
const joints=['Shoulder','Elbow','Wrist'];
const cuts=[{handX:-8,handY:3,trimX:-9,drift:75},{handX:0,handY:-5,trimX:0,drift:84},{handX:9,handY:6,trimX:9,drift:95}];
export const DESK_POP_VARIANTS=cuts.length;
function add(parent,tag,attrs){
  const n=parent.ownerDocument.createElementNS(NS,tag);
  for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));
  parent.append(n);return n;
}
function artFor(scene,id){
  const group=add(scene.propsLayer,'g',{'data-desk-pop-effects':id,'pointer-events':'none','aria-hidden':'true'});
  const prop=add(scene.storageLayer,'g',{'data-celebration':'desk-pop','data-hand-owned':'right',display:'none','pointer-events':'none'});
  const body=add(prop,'path',{d:'M-6 16 L-10 1 L-10 -39 Q-10 -45 -5 -45 H1 Q6 -45 6 -39 V-5 L11 1 L12 12 L4 12 V26 H-4Z',fill:'#53675e',stroke:'#c5bc9c','stroke-width':2});
  add(prop,'path',{d:'M-8 -37 H4 M-8 -31 H4',stroke:'#d6b46d','stroke-width':2.5});
  const tip=add(prop,'g',{'data-desk-pop-muzzle':'',transform:'translate(-2 -45)'});
  const flash=add(tip,'g',{'data-pop-puff':'',opacity:0});
  add(flash,'path',{d:'M0 0 L-13 -12 L-7 -14 L-12 -31 L-3 -24 L1 -42 L6 -24 L16 -31 L11 -14 L19 -14 L9 -5Z',fill:'#ffad50',stroke:'#9d6337','stroke-width':1.35,'stroke-linejoin':'round'});
  add(flash,'path',{d:'M0 -1 L-6 -13 L-2 -12 L1 -29 L5 -16 L10 -20 L6 -7Z',fill:'#fff3bd'});
  // Independent of the recoiling prop: the smoke begins at the witnessed muzzle.
  const smoke=add(group,'g',{'data-desk-pop-smoke':'',display:'none',style:'filter: blur(1.5px)'});
  const smokePuffs=[0,1,2].map((_,i)=>add(smoke,'ellipse',{cx:0,cy:0,rx:4+i,ry:3+i*.6,fill:'#d8d8cb',opacity:0}));
  // The loose casing crosses the foreground wrist, below the scene's status labels.
  const casing=add(scene.armLayer,'g',{'data-desk-pop-casing':'',display:'none','pointer-events':'none','aria-hidden':'true'});
  add(casing,'rect',{x:-6,y:-2.7,width:12,height:5.4,rx:1.7,fill:'#ddbd70',stroke:'#705730','stroke-width':1.1});
  add(casing,'path',{d:'M-3.8 -2.4 V2.4 M-1 -1.4 H3.7',fill:'none',stroke:'#f6dea0','stroke-width':1.0});
  return {group,prop,body,tip,flash,smoke,smokePuffs,casing,remove(){prop.remove();casing.remove();group.remove();}};
}
function solvePose(side,target,base,resolve){
  let best=null;
  for(const angle of [target.angle,0,50,-50,100,-100]){
    const candidate=resolve(side,{...target,angle},base);
    if(candidate?.pose&&Number.isFinite(candidate.error)&&(!best||candidate.error<best.error))best=candidate;
    if(best?.error<=1.6)break;
  }
  if(!best||best.error>2.5)return null;
  const key=side+'Contact';
  if(best.pose[key])return {[key]:{...best.pose[key]}};
  return Object.fromEntries(joints.map(j=>[side+j,best.pose[side+j]??base[side+j]??0]));
}
function armPlan(side,rest,targets,base,resolve){
  const ready=solvePose(side,targets[0],base,resolve);
  if(!ready)return null;
  const rebound=solvePose(side,targets[1],{...base,...ready},resolve);
  if(!rebound)return null;
  const key=side+'Contact';
  const idle=ready[key]?{[key]:{...rest}}:Object.fromEntries(joints.map(j=>[side+j,base[side+j]??0]));
  return {side,key,idle,ready,rebound};
}
function sampleArm({side,key,idle,ready,rebound},lift,kick){
  if(ready[key]){
    const a=idle[key],b=ready[key],c=rebound[key];
    const turn=(from,to)=>((to-from+540)%360)-180;
    return {[key]:{x:mix(a.x,b.x,lift)+(c.x-b.x)*kick,y:mix(a.y,b.y,lift)+(c.y-b.y)*kick,
      angle:a.angle+turn(a.angle,b.angle)*lift+turn(b.angle,c.angle)*kick}};
  }
  return Object.fromEntries(joints.map(j=>{
    const k=side+j;return [k,mix(idle[k],ready[k],lift)+(rebound[k]-ready[k])*kick];
  }));
}
function stage(t,shotAge){
  if(t<760)return 'Raise the prop';
  if(shotAge===null)return t<2800?'Hold the pose':'Lower the prop';
  if(shotAge<115)return 'Flash and recoil';
  if(shotAge<380)return 'Recover as the ceiling flakes';
  return t<2800?'Watch the falling chips':'Lower the prop';
}
function witness(svg,art){
  if(svg.ownerDocument.hidden||!art.prop.isConnected||!svg.contains(art.prop))return null;
  const win=svg.ownerDocument.defaultView;
  for(let n=art.body;n;n=n.parentElement){
    const style=win.getComputedStyle(n);
    if(style.display==='none'||style.visibility!=='visible'||Number(style.opacity)===0)return null;
  }
  const rect=art.body.getBoundingClientRect(),m=art.tip.getCTM(),s=svg.getCTM();
  if(!(rect.width>0&&rect.height>0&&m&&s))return null;
  const v=s.inverse().multiply(m);
  const origin={x:v.e,y:v.f},forward={x:v.e-v.c,y:v.f-v.d};
  if(!point(origin)||!point(forward))return null;
  return {origin,forward,casingStart:{x:v.e+v.a*6+v.c*20,y:v.f+v.b*6+v.d*20}};
}

export function createDeskPopPerformance({scene,svg,onCue=()=>{},onShot=()=>{},cancelCues=()=>{}}){
  let active=null,disposed=false;
  function cancel(){
    if(!active)return;
    const prior=active;active=null;prior.art.remove();cancelCues(prior.prefix);
  }
  function begin({id,character,room,start,basePose={},attachments,resolveContact,variant=0,preview=false}={}){
    if(disposed||active||typeof id!=='string'||!id||!Number.isFinite(start)||!point(attachments?.right?.grip)||
      !point(attachments?.left?.grip)||!attachments.right.layer||!attachments.left.layer||typeof resolveContact!=='function')return false;
    const v=Number.isSafeInteger(variant)?((variant%cuts.length)+cuts.length)%cuts.length:0,cut=cuts[v];
    const low=character==='atlas',x=(low?938:934)+cut.handX,y=(low?467:395)+cut.handY;
    const right=armPlan('right',attachments.right.grip,[{x,y,angle:low?-42:-70},{x:x+7,y:y+16,angle:low?-34:-61}],basePose,resolveContact);
    const left=armPlan('left',attachments.left.grip,[{x:661,y:521,angle:15},{x:649,y:526,angle:27}],basePose,resolveContact);
    if(!right||!left)return false;
    const edge=ceilingAim(room);
    active={id,character,room,start,preview:!!preview,variant:v,cut,right,left,edge,target:{x:edge.x+cut.trimX,y:edge.y},
      elapsedMs:0,shot:null,impact:false,fallout:null,flashOpacity:0,casing:null,art:artFor(scene,id),prefix:'desk-pop-'+id+'-'};
    return true;
  }
  function snapshot(){
    if(!active)return null;
    const s=active,p=s.shot,age=p?s.elapsedMs-p.elapsedMs:null;
    return {id:s.id,character:s.character,room:s.room,variant:s.variant,preview:s.preview,start:s.start,elapsedMs:s.elapsedMs,
      stage:stage(s.elapsedMs,age),fired:!!p,shotTime:p?.time??null,shotElapsedMs:p?.elapsedMs??null,shotAge:age,
      origin:p?{...p.origin}:null,forward:p?{...p.forward}:null,hit:p?{...p.hit}:null,
      impact:s.impact,flashOpacity:s.flashOpacity,casing:s.casing?{...s.casing}:null};
  }
  function sample(time){
    if(!active)return {pose:{},stage:null};
    const s=active;if(Number.isFinite(time))s.elapsedMs=Math.max(s.elapsedMs,time-s.start);
    const t=s.elapsedMs;if(t>=DESK_POP_DURATION_MS){cancel();return {pose:{},stage:null};}
    const age=s.shot?t-s.shot.elapsedMs:null;
    const lift=ramp(t,0,850)*(1-ramp(t,2780,3840));
    const kick=age===null?0:ramp(age,0,87)*(1-ramp(age,98,360));
    return {stage:stage(t,age),pose:{...sampleArm(s.right,lift,kick),...sampleArm(s.left,lift,kick),
      rightGrip:'capsule',rightGripAmount:lift,leftGrip:'open',leftGripAmount:0,
      rightArmDepth:'front',leftArmDepth:'front',gazeX:.27*lift,gazeY:-.50*lift,
      ...(s.character==='aureus'?{}:{expression:age===null?'focused':'surprised'})}};
  }
  function updateContacts(attachments){
    const s=active;if(!s)return;
    const right=attachments?.right;
    if(!point(right?.grip)||!right.layer||!point(attachments?.left?.grip)||!attachments.left.layer){cancel();return;}
    const {art,elapsedMs:t,target}=s;
    if(art.prop.parentNode!==right.layer)right.layer.append(art.prop);
    const visible=t>=180&&t<3700;
    art.prop.setAttribute('display',visible?'inline':'none');
    const angle=Math.atan2(target.x-right.grip.x,right.grip.y-target.y)*180/Math.PI;
    const at=propAtGrip(right.grip,{point:{x:-2,y:8},rotation:angle});
    art.prop.setAttribute('transform','translate('+at.x+' '+at.y+') rotate('+at.rotation+')');
    if(!s.shot&&visible&&t>=DESK_POP_SHOT_MS&&t<2780){
      const m=witness(svg,art),hit=m&&ceilingHit(m.origin,m.forward,s.edge);
      if(m&&hit){
        s.shot={...m,hit,elapsedMs:t,time:s.start+t};
        art.flash.setAttribute('opacity',1);s.flashOpacity=1;
        onShot({id:s.id,time:s.shot.time,origin:{...m.origin},forward:{...m.forward},hit:{...hit},variant:s.variant,
          preview:s.preview,character:s.character,room:s.room});
        if(active!==s)return;
        onCue('desk-pop',{id:s.prefix+'flash',x:m.origin.x,decorative:true});
        if(active!==s)return;
      }
    }
    if(!s.shot)return;
    const p=s.shot,age=t-p.elapsedMs;
    s.flashOpacity=1-clamp(age/140);art.flash.setAttribute('opacity',s.flashOpacity);
    art.flash.setAttribute('transform','scale('+(1+.22*ramp(age,0,140))+')');
    art.smoke.setAttribute('display',age<1050?'inline':'none');
    if(age<1050){
      art.smoke.setAttribute('transform','translate('+p.origin.x+' '+p.origin.y+')');
      art.smokePuffs.forEach((node,i)=>{
        const u=clamp((age-i*85)/850);
        node.setAttribute('transform','translate('+(i*2+Math.sin(u*4+i)*3)+' '+(-u*30)+') rotate('+(u*(i%2?20:-16))+') scale('+(.35+u*1.25)+')');
        node.setAttribute('opacity',Math.sin(Math.PI*u)*.28);
      });
    }
    if(age<780){
      const u=clamp(age/780),x=p.casingStart.x+s.cut.drift*u,y=p.casingStart.y-87*u+148*u*u;
      s.casing={visible:true,x,y,angle:18+(360+30*s.variant)*u};
      art.casing.setAttribute('display','inline');art.casing.setAttribute('transform','translate('+x+' '+y+') rotate('+s.casing.angle+')');
      art.casing.setAttribute('opacity',1-ramp(u,.77,1));
    }else if(!s.casing||s.casing.visible){
      s.casing={visible:false};art.casing.setAttribute('display','none');
    }
    const impactAge=age-CEILING_IMPACT_DELAY_MS;
    if(impactAge<0)return;
    if(!s.impact&&impactAge<1560){
      s.impact=true;s.fallout=mountCeilingImpact(art.group,p.hit);
      if(impactAge<160)onCue('desk-pop-impact',{id:s.prefix+'trim',follows:s.prefix+'flash',x:p.hit.x,decorative:true});
      if(active!==s)return;
    }
    s.fallout?.sample(impactAge);
  }
  return {begin,sample,updateContacts,snapshot,cancel,dispose(){disposed=true;cancel();}};
}
