// Hand-authored office fiction. This renderer neither schedules scenes nor writes work state.
import {mountBoss} from './office-boss.mjs';
import {mountColleague} from './background-colleagues.mjs';

const spec=(label,durationMs,variants,extra={})=>Object.freeze({
 label,durationMs,variants:Object.freeze(variants),...extra
});
export const AMBIENT_OFFICE_EVENTS=Object.freeze({
 'window-cleaner':spec('Exterior window cleaning',10400,['Suspended scaffold'],{requiresWindow:true}),
 'giant-window':spec('The upstairs office',8800,['Giant window visitor'],{requiresWindow:true,veryRare:true}),
 'boss-awards':spec('Bell presents Employee of the Month',12500,['Lark','Pip','Spool','Desk worker']),
 'oil-cooler':spec('A visit to the oil cooler',9400,['Fill and go','Oil-cooler chat','Take a break','One for the road']),
 'boss-nap':spec('Bell catches a nap',6900,['The wake-up bell'],{requiresDoze:true}),
 'squeaky-tile':spec('The squeaky floor tile',8900,['The squeak moves'])
});

// Coordinates share the 1536 × 865 workshop plate, not the HTML viewport.
const panes={
 bright:{left:610,right:930,top:70,bottom:272},
 study:{left:578,right:954,top:126,bottom:336},
 observatory:{left:420,right:1115,top:142,bottom:340},
 conservatory:{left:520,right:1016,top:105,bottom:320}
};
const svgNS='http://www.w3.org/2000/svg';
const clamp=t=>Math.max(0,Math.min(1,t));
const mix=(a,b,t)=>a+(b-a)*t;
const eased=t=>{t=clamp(t);return t*t*(3-2*t);};
const between=(t,a,b)=>eased((t-a)/(b-a));
const band=(t,a,b,c,d)=>between(t,a,b)*(1-between(t,c,d));
const show=(element,visible)=>element.setAttribute('display',visible?'inline':'none');
const transform=(element,x,y,scale=1,rotate=0)=>element.setAttribute('transform',
 'translate('+x+' '+y+') rotate('+rotate+') scale('+scale+')');
