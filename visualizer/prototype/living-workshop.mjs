// Original fixed-camera office fiction. This module never writes work facts.
import {solveContact,pixelContact,propAtGrip,smoothstep} from './motion.js';
import {birthdayOfficeRoute,colleagueFrame,officeEgress} from './colleague-exchange.mjs';
import {mountColleague,BACKGROUND_COLLEAGUE_SCALE,OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
import {planHatDressing,mountDressingClip} from './hat-dressing.mjs';
import {createOfficeStories,SMOKE_STORY,SMOKE_DURATION_MS} from './office-stories.mjs';
import {mountBoss} from './office-boss.mjs';
import {VEHICLE_DURATION,VEHICLE_KINDS,mountOfficeVehicle} from './office-vehicles.mjs';
import {CART_STORY,CART_STORY_DURATION,storyVariant} from './office-comedy.mjs';
import {createDeskPopPerformance,DESK_POP_DURATION_MS,DESK_POP_SHOT_MS,DESK_POP_VARIANTS} from './desk-pop-shot.mjs';
import {createDeskPopBoard} from './desk-pop-board.mjs';
import {createRocketPerformance,ROCKET_MS} from './rocket-performance.mjs';
import {BIRTHDAY_DISCOVERY_PROGRESS} from './entertainment-director.mjs';

import {GROUNDED,createGroundedOffice,variantDeck} from './grounded-office.mjs';
import {COPIER_ART,COPIER_ORIGIN} from './copier-incident.mjs';
import {createPopOfficeReaction} from './office-pop-reaction.mjs';

const NS='http://www.w3.org/2000/svg';
let partyPaintSerial=0;
function partyPaint(parent){
 const defs=node(parent,'defs'),prefix='party-paint-'+(++partyPaintSerial)+'-';
 return (name,colors,direction='horizontal')=>{
  const id=prefix+name;
  const g=node(defs,'linearGradient',{id,x1:'0%',y1:'0%',
   x2:direction==='vertical'?'0%':'100%',y2:direction==='vertical'?'100%':'0%'});
  colors.forEach((color,index)=>node(g,'stop',{offset:index/(colors.length-1),'stop-color':color}));
  return 'url(#'+id+')';
 };
}
const clamp=x=>Math.min(1,Math.max(0,x));
const POPPER_RELEASE=.4, CONFETTI_END=.92;
const POPPER_GRASP=.16, POPPER_SETDOWN=.82;
const POPPER_JOINTS=['rightShoulder','rightElbow','rightWrist','shiftX','lean','recline'];
const popperPose=(rightShoulder,rightElbow,rightWrist)=>({rightShoulder,rightElbow,rightWrist,shiftX:0,lean:0,recline:0});
const POPPER_PICKUP=popperPose(-30,-23,13), POPPER_LIFT=popperPose(-84,56,0),
 POPPER_WINDUP=popperPose(-86,57,-1), POPPER_PRESENT=popperPose(-83,58,4),
 POPPER_RECOIL=popperPose(-81,58,5), POPPER_SETTLE=popperPose(-83,59,3),
 POPPER_DISENGAGE=popperPose(-36,-23,17);
// In the air the wrist turns inward and the digits carry from the near side. Keep the pickup and set-down socket unchanged.
// The cap and wrapper are drawn on the tube's own -Y axis. This single
// roll relative to the curled fingers lets the tube turn with the fist.
export const partyPopperAtGrip=grip=>propAtGrip(grip,{followAngle:true,angleOffset:40});
const POPPER_SURFACE=partyPopperAtGrip(pixelContact(POPPER_PICKUP,'right'));
export function partyPopperFrame(t,base={}){
 if(!Number.isFinite(t)||t<0||t>=1)return null;
 const keys=[
  [0,base,'Reach to the standing popper'],[.12,POPPER_PICKUP,'Close fingers around the wrapper'],
  [POPPER_GRASP,POPPER_PICKUP,'Lift from the desk'],[.31,POPPER_LIFT,'Turn the popper outward'],
  [.365,POPPER_WINDUP,'Brace the grip just before the confetti'],[POPPER_RELEASE,POPPER_PRESENT,'Flick paper outward from the rim'],
  [.418,POPPER_RECOIL,'Soften the follow-through'],[.475,POPPER_SETTLE,'Watch the paper fall'],
  [.62,POPPER_SETTLE,'Lower toward the desk'],[POPPER_SETDOWN,POPPER_PICKUP,'Set the popper down'],
  [.87,POPPER_PICKUP,'Withdraw the open hand'],[.915,POPPER_DISENGAGE,'Return to rest'],[1,base,'Rest']
 ];
 const index=keys.findIndex(([at])=>at>t),[start,from,stage]=keys[index-1],[end,to]=keys[index];
 const weight=smoothstep(clamp((t-start)/(end-start)));
 const pose=Object.fromEntries(POPPER_JOINTS.map(key=>[key,(from[key]||0)+((to[key]||0)-(from[key]||0))*weight]));
 const grip=smoothstep(clamp((t-.12)/(POPPER_GRASP-.12)))*(1-smoothstep(clamp((t-POPPER_SETDOWN)/(.87-POPPER_SETDOWN))));
 return {stage,owner:t>=POPPER_GRASP&&t<POPPER_SETDOWN?'hand':'desk',
  placement:POPPER_SURFACE,pose:{...pose,rightArmDepth:'front',
   rightGrip:grip?'popper':'open',rightGripAmount:grip}};
}
const CONFETTI_FLIGHT=[
 [-136,235,-225],[-108,288,170],[-78,328,-230],[-50,254,245],[-25,296,-175],[2,344,190],
 [25,266,-250],[49,314,225],[76,276,-160],[99,322,268],[125,248,-235],[152,291,205]
];
const CONFETTI_PAPER=[
 {d:'M-5 -3 Q0 -5 6 -3 L5 3 Q-1 5 -6 3Z',fill:'#f2c976',stroke:'#947041'},
 {d:'M-4 -7 Q2 -6 1 -1 Q-1 3 5 5 L3 8 Q-5 5 -3 0 Q0 -4 -5 -5Z',fill:'#a5dfca',stroke:'#498879'},
 {d:'M-4 -5 Q0 -6 6 -3 L4 4 Q0 5 -5 2Z',fill:'#efa79d',stroke:'#a26261'},
 {d:'M-3 -6 Q3 -4 4 0 Q5 5 -2 7 L-4 4 Q1 2 0 -1 L-5 -3Z',fill:'#ffe5a1',stroke:'#a17e4a'}
];
export function partyConfettiFrame(progress){
 if(!Number.isFinite(progress)||progress<POPPER_RELEASE||progress>=CONFETTI_END)return null;
 const age=(progress-POPPER_RELEASE)/(CONFETTI_END-POPPER_RELEASE);
 const travel=1-(1-age)**2;
 const opacity=1-smoothstep(clamp((age-.55)/.45));
 return {opacity,pieces:CONFETTI_FLIGHT.map(([drift,lift,spin],i)=>({
  x:drift*travel,y:(-lift+(lift+58)*age)*age,
  angle:age*spin,scaleY:.4+.6*Math.abs(Math.cos(age*8+i*.7))
 }))};
}
const APPROVAL_TARGETS={
 pixel:{x:965,y:475,angle:-50},
 nexus:{x:960,y:425,angle:-15},
 atlas:{x:941,y:505,angle:0},
 aureus:{x:942,y:543,angle:-42}
};
const DURATIONS={...Object.fromEntries(Object.entries(GROUNDED).map(([k,e])=>[k,e.durationMs])),thumbs:2800,hat:8200,popper:3400,blower:3800,fireworks:ROCKET_MS,'desk-pop':DESK_POP_DURATION_MS,passer:7600,coffee:23000,birthday:42000,[SMOKE_STORY]:SMOKE_DURATION_MS,...VEHICLE_DURATION,[CART_STORY]:CART_STORY_DURATION};
const OFFICE_VEHICLES=new Set([...VEHICLE_KINDS,CART_STORY]);
const BACKGROUND=new Set(['passer','coffee','birthday',...OFFICE_VEHICLES,...Object.keys(GROUNDED)]);
const MAJOR=['hat','popper','blower','fireworks','desk-pop'];
const randomFrom=seed=>()=>{seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return(seed>>>0)/4294967296;};

/** Monotonic, bounded attention policy; fixtures inject time and seed. */
export function createLifePolicy({seed=14741}={}){
 const random=randomFrom(seed||1),drawVariant=variantDeck(randomFrom((seed||1)^74321)),seen=new Set();
 let now=0,foreground=null,background=null,reaction=null,pending=null,lastMedium=-Infinity,lastMajor=-Infinity;
 let nextOffice=45000,birthdayUsed=false,deskPops=0,popSerial=0,serial=0,passers=0,lastContext=null,disposed=false;
 const finish=()=>{foreground=null;background=null;reaction=null;pending=null;nextOffice=now+45000;};
 function request(kind,id,{major=false,preview=false,variant,walking}={}){
  if(disposed||typeof id!=='string'||!id||seen.has(id))return false;
  if(!['arrival','completion','blocked',...Object.keys(DURATIONS)].includes(kind))return false;
  seen.add(id);if(seen.size>2048)seen.delete(seen.values().next().value);
  if(kind==='arrival'||kind==='blocked'){
   reaction={id,kind,start:now,end:now+1250};foreground=null;background=null;nextOffice=now+45000;return true;
  }
  pending={kind:kind==='completion'?(major?MAJOR[Math.floor(random()*MAJOR.length)]:'thumbs'):kind,id,preview,created:now};
  if(kind===CART_STORY)pending.variant=storyVariant(variant);
  if((kind==='desk-pop'||Object.hasOwn(GROUNDED,kind))&&Number.isInteger(variant))pending.variant=variant;
  if(preview&&kind==='passer'&&typeof walking==='boolean')pending.walking=walking;
  return true;
 }
 function step(time,context={}){
  now=Math.max(now,Number.isFinite(time)?time:now);
  if(disposed)return {foreground:null,background:null,reaction:null,deskPops,pace:1};
  const changed=lastContext&&(lastContext.room!==context.room||lastContext.character!==context.character||lastContext.scope!==context.scope);
  const allowed=context.enabled!==false&&!context.reduced&&!context.hidden&&!context.paused&&!context.stopped&&context.fresh!==false;
  const pressure=clamp(Number.isFinite(context.pressure)?context.pressure:0);
  if(changed||!allowed){finish();lastContext={...context};return {foreground:null,background:null,reaction:null,deskPops,pace:1};}
  lastContext={...context};
  if(reaction&&now>=reaction.end)reaction=null;
  if(foreground&&(context.busy||!context.handsFree)){foreground=null;nextOffice=now+45000;}
  if(foreground&&now-foreground.start>=DURATIONS[foreground.kind]){foreground=null;nextOffice=now+45000;}
  if(background&&(pressure>=.5||now-background.start>=DURATIONS[background.kind]||(context.automatic===false&&(context.busy||!context.handsFree)))){background=null;nextOffice=Math.max(nextOffice,now+45000);}
  if(pending&&(now-pending.created>45000||((pending.kind==='passer'||OFFICE_VEHICLES.has(pending.kind))&&context.automatic===false&&(context.busy||!context.handsFree))))pending=null;
  if(pending&&!foreground&&!background&&!reaction&&context.admit!==false){
   const {kind,id,preview}=pending,isBackground=BACKGROUND.has(kind),isMajor=MAJOR.includes(kind);
   const safe=isBackground?pressure<.5&&(context.automatic!==false||(!context.busy&&context.handsFree)):!context.busy&&context.handsFree;
   if(safe&&!(kind==='hat'&&context.headwearOccupied)&&(preview||now-lastMedium>=30000)&&(!isMajor||preview||now-lastMajor>=300000)){
    const task={kind,id,start:now,popCounted:false,preview};
    if(Object.hasOwn(GROUNDED,kind))task.variant=drawVariant(kind,pending.variant);
    if(kind===CART_STORY)task.variant=pending.variant;
    if(kind==='desk-pop')task.variant=pending.variant??(popSerial++%DESK_POP_VARIANTS);
    if(kind==='passer'&&typeof pending.walking==='boolean')task.walking=pending.walking;
    if(isBackground)background=task;
    else {foreground=task;lastMedium=now;if(isMajor)lastMajor=now;}
    pending=null;
   }
  }
  if(context.automatic!==false&&!foreground&&!background&&!pending&&!reaction&&pressure<.5&&now>=nextOffice){
   const kind=!birthdayUsed&&now>=300000&&random()<.14?'birthday':random()<.68?'passer':'coffee';
   background={kind,id:'ambient-'+(++serial),start:now,popCounted:false};
   nextOffice=now+DURATIONS[kind]+60000+random()*60000;
  }
  if(background?.kind==='passer'&&background.walking===undefined){
   // Alternate locomotion without consuming random numbers used for scheduling.
   background.walking=Boolean(passers++%2);
  }
  // A scheduled threshold is not a witnessed shot. Only the rendered controller
  // may commit the current occurrence through recordDeskPop after valid CTMs.
  const view=task=>task?{...task,progress:clamp((now-task.start)/DURATIONS[task.kind])}:null;
  return {foreground:view(foreground),background:view(background),reaction:context.character==='aureus'?null:reaction,deskPops,pressure,pace:context.busy?1+pressure*.15:1};
 }
 function recordDeskPop(id){
  if(disposed||foreground?.kind!=='desk-pop'||foreground.id!==id||foreground.popCounted||now-foreground.start<DESK_POP_SHOT_MS||now-foreground.start>=DESK_POP_DURATION_MS)return null;
  foreground.popCounted=true;return ++deskPops;
 }
 // The app calls this after the encounter tracker witnesses a visible frame.
 // A mere reservation/early interrupted entrance does not spend the party.
 function recordBirthday(id){
  if(disposed||birthdayUsed||background?.kind!=='birthday'||background.id!==id||
     background.preview||now-background.start<BIRTHDAY_DISCOVERY_PROGRESS*DURATIONS.birthday||
     now-background.start>=DURATIONS.birthday)return false;
  birthdayUsed=true;return true;
 }
 function interruptGrounded(){
  // Never discard a queued real completion just because a background cameo lost its turn.
  const active=!!background&&Object.hasOwn(GROUNDED,background.kind);
  if(active)background=null;
  if(pending&&Object.hasOwn(GROUNDED,pending.kind))pending=null;
  return active;
 }
 return {request,step,interruptGrounded,recordDeskPop,recordBirthday,resetDeskPops(){deskPops=0;},cancel(){finish();lastContext=null;},dispose(){disposed=true;finish();seen.clear();},snapshot:()=>({deskPops,birthdayUsed,seen:seen.size,pending:pending?.kind??null,nextPasserWalking:Boolean(passers%2)})};
}

function node(parent,tag,attrs={},text){
 const el=document.createElementNS(NS,tag);for(const [k,v]of Object.entries(attrs))el.setAttribute(k,String(v));
 if(text!==undefined)el.textContent=text;parent.append(el);return el;
}
const show=(el,on)=>el.setAttribute('display',on?'inline':'none');
const move=(el,x,y,scale=1,angle=0)=>el.setAttribute('transform',`translate(${x} ${y}) rotate(${angle}) scale(${scale})`);
// Convert a physical stage contact into the rotated upper rig's local frame.
function handTo(actor,side,world,origin,weight=1){
 const a=-origin.angle*Math.PI/180,dx=(world.x-origin.x)/origin.scale;
 const dy=(world.y-origin.y)/origin.scale-actor.bodyYOffset();
 const point={x:dx*Math.cos(a)-dy*Math.sin(a),y:dx*Math.sin(a)+dy*Math.cos(a)};
 const rest=actor.restHand(side),w=clamp(weight);
 const hand={x:rest.x+(point.x-rest.x)*w,y:rest.y+(point.y-rest.y)*w},mode=w>.97?'grip':'relax';
 actor.arm(side,hand,mode);
 return {side,hand,mode};
}
const OFFICE_SCALE=1.8;
// Register the cabinet by its plinth, not by its top. The two measured ledges
// use the same asset-local coordinates as the hidden coffee-grip markers.
const copierArt=COPIER_ART;
const coffeeSet={...COPIER_ORIGIN,people:[540-62*OFFICE_SCALE,540+60*OFFICE_SCALE],
 pads:[[.245,.111],[.903,.106]].map(([u,v])=>[copierArt.x+u*copierArt.width,copierArt.y+v*copierArt.height])};
const COFFEE_ACTOR_SCALE=.69*OFFICE_SCALE*BACKGROUND_COLLEAGUE_SCALE;
const COFFEE_OFFSTAGE=180;
export function coffeePlacement(t,i){
 const enter=smoothstep(clamp(t/.16)),leave=smoothstep(clamp((t-.83)/.17));
 const mark=coffeeSet.people[i],entry=i?1536+COFFEE_OFFSTAGE:-COFFEE_OFFSTAGE;
 const depth=enter*(1-leave);
 const [padX,padY]=coffeeSet.pads[i];
 // A stop/lean shifts the torso, never yanks boots up onto the wall trim.
 return {mark,entry,x:mark+(entry-mark)*(1-enter+leave),y:OFFICE_AISLE_FLOOR_Y,
  scale:COFFEE_ACTOR_SCALE,angle:(i?-3:4)*depth,enter,leave,settled:enter===1&&leave===0,
  hand:{x:coffeeSet.x+padX*coffeeSet.scale,y:coffeeSet.y+padY*coffeeSet.scale}};
}
export function coffeeCupFrame(t,i){
 // A small acknowledgment over the cup, not a long reach to a robot lens.
 // Including the rim, the cup stays below the shoulder even at peak nod.
 const from=i?.515:.295,sign=i?1:-1;
 const lift=smoothstep(clamp((t-from)/.022))*(1-smoothstep(clamp((t-from-.035)/.022)));
 return {side:i?'right':'left',hand:{x:sign*((i?55:52)-4*lift),y:(i?-60:-63)-3*lift},
  lift,headTilt:lift?sign*6*lift:0};
}
export function coffeeRetirementPose({near,cup,index},rest,ms){
 const release=smoothstep(clamp(ms/360));
 const mix=(a,b)=>a+(b-a)*release;
 const hand=(a,b)=>({x:mix(a.x,b.x),y:mix(a.y,b.y)});
 const carry=coffeeCupFrame(0,index);
 return {near:{side:near.side,hand:hand(near.hand,rest),mode:release<.15?near.mode:'relax'},
  cup:{side:cup.side,hand:hand(cup.hand,carry.hand),lift:mix(cup.lift,0),headTilt:mix(cup.headTilt,0)},release};
}
export const birthdayRetirementOpacity=ms=>1-smoothstep(clamp(ms/480));
const bannerSet={left:498,right:1080};
let copierSerial=0;
function copier(parent){
 const g=node(parent,'g',{'data-office-prop':'copier'});
 const defs=node(g,'defs'),prefix='office-copier-'+(++copierSerial)+'-';
 const shadow=node(defs,'radialGradient',{id:prefix+'shadow'});
 node(shadow,'stop',{offset:'0%','stop-color':'#28211b','stop-opacity':'.62'});
 node(shadow,'stop',{offset:'53%','stop-color':'#28211b','stop-opacity':'.29'});
 node(shadow,'stop',{offset:'100%','stop-color':'#28211b','stop-opacity':'0'});
 const shade='url(#'+prefix+'shadow)';
 node(g,'ellipse',{'data-copier-shadow':'ambient',cx:-2,cy:-.7,rx:64,ry:10,transform:'rotate(-3 -2 -.7)',fill:shade,opacity:.53});
 node(g,'ellipse',{'data-copier-shadow':'contact',cx:7,cy:-1.75,rx:50,ry:4.8,transform:'rotate(-3 7 -1.75)',fill:shade});
 const outline=node(g,'g',{'data-copier-fallback':'',transform:'scale(1.1 1.48)'});
 function finish(id,colors,x2='82%'){
  const key=prefix+id,grad=node(defs,'linearGradient',{id:key,x1:'8%',y1:'0%',x2,y2:'100%'});
  colors.forEach((c,i)=>node(grad,'stop',{offset:100*i/(colors.length-1)+'%','stop-color':c}));
  return 'url(#'+key+')';
 }
 const shell=finish('shell',['#dcd6be','#c5c2a9','#969e8c','#777f76']);
 const side=finish('side',['#a29e8a','#7e877a','#626d65'],'35%');
 const fascia=finish('fascia',['#5e7168','#384e47','#293e39'],'61%');
 const rim=finish('rim',['#f4e8ca','#d9d5bb','#aeb29c']);
 const hood=finish('hood',['#9aab9e','#6d8578','#50695e','#40564e']);
 const recess=finish('recess',['#1c2b27','#30463d','#647568'],'45%');
 const paper=finish('paper',['#efe6c9','#e1dec7','#faf0d7']);
 const edge='#59675b';
 const skin=(d,fill,stroke='none',width=1)=>node(outline,'path',{d,fill,stroke,'stroke-width':width,'stroke-linejoin':'round','stroke-linecap':'round'});
 // Small material edges and enclosed, shaded openings instead of flat graphics.
 skin('M-49 -79 L-28 -65 L-27 -2 -48 -13 Q-50 -15 -50 -19Z',side,edge,1.05);
 skin('M-28 -65 L51 -79 L52 -18 Q52 -14 48 -12 L-25 1 Q-28 1 -28 -3Z',shell,edge,1.2);
 skin('M-47 -73 L-31 -62 M-47 -19 L-31 -10','none','#bdbaa1',.64);
 skin('M-44 -64 L-36 -58 -36 -44 -44 -50Z','#687970','#637265',.55);
 for(let row=0;row<5;row++)skin(`M-42 ${-61+row*2} l4 3`,'none','#394a43',.7);
 // An inset finished paper bay with a return lip and a sheet lying on its tray.
 skin('M-24 -57 Q-24 -61 -20 -62 L43 -73 Q47 -74 47 -70 L47 -46 -23 -34Z',fascia,'#637065',.8);
 skin('M-18 -53 L39 -63 L39 -49 -19 -39Z',recess,'#263a34',.85);
 skin('M-19 -43 L39 -53 42 -49 -18 -38Z','#778879');
 skin('M-9 -44 L30 -51 38 -46 Q35 -44 30 -43 L-5 -37 -12 -41Z',paper,'#9b9e87',.55);
 skin('M-8 -42 L-4 -39 28 -45 M-4 -43 L28 -49','none','#b0ae9a',.48);
 skin('M-22 -36 L47 -48 47 -44 -21 -31Z',hood,'#455a50',.65);
 skin('M-21 -35 L45 -47','none','#9fae99',.6);
 // Two paper cassettes have independent gaps, beveled pulls and recessed labels.
 for(const y of [-29,-17]){
  skin(`M-23 ${y} L47 ${y-12} L47 ${y-2} -23 ${y+10}Z`,shell,'#788478',.7);
  skin(`M-20 ${y+1.5} L43 ${y-9.4}`,'none','#dfdbc0',.56);
  skin(`M3 ${y-.7} L23 ${y-4.1} L22 ${y+.6} 4 ${y+3.8}Z`,fascia,edge,.45);
  skin(`M6 ${y+2.1} L20 ${y-.3}`,'none','#8d9c8b',.45);
  skin(`M34 ${y-5.7} l7 -1.2 v2.6 l-7 1.2Z`,'#ded8bb');
 }
 // Flatbed bevel and hinged automatic document feeder beneath the contact pads.
 skin('M-50 -83 L31 -97 L54 -81 L53 -76 -28 -62 -50 -78Z',rim,edge,1.1);
 skin('M-49 -82 L33 -96 51 -83 L-29 -69Z','#e7e1c9','#a8ac95',.7);
 skin('M-48 -81 L-29 -67 L52 -81','none','#faf1d5',1.1);
 skin('M-35 -84 L31 -95 42 -88 L-24 -76Z','#859589','#61756a',.68);
 skin('M-44 -87 L28 -100 Q33 -101 36 -98 L44 -91 44 -87 -27 -74 -44 -84Z',hood,edge,1.02);
 skin('M-41 -87 L30 -99 40 -91 -27 -80Z','#92a290','#adbaaa',.6);
 skin('M-37 -87 L24 -97 33 -91 -28 -80Z','#464f46');
 skin('M-31 -87 L21 -96 28 -92 -24 -83Z','#637a6d');
 skin('M-25 -87 L15 -94 22 -91 -19 -84Z',paper,'#b6b49b',.52);
 skin('M-27 -78 L42 -90 M-44 -83 L-29 -73 M-33 -82 L-27 -78','none','#bcc4ae',.62);
 // Angled display glass, hardware keys, and a single quiet ready indicator.
 skin('M5 -68 L45 -75 L48 -71 L8 -63Z',fascia,'#455b51',.68);
 skin('M10 -67 L22 -69 L24 -67 L12 -65Z','#94bfb1','#74928a',.48);
 skin('M12 -66.45 l8 -1.4','none','#c5ddc3',.42);
 for(const x of [28,32,36,42])node(outline,'ellipse',{cx:x,cy:-67.6-(x-28)*.17,rx:x===42?1.9:1.02,ry:x===42?1.16:.74,fill:x===42?'#aacaa0':'#b3b49d'});
 // A single background fixture, kept behind the desk and foreground actor.
 // The pads are hidden after decode, but still provide measurable ledge contacts.
 const photo=node(g,'image',{'data-copier-photo':'',...copierArt,preserveAspectRatio:'xMidYMid meet'});
 const pads=coffeeSet.pads.map(([cx,cy],i)=>node(g,'ellipse',{'data-copier-pad':i?'right':'left',cx,cy,rx:4.7,ry:2.0,fill:'#68786d',stroke:'#a9ad99','stroke-width':.72}));
 photo.addEventListener?.('load',()=>{
  show(outline,false);
  for(const pad of pads)pad.setAttribute('opacity','0');
 },{once:true});
 photo.setAttribute('href','../assets/equipment-photographic/copier.webp');
 return g;
}
function sceneBackground(parent,task,onCue){
 const {kind}=task;
 const actors=[];let machine=null,banner=null,cake=null,table=null;
 if(OFFICE_VEHICLES.has(kind))return {vehicle:mountOfficeVehicle(parent,kind,{onCue})};
 if(kind==='passer')actors.push(mountColleague(parent,task.walking?'lark':'spool'));
 if(kind==='coffee')actors.push(mountColleague(parent,'pip'),mountColleague(parent,'spool',{farArm:'right'}));
 if(kind==='birthday'){
  // The grips and cake pass in front of the support poles.
  banner=node(parent,'g',{'data-office-prop':'birthday-banner'});
  ['lark','spool','pip','spool'].forEach((design,i)=>actors.push(mountColleague(parent,design,{service:i===3})));
  table=node(parent,'g',{'data-office-prop':'birthday-table'});
  node(table,'path',{d:'M-48 0 V47 M48 0 V47',stroke:'#4c695b','stroke-width':7});
  node(table,'path',{d:'M-49 9 V41 M47 9 V41 M-45 34 H45',stroke:'#a6b59b','stroke-width':1.1});
  for(const x of [-48,48]){
   node(table,'circle',{cx:x,cy:47,r:4,fill:'#263a33'});
   node(table,'circle',{cx:x,cy:47,r:1.6,fill:'#bdc1a4'});
  }
  node(table,'path',{'data-table-handle':true,d:'M-48 0 V-34 H-72',stroke:'#4c695b','stroke-width':4,fill:'none','stroke-linecap':'round'});
  const tablePaint=partyPaint(table);
  node(table,'path',{d:'M-61 0 Q-59 10 0 13 Q58 11 61 0 V4 Q54 15 0 16 Q-56 14 -61 4Z',fill:'#445e53'});
  node(table,'ellipse',{cx:0,cy:0,rx:62,ry:12,fill:tablePaint('laminate',['#b5bba0','#7b9b82','#526f62'],'vertical'),stroke:'#385547','stroke-width':2});
  node(table,'path',{d:'M-55 0 Q0 -15 55 0',fill:'none',stroke:'#e0ddae','stroke-width':.9,opacity:.76});
  cake=node(parent,'g',{'data-office-prop':'cake'});
  const cakePaint=partyPaint(cake);
  const sponge=cakePaint('sponge',['#b07c68','#f4c5a3','#dea38c','#946453']);
  const cream=cakePaint('icing',['#fff5dd','#f1dbc1','#d9a88b'],'vertical');
  const wax=cakePaint('wax',['#2c625a','#9bd3a9','#4a8273']);
  node(cake,'ellipse',{cx:0,cy:1,rx:32,ry:7,fill:'#9c8469'});
  node(cake,'ellipse',{cx:0,cy:0,rx:32,ry:7,fill:'#ebe2bc',stroke:'#c3ac85','stroke-width':.9});
  node(cake,'path',{d:'M-27 -4 V-26 Q0 -38 27 -26 V-4 Q0 10 -27 -4Z',fill:sponge,stroke:'#957a66','stroke-width':1.1});
  node(cake,'path',{d:'M-26 -12 Q0 -2 26 -12 V-9 Q0 1 -26 -9Z',fill:'#f5d9bd',opacity:.86});
  node(cake,'path',{d:'M-27 -26 Q0 -35 27 -26 V-19 Q22 -20 19 -16 Q15 -14 11 -20 Q7 -14 2 -14 Q-4 -14 -7 -19 Q-11 -14 -16 -17 Q-22 -16 -27 -22Z',fill:cream});
  node(cake,'ellipse',{cx:0,cy:-26,rx:27,ry:7,fill:cream,stroke:'#fdf0cf','stroke-width':.6});
  for(const [x,y,c] of [[-21,-27,'#a55e50'],[-9,-24,'#6c9681'],[0,-22,'#b77b56'],[10,-24,'#a55e50'],[20,-27,'#6c9681']])
   node(cake,'ellipse',{cx:x,cy:y,rx:1.8,ry:.95,fill:c});
  for(const x of [-12,0,12]){
   node(cake,'rect',{x:x-1.5,y:-43,width:3,height:15,rx:.85,fill:wax});
   node(cake,'path',{d:`M${x-1.3} -38 l2.6 -2 m-2.6 7 l2.6 -2`,stroke:'#f1e4a9','stroke-width':.64});
   node(cake,'path',{d:`M${x} -43 v-2`,stroke:'#6c5b43','stroke-width':.64});
   node(cake,'path',{d:`M${x} -51 q4 5 1.1 7 q-3 1 -3.2 -2 q.2 -2 2.1 -5Z`,fill:'#e5a858'});
   node(cake,'ellipse',{cx:x,cy:-46,rx:.75,ry:1.45,fill:'#fff1b4'});
  }
  node(banner,'path',{'data-banner-poles':true,d:`M${bannerSet.left} ${OFFICE_AISLE_FLOOR_Y} V259 M${bannerSet.right} ${OFFICE_AISLE_FLOOR_Y} V259`,stroke:'#7d977e','stroke-width':4});
  const cloth=node(banner,'g',{'data-banner-cloth':true});
  const linen=partyPaint(cloth)('linen',['#f0e7be','#d7dec0','#a6b394'],'vertical');
  node(cloth,'path',{d:`M${bannerSet.left} 259 Q767 283 ${bannerSet.right} 259 L${bannerSet.right-4} 291 Q767 321 ${bannerSet.left+4} 291Z`,fill:linen,stroke:'#7f977d','stroke-width':1.5});
  node(cloth,'path',{d:`M${bannerSet.left+7} 264 Q767 287 ${bannerSet.right-7} 264 M${bannerSet.left+8} 287 Q767 316 ${bannerSet.right-8} 287`,fill:'none',stroke:'#617c64','stroke-width':.8,'stroke-dasharray':'3 2'});
  for(const x of [bannerSet.left+5,bannerSet.right-5])node(cloth,'circle',{cx:x,cy:273,r:1.6,fill:'#8b865f',stroke:'#f3e2a7','stroke-width':.7});
  for(const [x,text]of [[553,'HAPPY'],[974,'BIRTHDAY']])node(cloth,'text',{x,y:292,'text-anchor':'middle','font-family':'Georgia,serif','font-size':19,'font-weight':700,fill:'#355346','letter-spacing':2},text);
 }
 return {actors,machine,banner,cake,table};
}

function approvalReach(resolve,base,target){
 const rest=pixelContact(base,'right');
 const at=weight=>({
  x:rest.x+(target.x-rest.x)*weight,
  y:rest.y+(target.y-rest.y)*weight,
  angle:rest.angle+(target.angle-rest.angle)*weight
 });
 return [0,.25,.5,.75,1].every(weight=>(resolve('right',at(weight))?.error??Infinity)<2)?at:null;
}

function hatReachPath(resolve,base,crown,character){
 const rest=pixelContact(base,'right');
 // C-3PO's ordinary open hand rests turned inward at the wrist.
 if(character==='aureus'){
  const flex=Math.abs(base.rightShoulder||0)+Math.abs(base.rightElbow||0)+Math.abs(base.rightWrist||0);
  rest.angle+=58*clamp(1-flex/35);
 }
 const sonny=character==='nexus';
 const aureus=character==='aureus';
 const points=[rest,
  {x:crown.x+170,y:crown.y+(sonny?330:290),angle:sonny?90:100},
  {x:crown.x+(sonny?220:190),y:crown.y+(sonny?0:80),angle:sonny?80:145},
  // Approach the brim from the side: Aureus's heavier wrist stays clear of his eye.
  {x:crown.x+34,y:crown.y,angle:sonny?-35:aureus?105:160}
 ];
 function at(progress){
  const index=Math.min(2,Math.floor(progress*3)),w=smoothstep(clamp(progress*3-index));
  const from=points[index],to=points[index+1];
  return {x:from.x+(to.x-from.x)*w,y:from.y+(to.y-from.y)*w,angle:from.angle+(to.angle-from.angle)*w};
 }
 // Validate the path as well as the endpoint so the hat can stay attached
 // without stretching a visible arm through the forehead.
 const reachable=Array.from({length:25},(_,i)=>resolve('right',at(i/24))?.error)
  .every(error=>Number.isFinite(error)&&error<=2);
 return reachable?at:null;
}

const BLOWER_MOUTHPIECE_X=-52;
export function blowerMouthGrip(character,mouth){
 if(!['nexus','aureus'].includes(character)||![mouth?.x,mouth?.y].every(Number.isFinite))return null;
 // The pink housing continues to register to the palm. Only its small
 // mouthpiece touches the lips, leaving the hand outside the face.
 return {x:mouth.x-BLOWER_MOUTHPIECE_X,y:mouth.y,angle:character==='aureus'?72:63};
}

// The Atlas arm rolls through depth as it leaves its normal desk posture.
// Open the elbow before reaching the brim and unwind on the way back.
export function atlasPartyHatElbow(lift){return smoothstep(clamp((lift-.12)/.43));}

/** Owns the permanent copier fixture and temporary office/celebration nodes. */
export function createLivingWorkshop({scene,svg,onCue=()=>{},onCancelCue=()=>{},onCancelStory=()=>{},seed=14741}={}){
 const policy=createLifePolicy({seed});
 const officeStory=createOfficeStories({scene,mountBoss,onCue,cancelCues:onCancelStory});
 let storyError=null,shotError=null,rocketError=null,lastDeskPop=null,lastSceneContext=null;
 const rocket=createRocketPerformance({scene,onCue,cancelCues:onCancelStory});
 let witnessActor=null,secondWitness=null;
 const bellReaction=createPopOfficeReaction(scene,randomFrom((seed||1)^5107),svg);
 const scoreboard=createDeskPopBoard({parent:scene.officeLayer});
 const deskPop=createDeskPopPerformance({scene,svg,onCue,cancelCues:onCancelStory,onShot(event){
  const count=policy.recordDeskPop(event.id);if(count===null)return;
  const shot=deskPop.snapshot();
  lastDeskPop={...event,start:shot.start,at:event.time,count};latest.deskPops=count;
  scoreboard.record({id:event.id,count,time:event.time,room:event.room});
  bellReaction.trigger(event);
 }});
 // The copier belongs to the room, independently of transient colleague visits.
 const fixtures=node(scene.officeLayer,'g',{'data-life-layer':'fixtures','aria-hidden':'true'});
 const machine=copier(fixtures);move(machine,COPIER_ORIGIN.x,COPIER_ORIGIN.y,COPIER_ORIGIN.scale);
 const rear=node(scene.officeLayer,'g',{'data-life-layer':'rear','aria-hidden':'true'});
 const grounded=createGroundedOffice({scene,svg,onCue,cancelCues:onCancelStory});
 const front=node(scene.propsLayer,'g',{'data-life-layer':'celebration','aria-hidden':'true'});
 let backgroundId=null,background=null,foregroundId=null,prop=null,lastCue=null,disposed=false,latest={deskPops:0,pace:1},hatOnHead=null,hatLow=false,gesturePlan=null,exchange=null,retirement=null,lastTime=0;
 function clearRetirement(){retirement?.remove();retirement=null;}
 function placeBackgroundActor(actor,x,y,scale,from,to,angle=0){
  actor.officePosition={x,y,scale,angle};
  move(actor.g,x,y,scale);
  actor.drive(x,from,to,scale,angle);
 }
 function retireOfficeActors({actors,banner,table,cake},now){
  const active=actors.filter(a=>a.officePosition&&a.officePosition.x>-110&&a.officePosition.x<1646);
  if(!active.length)return null;
  const group=node(scene.officeLayer,'g',{'data-life-layer':'departing','aria-hidden':'true'});
  const props=[banner,table,cake].filter(prop=>prop&&prop.getAttribute('display')!=='none');
  if(props.includes(banner))group.append(banner);
  for(const actor of active){
   group.append(actor.g);
   if(!actor.officeCoffee){actor.arm('left');actor.arm('right');actor.tiltHead(0);}
  }
  for(const prop of props)if(prop!==banner)group.append(prop);
  return {sample(time){
   const ms=time-now,propAlpha=birthdayRetirementOpacity(ms);
   let following=props.length>0&&propAlpha>0;
   for(const prop of props){
    if(propAlpha>0)prop.setAttribute('opacity',String(propAlpha));
    else prop.remove();
   }
   for(const actor of active){
    const {x,y,scale,angle}=actor.officePosition,f=officeEgress(x,ms);
    if(f.done){actor.g.remove();continue;}
    following=true;move(actor.g,f.x,y,scale);
    const carry=actor.officeCoffee;
    if(carry){
     const {near,cup,release}=coffeeRetirementPose(carry,actor.restHand(carry.near.side),ms);
     actor.drive(f.x,x,f.wing,scale,angle*(1-release));
     actor.arm(near.side,near.hand,near.mode);
     actor.arm(cup.side,cup.hand,'cup',cup.lift);
     actor.tiltHead(cup.headTilt);
    }else actor.drive(f.x,x,f.wing,scale);
   }
   return following;
  },remove:()=>group.remove()};
 }
 function clearRear({retire=false}={}){
  if((exchange&&(exchange.greet||exchange.respond)&&!exchange.finished)||background?.vehicle?.needsCancel())onCancelCue();
  exchange=null;clearRetirement();grounded.clear();
  if(retire&&background){
   retirement=background.vehicle?background.vehicle.retire(scene.officeLayer,lastTime):retireOfficeActors(background,lastTime);
  }
  rear.replaceChildren();backgroundId=null;background=null;
 }
 function clearFront(){officeStory.cancel();deskPop.cancel();rocket.cancel();witnessActor?.g.remove();secondWitness?.g.remove();witnessActor=secondWitness=null;gesturePlan?.clip?.remove();gesturePlan?.confetti?.group.remove();prop?.remove();front.replaceChildren();foregroundId=null;prop=null;hatOnHead=null;hatLow=false;gesturePlan=null;if(!disposed&&front.parentNode!==scene.propsLayer)scene.propsLayer.append(front);}
 function updateRear(task,context,{hardCut=false,workArrival=false}={}){
  if(!task){
   if(backgroundId)clearRear({retire:!hardCut&&(workArrival||context.busy||context.pressure>=.5)});
   return;
  }
  if(Object.hasOwn(GROUNDED,task.kind)){
   if(backgroundId!==task.id){clearRear();backgroundId=task.id;}
   const frame=grounded.sample(task,context);task.visible=frame.visible===true;task.payoff=frame.payoff===true;task.phase=frame.phase;return frame.pose;
  }
  if(backgroundId!==task.id){clearRear();backgroundId=task.id;background=sceneBackground(rear,task,onCue);}
  if(background.vehicle){
   const frame=background.vehicle.sample(task,context);task.visible=frame.visible;
   if(task.kind===CART_STORY){task.phase=frame.phase;task.payoff=frame.payoff;return frame.pose;}
   return;
  }
  const {actors,banner,cake,table}=background,t=task.progress;
  if(task.kind==='passer'){
   const actor=actors[0],f=colleagueFrame(t,context.character,actor.walking,context.pose);
   placeBackgroundActor(actor,f.x,OFFICE_AISLE_FLOOR_Y,.69*OFFICE_SCALE*BACKGROUND_COLLEAGUE_SCALE,f.from,f.to);
   actor.tiltHead(f.headTilt);
   actor.arm('right',{x:f.waveX,y:f.waveY},f.waveY<-78?'wave':'relax');
   actor.countryHat({time:lastTime,wanted:!!context.country,freeHands:['left']});
   if(!exchange)exchange={greet:false,respond:false,finished:false};
   if(!exchange.greet&&t>=f.greetingAt&&t<.49){
    exchange.greet=true;onCue('wake-soft',{id:'colleague-'+task.id+'-greeting',x:f.x,character:f.voice,intensity:.55,decorative:true});
   }
   if(!exchange.respond&&t>=f.responseAt&&t<.70){
    exchange.respond=true;onCue('affirmation',{id:'colleague-'+task.id+'-reply',x:768,intensity:.55,decorative:true});
   }
   if(t>.85)exchange.finished=true;
   return f.pose;
  }
  if(task.kind==='coffee'){
   actors.forEach((actor,i)=>{
    const {x,y,scale,angle,enter,leave,entry,mark,settled,hand:ledge}=coffeePlacement(t,i);
    placeBackgroundActor(actor,x,y,scale,enter<1?entry:mark,leave>0?entry:mark,angle);
    // The near hand settles on its own copier ledge; the other owns the cup.
    const contactSide=i?'left':'right';
    let near={side:contactSide,hand:actor.restHand(contactSide),mode:'relax'};
    if(settled){
     const reach=smoothstep(clamp((t-.16)/.03))*(1-smoothstep(clamp((t-.80)/.03)));
     near=handTo(actor,contactSide,ledge,{x,y,scale,angle},reach);
    }
    else actor.arm(contactSide);
    const cup=coffeeCupFrame(t,i),{side,hand,lift,headTilt}=cup;
    actor.officeCoffee={index:i,near,cup};
    actor.arm(side,hand,'cup',lift);
    actor.tiltHead(headTilt);
    actor.countryHat({time:lastTime,wanted:!!context.country,freeHands:settled?[]:[contactSide],canStart:!settled&&(leave>0||t<=.16-1900/23000)});
   });return;
  }
  // Enter -> table/cake -> erect banner -> quiet party -> lower -> remove -> exit.
  const cakeCarrier=birthdayOfficeRoute(t,2);
  const cakeTravel=cakeCarrier.x-cakeCarrier.target;
  const erected=clamp((t-.20)/.10)*(1-clamp((t-.71)/.10));
  actors.forEach((actor,i)=>{
   const {x,from,to}=birthdayOfficeRoute(t,i);
   // The last holder stands one pace behind the cake, keeping the eye above the candle line.
   const floor=OFFICE_AISLE_FLOOR_Y+(i===3?-2:0),scale=(i===3?.63:.65)*OFFICE_SCALE*BACKGROUND_COLLEAGUE_SCALE;
   placeBackgroundActor(actor,x,floor,scale,from,to);
   if(i===0||i===3){
    if(t>=.18&&t<=.83)handTo(actor,'right',{x:i===0?bannerSet.left:bannerSet.right,y:489},{x,y:floor,scale,angle:0});
    else actor.arm('right');
   }
   if(i===2){
    if(t<.20||t>.82)handTo(actor,'left',{x:946+cakeTravel,y:484.5},{x,y:floor,scale,angle:0});
    else actor.arm('left');
   }
   actor.countryHat({time:lastTime,wanted:!!context.country,freeHands:i===2?['right']:['left']});
  });
  show(table,true);move(table,1000+cakeTravel,510,.75);
  show(cake,true);move(cake,1000+cakeTravel,504,.75);
  show(banner,t>.18&&t<.83);
  const top=489-230*erected;
  banner.querySelector('[data-banner-poles]').setAttribute('d',`M${bannerSet.left} ${OFFICE_AISLE_FLOOR_Y} V${top} M${bannerSet.right} ${OFFICE_AISLE_FLOOR_Y} V${top}`);
  banner.querySelector('[data-banner-cloth]').setAttribute('transform',`translate(0 ${top}) scale(1 ${Math.max(.04,erected)}) translate(0 -259)`);
 }
 function foregroundProp(kind){
  const g=node(front,'g',{'data-celebration':kind});
    const paint=partyPaint(g);
  if(kind==='hat'){
     const paper=paint('cone',['#9f7340','#e1be73','#fff0ae','#d6aa5d','#916840']);
     const ribbon=paint('band',['#334f4b','#588976','#90b08e','#476d64','#2e524b']);
     node(g,'path',{d:'M-34 0 L0 -74 L34 0 Q0 14 -34 0Z',fill:paper,stroke:'#78633e','stroke-width':1.35});
     node(g,'path',{d:'M-16 -35 Q0 -32 13 -44 L18 -34 Q0 -23 -20 -27Z M-24 -19 Q1 -13 22 -26 L27 -17 Q0 -4 -28 -11Z',fill:ribbon});
     node(g,'path',{d:'M-28 -1 Q0 8 28 -1 M-24 -11 L-3 -61',fill:'none',stroke:'#fff1bd','stroke-width':.85,opacity:.8});
     node(g,'circle',{cx:0,cy:-76,r:6,fill:paint('pom',['#8eae97','#e7efc9','#a5c2a3'],'vertical'),stroke:'#7c9c85','stroke-width':.65});
     node(g,'path',{d:'M-3 -77 Q0 -80 2.5 -78 m-5 3 q2 -2 4 -1',fill:'none',stroke:'#f1f4d1','stroke-width':.7});
  }else if(kind==='blower'){
   // Keep the palm fulcrum and nozzle fixed. Bright enamel against the metal
   // fingers and the pleated orange rubber should read in the room-wide shot.
   const shell=paint('raspberry-enamel',['#652237','#a52e56','#f47496','#b63d65','#632138'],'vertical');
   const release=paint('yellow-guard',['#fff3bb','#ffcc64','#d8893d'],'vertical');
   const accordion=paint('accordion',['#9c382d','#ffaf43','#ffdd6c','#ef663c','#923b38']);
    const mouthpiece=node(g,'g',{'data-blower-mouthpiece':true,display:'none'});
    node(mouthpiece,'path',{d:`M${BLOWER_MOUTHPIECE_X} -2.5 H-39 L-34 -4.5 H-20 Q-13 -4.5 -10 1 L-6 6 Q-5 9 -9 10 H-14 L-18 6 Q-21 4.5 -24 4.5 H-39 L-42 2.5 H${BLOWER_MOUTHPIECE_X}Z`,fill:shell,stroke:'#541d35','stroke-width':1.5});
    node(mouthpiece,'path',{d:'M-44 -2 H-40 V3 H-44Z M-32 -3.5 H-29 V4 H-32Z',fill:release,stroke:'#753248','stroke-width':.7});
   node(g,'path',{d:'M-12 8 Q-14 13 -8 15 L31 15 Q35 15 35 11 V4 Q35 -2 40 -2 H44 V-7 H39 Q29 -7 29 3 V8Z',fill:shell,stroke:'#541d35','stroke-width':1.65});
   node(g,'path',{d:'M-9 9.5 H29 Q32 9.5 32 6.5 V3.5 Q32 -.5 35 -2.5',fill:'none',stroke:'#ffb6b3','stroke-width':1.25});
   node(g,'path',{d:'M-10.5 10.5 L-7 14 H-3 L-6.5 9Z M1 9 L4.5 14 H8.5 L5 9Z',fill:release,opacity:.94});
   const folds=node(g,'g',{'data-pump-folds':true});
   node(folds,'path',{d:'M11 8 L7 4 L11 1 L7 -3 L11 -6 L7 -10 L11 -13 H28 L33 -10 L28 -6 L33 -3 L28 1 L33 4 L28 8Z',fill:accordion,stroke:'#78333a','stroke-width':1.5});
   node(folds,'path',{d:'M8 -10 L11 -6 H28 L32 -10Z M8 -3 L11 1 H28 L32 -3Z M8 4 L11 8 H28 L32 4Z',fill:'#a83843',opacity:.72});
   node(folds,'path',{d:'M8.5 3.4 H31 M8.5 -3.5 H31 M8.5 -10.6 H31',fill:'none',stroke:'#fff2ad','stroke-width':1.3,'stroke-linecap':'round'});
   const press=node(g,'g',{'data-pump-press':true});
   node(press,'path',{d:'M-14 -16 Q-16 -13 -13 -10 H29 V-15Z',fill:shell,stroke:'#551f35','stroke-width':1.55});
   node(press,'path',{d:'M-11 -14.6 H26',fill:'none',stroke:'#ffd7b4','stroke-width':1.15,'stroke-linecap':'round'});
   node(press,'path',{d:'M-12 -14 L-7.5 -11.1 H-3.8 L-8.2 -14Z M-.5 -14 L3.5 -11.1 H7 L3.3 -14Z',fill:release});
   // Paper, not an emitted effect: each printed band stays on the same
   // curling path as the ribbon and returns into a tight curl on release.
   const ribbonPath='M0 0 Q12 -4 25 -9';
   node(g,'path',{'data-blower-ribbon':true,d:ribbonPath,fill:'none',stroke:'#62263b','stroke-width':15,'stroke-linecap':'round'});
   node(g,'path',{'data-blower-ribbon':true,'data-blower':true,d:ribbonPath,fill:'none',stroke:'#fff0a7','stroke-width':11.8,'stroke-linecap':'round'});
   node(g,'path',{'data-blower-ribbon':true,d:ribbonPath,fill:'none',stroke:'#db4773','stroke-width':11.8,'stroke-dasharray':'10 13','stroke-dashoffset':-5,'stroke-linecap':'butt'});
   node(g,'path',{'data-blower-ribbon':true,d:ribbonPath,fill:'none',stroke:'#fff9d6','stroke-width':1.2,opacity:.62,'stroke-linecap':'round'});
   node(g,'path',{d:'M37 -8.5 Q39 -10 42 -8.5 V-.5 Q38 1 37 -1Z',fill:release,stroke:'#753248','stroke-width':1.15});
  }else if(kind==='popper'){
   // The pinch mark (local origin) is on the lower wrapper, not the
   // tube's bottom edge. The body extends through the drawn fingers.
     const wrapper=paint('wrapper',['#9b784c','#ddbf81','#f6e2ab','#bf9d68','#8c6948']);
     const foil=paint('foil',['#35554f','#5f8e78','#9dbaa0','#446d60','#35554f']);
     node(g,'path',{d:'M-7 12 L-9 -36 Q0 -41 9 -36 L7 12 Q0 16 -7 12Z',fill:wrapper,stroke:'#65523b','stroke-width':1.25});
     node(g,'path',{d:'M-7.9 -15 L8.5 -24 L8.1 -19 L-7.7 -10Z M-8.4 -26 L9 -35 L8.8 -30 L-8.1 -21Z',fill:foil});
     node(g,'path',{d:'M-3 -4 L3 -7 M-2 -1 L2 -3 M-2 2 L2 0',fill:'none',stroke:'#856245','stroke-width':.65});
   node(g,'path',{d:'M-4.9 8 L-6.5 -29',fill:'none',stroke:'#f9deb1','stroke-width':1,'stroke-linecap':'round'});
   node(g,'path',{d:'M-7 8 Q0 11 7 8 L7 12 Q0 16 -7 12 Z',fill:'#966848',stroke:'#65523b','stroke-width':1});
   const rim=node(g,'g',{'data-popper-rim':true,transform:'translate(0 -37.6)'});
   node(rim,'ellipse',{rx:9.2,ry:3.7,fill:'#526a5e',stroke:'#eace9e','stroke-width':1.4});
   node(rim,'path',{d:'M-6 -1.1 Q0 -3 5 -1',fill:'none',stroke:'#89a598','stroke-width':.8});
   node(rim,'path',{'data-popper-tissue':true,d:'M-6.4 0 Q-3.8 -2.6 -.6 -.9 Q1 -2 2.5 -.7 Q5 -1.7 6.4 .2 Q.2 2.5 -6.4 0Z',
    fill:'#f6d89e',stroke:'#c4a474','stroke-width':.5});
  }
  return g;
 }
 function gesture(task,context){
  if(!task)return {};
  const {kind,progress:t}=task,base=context.pose||{};
  if(kind==='fireworks'){
   if(foregroundId!==task.id){
    clearFront();rocketError=null;foregroundId=task.id;
    const basePose={...base,recline:0,lean:0,view:'front',viewWeights:{front:1},tilt:0};
    gesturePlan={basePose,pendingRocket:{id:task.id,character:context.character,start:task.start,basePose,resolveContact:context.solveHand}};
   }
   const frame=rocket.sample(lastTime);task.phase=frame.stage??'Preparing the props';task.payoff=!!rocket.snapshot()?.reported;
   return {...gesturePlan.basePose,...frame.pose};
  }
  if(kind==='desk-pop'){
   if(foregroundId!==task.id){
    clearFront();shotError=null;foregroundId=task.id;
    const basePose={...base,recline:0,lean:0,view:'front',viewWeights:{front:1},tilt:0};
    gesturePlan={basePose,pendingShot:{id:task.id,character:context.character,room:context.room,start:task.start,basePose,
     resolveContact:context.solveHand,variant:task.variant,preview:task.preview}};
   }
   if(task.variant!==0){
    const elapsed=lastTime-task.start;
    if(!witnessActor){witnessActor=mountColleague(rear,task.variant===1?'lark':'spool');witnessActor.g.setAttribute('data-desk-pop-witness',String(task.variant));}
    const shot=deskPop.snapshot(),age=shot?.fired?lastTime-shot.shotTime:-1;
    const flinch=age>=0?smoothstep(clamp(age/80))*(1-smoothstep(clamp((age-110)/440))):0;
    const stare=age>=0?smoothstep(clamp((age-240)/240))*(1-smoothstep(clamp((age-1320)/350))):0;
    // Sprint off only after the witnessed surprise, not a predicted animation timestamp.
    const enter=smoothstep(clamp(elapsed/900)),leave=age<0?0:smoothstep(clamp((age-130)/780));
    const left=task.variant===1,mark=left?530:1030,entry=left?-80:1616;
    const x=mark+(entry-mark)*(1-enter+leave),direction=left?-1:1,size=.83*BACKGROUND_COLLEAGUE_SCALE;
    move(witnessActor.g,x,OFFICE_AISLE_FLOOR_Y-25*flinch,size);witnessActor.drive(x,enter<1?entry:mark,leave>0?entry:mark,size,flinch*12*direction);
    witnessActor.tiltHead(direction*(flinch*25-stare*11+(left?0:stare*5*Math.sin(age*.021))));
    for(const side of ['left','right']){
      const home=witnessActor.restHand(side),sign=side==='right'?1:-1;
      const weight=left?flinch:(side==='left'?Math.max(flinch,stare*.5):0);
      if(home&&weight>0)witnessActor.arm(side,{x:home.x+(sign*35-home.x)*weight,y:home.y+(-105-home.y)*weight},'wave');
      else witnessActor.arm(side);
    }
    // The group variation places a second, physically present visitor in the aisle.
    // Both flee only when the rendering controller actually witnesses the surprise.
    if(task.variant===2){
     if(!secondWitness){secondWitness=mountColleague(rear,'pip');secondWitness.g.setAttribute('data-startled-visitor','pip');}
     const start=-92,spot=422,arrive=smoothstep(clamp(elapsed/1200)),escape=age<0?0:smoothstep(clamp((age-225)/940));
     const hop=age<0?0:Math.sin(Math.PI*clamp((age-60)/275));
     const walk=spot+(start-spot)*(1-arrive+escape),pipSize=.80*BACKGROUND_COLLEAGUE_SCALE;
     move(secondWitness.g,walk,OFFICE_AISLE_FLOOR_Y-18*hop,pipSize);
     secondWitness.drive(walk,arrive<1?start:spot,escape>0?start:spot,pipSize,-6*hop);
     secondWitness.tiltHead(15*hop);
     for(const side of ['left','right']){
      const home=secondWitness.restHand(side);if(hop>.001)secondWitness.arm(side,{x:home.x+(side==='right'?9:-9)*hop,y:home.y-18*hop},'wave');else secondWitness.arm(side);
     }
    }

   }
   const frame=deskPop.sample(lastTime);task.phase=frame.stage??'Preparing the prop';
   task.payoff=!!deskPop.snapshot()?.fired;task.visible=task.payoff;
   return {...gesturePlan.basePose,...frame.pose};
  }
  if(kind===SMOKE_STORY){
   if(foregroundId!==task.id){
    clearFront();foregroundId=task.id;storyError=null;
    const basePose={...base,recline:0,view:'front',viewWeights:{front:1},tilt:0};
    gesturePlan={basePose,pendingStory:{id:task.id,kind,character:context.character,start:task.start,basePose,resolveContact:context.solveHand,preview:task.preview,country:context.country}};
   }
   const frame=officeStory.sample(lastTime);task.phase=frame.stage??'Preparing the Worker';task.payoff=frame.payoff;
   return {...gesturePlan.basePose,...frame.pose};
  }
  if(kind==='popper'){
   if(foregroundId!==task.id){
    clearFront();foregroundId=task.id;prop=foregroundProp(kind);
    gesturePlan={basePose:{...base},id:task.id};
   }
   const frame=gesturePlan.popper=partyPopperFrame(t,gesturePlan.basePose);
   if(!frame)return {};
   gesturePlan.confettiProgress=t;task.phase=frame.stage;
   prop.setAttribute('data-owner',frame.owner);
   prop.setAttribute('data-popper-stage',frame.stage);show(prop,true);
   prop.setAttribute('opacity',1-smoothstep(clamp((t-.947)/.047)));
   const paper=prop.querySelector('[data-popper-tissue]');
   if(paper)show(paper,t<POPPER_RELEASE);
   return {...frame.pose,...(context.character==='aureus'?{}:{expression:'delighted',view:'front',viewWeights:{front:1}})};
  }
  if(kind==='blower'){
   if(foregroundId!==task.id){
    clearFront();foregroundId=task.id;prop=foregroundProp(kind);
    const stable={...base,shiftX:base.shiftX||0,recline:0,lean:0};
    const pickup=solveContact('right',{x:850,y:604,angle:0},stable);
    const raised=solveContact('right',{x:866,y:414,angle:0},stable);
     const mouthGrip=blowerMouthGrip(context.character,context.attachments?.mouth);
     const mouthReach=mouthGrip&&context.resolveContact?.('right',mouthGrip);
     gesturePlan={pickup,raised,mouthGrip:mouthReach?.error<=2?mouthGrip:null,blower:null};
     show(prop.querySelector('[data-blower-mouthpiece]'),!!gesturePlan.mouthGrip);
   }
    const {pickup,raised,mouthGrip}=gesturePlan;
    const atDesk=38,grasp=.15,up=mouthGrip ? .31 : .24,lower=.755,
      putDown=mouthGrip ? .914 : .868,clear=mouthGrip ? .95 : .91;
   const beforeLift=t<grasp, afterPutDown=t>=putDown;
   const ease=(begin,end)=>smoothstep(clamp((t-begin)/(end-begin)));
   const rising=ease(grasp,up),descending=ease(lower,putDown);
   const hold=ease(.10,grasp)*(1-ease(putDown,clear));
    const open=Math.sin(Math.PI*clamp((t-up)/(.74-up)));
   const keys=['rightShoulder','rightElbow','rightWrist','shiftX','lean','recline'];
   const [from,to,blend]=beforeLift?[base,pickup.pose,ease(0,.10)]:
    afterPutDown?[pickup.pose,base,ease(clear,1)]:
    t<lower?[pickup.pose,raised.pose,rising]:[raised.pose,pickup.pose,descending];
   const pose=Object.fromEntries(keys.map(key=>[key,(from[key]||0)+((to[key]||0)-(from[key]||0))*blend]));
   const owner=beforeLift||afterPutDown?'desk':'hand';
    if(mouthGrip&&owner==='hand'){
     const aim=blowerMouthGrip(context.character,context.attachments?.mouth)??mouthGrip;
     const progress=t<lower?rising:1-descending;
     const hand=pickup.contact;
     pose.rightContact={x:hand.x+(aim.x-hand.x)*progress,y:hand.y+(aim.y-hand.y)*progress,angle:hand.angle+(aim.angle-hand.angle)*progress};
     // Same outside elbow branch as a headwear fit. Sonny additionally
     // turns his long upper link in depth as he bends toward the nozzle.
     const outside=smoothstep(clamp((progress-.33)/.62));
     pose.hatElbowOutward=outside;
     if(context.character==='nexus')pose.rightBlowerDepth=outside;
    }
   const rotation=t<lower?atDesk*(1-rising):atDesk*descending;
   const placement=propAtGrip(pickup.contact,{rotation:atDesk});
   gesturePlan.blower={owner,placement,rotation};
   prop.setAttribute('data-owner',owner);
   prop.setAttribute('data-hand-owned',owner==='hand'?'right':'');
   // The presentation is brief: stage the object quietly and clear it only
   // once the fingers open and withdraw. It never dissolves out of the palm.
   prop.setAttribute('opacity',String(ease(0,.035)*(1-ease(.95,1))));
   show(prop,true);
   const length=25+114*open,rise=11+40*open,curl=6+8*open;
   const shape=`M0 0 C${length*.23} -3 ${length*.49} ${-rise*.09} ${length*.70} ${-rise*.5} Q${length*.92} ${-rise*1.20} ${length} ${-rise} c${curl*.86} ${curl*.82} ${curl*.79} ${curl*2.1} ${-curl*.11} ${curl*2.42} q${-curl*.82} ${curl*.29} ${-curl*.99} ${-curl*.56} q${-curl*.11} ${-curl*.61} ${curl*.58} ${-curl*.79}`;
   const press=prop.querySelector('[data-pump-press]'),folds=prop.querySelector('[data-pump-folds]');
   press.setAttribute('transform',`translate(0 ${open*13})`);
   folds.setAttribute('transform',`translate(0 8) scale(1 ${1-open*13/21}) translate(0 -8)`);
   for(const ribbon of prop.querySelectorAll('[data-blower-ribbon]')){
    ribbon.setAttribute('d',shape);ribbon.setAttribute('transform','translate(42 -4.5)');
   }
    if(t>=up&&lastCue!==task.id){
     lastCue=task.id;onCue('blower',{id:'life-'+task.id,x:pose.rightContact?.x??pixelContact({...base,...pose},'right').x,decorative:true});
   }
   return {...pose,rightGrip:hold?'capsule':'open',rightGripAmount:hold*(.30+.70*open),rightArmDepth:'front',
    ...(context.character==='aureus'?{}:{expression:'delighted',view:'front',viewWeights:{front:1}})};
  }
  const weight=kind==='hat'?smoothstep(clamp(t/.10))*(1-smoothstep(clamp((t-.90)/.10))):smoothstep(clamp(t/.2))*(1-smoothstep(clamp((t-.77)/.23)));
  if(foregroundId!==task.id){
   clearFront();foregroundId=task.id;if(kind!=='thumbs')prop=foregroundProp(kind);
   if(kind==='hat'){
    const candidate=context.crown;
    const hasCrown=Number.isFinite(candidate?.x)&&Number.isFinite(candidate?.y);
    // Seat the brim on the visible shell and head crests.
    const rise={atlas:32,aureus:44}[context.character]??0;
    const crown=hasCrown?{x:candidate.x,y:candidate.y-rise}:{x:768,y:280};
    const dressing=hasCrown&&context.character==='pixel'?planHatDressing({basePose:base,crown}):null;
    const nativeReach=hasCrown&&context.resolveContact?hatReachPath(context.resolveContact,base,crown,context.character):null;
    if(dressing)gesturePlan={dressing,clip:mountDressingClip(front),canWear:true,crown};
    else if(nativeReach)gesturePlan={nativeReach,canWear:true,crown};
    else{
     const low=solveContact('right',{x:915,y:610,angle:10},{...base,shiftX:65,lean:0,recline:0});
     const high=context.resolveContact?null:solveContact('right',{x:crown.x+34,y:crown.y,angle:35},{...base,shiftX:0,lean:0,recline:0});
     const canWear=hasCrown&&high?.error<4;
     gesturePlan={low,high:canWear?high:solveContact('right',{x:920,y:500,angle:-30},{...base,shiftX:65,lean:0,recline:0}),canWear,crown};
    }
   }else {
    const salute=APPROVAL_TARGETS[context.character]??APPROVAL_TARGETS.pixel;
    const nativeApproval=kind==='thumbs'&&context.character==='nexus'&&context.resolveContact?approvalReach(context.resolveContact,base,salute):null;
    const shiftX=kind==='thumbs'&&['pixel','aureus'].includes(context.character)?24:base.shiftX||0;
    gesturePlan={nativeApproval,solved:nativeApproval?null:solveContact('right',salute,{...base,shiftX,recline:0,lean:0})};
   }
  }
  let visible=weight>0,solved=gesturePlan.solved;
  const pose={};
  if(kind==='hat'){
   const {low,high,canWear,crown,nativeReach,dressing}=gesturePlan;
   visible=t>.11&&t<.90;
   hatOnHead=canWear&&t>=.39&&t<=.65?{x:crown.x,y:crown.y,angle:0}:null;
   if(dressing){
    const frame=gesturePlan.dressingFrame=dressing.sample(t);
    Object.assign(pose,frame.pose);visible=frame.visible;
    hatLow=pose.rightArmDepth==='behind';
    hatOnHead=frame.headOwned?{...crown,angle:0}:null;
   }else if(nativeReach){
    const lift=smoothstep(clamp(t/.39))*(1-smoothstep(clamp((t-.65)/.28)));
    const release=smoothstep(clamp((t-.39)/.08))*smoothstep(clamp((.65-t)/.08));
    pose.rightContact=nativeReach(lift*(1-.24*release));
     if(context.character==='aureus')pose.hatElbowOutward=smoothstep(clamp((lift-.18)/.60));
    hatLow=pose.rightContact.y>535;
    pose.rightGrip='capsule';
    pose.rightGripAmount=weight*(1-release);
    pose.rightArmDepth=hatLow?'behind':'front';
   }else{
    const k=smoothstep(clamp((t-.14)/.23))*(1-smoothstep(clamp((t-.68)/.20)));
    // Atlas takes the calibrated joint path rather than native decorated
    // contact. Change only the projected elbow, never that hand trajectory.
    if(context.character==='atlas'&&canWear)pose.rightAtlasPartyHatDepth=atlasPartyHatElbow(k);
    const targetPose={...low.pose};
    for(const key of ['rightShoulder','rightElbow','rightWrist','shiftX','lean','recline'])targetPose[key]=(low.pose[key]||0)+((high.pose[key]||0)-(low.pose[key]||0))*k;
    solved={pose:targetPose,error:Math.max(low.error,high.error)};
   }
  }
  if(gesturePlan.nativeApproval){
   pose.rightContact=gesturePlan.nativeApproval(weight);
   pose.rightGrip='thumbs-up';
   pose.rightGripAmount=weight;
   pose.rightArmDepth='front';
  }
  if(solved?.error<4){
   for(const key of ['rightShoulder','rightElbow','rightWrist','shiftX','lean','recline'])pose[key]=(base[key]||0)+((solved.pose[key]||0)-(base[key]||0))*weight;
   if(kind==='hat')hatLow=pixelContact({...base,...pose},'right').y>535;
   pose.rightGrip=kind==='thumbs'?'thumbs-up':'capsule';pose.rightGripAmount=weight;
   pose.rightArmDepth=kind==='hat'&&hatLow?'behind':'front';
  }
  if(kind==='thumbs'&&context.character!=='pixel')pose.tilt=(base.tilt||0)+Math.sin(t*Math.PI)*(context.character==='aureus'?1.5:3);
  if(context.character!=='aureus'){pose.expression='delighted';pose.view='front';pose.viewWeights={front:1};}
  if(kind!=='thumbs'){
   show(prop,visible);
   {
    // Attached after final rig composition in updateContacts(), never screen-guessed.
    prop.setAttribute('data-hand-owned',hatOnHead?'head':'right');
    if(hatOnHead)move(prop,hatOnHead.x,hatOnHead.y,1,0);
   }
  }
  const cueAt={thumbs:.2,hat:gesturePlan.dressing ? .31 : gesturePlan.canWear ? .39 : .14}[kind];
  if(t>=cueAt&&lastCue!==task.id){
   lastCue=task.id;
   const x=kind==='hat'&&hatOnHead?hatOnHead.x:pixelContact({...base,...pose},'right').x;
   onCue(kind==='thumbs'?'affirmation':kind,{id:'life-'+task.id,x,decorative:true});
  }
  return pose;
 }
 function updateConfetti(plan){
  const progress=plan.confettiProgress,frame=partyConfettiFrame(progress);
  if(!frame){
   plan.confetti?.group.remove();
   plan.confetti=null;
   return;
  }
  if(!plan.confetti){
   // On the release frame the composed hand owns the tube, but the paper
   // starts a separate flight from its actual painted rim in room space.
   if(progress>POPPER_RELEASE+.09)return;
   const rim=prop.querySelector('[data-popper-rim]'),rimMatrix=rim.getCTM(),roomMatrix=scene.propsLayer.getCTM();
   if(!rimMatrix||!roomMatrix)return;
   const {a,b,e:x,f:y}=roomMatrix.inverse().multiply(rimMatrix);
   if(![a,b,x,y].every(Number.isFinite))return;
   const group=node(scene.propsLayer,'g',{'data-popper-confetti':true,'aria-hidden':'true','pointer-events':'none'});
   move(group,x,y);
   const tuft=node(group,'path',{d:'M-.5 0 Q-4 -5 -3 -10 Q1 -6 2 -10 Q5 -8 4 -4 L1 0Z',
    fill:'#fff2ce',stroke:'#d4aa68','stroke-width':.9,'stroke-linejoin':'round'});
   const pieces=CONFETTI_FLIGHT.map((_,i)=>node(group,'path',{'data-confetti':i,...CONFETTI_PAPER[i%CONFETTI_PAPER.length],'stroke-width':1.05,'stroke-linejoin':'round'}));
   plan.confetti={group,pieces,tuft,heading:Math.atan2(b,a)};
   lastCue=plan.id;onCue('popper',{id:'life-'+plan.id,x,decorative:true});
  }
  const {group,pieces,tuft,heading}=plan.confetti;
  group.setAttribute('opacity',frame.opacity);
  const puffAge=clamp((progress-POPPER_RELEASE)/.037);
  tuft.setAttribute('transform',`rotate(${heading*180/Math.PI}) scale(${.6+.75*puffAge})`);
  tuft.setAttribute('opacity',1-puffAge);
  for(const [i,{x,y,angle,scaleY}] of frame.pieces.entries()){
   const initialBias=Math.sin(heading)*Math.max(0,-y)*.88;
   pieces[i].setAttribute('transform',`translate(${x+initialBias} ${y}) rotate(${angle}) scale(1 ${scaleY})`);
  }
 }
 function sample(time,context={}){
  if(disposed)return {foreground:null,background:null,reaction:null,pose:{},deskPops:latest.deskPops,pace:1};
  lastTime=time;
  const changed=lastSceneContext&&(lastSceneContext.room!==context.room||lastSceneContext.character!==context.character||lastSceneContext.scope!==context.scope);
  const hardCut=changed||context.hidden||context.paused||context.reduced||context.stopped||context.enabled===false||context.fresh===false;
  if(hardCut||context.busy){scoreboard.cancel();bellReaction.clear();lastDeskPop=null;}
  lastSceneContext={room:context.room,character:context.character,scope:context.scope};
  scoreboard.sample(time);bellReaction.sample(time);
  if(retirement&&(hardCut||!retirement.sample(time)))clearRetirement();
  latest=policy.step(time,context);
  if(latest.reaction)bellReaction.clear();
  const rearPose=updateRear(latest.background,context,{hardCut,workArrival:!!latest.reaction});
  if(!latest.foreground){if(foregroundId)clearFront();}
  const pose={...rearPose,...gesture(latest.foreground,context)};
  if(latest.reaction){
   const {kind,start,end}=latest.reaction,progress=clamp((time-start)/(end-start));
   const weight=smoothstep(clamp(progress/.12))*(1-smoothstep(clamp((progress-.65)/.35)));
   const base=context.pose||{},target=kind==='arrival'?-.58:.35;
   pose.gazeX=(base.gazeX||0)+(target-(base.gazeX||0))*weight;
   if(weight>.12){
    pose.expression=kind==='arrival'?'surprised':'concerned';
    const source=base.view||'front';
    pose.view=weight>.5?'front':source;
    pose.viewWeights=source==='front'?{front:1}:{[source]:1-weight,front:weight};
   }
  }
  return {...latest,pose,scoreboard:scoreboard.snapshot(),shot:deskPop.snapshot(),lastDeskPop};
 }
 function updateContacts(grip,gripLayer,attachments){
  if(disposed)return;
  if(gesturePlan?.pendingRocket&&attachments){
   const options=gesturePlan.pendingRocket;delete gesturePlan.pendingRocket;
   if(!rocket.begin({...options,attachments})){policy.cancel();clearFront();latest={...latest,foreground:null,background:null,reaction:null};rocketError='A rocket contact is outside the Worker reach.';return;}
  }
  rocket.updateContacts(attachments);
  if(gesturePlan?.pendingStory&&attachments){
   const options=gesturePlan.pendingStory;delete gesturePlan.pendingStory;
   if(!officeStory.begin({...options,attachments})){
    if(latest.foreground)latest.foreground.visible=false;
    policy.cancel();clearFront();latest={...latest,foreground:null,background:null,reaction:null};
    storyError='A smoke-break contact is outside the Worker\'s reach.';
    return;
   }
  }
  if(gesturePlan?.pendingShot&&attachments){
   const options=gesturePlan.pendingShot;delete gesturePlan.pendingShot;
   if(!deskPop.begin({...options,attachments})){
    policy.cancel();clearFront();scoreboard.cancel();lastDeskPop=null;
    latest={...latest,foreground:null,background:null,reaction:null};shotError='The desk-pop pose is outside the Worker reach.';return;
   }
  }
  deskPop.updateContacts(attachments);
  const shot=deskPop.snapshot();
  if(shot&&latest.foreground?.kind==='desk-pop'){latest.foreground.phase=shot.stage;latest.foreground.payoff=shot.fired;latest.foreground.visible=shot.fired;}
  officeStory.updateContacts(attachments);
  const story=officeStory.snapshot();
  if(story&&latest.foreground?.kind===SMOKE_STORY){latest.foreground.phase=story.stage;latest.foreground.payoff=story.payoff;}
  if(prop&&gesturePlan?.popper){
   const {owner,placement}=gesturePlan.popper;
   const parent=owner==='hand'?gripLayer:scene.deskPropsLayer;
   if(!parent||owner==='hand'&&!grip){show(prop,false);}
   else{
    if(prop.parentNode!==parent)parent.append(prop);
    const at=owner==='hand'?partyPopperAtGrip(grip):placement;
    move(prop,at.x,at.y,at.scale,at.rotation);
    updateConfetti(gesturePlan);
   }
  }else if(prop&&gesturePlan?.blower){
   const {owner,placement,rotation}=gesturePlan.blower;
   const parent=owner==='hand'?gripLayer:scene.deskPropsLayer;
   if(!parent||owner==='hand'&&!grip)show(prop,false);
   else{
    if(prop.parentNode!==parent)parent.append(prop);
    const at=owner==='hand'?propAtGrip(grip,{rotation}):placement;
    move(prop,at.x,at.y,at.scale,at.rotation);
   }
  }else if(prop){
   const handOwned=prop.getAttribute('data-hand-owned')==='right';
   const headOwned=prop.getAttribute('data-hand-owned')==='head'&&attachments?.head?.layer;
   const parent=headOwned?attachments.head.layer:handOwned&&gripLayer?gripLayer:front;
   if(prop.parentNode!==parent)parent.append(prop);
   if(gesturePlan?.dressingFrame&&grip){
    const {dressingFrame,clip,crown}=gesturePlan;
    const placement=dressingFrame.placement(grip,crown);
    if(gripLayer&&clip.node.parentNode!==gripLayer)gripLayer.append(clip.node);
    if(prop.parentNode===clip.node.parentNode&&prop.nextSibling!==clip.node)prop.parentNode.insertBefore(prop,clip.node);
    clip.set(placement);if(!headOwned)move(prop,placement.hat.x,placement.hat.y,1,placement.hat.angle);
   }else if(handOwned&&grip){
    const kind=prop.getAttribute('data-celebration');
    {
     const point=kind==='hat'?{x:34,y:0}:{x:0,y:0};
     const at=propAtGrip(grip,{point,rotation:kind==='hat'?0:grip.angle+70});
     move(prop,at.x,at.y,1,at.rotation);
    }
   }
   if(headOwned)prop.setAttribute('transform','translate(0 0)');
  }
  const target=hatLow?scene.bodyLayer:scene.propsLayer;
  if(front.parentNode!==target)target.append(front);
 }
 return {sample,observe:policy.request,recordBirthday:policy.recordBirthday,updateContacts,
  interruptGrounded(){
   const active=policy.interruptGrounded();
   if(active){clearRear();latest={...latest,background:null};}
   return active;
  },
  preview(kind,{variant,walking}={}){storyError=null;shotError=null;rocketError=null;return policy.request(kind,'preview-'+Date.now()+'-'+Math.random(),{preview:true,variant,walking});},
  resetDeskPops(){scoreboard.cancel();lastDeskPop=null;policy.resetDeskPops();latest.deskPops=0;},
  cancel({retire=false}={}){if(disposed)return;storyError=null;shotError=null;rocketError=null;scoreboard.cancel();bellReaction.clear();lastDeskPop=null;lastSceneContext=null;policy.cancel();clearRear({retire});clearFront();latest={...latest,foreground:null,background:null,reaction:null};},
  snapshot(){
   const task=latest.background,occurrence=latest.foreground??task;
   return {...policy.snapshot(),foreground:latest.foreground?.kind??null,background:task?.kind??null,
    occurrence:occurrence?{id:occurrence.id,kind:occurrence.kind,start:occurrence.start,variant:occurrence.variant,phase:occurrence.phase,elapsedMs:Math.max(0,lastTime-occurrence.start),progress:occurrence.progress}:null,
    reaction:latest.reaction?.kind??null,retiring:!!retirement,story:officeStory.snapshot(),storyError,
    grounded:grounded.snapshot(),bellReaction:bellReaction.snapshot(),shot:deskPop.snapshot(),rocket:rocket.snapshot(),rocketError,shotError,lastDeskPop,scoreboard:scoreboard.snapshot(),
    ...(task?.kind===CART_STORY?{backgroundTask:{...task}}:{})};
  },
  dispose(){if(disposed)return;disposed=true;clearRear();policy.dispose();clearFront();officeStory.dispose();deskPop.dispose();rocket.dispose();scoreboard.dispose();grounded.dispose();bellReaction.dispose();rear.remove();front.remove();fixtures.remove();latest={...latest,foreground:null,background:null,reaction:null};}
 };
}
