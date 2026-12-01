// A mock office showdown, never attached to any real work order.
// The object and both grippers use the same stage-space contact positions.
import {mountColleague,BACKGROUND_COLLEAGUE_SCALE,OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
const VS=[
 ['Last swivel chair','lark','spool','chair',43],
 ['Blue-tape tug','pip','lark','tape',33],
 ['The two-handled tote','spool','pip','tote',26],
 ['The last doughnut box','lark','pip','box',26],
 ['Employee parking cone','spool','lark','cone',22]
];
export const OFFICE_SCRAMBLE={label:'Office showdown',durationMs:11700,variants:VS.map(x=>x[0])};
const ns='http://www.w3.org/2000/svg',clamp=t=>Math.max(0,Math.min(1,t));
const s=t=>{t=clamp(t);return t*t*(3-2*t);},r=(a,b,t)=>s((t-a)/(b-a)),mix=(a,b,p)=>a+(b-a)*p;
function node(p,k,a){const n=p.ownerDocument.createElementNS(ns,k);for(const [x,v]of Object.entries(a??{}))n.setAttribute(x,v);p.append(n);return n;}
function drawProp(p,kind,w){
 if(kind==='chair'){
  // Rear aisle floor is y=55 relative to both wheel sockets and the grab bar.
  node(p,'ellipse',{cy:54,rx:43,ry:3.8,opacity:.33,fill:'#27231c'});
  // Use the same photographic brown-and-brass chair as the seated cast;
  // crop the original scene-sized plate via an SVG viewport, no duplicate asset.
  const crop=node(p,'svg',{x:-51,y:-72,width:102,height:127,viewBox:'556 227 562 704',overflow:'hidden'});
  node(crop,'image',{x:0,y:0,width:1672,height:941,href:'../assets/recovered-20261127/shared-chair-brown-brass.png'});
 }else{
  // Registration keeps the two existing x=±w grips on the tangible side
  // contact line. Object position/rotation and the hand solver share it.
  const plates={
   tape:['blue-tape',-w-4,-20,2*w+9,45],
   tote:['document-tote',-w-5,-14,2*w+10,35],
   box:['pink-box',-w-5,-12,2*w+10,34],
   cone:['safety-cone',-w-4,-54,2*w+8,58]
  };
  const [name,x,y,width,height]=plates[kind];
  node(p,'image',{x,y,width,height,preserveAspectRatio:'none','data-office-photo-prop':name,
   href:'../assets/photoreal-office-props/'+name+'.webp'});
 }
}
export function createOfficeScramble({scene}){
 let running=null;
 function clear(){running?.g.remove();running=null;}
 function sample(task,c={}){
  if(!task||task.kind!=='office-showdown'||c.quiet!==true){clear();return {visible:false,payoff:false};}
  if(running?.id!==task.id){
   clear();const variant=Number.isInteger(task.variant)?task.variant:0, [name,one,two,prop,w]=VS[(variant%VS.length+VS.length)%VS.length];
   const g=node(scene.officeLayer,'g',{'data-office-showdown':name,'aria-hidden':'true'});
   const a=mountColleague(g,one),b=mountColleague(g,two),object=node(g,'g',{'data-showdown-prop':prop});drawProp(object,prop,w);
   running={id:task.id,g,a,b,object,w,variant,name,prop};
  }
  const {g,a,b,object,w,variant,prop}=running,t=clamp(task.progress),meet=r(0,.27,t),unhand=r(.69,.735,t),leave=r(.78,1,t);
  const contest=r(.32,.38,t)*(1-r(.63,.68,t)),beats=[8,16,6,13,9];
  const rhythm=Math.sin((t-.33)*Math.PI*beats[variant])*contest;
  // Five different physical jokes, not only a different object color.
  // A chair rolls away, tape stretches, a heavy tote sags, the box wobbles,
  // and two robots disagree about which way a parking cone should point.
  const tx=[15,7,3,4,5][variant],ty=[0,0,6,4,1][variant];
  const ax=[0,0,6,14,23][variant]*rhythm;const stretch=prop==='tape'?1+.18*(.5+.5*rhythm)*contest:1;
  // Open floor apron in front of the copier: side lanes are hidden by the
  // real intake and dispatch machines even though their stage coordinates are valid.
  const mark=550+(variant%2)*5, winLeft=variant%2===0, polarity=winLeft?-1:1;
  const holdHeight=prop==='chair'?55:50,baseY=OFFICE_AISLE_FLOOR_Y,scale=.82*BACKGROUND_COLLEAGUE_SCALE;
  const exitDistance=(winLeft?-105:1641)-mark;
  const objX=mark+rhythm*tx+polarity*r(.675,.75,t)*11 + exitDistance*leave;
  const objY=baseY-holdHeight+(prop==='chair'?0:Math.sin(t*74)*1.5*r(.31,.36,t)*(1-unhand)+ty*(.5+.5*rhythm)*contest);

  object.setAttribute('visibility',t<.025||t>.987?'hidden':'visible');
  // Props arrive with the eventual winner rather than appearing at center.
  const winnerFrom=winLeft?-95:1631,loserFrom=winLeft?1631:-95;
  const arrivingOffset=(winnerFrom-mark)*(1-meet);
  object.setAttribute('transform','translate('+(objX+arrivingOffset)+' '+objY+') rotate('+ax+') scale('+stretch+' 1)');
  const phase=t<.27?'Arrive':t<.34?'Both claim it':t<.68?'Tug of war':t<.77?'Give way':'Walk it off';
  g.setAttribute('data-phase',phase);
  for(const [i,actor]of [[0,a],[1,b]]){
   const sign=i===0?-1:1,winner=(i===0)===winLeft,side=i===0?'right':'left',origin=winner?winnerFrom:loserFrom;
   const target=mark+sign*(w+(prop==='chair'?20:27)),x=mix(origin,target,meet)+rhythm*5+polarity*r(.675,.75,t)*11+
    (winner?exitDistance*leave:sign*(unhand*42+leave*(Math.abs(origin-target)+80)));
   const lean=meet*(1-unhand)*(-sign)*(1.4+rhythm*2.6)+(!winner?sign*10*(r(.68,.716,t)-r(.72,.8,t)):0);
   actor.g.setAttribute('transform','translate('+x+' '+baseY+') scale('+scale+')');
   actor.drive(x,leave?target:origin,leave?origin:target,scale,lean);
   const reach=winner?1:r(.20,.30,t)*(1-unhand);
   const rest=actor.restHand(side);
   const angle=ax*Math.PI/180,localEdge=sign*w*stretch;
   const hand=[(objX+arrivingOffset+localEdge*Math.cos(angle)-x)/scale,(objY+localEdge*Math.sin(angle)-baseY)/scale-actor.bodyYOffset()];
   // Undo rig lean to keep hand-to-prop contact exact in the held interval.
   const ang=-lean*Math.PI/180, hx=hand[0]*Math.cos(ang)-hand[1]*Math.sin(ang),hy=hand[0]*Math.sin(ang)+hand[1]*Math.cos(ang);
   actor.arm(side,{x:mix(rest.x,hx,reach),y:mix(rest.y,hy,reach)},reach>.6?'hold':'relax');actor.tiltHead(-sign*(3+4*rhythm)*meet*(1-leave));
  }
  return {visible:t>.24&&t<.82,payoff:t>=.69,phase,pose:t>.55&&t<.81?{gazeX:mark<768?-.58:.58,tilt:mark<768?-2:2}:null};
 }
 return {sample,clear,dispose:clear,snapshot:()=>running?{id:running.id,variant:running.variant,prop:running.prop}:null};
}