function add(parent,tag,attrs={},content){
 const el=parent.ownerDocument.createElementNS(svgNS,tag);
 for(const [key,value] of Object.entries(attrs))el.setAttribute(key,value);
 if(content!==undefined)el.textContent=content;
 parent.append(el);return el;
}
const group=(parent,attrs={})=>add(parent,'g',attrs);
const shape=(parent,d,fill,stroke='none',width=1)=>add(parent,'path',{
 d,fill,stroke,'stroke-width':width,'stroke-linejoin':'round','stroke-linecap':'round'
});
const rect=(p,x,y,w,h,fill,stroke='none',rx=3)=>add(p,'rect',{x,y,width:w,height:h,fill,stroke,rx});
const circle=(p,x,y,r,fill,stroke='none')=>add(p,'circle',{cx:x,cy:y,r,fill,stroke});
const ellipse=(p,x,y,rx,ry,fill,opacity=1)=>add(p,'ellipse',{cx:x,cy:y,rx,ry,fill,opacity});
function caption(p,x,y,words,{size=18,ink='#fcf2d0'}={}){
 const placed=group(p,{'data-ambient-caption':words,'aria-hidden':'true'});
 const w=words.length*size*.55+24;
 rect(placed,x-w/2,y-size-5,w,size+13,'#253c3a','#9ea58b',7).setAttribute('opacity','.96');
 add(placed,'text',{x,y,fill:ink,'text-anchor':'middle','font-family':'system-ui,sans-serif',
  'font-size':size,'font-weight':700,'letter-spacing':'.45'},words);
 return placed;
}
function cast(parent,design){
 const actor=mountColleague(parent,design);
 return actor;
}
function stand(actor,x,y,scale,from=x,to=x,lean=0){
 transform(actor.g,x,y,scale);
 actor.drive(x,from,to,scale,lean);
}
function reach(actor,side,x,y,pose,weight=1,style='grip'){
 // Actors are parked during contact so their local feet/hips are stable.
 const {x:tx,y:ty,scale}=pose,rest=actor.restHand(side);
 actor.arm(side,{x:mix(rest.x,(x-tx)/scale,weight),
  y:mix(rest.y,(y-ty)/scale-(actor.bodyYOffset?.()??0),weight)},weight>.97?style:'relax');
}
const propsFront=scene=>scene.propsLayer??scene.deskPropsLayer;
function shiny(parent,x,y,size=12){
 const star=shape(parent,'M0 -1 L.22 -.22 L1 0 L.22 .22 L0 1 L-.22 .22 L-1 0 L-.22 -.22Z',
  '#fff8cc','#fff2aa',.08);
 transform(star,x,y,size);return star;
}
function windowAppearance(root,room){
 const masked=group(root,{'data-ambient-behind-glass':room});
 const svg=root.ownerSVGElement;
 if(svg?.querySelector('#workshop-atmosphere-'+room))masked.setAttribute('mask','url(#workshop-atmosphere-'+room+')');
 // Tests and minimal renderers may omit atmosphere; never leak onto walls even there.
 else return null;
 return masked;
}
function mountWindow(root,_,context){
 const room=context.room,box=panes[room],outside=box&&windowAppearance(root,room);
 if(!outside)return null;
 const scaffold=group(outside,{'data-window-cleaner':'scaffold'});
 const ropes=[shape(outside,'','none','#a2a79a',3),shape(outside,'','none','#a2a79a',3)];
 const suds=group(outside,{'data-window-suds':''});
 const bubbles=Array.from({length:15},(_,i)=>circle(suds,0,0,4+i%4*2,'#f4fbf5','#c1d6cd'));
 const sparkle=shiny(suds,0,0,14);
 const tray=group(scaffold);
 shape(tray,'M-92 -5 L91 -5 L85 13 L-87 13Z','#7b7553','#303b36',3);
 shape(tray,'M-88 13 H85 M-86 -25 H88 M-84 -25 V9 M83 -25 V9','none','#bcaa76',4);
 for(const x of [-65,-28,10,48])shape(tray,'M'+x+' -14 v24','none','#6e7d69',3);
 const cleaner=cast(scaffold,'lark'),scale=.69;
 stand(cleaner,-12,-6,scale);
 const tool=group(scaffold,{'data-window-cleaner':'squeegee'});
 shape(tool,'M0 12 L19 -49','none','#efa953',5.5);
 shape(tool,'M0 -51 H38','none','#3f5657',10);
 shape(tool,'M0 -56 H38','none','#e5e5cb',2.8);
 const bucket=group(scaffold);
 transform(bucket,64,-12);
 shape(bucket,'M-12 -20 Q0 -40 12 -20','none','#d1c4a4',2);
 shape(bucket,'M-14 -21 H14 L10 2 H-9Z','#b46e42','#45483a',2.5);
 shape(bucket,'M-10 -19 H10 L8 -12 H-8Z','#a9c2be');
 return (t,emit)=>{
  const entry=between(t,0,.25),exit=between(t,.79,1);
  const x=mix(box.left+92,box.left+(box.right-box.left)*.69,between(t,.19,.81));
  const y=box.bottom-64-(box.bottom-box.top+135)*(1-entry+exit)+Math.sin(t*14)*2;
  transform(scaffold,x,y);
  ropes.forEach((rope,i)=>rope.setAttribute('d','M'+(x+(i?84:-84))+' -35 V'+(y-26)));
  const wipe=band(t,.30,.37,.67,.79);
  const move=Math.sin((t-.3)*Math.PI*9)*wipe,wx=22+move*24,wy=-47+move*15;
  transform(tool,wx,wy,1,-move*13);
  const angle=-move*13*Math.PI/180,handX=wx-12*Math.sin(angle),handY=wy+12*Math.cos(angle);
  reach(cleaner,'right',handX,handY,{x:-12,y:-6,scale},1);
  cleaner.tiltHead(-7*wipe);
  for(const [i,bubble] of bubbles.entries()){
   const gone=between(t,.35+i*.019,.42+i*.02);
   bubble.setAttribute('cx',mix(box.left+58,box.right-55,(i%5)/4));
   bubble.setAttribute('cy',box.bottom-160+Math.floor(i/5)*17+(i%2)*7);
   bubble.setAttribute('opacity',band(t,.19,.26,.69,.78)*(1-gone)*.69);
  }
  transform(sparkle,x+62,box.bottom-155,16*band(t,.60,.64,.72,.76));
  emit('wipe','paper',.43,x,.2);
  return {phase:t<.25?'lowering':t<.62?'squeegee':t<.78?'clean-glass':'raising',payoff:t>=.63};
 };
}
function mountGiant(root,_,context){
 const room=context.room,box=panes[room],outside=box&&windowAppearance(root,room);
 if(!outside)return null;
 const giant=group(outside,{'data-ambient-giant':'visitor'});
 const eye=group(giant);
 shape(eye,'M-163 -52 Q0 -112 166 -50 V62 Q2 111 -160 52Z','#6c7f78','#353e39',11);
 shape(eye,'M-139 -58 Q0 -103 144 -53','none','#a7b4a4',11);
 ellipse(eye,0,0,123,57,'#384e4a');
 ellipse(eye,0,0,100,40,'#c8d7b7');
 const iris=group(eye,{'data-giant-iris':''});
 circle(iris,0,0,39,'#b0d8bc','#567b68');circle(iris,0,0,24,'#364d48');
 circle(iris,-12,-11,9,'#f7f4d1');
 const finger=group(outside,{'data-ambient-giant':'finger'});
 shape(finger,'M-28 0 Q-27 -21 -10 -24 H123 Q153 -20 155 0 Q153 18 123 23 H-7 Q-23 20 -28 0Z',
  '#a9a68a','#5f6c63',5);
 shape(finger,'M-15 -14 H108 Q125 -11 129 -5','none','#d1ccb0',4);
 const keypad=group(outside,{'data-ambient-giant':'keypad'});
 shape(keypad,'M-120 0 H119 L105 32 H-104Z','#65706a','#3a4a46',5);
 for(const y of [11,21])for(let x=-95;x<=95;x+=19)rect(keypad,x,y,13,5,'#a5b0a1','none',1);
 const ghost=ellipse(outside,0,0,125,68,'#dce8dc',0);
 return (t,emit)=>{
  const x=mix(box.left,box.right,.61),y=mix(box.top,box.bottom,.40);
  const pop=between(t,.15,.36)*(1-between(t,.77,.98));
  transform(giant,x,mix(y-190,y,pop),.93,5*Math.sin(t*9)*band(t,.33,.38,.64,.69));
  transform(iris,mix(-36,0,between(t,.32,.58)),8);
  transform(finger,mix(box.right+110,x-52,between(t,.05,.2))+160*between(t,.24,.38),y+17,.95,-12);
  ghost.setAttribute('cx',x);ghost.setAttribute('cy',y);ghost.setAttribute('opacity',.29*band(t,.02,.07,.16,.28));
  transform(keypad,mix(box.right+150,x+10,between(t,.61,.72))+170*between(t,.83,.98),y+49,.94);
  emit('wipe','paper',.20,x,.27);emit('typing','counter-click',.74,x,.27);
  return {phase:t<.24?'wipe':t<.61?'look-through':t<.83?'caught-at-window':'return-to-work',
   payoff:t>=.72,pose:t>.29&&t<.64?{gazeX:.54,gazeY:-.64,tilt:3}:{}};
 };
}

