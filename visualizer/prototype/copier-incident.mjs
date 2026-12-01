// A rear-room vignette. All times, contacts, sheets and poses can be sampled
// from a Studio bookmark; no timers, random draws or job/ledger writes here.
import {BACKGROUND_COLLEAGUE_SCALE,OFFICE_AISLE_FLOOR_Y,mountColleague} from './background-colleagues.mjs';

export const COPIER_INCIDENT=Object.freeze({
  label:'Copier revolt',durationMs:14400,variants:Object.freeze(['overrun'])
});
const NS='http://www.w3.org/2000/svg';
const clamp=n=>Math.min(1,Math.max(0,n));
const mix=(a,b,q)=>a+(b-a)*q;
const rise=(t,a,b)=>{const p=clamp((t-a)/(b-a));return p*p*(3-2*p);};
const pulse=(t,a,b,c,d)=>rise(t,a,b)*(1-rise(t,c,d));
const rad=a=>a*Math.PI/180;
const n2=n=>Math.round(n*100)/100;
const pt=(x,y)=>({x,y});
const lerpPt=(a,b,q)=>pt(mix(a.x,b.x,q),mix(a.y,b.y,q));
function node(parent,tag,attrs={}){const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);parent.append(el);return el;}
// The visible strip above the foreground desk is decorative wall paneling,
// not a walking surface. Register the bottom of the copier's photographed
// plinth to the same hidden floor as both soles. The nearer desk masks them.
export const COPIER_ART=Object.freeze({x:-58,y:-147.7,width:116,height:116*667/500});
const PLINTH_SOURCE_ROW=650, COPIER_STAGE_SCALE=1.476;
const plinthOffset=COPIER_STAGE_SCALE*(COPIER_ART.y+COPIER_ART.height*PLINTH_SOURCE_ROW/667);
export const COPIER_ORIGIN=Object.freeze({x:540,y:OFFICE_AISLE_FLOOR_Y-plinthOffset,scale:COPIER_STAGE_SCALE});
export function copierFixturePoint(u,v){
  const a=COPIER_ART,o=COPIER_ORIGIN;
  return pt(o.x+o.scale*(a.x+a.width*u),o.y+o.scale*(a.y+a.height*v));
}
const BUTTON=copierFixturePoint(.772,.179), SLOT=copierFixturePoint(.624,.320);
export const COPIER_PLINTH_Y=copierFixturePoint(.29,PLINTH_SOURCE_ROW/667).y;
export const COPIER_AISLE_FLOOR=OFFICE_AISLE_FLOOR_Y;
const FLOOR=COPIER_AISLE_FLOOR, MARK=481, BACK=413, ENTRY=-110, SCALE=1.22*BACKGROUND_COLLEAGUE_SCALE;
// Stock resting on the tray extends toward the viewer over its lower lip.
const copyTip=pt(SLOT.x-36,SLOT.y+23);
// Visible pivot projected from the photographed shoulder bearing's center
// (469, 282) through the mirrored torso crop. The far socket stays inside
// the opposite shell edge and stays behind that plate in the SVG painter order.
const LARK_NEAR_SOCKET=Object.freeze({x:16.18,y:-101.76});
const COPIER_ARMS=Object.freeze({
  right:{shoulder:LARK_NEAR_SOCKET,rest:pt(28,-55)},
  left:{shoulder:pt(-12.4,-98),rest:pt(-37,-57)}
});
const burstAt=.448;
const paperCount=16;
const phases=[[0,'Walk to the copier'],[.235,'Press Copy'],[.309,'The first sheet feeds'],[.378,'Collect the copy'],
  [burstAt,'The copier runs away'],[.506,'Duck and step back'],[.640,'Wait for the last sheets'],[.760,'Take the copy and leave']];

