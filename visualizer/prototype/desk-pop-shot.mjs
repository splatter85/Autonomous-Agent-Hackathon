import {propAtGrip,smoothstep} from './motion.js';
import {ceilingAim,ceilingHit,CEILING_IMPACT_DELAY_MS,CEILING_FALLOUT_MS,mountCeilingImpact} from './ceiling-impact.mjs';
import {planPistolReach,samplePistolReach} from './celebration-reach.mjs';

export const DESK_POP_DURATION_MS=4000;
export const DESK_POP_SHOT_MS=1850;
export const DESK_POP_FLOOR_MS=820;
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
function artFor(scene,id,character){
  const group=add(scene.propsLayer,'g',{'data-desk-pop-effects':id,'pointer-events':'none','aria-hidden':'true'});
  const prop=add(scene.storageLayer,'g',{'data-celebration':'desk-pop','data-hand-owned':'right',display:'none','pointer-events':'none'});
  // A stylized underside hand view uses the actual wrist-to-grip vector.
  const finish={pixel:['#edf0ed','#aab1af','#34393c'],nexus:['#ccd2d4','#889399','#3b4347'],atlas:['#9caeaf','#637b80','#263b3e'],aureus:['#c8a35e','#876734','#473623']}[character]??['#edf0ed','#aab1af','#34393c'];
  const palette={pixel:['#fffdf5','#bdc8c9','#778386'],nexus:['#ecf2f4','#9baab0','#536069'],atlas:['#d1e0db','#8aabae','#354b54'],aureus:['#e8cb83','#a47b3e','#574023']}[character]??['#fffdf5','#bdc8c9','#778386'];
  const handDefs=add(prop,'defs',{}),handId='palm-finish-'+id;
  const handGrad=add(handDefs,'linearGradient',{id:handId,x1:'0%',x2:'100%',y1:'15%',y2:'85%'});
  for(const [offset,color] of [[0,palette[2]],[.25,palette[0]],[.55,palette[1]],[1,palette[2]]])add(handGrad,'stop',{offset,'stop-color':color});
  const surface='url(#'+handId+')';
  const rearHand=add(prop,'g',{'data-pistol-palm':'',opacity:0});
  const palm=add(rearHand,'path',{fill:surface,stroke:finish[2],'stroke-width':2,'stroke-linejoin':'round'});
  const palmInset=add(rearHand,'path',{fill:'none',stroke:finish[1],'stroke-width':2.2,'stroke-linecap':'round'});
  const wristRing=add(rearHand,'g',{'data-pistol-wrist-anchor':''});
  add(wristRing,'circle',{r:9.8,fill:finish[2],stroke:palette[1],'stroke-width':1.2});
  add(wristRing,'circle',{r:6.7,fill:surface,stroke:finish[2],'stroke-width':1.1});
  add(wristRing,'circle',{r:2.7,fill:finish[2],stroke:palette[0],'stroke-width':.8});
  const palmPanel=add(rearHand,'path',{fill:'none',stroke:palette[0],'stroke-width':1.2,'stroke-linecap':'round',opacity:.8});
  // Paint-only projection of the inert office-stage prop. Narrow the
  // broad flat side and paint a separate trailing plane, so the raised
  // sightline reads three-quarter from behind instead of a sideways card.
  function paint(name,stops,bevel=false){
    const idName='stage-pop-'+name+'-'+id;
    const grad=add(handDefs,'linearGradient',{
      id:idName,x1:'0%',y1:bevel?'100%':'8%',x2:'100%',y2:bevel?'0%':'25%'});
    for(const [offset,c] of stops)add(grad,'stop',{offset,'stop-color':c});
    return 'url(#'+idName+')';
  }
  const shellPaint=paint('shell',[[0,'#282c2d'],[.16,'#777b74'],[.41,'#424746'],[.75,'#2c3333'],[1,'#202625']]);
  const edgePaint=paint('edge',[[0,'#201f1e'],[.24,'#676763'],[.55,'#46494a'],[1,'#242a2b']],true);
  const backingPaint=paint('back',[[0,'#272c2b'],[.17,'#7c8073'],[.48,'#555c56'],[.82,'#454c4a'],[1,'#222a2b']]);
  const varnish=paint('handle',[[0,'#38291f'],[.28,'#9c6d46'],[.58,'#825136'],[.84,'#61432e'],[1,'#372a24']]);
  const shade=paint('hold',[[0,'#222120'],[.48,'#302820'],[1,'#191b1b']],true);
  const body=add(prop,'path',{d:'M-15 -57 L-9 -62 L7 -62 L12 -57 L11 -12 L16 -7 L15 0 L21 5 L41 14 Q45 16 43 20 L38 35 L32 37 L8 27 L-3 15 L-11 15 L-11 9 L-15 8Z',
    fill:'#212727',stroke:'#141918','stroke-width':1.65,'stroke-linejoin':'round'});
  const nearShell=add(prop,'g',{'data-stage-prop-surface':'side'});
  add(nearShell,'path',{d:'M-14 -57 L-8 -61 L3 -61 L5 -57 L5 -12 L9 -6 L8 3 L14 9 L9 16 L-4 14 L-10 8 L-14 7Z',
    fill:shellPaint});
  add(nearShell,'path',{d:'M-12.5 -55 V5 M-11.5 -56 H3',fill:'none',stroke:'#d4d1bd',
    'stroke-width':.82,opacity:.5,'stroke-linecap':'round'});
  add(nearShell,'path',{d:'M-10 -53 V2 M-8.6 3.4 L-2 5 M-8.2 -11 H2.5',
    fill:'none',stroke:'#a6ada1','stroke-width':.64,opacity:.33,'stroke-linecap':'round'});
  add(nearShell,'path',{d:'M-9 6 L2 6 L3.6 9 L-8 9Z',fill:'#9b9174',opacity:.52});
  const backShell=add(prop,'g',{'data-stage-prop-surface':'rear'});
  add(backShell,'path',{d:'M-.9 -57 L6 -61 L11 -57 L10 -12 L14.8 -7 L14 0 L19 5 L13 10 L6.5 5 L5.2 -4 L1.9 -10Z',
    fill:backingPaint,stroke:'#262b29','stroke-width':.9,'stroke-linejoin':'round'});
  add(backShell,'path',{d:'M-14.2 -57 L-7.8 -62 L6.5 -62 L11 -57 L6.5 -56 L2.1 -58 L-12.9 -55.8Z',
    fill:edgePaint,stroke:'#282c2b','stroke-width':.65,'stroke-linejoin':'round'});
  add(backShell,'path',{d:'M9.8 -54 L9.2 -13 L13.2 -7.8 M-11.5 -57.4 L-7.2 -61 L5.4 -61',
    fill:'none',stroke:'#c6c6b6','stroke-width':.89,opacity:.49,'stroke-linecap':'round'});
  add(backShell,'path',{d:'M4.8 -54 L4.6 -17 Q4.4 -13 8 -9',
    fill:'none',stroke:'#1e2424','stroke-width':1.25,opacity:.66,'stroke-linecap':'round'});
  add(backShell,'path',{d:'M1.15 -54 L2.7 -19 L3.5 -13 M4 -8 L7 -5',
    fill:'none',stroke:'#d8d3bc','stroke-width':.6,opacity:.4,'stroke-linecap':'round'});
  // Not drawn as mechanical controls: just molded front and back faces
  // of the fictional prop's external silhouette and its smooth hand rest.
  add(prop,'path',{d:'M9 -27 Q16 -27 23 -24 Q27 -21 26 -14 L25 -8 Q23 -1 15 1 L11.5 1.5 L10 -1.5 Q19 -2 21 -7 L22 -15 Q23 -21 17 -22 L10 -24Z',
    fill:edgePaint,stroke:'#202624','stroke-width':1,'stroke-linejoin':'round'});
  add(prop,'path',{d:'M13 -25 Q20 -26 23 -22 L23.8 -18 M13 -.7 Q21 -2.5 23 -7.2',
    fill:'none',stroke:'#a8aba0','stroke-width':.73,opacity:.54,'stroke-linecap':'round'});
  const gripShell='M8 8 L34 14 Q39 16 37 23 L33.5 34 L10 25 L2 15Z';
  add(prop,'path',{d:'M15 5 L41 14 L43.2 18 L38 35 L32 37 L33.5 34 L37 22 L34 16 L8 8Z',
    fill:edgePaint,stroke:'#242724','stroke-width':1,'stroke-linejoin':'round'});
  add(prop,'path',{d:gripShell,fill:varnish,stroke:'#392e27','stroke-width':1,'stroke-linejoin':'round'});
  add(prop,'path',{d:'M7 11 L32 17 Q34 18 33 21 L29 28 M12 13 Q20 17 26 18 M11 16 Q17 18 22 19',
    fill:'none',stroke:'#cd9863','stroke-width':.72,opacity:.58,'stroke-linecap':'round'});
  add(prop,'path',{d:'M14 24 L32 32 M34.5 33 L38 23 M38 19 L36.7 17.4',
    fill:'none',stroke:'#261f1c','stroke-width':1.1,opacity:.76,'stroke-linecap':'round'});
  const clipId='stage-pop-hold-'+id;
  const contactClip=add(handDefs,'clipPath',{id:clipId});
  add(contactClip,'path',{d:gripShell});
  const contact=add(prop,'g',{'data-stage-prop-hand-shade':'',opacity:0,'clip-path':'url(#'+clipId+')'});
  add(contact,'ellipse',{cx:16.5,cy:17,rx:9,ry:6.1,transform:'rotate(28 16.5 17)',fill:shade});
  add(contact,'ellipse',{cx:26.5,cy:24,rx:10,ry:6.8,transform:'rotate(25 26.5 24)',fill:shade});
  const fingers=add(prop,'g',{'data-pistol-underside-digits':'',opacity:0});
  // Short projected knuckle plates, separated by dark hinge gaps.
  const digits=[];
  for(const [i,x,y] of [[0,9,11],[1,15,16],[2,21,21],[3,27,26]]){
    if(character==='atlas'&&i===3)continue;
    const digit=add(fingers,'g',{'data-pistol-digit':i}),w=character==='pixel'?5:4.5;
    add(digit,'path',{d:'M-'+w+' -3 Q-8 -1 -6 3 L2 6 Q6 5 6 1 L2 -2Z',fill:surface,stroke:finish[2],'stroke-width':1.15});
    add(digit,'circle',{cx:3,cy:2,r:2,fill:finish[2],stroke:palette[1],'stroke-width':.7});
    add(digit,'path',{d:'M4 0 Q7 -1 9 2 L11 5 Q8 8 5 5Z',fill:surface,stroke:finish[2],'stroke-width':.85});
    add(digit,'path',{d:'M-4 -1 L0 1',fill:'none',stroke:palette[0],'stroke-width':1.1,'stroke-linecap':'round'});
    digits.push({node:digit,x,y,i});
  }
  const thumb=add(fingers,'g',{'data-pistol-thumb':''});
  add(thumb,'path',{d:'M-6 2 Q-8 -4 -3 -6 L6 -4 Q10 -1 8 3 L2 7Z',fill:surface,stroke:finish[2],'stroke-width':1.1});
  add(thumb,'circle',{cx:-2,cy:0,r:2.3,fill:finish[2],stroke:palette[1],'stroke-width':.8});
  const tip=add(prop,'g',{'data-desk-pop-muzzle':'',transform:'translate(-2 -61)'});
  const flash=add(tip,'g',{'data-pop-puff':'',opacity:0});
  const defs=add(group,'defs',{}),grad=add(defs,'radialGradient',{id:'desk-pop-light-'+id});
  for(const [offset,color,opacity] of [[0,'#fffdf3',.9],[.24,'#ffe7ad',.65],[.6,'#ffae4e',.21],[1,'#ff9d47',0]])add(grad,'stop',{offset,'stop-color':color,'stop-opacity':opacity});
  add(flash,'ellipse',{cy:-19,rx:41,ry:55,fill:'url(#desk-pop-light-'+id+')'});
  add(flash,'path',{d:'M0 1 L-12 -5 L-24 -13 L-8 -14 L-17 -27 L-4 -21 L0 -45 L7 -23 L17 -34 L11 -16 L29 -13 L12 -6Z',fill:'#ffbd62','stroke-linejoin':'round'});
  add(flash,'path',{d:'M0 1 L-10 -8 L-17 -13 L-5 -13 L0 -35 L5 -17 L15 -11 L7 -6Z',fill:'#fff3c4'});
  add(flash,'path',{d:'M0 0 L-5 -9 L0 -21 L6 -10Z',fill:'#fffef5'});
  // Independent of the recoiling prop: the smoke begins at the witnessed muzzle.
  const smoke=add(group,'g',{'data-desk-pop-smoke':'',display:'none',style:'filter: blur(1.5px)'});
  const smokePuffs=[0,1,2].map((_,i)=>add(smoke,'ellipse',{cx:0,cy:0,rx:4+i,ry:3+i*.6,fill:'#d8d8cb',opacity:0}));
  // The loose casing crosses the foreground wrist, below the scene's status labels.
  const casing=add(scene.armLayer,'g',{'data-desk-pop-casing':'',display:'none','pointer-events':'none','aria-hidden':'true'});
  add(casing,'rect',{x:-6,y:-2.7,width:12,height:5.4,rx:1.7,fill:'#ddbd70',stroke:'#705730','stroke-width':1.1});
  add(casing,'path',{d:'M-3.8 -2.4 V2.4 M-1 -1.4 H3.7',fill:'none',stroke:'#f6dea0','stroke-width':1.0});
  return {group,prop,body,nearShell,contact,tip,flash,smoke,smokePuffs,casing,rearHand,palm,palmInset,palmPanel,wristRing,fingers,digits,thumb,remove(){prop.remove();casing.remove();group.remove();}};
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
  if(t<1100)return 'Raise the prop';
  if(shotAge===null)return t<2800?'Hold the pose':'Lower the prop';
  if(shotAge<115)return 'Flash and recoil';
  if(shotAge<CEILING_IMPACT_DELAY_MS+80)return 'Recover after the flash';
  if(t>=2800)return 'Lower the prop';
  if(shotAge>=DESK_POP_FLOOR_MS)return 'Check the floor';
  return shotAge<620?'Watch the falling fragments':'Fine dust starts to drift';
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
    const mark={pixel:[934,375,110],nexus:[966,282,110],atlas:[970,415,150],aureus:[995,334,110]}[character]??[934,375,110];
    const x=mark[0]+cut.handX,y=mark[1]+cut.handY,angle=mark[2];
    const right=armPlan('right',attachments.right.grip,[{x,y,angle},{x:x+7,y:y+16,angle:angle+9}],basePose,resolveContact);
    const left=armPlan('left',attachments.left.grip,[{x:661,y:521,angle:15},{x:649,y:526,angle:27}],basePose,resolveContact);
    if(!right||!left)return false;
    const edge=ceilingAim(room);
    active={id,character,room,start,preview:!!preview,variant:v,cut,right,left,edge,target:{x:edge.x+cut.trimX,y:edge.y},
      nativeReach:planPistolReach(right,attachments.right,character),elapsedMs:0,shot:null,impact:false,fallout:null,flashOpacity:0,casing:null,
      floorContact:false,art:artFor(scene,id,character),prefix:'desk-pop-'+id+'-'};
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
    const lift=ramp(t,0,1100)*(1-ramp(t,2780,3840));
    const kick=age===null?0:ramp(age,0,44)*(1-ramp(age,68,290));
    const glance=age===null?0:ramp(age,490,880)*(1-ramp(age,1150,1670));
    return {stage:stage(t,age),pose:{...(s.nativeReach?samplePistolReach(s.nativeReach,lift,kick):sampleArm(s.right,lift,kick)),...sampleArm(s.left,lift,kick),
      rightGrip:'pistol',rightGripAmount:lift,leftGrip:'open',leftGripAmount:0,
      ...(s.character==='aureus'?{leftCelebrationLinkScale:1+.15*(1-lift)}:{}),
      rightArmDepth:'front',leftArmDepth:'front',gazeX:.27*lift+.45*glance,gazeY:-.50*lift+1.1*glance,tilt:9*glance,
      ...(s.character==='aureus'?{}:{expression:age===null?'focused':age<490?'surprised':age<1140?'curious':'delighted'})}};
  }
  function updateContacts(attachments){
    const s=active;if(!s)return;
    const right=attachments?.right;
    if(!point(right?.grip)||!right.layer||!point(attachments?.left?.grip)||!attachments.left.layer){cancel();return;}
    const {art,elapsedMs:t,target}=s;
    if(art.prop.parentNode!==right.layer)right.layer.append(art.prop);
    const visible=t>=180&&t<3840;
    art.prop.setAttribute('display',visible?'inline':'none');
    art.prop.setAttribute('opacity',ramp(t,180,340)*(1-ramp(t,3550,3840)));
    const dx=target.x-right.grip.x,dy=right.grip.y-target.y;
    const size=1.25;
    const angle=(Math.atan2(dx,dy)+Math.asin(16*size/Math.hypot(dx,dy)))*180/Math.PI;
    const at=propAtGrip(right.grip,{point:{x:14*size,y:18*size},rotation:angle});
    art.prop.setAttribute('transform','translate('+at.x+' '+at.y+') rotate('+at.rotation+') scale('+size+')');
    const lift=ramp(t,0,1100)*(1-ramp(t,2780,3840));
    const handBlend=clamp((lift-.25)/.5);
    // Only the painted side foreshortens. The parent registration, grip,
    // tip and the rendered effect's origin are unchanged.
    const turn=smoothstep(lift);
    art.nearShell.setAttribute('transform','matrix('+(1-.13*turn)+' '+(-.02*turn)+' 0 1 '+(-.5*turn)+' 0)');
    art.contact.setAttribute('opacity',.38*handBlend);
    if(point(right.wrist)){
      const a=-at.rotation*Math.PI/180,dx=right.wrist.x-at.x,dy=right.wrist.y-at.y;
      const wx=(dx*Math.cos(a)-dy*Math.sin(a))/size,wy=(dx*Math.sin(a)+dy*Math.cos(a))/size;
      const gx=14,gy=18,len=Math.hypot(gx-wx,gy-wy)||1,nx=(gy-wy)/len,ny=-(gx-wx)/len;
      const p=(x,y)=>x+' '+y, w=10,g=13;
      art.palm.setAttribute('d','M'+p(wx+nx*w,wy+ny*w)+' Q'+p(gx+nx*g,gy+ny*g)+' '+p(gx+nx*8,gy+ny*8)+' L'+p(gx-nx*8,gy-ny*8)+' Q'+p(gx-nx*g,gy-ny*g)+' '+p(wx-nx*w,wy-ny*w)+'Z');
      art.palmInset.setAttribute('d','M'+p(wx+nx*5,wy+ny*5)+' L'+p(gx+nx*5,gy+ny*5));
      art.wristRing.setAttribute('transform','translate('+wx+' '+wy+')');
      art.palmPanel.setAttribute('d','M'+p(wx+nx*7,wy+ny*7)+' Q'+p((wx+gx)/2+nx*9,(wy+gy)/2+ny*9)+' '+p(gx+nx*5,gy+ny*5));
      for(const digit of art.digits){
        const curl=clamp((handBlend-.07*digit.i)/.72);
        digit.node.setAttribute('transform','translate('+(digit.x+3*(1-curl)+1.4*curl)+' '+(digit.y+5*(1-curl)-1.7*curl)+') rotate('+(-12+19*curl+digit.i*2)+')');
      }
      art.thumb.setAttribute('transform','translate('+(gx-8-3*(1-handBlend)+2.2*handBlend)+' '+(gy+2-5.6*handBlend)+') rotate('+(-40+27*handBlend)+')');
      art.rearHand.setAttribute('opacity',handBlend);art.fingers.setAttribute('opacity',handBlend);
    }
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
    art.flash.setAttribute('transform','scale('+(1.35+.22*ramp(age,0,140))+')');
    art.smoke.setAttribute('display',age<1050?'inline':'none');
    if(age<1050){
      art.smoke.setAttribute('transform','translate('+p.origin.x+' '+p.origin.y+')');
      art.smokePuffs.forEach((node,i)=>{
        const u=clamp((age-i*85)/850);
        node.setAttribute('transform','translate('+(i*2+Math.sin(u*4+i)*3)+' '+(-u*30)+') rotate('+(u*(i%2?20:-16))+') scale('+(.35+u*1.25)+')');
        node.setAttribute('opacity',Math.sin(Math.PI*u)*.28);
      });
    }
    // This is a drawn comedy prop. Let it fall into the rear aisle; the desk
    // hides the last part of its fall and the following metallic floor taps.
    const u=clamp(age/DESK_POP_FLOOR_MS),floorY=Math.max(563,p.casingStart.y+96);
    const casingX=p.casingStart.x+s.cut.drift*u;
    const casingY=p.casingStart.y-82*u+(floorY-p.casingStart.y+82)*u*u;
    const occlusion=1-ramp(casingY,507,532);
    if(age<DESK_POP_FLOOR_MS&&occlusion>0){
      s.casing={visible:true,x:casingX,y:casingY,angle:18+(360+30*s.variant)*u};
      art.casing.setAttribute('display','inline');art.casing.setAttribute('transform','translate('+casingX+' '+casingY+') rotate('+s.casing.angle+')');
      art.casing.setAttribute('opacity',occlusion);
    }else if(!s.casing||s.casing.visible){
      s.casing={visible:false};art.casing.setAttribute('display','none');
    }
    if(age>=DESK_POP_FLOOR_MS&&!s.floorContact){
      s.floorContact=true;
      if(age<DESK_POP_FLOOR_MS+120)
        onCue('desk-pop-casing',{id:s.prefix+'floor',follows:s.prefix+'flash',x:casingX,decorative:true});
      if(active!==s)return;
    }
    const impactAge=age-CEILING_IMPACT_DELAY_MS;
    if(impactAge<0)return;
    if(!s.impact&&impactAge<CEILING_FALLOUT_MS){
      s.impact=true;s.fallout=mountCeilingImpact(art.group,p.hit);
      if(impactAge<160)onCue('desk-pop-impact',{id:s.prefix+'trim',follows:s.prefix+'flash',x:p.hit.x,decorative:true});
      if(active!==s)return;
    }
    s.fallout?.sample(impactAge);
  }
  return {begin,sample,updateContacts,snapshot,cancel,dispose(){disposed=true;cancel();}};
}