function trophy(parent){
 const art=group(parent,{'data-trophy':'employee-of-month'});
 shape(art,'M-9 0 H9 L12 8 H-12Z','#66543b','#594331',1.4);
 rect(art,-14,7,28,5,'#5e4837','#3c3530');
 shape(art,'M-13 -23 Q-23 -23 -21 -15 Q-20 -10 -9 -10 M13 -23 Q23 -23 21 -15 Q20 -10 9 -10',
  'none','#d49c46',3.2);
 shape(art,'M-13 -26 H13 Q12 -11 4 -8 L2 -2 L7 1 H-7 L-2 -2 L-4 -8 Q-12 -11 -13 -26Z',
  '#ebbb5c','#7f632f',1.8);
 shape(art,'M-10 -24 Q-8 -13 -4 -12','none','#fff1b4',2);
 return art;
}
const designs=['lark','pip','spool'], workerNames={pixel:'Pixel',nexus:'Nexus',atlas:'Atlas',aureus:'Aureus',sonny:'Nexus'};
function mountAwards(root,front,context,variant){
 const banner=caption(front,1095,246,'EMPLOYEE OF THE MONTH',{size:23});
 const podium=group(root,{'data-awards-podium':''});
 shape(podium,'M-32 -43 H32 L38 -37 H-38Z','#d0a878','#514637',2);
 rect(podium,-36,-37,72,37,'#82654b','#4e4437',2);
 rect(podium,-28,-30,56,24,'#a47b54','#65523d',2);
 rect(podium,-16,-22,32,8,'#dbb46a','#6f5b3e',1);
 const boss=mountBoss(root);
 const castRoster=designs.map(name=>cast(root,name));
 // The real desk worker is never cloned; Bell presents that variant toward the desk.
 const workerWins=variant===3;
 const winnerName=workerWins?(workerNames[context.character]??'Desk worker'):['Lark','Pip','Spool'][variant];
 const title=caption(front,1095,276,winnerName+' wins!',{size:20});
 const prize=trophy(front),glint=shiny(front,0,0);
 return (t,emit)=>{
  const arrive=between(t,0,.23),exit=between(t,.81,1),ready=arrive*(1-exit),
   handover=between(t,.48,.59),proud=band(t,.56,.65,.77,.86);
  // Work surfaces and status legends stay still; the ceremony gets a compact back-right mark.
  transform(podium,1405,539,.86*ready);
  for(const [i,actor] of castRoster.entries()){
   const winner=i===variant,mark=winner?1350:[660,1002,1277][i];
   const start=i===0?-89:1550,leavePoint=i===0?-89:1550, x=mix(start,mark,arrive)+(leavePoint-mark)*exit;
   const y=i===2?538:533,scale=winner?1.03:.87;
   stand(actor,x,y,scale,arrive<1?start:mark,exit>0?leavePoint:mark);
   const applaud=ready*band(t,.58,.63,.75,.81)*(i!==variant);
   for(const side of ['left','right']){
    if(applaud>.01){
     const sign=side==='left'?-1:1;
     const s=actor.restHand(side);
     actor.arm(side,{x:mix(s.x,sign*(10+5*Math.abs(Math.sin(t*101))),applaud),y:mix(s.y,-88,applaud)},'open');
    }else actor.arm(side);
   }
   actor.tiltHead(winner?proud*-11:applaud*4);
   if(winner&&t>=.50&&t<=.87)reach(actor,'right',1380,456,{x,y,scale},band(t,.49,.56,.80,.87));
  }
  const bossMark=workerWins?1040:1465;
  const bx=mix(1655,bossMark,arrive)+(1655-bossMark)*exit;
  const point=band(t,.35,.48,.64,.71);
  boss.set({x:bx,y:550,scale:.93,travel:bx-1655,point,look:-point,
   reprimand:.38*band(t,.23,.29,.47,.52),turn:between(t,.79,.9)});
  const lift=band(t,.33,.47,.79,.88);
  const px=mix(bx-42,workerWins?942:1380,handover),py=mix(502,workerWins?558:456,lift);
  transform(prize,px,py,1.38,7*between(t,.8,.88));
  show(prize,t>.10&&t<.9);
  transform(glint,px+19,py-32,17*proud);
  banner.setAttribute('opacity',band(t,.18,.26,.78,.89));
  title.setAttribute('opacity',band(t,.55,.60,.76,.87));
  emit('address','office-boss',.26,1145,.65);
  emit('award','motif-success',.60,1030,.50);
  return {phase:t<.23?'gathering':t<.49?'announcing':t<.80?'trophy-handoff':'dispersing',payoff:t>=.59,
   pose:workerWins&&t>.53&&t<.83?{expression:'happy',gazeX:.48,gazeY:.35,tilt:4*proud}:{}};
 };
}

