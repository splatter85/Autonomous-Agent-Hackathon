// One optional, finite office performance. The application owns time, work facts and the rig.
import {smoothstep} from './motion.js';
import {BACKGROUND_COLLEAGUE_SCALE,OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
let storyPaintSerial=0;

export const SMOKE_STORY='smoke-break';
export const SMOKE_DURATION_MS=19600;
export const SMOKE_BOOKMARKS=Object.freeze([
  [2300,'Tray on the desk'],[4680,'Flame at the tip'],[7580,'Mouth or intake contact'],
  [8620,'Exhale'],[12200,'Bell reprimands the Worker'],[15050,'Stub extinguished'],
  [16780,'Bell turns and rolls out'],[18400,'Props stowed']
].map(([ms,label])=>Object.freeze({ms,label})));
const clamp=x=>Math.max(0,Math.min(1,x));
const ease=(t,start,end)=>smoothstep(clamp((t-start)/(end-start)));
const mix=(a,b,w)=>a+(b-a)*w;
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const at=(x,y,angle=0)=>({x,y,angle});
const swing=(origin,x,y,degrees)=>{
  const a=degrees*Math.PI/180;
  return {x:origin.x+x*Math.cos(a)-y*Math.sin(a),y:origin.y+x*Math.sin(a)+y*Math.cos(a)};
};
const NS='http://www.w3.org/2000/svg';
const TRAY=at(947,565),TRAY_GRIP=at(-14,1);
// Offsets from the finger pinch. Move both ends outward together so mouth,
// flame, wisp and tray calculations stay tied to the visible paper.
const GRIP_OUTWARD=26;
const FILTER=-44+GRIP_OUTWARD,TIP=42+GRIP_OUTWARD,USED_TIP=32+GRIP_OUTWARD,FILTER_WIDTH=28,FLAME={x:4,y:-48};
// The same end faces the mouth while the slightly lower tip can meet the
// tray from above. No separate spin between lighting, carrying or stubbing.
const CARRY_ANGLE=8;
const EXHALE_START=8110,EXHALE_END=9560,EXHALE_PUFFS=7;
const BELL_TURN_START=15840,BELL_DEPART=16400,BELL_OFFSCREEN=19000;
const phases=[
  [0,'Reach for the ashtray'],[1080,'Bring out the ashtray'],[2040,'Set the ashtray down'],
  [2410,'Retrieve the cigarette and lighter'],[3650,'Raise the lighter'],[4380,'Strike the lighter'],
  [4930,'Close and stow the lighter'],[6240,'Raise the cigarette'],[7210,'Take a drag'],
  [8110,'Exhale'],[8930,'Bell enters'],[11300,'Bell says “Put it out!”'],
  [13400,'Lower the stub to the tray'],[14750,'Extinguish the stub'],[15350,'Stow the stub'],
  [16550,'Put the ashtray away'],[18120,'Bell leaves']
];
const rightPath=[
  [0,'rest'],[520,'clear'],[1000,'storage'],[1160,'storage'],[1600,'clear'],[1950,'tray'],[2170,'tray'],
  [2410,'clear'],[2900,'storage'],[3150,'storage'],[3550,'clear'],[4160,'light'],[4930,'light'],
  [5530,'display'],[6200,'display'],[7080,'drag'],[7940,'drag'],[8680,'display'],[10050,'display'],[11250,'caught'],[13180,'caught'],
  [13920,'aboveTray'],[14650,'extinguish'],[15150,'extinguish'],[15500,'aboveTray'],[15980,'storage'],[16340,'storage'],
  [16630,'clear'],[16980,'tray'],[17200,'tray'],[17700,'clear'],[18120,'storage'],[18370,'storage'],[18900,'rest']
];
const leftPath=[
  [0,'rest'],[2230,'rest'],[2570,'clear'],[2920,'storage'],[3150,'storage'],[3580,'clear'],
  [4120,'present'],[4390,'light'],[4900,'light'],[5200,'present'],[5540,'clear'],[6030,'storage'],
  [6220,'storage'],[6670,'rest']
];
function pointFromEnd(end,offset,angle){
  const v=swing({x:0,y:0},offset.x,offset.y,angle);
  return at(end.x-v.x,end.y-v.y);
}
function stageAt(time) {
  for(let i=phases.length-1;i>=0;i--)if(time>=phases[i][0])return phases[i][1];
  return phases[0][1];
}
function ownersAt(t) {
  const tray=t<1080||t>=18270?'storage':t<2040||t>=17090?'right':'desk';
  const cigarette=t>=3050&&t<16170?'right':'storage';
  const lighter=t>=3050&&t<6120?'left':'storage';
  return {tray,cigarette,lighter};
}
export function smokeExhaleFrame(t) {
  if(!Number.isFinite(t)||t<EXHALE_START||t>=EXHALE_END)return null;
  const u=(t-EXHALE_START)/(EXHALE_END-EXHALE_START);
  return {breath:ease(u,0,.12)*(1-ease(u,.33,.68))*.86,
    puffs:Array.from({length:EXHALE_PUFFS},(_,i)=>{
      const p=clamp((u-i*.047)/(.73+i*.027)),spread=1-(1-p)**2;
      return {x:-11-153*spread,y:-2-(38+4*i)*p+Math.sin(i*1.8)*18*p,
        angle:p*(i%2?21:-17),scale:.37+1.42*p,
        opacity:ease(p,0,.14)*(1-ease(p,.50,.99))*(.58-.034*i)};
    })};
}
function armKeys(side) {return ['Shoulder','Elbow','Wrist'].map(j=>side+j);}
export function makePlan(side,targets,base,attachments,resolve) {
  const keys=armKeys(side),prefix=side+'Contact';
  const rest=attachments[side].grip;
  const poses={};
  for(const [name,target] of Object.entries(targets)){
    let best=null;
    // Decorative native contacts and canonical fixed-link joint solutions use
    // the same target. Try alternate palm rolls only if the initial reach misses.
    for(const angle of [target.angle??0,-35,35,-70,70]){
      const attempt=resolve(side,{x:target.x,y:target.y,angle},base);
      if(attempt&&Number.isFinite(attempt.error)&&(!best||attempt.error<best.error))best=attempt;
      if(best?.error<1.3)break;
    }
    if(!best||best.error>3)return null;
    poses[name]=best.pose[prefix]?{[prefix]:best.pose[prefix]}:
      Object.fromEntries(keys.map(k=>[k,best.pose[k]??base[k]??0]));
  }
  poses.rest=poses.clear[prefix]?{[prefix]:{...rest}}:Object.fromEntries(keys.map(k=>[k,base[k]??0]));
  return poses;
}
export function sampleArm(side,poses,path,time){
  let last=path[0];
  for(const next of path.slice(1)){
    if(time<=next[0]){
      const a=poses[last[1]],b=poses[next[1]],w=ease(time,last[0],next[0]),key=side+'Contact';
      if(a[key]){
        const p=a[key],q=b[key];
        const delta=((q.angle-p.angle+540)%360)-180;
        return {[key]:at(mix(p.x,q.x,w),mix(p.y,q.y,w),p.angle+delta*w)};
      }
      return Object.fromEntries(armKeys(side).map(k=>[k,mix(a[k],b[k],w)]));
    }
    last=next;
  }
  return {...poses[last[1]]};
}
const lightingMarks={
  pixel:{x:774,y:495,right:98,left:-20},nexus:{x:782,y:490,right:63,left:-20},
  atlas:{x:783,y:494,right:97,left:-50},aureus:{x:776,y:488,right:92,left:-42}
};
function makePlans({character,attachments,basePose={},resolveContact}){
  const mark=lightingMarks[character]??lightingMarks.pixel;
  const mouth=attachments.mouth,drag=pointFromEnd(mouth,{x:FILTER,y:0},CARRY_ANGLE);
  // Each cast keeps one wrist roll for the visible carry phases instead of
  // turning its fingers around a prop that stays in the same palm.
  drag.angle=mark.right;
  // Keep the lighter at its calibrated point. Only the cigarette hand takes
  // up the new offset, rather than overextending the opposite arm.
  const newMark=swing(mark,-GRIP_OUTWARD,0,CARRY_ANGLE);
  const light=at(newMark.x,newMark.y,mark.right),ember=swing(light,TIP,0,CARRY_ANGLE);
  // The tray's grip is left of its bowl. The stub works on the bowl's centre.
  const tray=at(TRAY.x+TRAY_GRIP.x,TRAY.y+TRAY_GRIP.y);
  const extinguish=pointFromEnd(TRAY,{x:USED_TIP,y:0},CARRY_ANGLE);
  extinguish.angle=character==='aureus'?73:mark.right;
  // Pull the wrist in towards the body so the forearm clears Bell's pointing hand.
  const caught=character==='pixel'?at(878,506,mark.right):character==='nexus'?at(826,482,mark.right):at(843,525,mark.right);
  const right={clear:at(900,486),storage:at(903,573),tray,light,display:at(863,461,mark.right),caught,
    drag,aboveTray:at(925,505,mark.right),extinguish};
  const left={clear:at(673,488),storage:at(641,577),present:at(740,503),light:at(ember.x-FLAME.x,ember.y-FLAME.y,mark.left)};
  const r=makePlan('right',right,basePose,attachments,resolveContact);
  const l=makePlan('left',left,basePose,attachments,resolveContact);
  return r&&l?{right:r,left:l}:null;
}
function el(parent,tag,attrs,text){
  const n=parent.ownerDocument.createElementNS(NS,tag);
  for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));
  if(text)n.textContent=text;
  parent.append(n);return n;
}
function path(parent,d,fill,stroke,width=1){
  return el(parent,'path',{d,fill,stroke,'stroke-width':width,'stroke-linejoin':'round','stroke-linecap':'round'});
}
function show(n,on){n.setAttribute('display',on?'inline':'none');}
function place(n,layer,p,angle=0){
  if(n.parentNode!==layer)layer.append(n);
  n.setAttribute('transform','translate('+p.x+' '+p.y+') rotate('+angle+')');
}
function buildArt(scene,mountBoss,id,country){
  const group=(where,tag)=>el(where,'g',{'data-office-story-part':tag,'data-story-id':id,'pointer-events':'none'});
  const tray=group(scene.storageLayer,'ashtray');
    const idForArt=++storyPaintSerial;
    const finish=(parent,name,colors,vertical=false)=>{
      const defs=el(parent,'defs',{}),id='office-story-'+idForArt+'-'+name;
      const grad=el(defs,'linearGradient',{id,x1:0,y1:0,x2:vertical?0:1,y2:vertical?1:0});
      colors.forEach((color,index)=>el(grad,'stop',{offset:index/(colors.length-1),'stop-color':color}));
      return 'url(#'+id+')';
    };
    const ceramic=finish(tray,'glaze',['#405759','#9db2a6','#667f76','#3a5351']);
    const lip=finish(tray,'lip',['#dcdac4','#9ba99c','#e3dbc1'],true);
  el(tray,'ellipse',{cx:0,cy:4,rx:20,ry:5,fill:'#513d32',opacity:'.32'});
    path(tray,'M-20 -2 Q-18 9 0 10 Q17 9 20 -2Z',ceramic,'#334648',1.2);
    el(tray,'ellipse',{cx:0,cy:-1,rx:20,ry:6.4,fill:lip,stroke:'#425a5a','stroke-width':1.5});
  el(tray,'ellipse',{'data-story-anchor':'ash-well',cx:0,cy:0,rx:14.6,ry:3.7,fill:'#626f69'});
  path(tray,'M-19 -2 Q-16 0 -13 -1 M12 -5 Q16 -3 19 -3','none','#e6dfc5',1.8);
  const cigarette=group(scene.storageLayer,'cigarette');
  const paper=el(cigarette,'rect',{x:FILTER,y:-2.6,width:TIP-FILTER,height:5.2,rx:2.3,fill:'#ece1c8',stroke:'#574f45','stroke-width':1});
  el(cigarette,'rect',{'data-story-anchor':'filter',x:FILTER,y:-2.5,width:FILTER_WIDTH,height:5,rx:2.1,fill:'#ac744b'});
  const seam=FILTER+FILTER_WIDTH;
  path(cigarette,'M'+(seam-2)+' -1.9 V1.9','none','#dfbc8a',.8);
  const ember=el(cigarette,'g',{'data-story-anchor':'ember'});
  el(ember,'ellipse',{cx:0,cy:0,rx:2.4,ry:2.6,fill:'#736962'});
  const glow=el(ember,'ellipse',{cx:0,cy:0,rx:2.6,ry:2.45,fill:'#f68c46',stroke:'#b04d32','stroke-width':.75});
    const lighter=group(scene.storageLayer,'lighter');
    const enamel=finish(lighter,'enamel',['#355157','#8da9a6','#526f74','#293f47']);
    const nickel=finish(lighter,'nickel',['#807961','#e0d7b6','#898c7c','#515d56']);
    el(lighter,'rect',{x:-9.25,y:-28,width:18.5,height:38,rx:3,fill:enamel,stroke:'#273d42','stroke-width':1.25});
    path(lighter,'M-7 6 V-20 Q-2 -24 4 -22 M-6 5 h10','none','#c9d0bd',.9);
  const lid=el(lighter,'g',{'data-story-part':'lid'});
    path(lid,'M-9 -27 V-36 Q-8 -40 -5 -40 H6 Q9 -40 9 -35 V-27Z',nickel,'#444b46',1.2);
    path(lid,'M-6 -36 Q-5 -38 1 -38 H5','none','#efe7c5',.7);
    const chimney=el(lighter,'g',{});path(chimney,'M-5 -27 V-36 H6 V-27Z',nickel,'#394545',1);
  el(chimney,'circle',{cx:-3,cy:-35,r:2.6,fill:'#5b5e56'});el(chimney,'circle',{cx:3.5,cy:-31,r:.9,fill:'#384844'});
  const flame=el(lighter,'g',{'data-story-anchor':'flame'});
  path(flame,'M1 -35 Q-1 -41 4 -48 Q3 -43 6 -41 Q10 -36 5 -33Z','#ef9a49','#b8693c',.6);
  path(flame,'M2 -34 Q1 -38 4 -42 Q7 -38 5 -34Z','#fff0b1','none');
  const smoke=group(scene.propsLayer,'smoke');
  smoke.setAttribute('style','filter: blur(1.6px)');
  const breath=path(smoke,'M1 -1 C-16 -1 -26 -20 -61 -17 C-76 -14 -72 1 -55 7 C-37 14 -25 7 -13 5 Q-3 4 1 2Z','#e8e7df','none');
  const puffShapes=[
    'M-31 2 Q-30 -8 -20 -11 Q-20 -20 -4 -20 Q6 -22 10 -16 Q24 -18 29 -8 Q37 4 23 11 Q19 18 5 17 Q-2 22 -11 14 Q-25 18 -30 9Z',
    'M-32 3 Q-33 -5 -24 -10 Q-23 -20 -14 -20 Q-4 -24 5 -18 Q20 -24 24 -13 Q36 -8 33 3 Q31 13 19 14 Q12 23 -1 17 Q-11 21 -19 13 Q-31 12 -32 3Z',
    'M-29 1 Q-27 -13 -15 -13 Q-10 -22 4 -17 Q13 -21 20 -13 Q33 -12 34 2 Q31 14 20 17 Q9 24 -1 17 Q-13 19 -19 12 Q-31 11 -29 1Z'
  ];
  const puffs=Array.from({length:EXHALE_PUFFS},(_,i)=>el(smoke,'path',
    {d:puffShapes[i%puffShapes.length],fill:['#e2e1d9','#eae8df','#f1eee4'][i%3],opacity:0}));
  const idleSmoke=group(scene.propsLayer,'cigarette-smoke');
  const wisps=[0,1,2].map((_,i)=>path(idleSmoke,'M0 0 C-3 -7 5 -11 1 -18 S-3 -27 2 -34','none','#d8d8cb',1.2-i*.2));
  const bossHost=group(scene.officeLayer,'bell');
  const boss=mountBoss(bossHost,{country});
  const caption=group(scene.propsLayer,'caption');
  path(caption,'M-65 -19 Q-65 -26 -55 -26 H48 Q59 -26 59 -17 V6 Q59 13 50 13 H27 L13 23 L17 13 H-55 Q-65 13 -65 5Z','#f5ead4','#475950',2);
  el(caption,'text',{x:-4,y:-1,'text-anchor':'middle','font-family':'system-ui, sans-serif','font-weight':700,'font-size':16,fill:'#3f4845'},'Put it out!');
  const nodes=[tray,cigarette,lighter,smoke,idleSmoke,bossHost,caption];for(const n of nodes)show(n,false);
  return {tray,cigarette,lighter,paper,ember,glow,lid,chimney,flame,smoke,breath,puffs,idleSmoke,wisps,boss,bossHost,caption,
    remove(){boss.remove();for(const n of nodes)n.remove();}};
}
export function createOfficeStories({scene,mountBoss,onCue=()=>{},cancelCues=()=>{}}){
  let active=null,disposed=false;
  function cancel(){
    if(!active)return;
    const retired=active;active=null;retired.art.remove();cancelCues(retired.prefix);
  }
  function begin(options){
    if(disposed||active||options?.kind!==SMOKE_STORY||!options.id||!Number.isFinite(options.start))return false;
    const {attachments}=options;
    if(!attachments?.mouth||!attachments.left?.grip||!attachments.right?.grip||typeof options.resolveContact!=='function')return false;
    const plans=makePlans(options);if(!plans)return false;
    active={...options,plans,t:0,stage:stageAt(0),art:buildArt(scene,mountBoss,options.id,!!options.country),prefix:'office-story-'+options.id+'-',
      owners:ownersAt(0),lit:false,dragged:false,payoff:false,boss:false,extinguished:false,cues:new Set(),contacts:{}};
    return true;
  }
  function sample(now){
    if(!active)return {pose:{},stage:null,payoff:false};
    const s=active,t=s.t=Math.max(s.t,Math.min(SMOKE_DURATION_MS,now-s.start));
    if(t>=SMOKE_DURATION_MS){cancel();return {pose:{},stage:null,payoff:false};}
    s.stage=stageAt(t);s.owners=ownersAt(t);
    const r=sampleArm('right',s.plans.right,rightPath,t),l=sampleArm('left',s.plans.left,leftPath,t);
    const behindRight=t<1390&&t>=650||t>=2670&&t<3360||t>=15800&&t<16510||t>=17900&&t<18500;
    const behindLeft=t>=2630&&t<3360||t>=5750&&t<6420;
    const attending=ease(t,10050,11100)*(1-ease(t,13200,13850));
    return {pose:{...r,...l,rightArmDepth:behindRight?'behind':'front',leftArmDepth:behindLeft?'behind':'front',
      rightGrip:s.owners.tray==='right'||s.owners.cigarette==='right'?'capsule':'open',
      leftGrip:s.owners.lighter==='left'?'capsule':'open',rightGripAmount:1,leftGripAmount:1,
      gazeX:mix(.18,.9,attending),gazeY:mix(.29,-.12,attending)},
      stage:s.stage,payoff:s.payoff};
  }
  function cue(s,name,x){
    if(s.cues.has(name))return;s.cues.add(name);
    const actor=name==='office-boss'?'bell':s.character;
    onCue(name,{id:s.prefix+name,decorative:true,x,character:actor,robotId:actor});
  }
  function updateContacts(attachments){
    if(!active||!attachments?.left?.grip||!attachments.right?.grip||!attachments.mouth)return;
    const s=active,{art,t,owners}=s,left=attachments.left,right=attachments.right;
    for(const [name,node] of [['tray',art.tray],['lighter',art.lighter],['cigarette',art.cigarette]]){
      node.setAttribute('data-owner',owners[name]);show(node,owners[name]!=='storage');
      if(owners[name]==='storage'&&node.parentNode!==scene.storageLayer)scene.storageLayer.append(node);
    }
    if(owners.tray==='right')place(art.tray,right.layer,{x:right.grip.x-TRAY_GRIP.x,y:right.grip.y-TRAY_GRIP.y});
    if(owners.tray==='desk')place(art.tray,scene.deskPropsLayer,TRAY);
    const angle=CARRY_ANGLE,burn=s.dragged?ease(t,7520,8860):0,tip=mix(TIP,USED_TIP,burn);
    const tipWorld=swing(right.grip,tip,0,angle),butt=swing(right.grip,FILTER,0,angle);
    if(owners.cigarette==='right')place(art.cigarette,right.layer,right.grip,angle);
    art.paper.setAttribute('width',tip-FILTER);art.ember.setAttribute('transform','translate('+tip+' 0)');
    if(owners.lighter==='left')place(art.lighter,left.layer,left.grip);
    const open=ease(t,3820,4140)*(1-ease(t,4930,5270));
    art.lid.setAttribute('transform','rotate('+(-110*open)+' -8 -27)');show(art.chimney,open>.25);
    const firing=t>=4380&&t<4920;show(art.flame,firing);
    const flamePoint={x:left.grip.x+FLAME.x,y:left.grip.y+FLAME.y};
    const flameGap=distance(flamePoint,tipWorld),mouthGap=distance(butt,attachments.mouth),trayGap=distance(tipWorld,TRAY);
    s.contacts={flameGap,mouthGap,trayGap};
    if(firing&&flameGap<3&&!s.lit){s.lit=true;cue(s,'office-lighter',tipWorld.x);}
    if(s.lit&&t>=7210&&t<8020&&mouthGap<3&&!s.dragged){s.dragged=true;cue(s,'office-drag',butt.x);}
    if(s.lit&&t>=14750&&trayGap<3&&owners.tray==='desk'){s.lit=false;s.extinguished=true;cue(s,'office-extinguish',tipWorld.x);}
    const inhaling=s.dragged&&t<8090;
    show(art.glow,s.lit);art.glow.setAttribute('opacity',inhaling?'1':'.58');
    art.glow.setAttribute('fill',inhaling?'#ffb455':'#d66c3e');
    const exhale=s.dragged?smokeExhaleFrame(t):null;
    const idleStrength=s.lit&&!inhaling?((1-ease(t,6800,7210))+ease(t,8090,8500))*(exhale ? .32 : 1):0;
    show(art.idleSmoke,idleStrength>.01);
    if(idleStrength>.01){
      place(art.idleSmoke,scene.propsLayer,tipWorld);
      art.wisps.forEach((w,i)=>{
        const u=((t/2200+i/3)%1);
        w.setAttribute('transform','translate('+(Math.sin(u*5+i)*2)+' '+(-u*17)+') scale('+(0.55+u*.5)+')');
        w.setAttribute('opacity',idleStrength*Math.sin(Math.PI*u)*.36);
      });
    }
    show(art.smoke,!!exhale);
    if(exhale){
      place(art.smoke,scene.propsLayer,attachments.mouth);
      art.breath.setAttribute('opacity',exhale.breath);
      art.puffs.forEach((w,i)=>{
        const {x,y,angle,scale,opacity}=exhale.puffs[i];
        w.setAttribute('transform',`translate(${x} ${y}) rotate(${angle}) scale(${scale})`);
        w.setAttribute('opacity',opacity);
      });
    }
    const enter=ease(t,8930,11130),exit=ease(t,BELL_DEPART,BELL_OFFSCREEN),bellX=mix(1630,1009,enter)+621*exit;
    s.boss=t>=8930&&t<BELL_OFFSCREEN;show(art.bossHost,s.boss);
    const reprimand=ease(t,11300,11600)*(1-ease(t,13080,13400));
    const speaking=s.boss&&reprimand>.06;show(art.caption,speaking);
    if(speaking){
      place(art.caption,scene.propsLayer,at(bellX-11,390));
      if(!s.payoff&&s.dragged){s.payoff=true;s.voiceAt=t;cue(s,'office-boss',bellX);}
    }
    if(s.boss){
      // The grille follows Bell's three clipped syllables even when effects are muted.
      const q=t-(s.voiceAt??Infinity);
      const syllable=(start,length)=>ease(q,start,start+15)*(1-ease(q,start+length-60,start+length));
      const voice=Math.max(syllable(0,173),syllable(205,173),syllable(410,280));
      art.boss.set({x:bellX,y:OFFICE_AISLE_FLOOR_Y,scale:.79*BACKGROUND_COLLEAGUE_SCALE,travel:bellX-1630,
        turn:ease(t,BELL_TURN_START,BELL_DEPART),
        point:ease(t,10840,11440)*(1-ease(t,13400,14060)),reprimand:reprimand*(.32+.68*voice)});
    }
  }
  function snapshot(){
    if(!active)return null;
    const s=active;return {id:s.id,kind:s.kind,character:s.character,preview:!!s.preview,elapsedMs:s.t,
      stage:s.stage,owners:{...s.owners},contacts:{...s.contacts},lit:s.lit,dragged:s.dragged,extinguished:s.extinguished,boss:s.boss,payoff:s.payoff};
  }
  return {begin,sample,updateContacts,snapshot,cancel,dispose(){cancel();disposed=true;}};
}