export function copierFrame(progress){
  if(!Number.isFinite(progress)||progress<0||progress>=1)return null;
  const t=progress, enter=rise(t,0,.235),retreat=rise(t,.486,.568),exit=rise(t,.774,1);
  const x=mix(mix(mix(ENTRY,MARK,enter),BACK,retreat),ENTRY,exit);
  const walk=t<.235?[ENTRY,MARK]:t>=.774?[BACK,ENTRY]:t>=.486&&t<.568?[MARK,BACK]:[x,x];
  const contact=pulse(t,.234,.270,.290,.329),grab=pulse(t,.327,.379,.408,.457);
  const carry=rise(t,.379,.459);
  const flinch=pulse(t,.460,.488,.565,.710);
  const shield=pulse(t,.485,.524,.607,.747);
  const lean=.65*contact+4*grab-8*flinch-3*exit*(1-exit);
  const head=9*contact+11*grab-17*flinch+5*pulse(t,.625,.660,.697,.735);
  const turn=pulse(t,.474,.525,.654,.724);
  const phase=phases.reduce((prev,[start,name])=>t>=start?name:prev,phases[0][1]);
  return {t,x,walk,contact,grab,carry,flinch,shield,lean,head,turn,phase,button:BUTTON,slot:SLOT};
}
// The 16 sheets have staggered launches and deterministic but varied air drag.
// Shape is built from the slot's trailing edge; on its first frame no sheet
// exists yet. Once airborne, it broadens, twists and comes to rest on the floor.
export function copierSheet(index,t){
  if(!Number.isInteger(index)||index<0||index>=paperCount||!Number.isFinite(t))return null;
  const start=burstAt+index*.00915;
  if(t<=start)return null;
  const dt=(t-start)*COPIER_INCIDENT.durationMs/1000;
  const delay=.118, print=clamp(dt/delay);
  const v=(index*7%16)/15, sign=index%4===0?1:-1;
  const life=1.27+.65*v, u=clamp((dt-delay)/life), drag=1-(1-u)**1.62;
  const phase=(index*.87),wind=Math.sin(Math.PI*u);
  const x=SLOT.x-7*print+sign*(56+111*v)*drag+wind*9*Math.sin(u*7+phase);
  const ground=FLOOR+19*((index*3)%11)/10;
  const y=mix(SLOT.y+5*print,ground,u)-(39+77*((index*11)%16)/15)*Math.sin(Math.PI*u)+wind*4*Math.sin(u*8+phase);
  const spread=rise(dt,.085,.46);
  const halfWidth=mix(9.5,13.7,spread);
  const angle=mix(-6,sign*(41+10*Math.sin(phase)),wind)+wind*(9+17*v)*Math.sin(u*7+phase)+mix(0,-3+v*7,u);
  const thickness=mix(0,6,print)+spread*wind*(4+2*Math.sin(phase+u*11));
  const curl=wind*3.4*Math.sin(u*12+phase);
  return {x,y,angle,halfWidth:halfWidth*print,thickness,curl,grounded:u===1,
    opacity:(1-rise(t,.909,.988))*.98};
}
function drawSheet(parent,attrs){
  const g=node(parent,'g',attrs);
  const paper=node(g,'path',{fill:'#f7f1da',stroke:'#716e5e','stroke-width':.84,'stroke-linejoin':'round'});
  const print=node(g,'path',{fill:'none',stroke:'#818882','stroke-width':.72,opacity:.82});
  const crease=node(g,'path',{fill:'none',stroke:'#fffdf2','stroke-width':.75,opacity:.95});
  return f=>{
    if(!f){g.setAttribute('display','none');return;}
    const {x,y,halfWidth:w,thickness:h,curl:c,angle,opacity}=f;
    g.removeAttribute('display');g.setAttribute('transform','translate('+n2(x)+' '+n2(y)+') rotate('+n2(angle)+')');
    g.setAttribute('opacity',String(n2(opacity??1)));
    // Back edge is tucked into the output bay. Only the exposed length is drawn.
    paper.setAttribute('d',`M${n2(-w)} 0 Q0 ${n2(c)} ${n2(w)} 0 L${n2(w+1.4)} ${n2(h)} Q0 ${n2(h+1.1*c)} ${n2(-w-2)} ${n2(h)} Z`);
    print.setAttribute('d',`M${n2(-w*.64)} ${n2(h*.32)} q${n2(w*.43)} ${n2(c*.7)} ${n2(w*.83)} 0 M${n2(-w*.63)} ${n2(h*.52)} q${n2(w*.32)} ${n2(c*.45)} ${n2(w*.57)} 0`);
    crease.setAttribute('d',`M${n2(-w)} .6 Q0 ${n2(c+.6)} ${n2(w)} .6`);
  };
}
function toLocal(actor,f,p){
  const a=-rad(f.lean),dx=(p.x-f.x)/SCALE,dy=(p.y-FLOOR)/SCALE-actor.bodyYOffset();
  return pt(dx*Math.cos(a)-dy*Math.sin(a),dx*Math.sin(a)+dy*Math.cos(a));
}
function world(actor,f,p){
  const a=rad(f.lean);
  return pt(f.x+SCALE*(p.x*Math.cos(a)-p.y*Math.sin(a)),FLOOR+SCALE*(actor.bodyYOffset()+p.x*Math.sin(a)+p.y*Math.cos(a)));
}
// The shared chair rig owns its SVG matrices, including the seat recline. An
// exterior g adds yaw to the upholstery without ever moving the fixed pedestal.
function createSwivel(scene){
  let shell=null,seat=null,bodyTransform=null,armsTransform=null,active=false;
  function restore(el,val){if(!el)return;if(val===null)el.removeAttribute('transform');else el.setAttribute('transform',val);}
  function unwrap(){
    if(shell?.parentNode&&seat?.parentNode===shell){const p=shell.parentNode;p.insertBefore(seat,shell);}
    shell?.remove();shell=null;seat=null;
  }
  function clear(){if(!active)return;restore(scene.bodyLayer,bodyTransform);restore(scene.armLayer,armsTransform);unwrap();active=false;}
  return {clear,apply(q){
    if(!(q>.0001)){clear();return;}
    if(!scene.bodyLayer||!scene.armLayer)return;
    if(!active){bodyTransform=scene.bodyLayer.getAttribute('transform');armsTransform=scene.armLayer.getAttribute('transform');active=true;}
    const target=scene.chairLayer?.querySelector('[data-pixel-part="chair-seat-back"]');
    if(target!==seat){unwrap();if(target?.parentNode?.insertBefore){seat=target;const p=seat.parentNode;
      shell=node(p,'g',{'data-copier-swivel':'seat'});p.insertBefore(shell,seat);shell.append(seat);}}
    const around=(shift,scale,skew)=>'translate('+n2(768+shift*q)+' 600) skewY('+n2(skew*q)+') scale('+n2(1-(1-scale)*q)+' 1) translate(-768 -600)';
    for(const [el,base] of [[scene.bodyLayer,bodyTransform],[scene.armLayer,armsTransform]])
      el.setAttribute('transform',(base?base+' ':'')+around(-9,.88,-2.3));
    shell?.setAttribute('transform',around(8,.80,-2.2));
  }};
}
export function createCopierIncident({scene,onCue=()=>{},cancelCues=()=>{}}={}){
  let stage=null,actor=null,sheets=[],original=null,heldCopy=null,swivel=createSwivel(scene),id=null,lastT=null,disposed=false;
  let state={visible:false,phase:null,pose:{},sheets:0,workerTurn:0,payoff:false};
  function clear(){
    if(id!==null)cancelCues('copier-incident:'+id+':');
    swivel.clear();stage?.remove();stage=null;actor=null;id=null;lastT=null;sheets=[];original=null;heldCopy=null;
    state={visible:false,phase:null,pose:{},sheets:0,workerTurn:0,payoff:false};
  }
  function build(task){
    stage=node(scene.officeLayer,'g',{'data-copier-incident':'active','pointer-events':'none','aria-hidden':'true'});
    original=drawSheet(stage,{'data-copier-original':'true'});
    actor=mountColleague(stage,'lark',{farArm:'left',mirrorTorsoPhoto:true,armRegistration:COPIER_ARMS});
    heldCopy=drawSheet(actor.g.querySelector('[data-colleague-held-layer="right"]'),{'data-copier-held':'true'});
    for(let i=0;i<paperCount;i++)sheets.push(drawSheet(stage,{'data-copier-sheet':i}));
    id=task.id??'studio';
  }
  function sample(task,context={}){
    const f=task?.kind==='copier-incident'?copierFrame(task.progress):null;
    if(disposed||!f||context.reduced||context.reducedMotion||context.hidden){clear();return state;}
    if(!stage||id!==(task.id??'studio')){clear();build(task);}
    const t=f.t,[from,to]=f.walk;
    actor.g.setAttribute('transform',`translate(${n2(f.x)} ${FLOOR}) scale(${SCALE})`);
    actor.drive(f.x,from,to,SCALE,f.lean);actor.tiltHead(f.head);
    let right=actor.restHand('right'), left=actor.restHand('left');
    const stride=Math.abs(to-from)>1?Math.sin((f.x-from)/(SCALE*14))*Math.min(1,Math.abs(f.x-from)/35,Math.abs(to-f.x)/35):0;
    right=pt(right.x+stride*7,right.y-stride*3);left=pt(left.x-stride*7,left.y+stride*3);
    const tip=pt(14,-7);
    const touch=toLocal(actor,f,BUTTON);touch.x-=tip.x;touch.y-=tip.y;
    right=lerpPt(right,touch,f.contact);
    right=lerpPt(right,toLocal(actor,f,copyTip),f.grab);
    right=lerpPt(right,pt(38,-67),f.carry*(1-f.grab));
    right=lerpPt(right,pt(43,-74),f.shield);
    left=lerpPt(left,pt(-46,-99),f.flinch);
    left=lerpPt(left,pt(-35,-128),f.shield*.93);
    // Keep the near elbow low and outside the torso during the entire fold.
    // The raised far hand is a separate silhouette at screen left, not a crossed linkage.
    const nearElbow=pt(31+8*f.contact+3*f.grab+2*f.shield+2*stride,-76+4*f.contact+3*f.carry);
    const farElbow=pt(-31-7*f.flinch,-75-10*f.shield);
    actor.arm('right',right,f.contact>.03?'point':'relax',0,-1,nearElbow);
    actor.arm('left',left,f.flinch>.12?'wave':'relax',0,1,farElbow);
    // Follow the same physical sheet: printer -> grip -> carried out. Keep
    // its contact corner under the receiving hand, even during the recoil.
    const emit=rise(t,.307,.374),held=rise(t,.378,.40);
    const grip=world(actor,f,right),free=lerpPt(SLOT,copyTip,emit);
    const anchor=lerpPt(free,grip,held),angle=mix(-9,-37,held)+f.shield*20, w=15*emit,h=(6+11*held)*emit;
    // Right top corner contacts the fingers; rotate the offset too.
    const p=pt(anchor.x-w*Math.cos(rad(angle)),anchor.y-w*Math.sin(rad(angle)));
    original(emit>0&&t<.378?{...p,angle,halfWidth:w,thickness:h,curl:2*held,opacity:1}:null);
    const localAngle=angle-f.lean, lw=w/SCALE;
    heldCopy(t>=.378?{x:-lw*Math.cos(rad(localAngle)),y:-lw*Math.sin(rad(localAngle)),angle:localAngle,
      halfWidth:lw,thickness:h/SCALE,curl:2*held/SCALE,opacity:1}:null);
    let count=0;for(let i=0;i<paperCount;i++){const s=copierSheet(i,t);sheets[i](s);if(s&&s.opacity>0)count++;}
    const q=context.quiet===true?f.turn:0;swivel.apply(q);
    const pose=q>.0001?{view:'left',viewWeights:{front:1-q,left:q},gazeX:-.78*q,gazeY:.09*q,tilt:-6*q,lean:-4*q}: {};
    // Crossing a cue in natural playback is audible. Jumping to a bookmark or
    // rewinding never blasts the entire printer sequence at once.
    if(lastT!==null&&t>=lastT&&t-lastT<.1){
      for(const [at,cue,key] of [[.300,'printer','first'],[burstAt,'printer','surge'],[.503,'paper','scatter']]){
        if(lastT<at&&t>=at)onCue(cue,{id:'copier-incident:'+id+':'+key,x:SLOT.x,decorative:true,intensity:key==='first'?.42:.68});
      }
    }
    lastT=t;
    stage.setAttribute('data-phase',f.phase);
    state={visible:true,phase:f.phase,pose,sheets:count,workerTurn:q,payoff:t>=.511,hand:grip,slot:SLOT,button:BUTTON};
    return state;
  }
  return {sample,clear,dispose(){clear();disposed=true;},snapshot:()=>({...state})};
}