const OIL={x:1394,y:534,spigotX:1385,spigotY:456};
function oilStation(parent){
 const {x,y}=OIL;
 const g=group(parent,{'data-oil-cooler':'fixture'});
 transform(g,x,y);
 ellipse(g,0,2,44,7,'#293731',.36);
 shape(g,'M-38 -94 L32 -94 L37 -5 L-40 -5Z','#526865','#324745',2.1);
 rect(g,-37,-95,69,88,'#667b72','#334444',5);
 rect(g,-31,-84,57,46,'#354b47','#233c39',3);
 rect(g,-26,-40,47,26,'#819086','#465953',2);
 rect(g,-34,-15,64,12,'#415951','#2b423c',2);
 shape(g,'M-30 -104 L-27 -153 Q-25 -164 -13 -165 H15 Q26 -163 27 -151 L30 -105Z',
  '#9e9173','#4f5549',2.8);
 shape(g,'M-24 -108 L-22 -142 Q3 -139 23 -143 L25 -108Z','#b08550','#6a583c',1);
 shape(g,'M-23 -151 V-143 M-23 -138 V-112 M23 -152 V-108','none','#c5be97',2.8);
 rect(g,-20,-173,40,10,'#c3a56b','#615845',3);
 rect(g,-23,-117,46,24,'#e0ba75','#65553d',4);
 add(g,'text',{x:0,y:-100,'text-anchor':'middle','font-family':'system-ui,sans-serif',
  'font-size':19,'font-weight':850,fill:'#3d372c'},'OIL');
 const lever=group(g,{'data-oil-cooler':'tap'});
 shape(lever,'M-12 -83 H2 L1 -76 H-7 V-69 H-12Z','#c9cbb5','#364640',2);
 rect(g,-27,-60,43,5,'#99a697','#334a41',2);
 return {g,lever};
}
function paperCup(parent){
 const cup=group(parent,{'data-oil-cooler':'cup'});
 shape(cup,'M-11 1 H12 L9 23 H-7Z','#eddfc1','#786b53',1.8);
 ellipse(cup,.4,2,11,3,'#d5c2a2');
 ellipse(cup,.4,3,7.5,2,'#76502c');
 shape(cup,'M-9 10 H10 L9 15 H-8Z','#a78a5b');
 return cup;
}
function mountCooler(root,_,context,variant,fixture){
 const actor=cast(root,['pip','lark','spool','pip'][variant]);
 const partner=variant===1?cast(root,'spool'):null;
 const otherCup=partner?paperCup(root):null;
 const cup=paperCup(root),second=variant===3?paperCup(root):null;
 const dribble=shape(root,'','none','#c28546',3);
 const side='right';
 const mark=1343,scale=.88,y=531;
 return (t,emit)=>{
  const arrive=between(t,0,.24),leave=between(t,variant===0?.64:.81,1);
  const from=variant%2===0?1625:584, x=mix(from,mark,arrive)+(from-mark)*leave;
  const stable=arrive*(1-leave);
  stand(actor,x,y,scale,arrive<1?from:mark,leave>0?from:mark);
  const fill=band(t,.25,.35,.48,.54),drink=variant===2?band(t,.53,.63,.71,.78):0;
  const aim=actor.restHand(side);
  const restX=x+aim.x*scale,restY=y+aim.y*scale+(actor.bodyYOffset?.()??0)*scale;
  const px=mix(mix(restX,OIL.spigotX,fill),x+(side==='left'?-12:12),drink);
  const py=mix(mix(restY-8,OIL.spigotY+15,fill),y+actor.mouthY*scale+3,drink);
  reach(actor,side,px,py+8,{x,y,scale});
  actor.tiltHead(drink*8+stable*3*Math.sin(t*27));
  transform(cup,px,py,1,drink*-23);
  fixture.lever.setAttribute('transform','rotate('+(-16*fill)+' -8 -78)');
  dribble.setAttribute('d','M'+OIL.spigotX+' '+(OIL.spigotY+5)+' V'+(OIL.spigotY+15));
  dribble.setAttribute('opacity',band(t,.35,.375,.47,.51));
  if(partner){
   const w=band(t,.09,.31,.78,1),qx=mix(1635,1480,w),qscale=.84;
   stand(partner,qx,532,qscale,w<1?1635:1480,w<1?1480:qx);
   const emphasis=band(t,.50,.54,.70,.74),rest=partner.restHand('right');
   const qy=532+(rest.y-20*emphasis)*qscale;
   reach(partner,'right',qx+(rest.x-5*emphasis)*qscale,qy,{x:qx,y:532,scale:qscale},1,'grip');
   transform(otherCup,qx+(rest.x-5*emphasis)*qscale,qy-8);
   partner.tiltHead(emphasis*8*Math.cos(t*39));
   actor.tiltHead(-emphasis*7*Math.sin(t*37));
   emit('chat-one','wake-soft',.54,mark,.34);
   emit('chat-two','thought',.62,1480,.37);
  }
  if(second){
   const pop=band(t,.56,.58,.79,.87),plug=band(t,.60,.65,.77,.86);
   show(second,pop>.01);
   const sx=mix(OIL.spigotX,x-36,plug),sy=mix(OIL.spigotY+14,y-83,plug);
   transform(second,sx,sy);
   const opposite=side==='right'?'left':'right';
   reach(actor,opposite,sx,sy+9,{x,y,scale},plug);
   dribble.setAttribute('opacity',Math.max(band(t,.35,.375,.47,.51),band(t,.555,.57,.63,.65)));
  }
  emit('dispense','valve-hiss',.37,OIL.x,.25);
  if(variant===3)emit('refill','valve-hiss',.58,OIL.x,.21);
  const linger=['departing','chatting','sipping','taking-an-extra-cup'][variant];
  return {phase:t<.25?'approach':t<.53?'fill':t<.82?linger:'depart',payoff:t>=.55};
 };
}

function mountTile(root){
 const first=cast(root,'pip'),second=cast(root,'lark'),keeper=cast(root,'spool');
 const tile=group(root,{'data-squeaky-tile':'board'});
 shape(tile,'M-35 -3 L24 -3 L36 5 L-26 7Z','#ae9073','#51483d',2);
 shape(tile,'M-26 7 L36 5 L35 11 L-25 13Z','#695646','#51483d',1.6);
 shape(tile,'M-28 0 L22 0','none','#d9b78c',1);
 const waves=group(root,{'data-squeaky-tile':'sound-lines'});
 shape(waves,'M-20 -10 L-29 -21 M0 -14 V-28 M17 -13 L26 -25','none','#d4a670',4);
 const stop=1352,y=525;
 return (t,emit)=>{
  let x=mix(1565,stop,between(t,0,.20))+(1565-stop)*between(t,.34,.49);
  const wobble=Math.sin(t*165)*band(t,.185,.205,.23,.245);
  stand(first,x,y,.95,t<.20||t>.34?1565:stop,stop,wobble*8);
  first.tiltHead(10*band(t,.205,.24,.32,.36)+wobble*4);
  let next=mix(1570,stop+60,between(t,.24,.45));
  next-=125*between(t,.45,.55);next-=540*between(t,.56,.70);
  const skip=band(t,.446,.489,.51,.551);
  stand(second,next,y-skip*34,.90,t<.45?1570:stop+60,stop-70,skip*12);
  second.tiltHead(skip*-9);
  const enter=between(t,.56,.72),exit=between(t,.83,1),carry=band(t,.715,.77,.99,1);
  const kx=mix(1665,1400,enter)+(1665-1400)*exit;
  stand(keeper,kx,y,1.05,enter<1?1665:1400,exit>0?1665:1400);
  const tx=mix(stop,kx-39,carry),ty=mix(y,y-56,carry);
  transform(tile,tx,ty,1,wobble*5+carry*-17);
  reach(keeper,'left',tx+11,ty+3,{x:kx,y,scale:1.05},carry);
  const creak=Math.max(band(t,.185,.203,.224,.25),band(t,.848,.858,.87,.89),band(t,.920,.929,.94,.956));
  transform(waves,tx,ty,1+creak*.12);
  waves.setAttribute('opacity',creak);
  emit('first-creak','duck-squeak',.202,stop,.38);
  emit('carry-creak-a','duck-squeak',.853,1220,.38);
  emit('carry-creak-b','duck-squeak',.929,1360,.30);
  return {phase:t<.19?'approaching':t<.44?'squeak-and-inspect':t<.70?'big-step':t<.82?'lift-tile':'squeak-follows',payoff:t>=.86};
 };
}
function serviceBell(host){
 const b=group(host,{'data-nap-prop':'service-bell'});
 ellipse(b,0,2,24,6,'#292f2c',.32);
 shape(b,'M-22 -4 Q-14 -9 -12 -13 L-11 -20 Q-8 -30 1 -31 Q12 -30 14 -20 L15 -12 Q16 -8 23 -4Z',
  '#d6ad67','#5b533c',2.5);
 shape(b,'M-8 -19 Q-7 -25 1 -26 L4 -24','none','#f8dfa1',2.1);
 rect(b,-25,-6,50,8,'#a68149','#4a4936',3);
 const cap=rect(b,-5,-36,11,7,'#e4c87f','#685438',2);
 return {b,cap};
}
function smallKeyboard(host){
 const board=group(host,{'data-nap-prop':'keyboard'});
 shape(board,'M-54 -9 H48 L62 12 H-61Z','#4d5d59','#303e39',3.4);
 shape(board,'M-61 12 H62 L58 19 H-58Z','#344844');
 for(let row=0;row<3;row++)for(let i=0;i<9;i++){
  const x=-42+i*10-row*1.5;rect(board,x,-7+row*6,7,4,'#bcc1a9','none',.7);
 }
 return board;
}
function typingPose(context,t,keyboardY){
 const character=context.character, atlas=character==='atlas';
 const sleep=t<.33,wake=band(t,.31,.35,.42,.53),type=band(t,.39,.49,.80,.91);
 if(sleep)return {blink:true,...(atlas?{gazeY:.72,gazeX:0}:{expression:'sleepy',recline:6,tilt:2})};
 const overlay={blink:false,expression:wake>.4?'wake':type>.3?'working':'neutral',gazeX:.15,gazeY:.34*type,
  recline:0,lean:1.25+2.4*type,tilt:-4*wake};
 if(type>0){
  const base={...(context.basePose??context.pose??{}),...overlay};
  for(const [i,side] of ['left','right'].entries()){
   const cadence=Math.sin(t*154+i*Math.PI),x=(i?855:795)+cadence*3;
   const y=keyboardY-1-4*type*(.5+.5*cadence);
   const solution=context.solveHand?.(side,{x,y,angle:-5},base)??context.resolveContact?.(side,{x,y,angle:-5});
   if(solution?.pose&&(!Number.isFinite(solution.error)||solution.error<=5))Object.assign(overlay,solution.pose);
   else if(solution?.contact){overlay[side+'Contact']=solution.contact;overlay[side+'ArmDepth']='front';}
   else{
    overlay[side+'Shoulder']=(base[side+'Shoulder']??0)-type*(i?14:12);
    overlay[side+'Elbow']=(base[side+'Elbow']??0)+type*(i?26:22)+4*type*cadence;
    overlay[side+'Wrist']=(base[side+'Wrist']??0)+type*cadence*8;
   }
   overlay[side+'Grip']='open';
  }
 }
 return overlay;
}
function mountNap(root,front,context){
 const boss=mountBoss(root),{b,cap}=serviceBell(front),keyboard=smallKeyboard(front);
 const pusher=shape(front,'','none','#a29a75',5);
 pusher.setAttribute('data-nap-prop','keyboard-pusher');
 const ripple=group(front,{'data-nap-prop':'chime'});
 shape(ripple,'M-22 -28 L-33 -39 M0 -34 V-50 M23 -29 L34 -41','none','#f0d58a',4);
 const bell={x:976,y:545},keyboardY=589;
 return (t,emit)=>{
  const near=between(t,0,.25),exit=between(t,.79,1),visible=band(t,.05,.20,.79,.96);
  const x=mix(1585,1038,near)+(1585-1038)*exit,y=543,scale=1.01;
  const ding=band(t,.294,.325,.351,.382),push=band(t,.52,.58,.731,.77);
  const point=.16*band(t,.16,.22,.80,.90)+ding*.32+push*.75;
  boss.set({x,y,scale,point,look:-point,reprimand:.14*ding,travel:x-1585,turn:between(t,.80,.88)});
  const startKeyboard=mix(966,919,between(t,.18,.27)),trayX=mix(startKeyboard,826,between(t,.575,.706));
  transform(b,bell.x,bell.y);
  b.setAttribute('opacity',visible);
  cap.setAttribute('transform','translate(0 '+(4*ding)+')');
  transform(ripple,bell.x,bell.y,1+.39*ding);
  ripple.setAttribute('opacity',band(t,.322,.343,.391,.427));
  transform(keyboard,trayX,keyboardY,1,4*(1-between(t,.565,.72)));
  keyboard.setAttribute('opacity',visible);
  pusher.setAttribute('d','M'+(x+(-37-21*point)*scale)+' '+(y+(-52-34*point)*scale)+
   ' Q'+(trayX+70)+' '+(keyboardY-14)+' '+(trayX+59)+' '+(keyboardY+8));
  pusher.setAttribute('opacity',push);
  emit('ring','wake-alarm',.326,bell.x,.59);
  emit('jolt','surprise',.352,785,.41);
  for(const [i,at] of [.47,.51,.56,.64,.70,.76].entries())emit('typing-'+i,'pen-tap',at,826,.3);
  return {phase:t<.32?'asleep':t<.43?'wake':t<.575?'typing-bare-wood':t<.71?'keyboard-slides':'typing-on-keyboard',
   payoff:t>=.71,pose:typingPose(context,t,keyboardY)};
 };
}

const factories={
 'window-cleaner':mountWindow,'giant-window':mountGiant,'boss-awards':mountAwards,
 'oil-cooler':mountCooler,'squeaky-tile':mountTile,'boss-nap':mountNap
};
function variantFor(value,count){
 return Number.isSafeInteger(value)&&value>=0&&value<count?value:0;
}
/** Applies one admitted cosmetic task. Caller owns policy, clock and work priority. */
export function createAmbientOfficeEncounters({scene,svg,onCue=()=>{},cancelCues=()=>{}}={}){
 let active=null,disposed=false,fixture=null,roots=[],outsideHost=null;
 const calm={visible:false,payoff:false,phase:'absent',pose:{}};
 function clear(){
  if(active?.heard)cancelCues();
  if(fixture)fixture.lever.removeAttribute('transform');
  for(const root of roots)root.remove();
  roots=[];active=null;
 }
 function installCooler(){
  if(!fixture)fixture=oilStation(scene.officeLayer);
  return fixture;
 }
 function sample(task,context={}){
  const def=task&&Object.hasOwn(AMBIENT_OFFICE_EVENTS,task.kind)?AMBIENT_OFFICE_EVENTS[task.kind]:null;
  if(disposed||!def||typeof task.id!=='string'||!task.id||!Number.isFinite(task.progress)||task.progress<0||
    task.progress>=1||context.reduced||context.busy||context.hidden||context.paused||context.enabled===false){
   clear();return calm;
  }
  if(context.room&&context.room!==active?.room&&active?.id===task.id){clear();return calm;}
  const t=task.progress;
  if(task.id!==active?.id||task.kind!==active?.kind){
   clear();
   const variant=variantFor(task.variant,def.variants.length);
   let parent=scene.officeLayer;
   if(def.requiresWindow){
    const atmosphere=svg?.querySelector('[data-atmosphere-layer="window"]');
    if(!panes[context.room]||!atmosphere)return calm;
    if(!outsideHost){
     outsideHost=atmosphere.ownerDocument.createElementNS(svgNS,'g');
     outsideHost.setAttribute('data-ambient-window-layer','outside');
     outsideHost.setAttribute('pointer-events','none');
     atmosphere.after(outsideHost);
    }
    parent=outsideHost;
   }
   if(task.kind==='oil-cooler')installCooler();
   const marker={'data-ambient-encounter':task.kind,'pointer-events':'none','aria-hidden':'true'};
   const rear=group(parent,marker),front=def.requiresWindow||!['boss-nap','boss-awards'].includes(task.kind)?
    rear:group(propsFront(scene),{'data-ambient-encounter-front':task.kind,'pointer-events':'none','aria-hidden':'true'});
   roots=front===rear?[rear]:[rear,front];
   const draw=factories[task.kind](rear,front,context,variant,fixture);
   if(!draw){clear();return calm;}
   active={id:task.id,kind:task.kind,room:context.room,variant,draw,previous:0,sent:new Set(),heard:false,frame:null};
  }
  const emit=(tag,cue,at,x,intensity)=>{
   // A drag-scrub or long resumed frame cannot play missed sounds late.
   if(t<at||t-at>.08||active.previous>=at||active.sent.has(tag))return;
   active.sent.add(tag);
   if(context.silent||context.scrubbing)return;
   active.heard=true;
   onCue(cue,{id:'ambient-'+task.id+'-'+tag,x,character:context.character,intensity,decorative:true});
  };
  const frame={visible:true,pose:{},...active.draw(t,emit)};
  active.previous=t;
  active.frame={...frame,pose:{...frame.pose}};
  for(const root of roots)root.setAttribute('data-ambient-phase',frame.phase);
  return frame;
 }
 return {sample,clear,installCooler,snapshot(){
   return active?{id:active.id,kind:active.kind,room:active.room,variant:active.variant,...active.frame}:null;
  },dispose(){clear();outsideHost?.remove();fixture?.g.remove();outsideHost=fixture=null;disposed=true;}};
}
