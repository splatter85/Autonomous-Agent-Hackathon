import {mountColleague,BACKGROUND_COLLEAGUE_SCALE} from './background-colleagues.mjs';
import {mountBoss} from './office-boss.mjs';
import {PERFORMANCE_EFFECTS,mountPerformanceEffects,samplePerformanceEffects} from './performance-effects.mjs';
import {PERFORMANCE_VARIATIONS,PERFORMANCE_STYLES,configureStory,createVariationPolicy,isBell,performanceRearLip,performanceSeed,
  routeBeat,sampleStoryBell,sampleWorkerCue,storyEvent,storyGaze,storyGestureKeys} from './performance-variations.mjs';

export const PERFORMANCE_ROUTINES=Object.freeze({
  'boy-band':Object.freeze(['side-pocket','walk-up','corner-answer']),
  'k-pop':Object.freeze(['switchframe','prism-relay','compass-turn'])
});
export const PERFORMANCE_FORMATIONS=Object.freeze(['line','chevron','stagger']);
export const PERFORMANCE_ENTRANCES=Object.freeze(['left','right','split']);
const clamp=(v,a=0,b=1)=>Math.min(b,Math.max(a,v));
const smooth=v=>{v=clamp(v);return v*v*(3-2*v);};
const mix=(a,b,p)=>a+(b-a)*p;
const round=v=>Math.round(v*100)/100;
function seeded(seed){
  let state=(seed>>>0)||1;
  return ()=>{state^=state<<13;state^=state>>>17;state^=state<<5;return (state>>>0)/4294967296;};
}
const choose=(items,random)=>items[Math.floor(random()*items.length)];

// Each hand target is a vector from its actual shoulder bearing. The pair
// of offsets at the end lifts the shoulder mechanisms independently.
function pose(lx,ly,rx,ry,lean=0,head=0,leftLift=0,rightLift=0,leftMode='relax',rightMode='relax'){
  return {left:{x:lx,y:ly,mode:leftMode},right:{x:rx,y:ry,mode:rightMode},lean,headTilt:head,leftLift,rightLift};
}
const poses={
  neutral:pose(-8,35,8,35),
  caught:pose(-19,-20,16,-22,-4,10,7,6,'wave','wave'),
  question:pose(-29,14,18,-24,5,-8,1,7,'relax','point'),
  sway:pose(-29,20,8,30,-6,5,1,5),
  draw:pose(8,7,-13,0,6,-7,2,8),
  open:pose(-46,-8,36,4,-5,7,6,1,'wave','wave'),
  point:pose(-15,20,46,-22,6,-7,1,6,'relax','point'),
  lowSwing:pose(-17,31,9,17,-3,4,4,0),
  highSwing:pose(7,18,24,28,4,-3,0,4),
  present:pose(-34,-13,36,-14,0,-3,5,5,'wave','wave'),
  fold:pose(21,8,-21,12,0,5,0,1),
  scoop:pose(6,17,29,-24,8,-7,0,8,'relax','wave'),
  diagonal:pose(-32,-26,-12,3,-9,8,8,0,'point','relax'),
  stack:pose(22,-9,-20,6,-3,-5,4,0),
  flick:pose(19,-12,22,-32,-5,6,1,7,'relax','point'),
  cut:pose(-30,17,23,-35,5,-8,0,8,'point','point'),
  frame:pose(-16,-34,-22,-7,-4,4,8,2),
  hinge:pose(12,-23,-9,-23,0,6,6,6),
  blade:pose(24,14,-34,23,-7,9,2,0,'point','point'),
  tall:pose(-24,-34,24,-34,0,-5,8,8,'wave','wave'),
  corner:pose(-29,-8,-8,14,-8,9,6,0,'point','relax'),
  lock:pose(17,0,-16,1,0,0,6,6),
  turn:pose(9,-27,26,-8,7,-7,0,7,'relax','point'),
  crown:pose(-30,-31,31,-32,0,-4,7,7,'point','point')
};
// Counts are zero based; a half count is the musical "and". Holds are
// authored poses. Transitions arrive on the count, including the shared hit.
const gestures={
  'side-pocket':[[0,'sway'],[1,'draw'],[2,'open'],[3,'sway'],[4,'point'],[5,'draw'],[6,'present'],[7,'neutral']],
  'walk-up':[[0,'lowSwing'],[1,'highSwing'],[2,'scoop'],[3,'present'],[4,'highSwing'],[5,'lowSwing'],[6,'fold'],[7,'neutral']],
  'corner-answer':[[0,'scoop'],[1,'point'],[2,'draw'],[3,'neutral'],[4,'lowSwing'],[6,'highSwing'],[7,'neutral']],
  switchframe:[[0,'stack'],[.5,'flick'],[1,'cut'],[2,'frame'],[4,'turn'],[5,'stack'],[5.5,'flick'],[6,'cut']],
  'prism-relay':[[0,'hinge'],[2,'lock'],[3,'frame'],[4,'open'],[5,'tall'],[6,'blade']],
  'compass-turn':[[0,'draw'],[1,'turn'],[2,'corner'],[2.5,'frame'],[3,'lock'],[4,'highSwing'],[5,'lowSwing'],[6,'turn'],[6.5,'stack'],[7,'frame']]
};
const finales={'side-pocket':'point','walk-up':'present','corner-answer':'diagonal',
  switchframe:'frame','prism-relay':'blade','compass-turn':'crown'};
const floors={
  'side-pocket':[[14,0],[14,0],[-14,0],[-14,0],[5,6],[0,0],[-3,0],[0,0]],
  'walk-up':[[0,3],[0,9],[4,11],[4,11],[0,5],[0,-1],[8,-1],[0,0]],
  'corner-answer':[[10,2],[14,8],[1,1],[0,0],[-2,0],[0,0],[-2,0],[0,0]],
  switchframe:[[10,0],[10,0],[3,0],[3,0],[-10,-7],[-2,-3],[8,0],[8,0]],
  'prism-relay':[[0,0],[0,0],[0,0],[0,0],[7,3],[10,4],[0,0],[0,0]],
  'compass-turn':[[2,7],[10,8],[12,5],[12,5],[2,0],[-5,-3],[-2,-2],[0,0]]
};
function mirrored(p){
  return {...p,left:{...p.right,x:-p.right.x},right:{...p.left,x:-p.left.x},
    lean:-p.lean,headTilt:-p.headTilt,leftLift:p.rightLift,rightLift:p.leftLift};
}
const actorCast=[
  {design:'lark',service:false,walking:true,span:13},
  {design:'pip',service:false,walking:true,span:17},
  {design:'spool',service:false,walking:false,span:22},
  {design:'spool',service:true,walking:false,span:22}
];
function casting(count,random){
  const walker=random()<.5?0:1,roller=random()<.5?2:3;
  const extra=[1-walker,5-roller];
  if(random()<.5)extra.reverse();
  const cast=[walker,roller,...extra].slice(0,count);
  for(let i=cast.length-1;i>0;i--){
    const j=Math.floor(random()*(i+1));[cast[i],cast[j]]=[cast[j],cast[i]];
  }
  return cast.map(i=>actorCast[i]);
}

function formationMark(shape,slot,stations){
  const count=stations.length,x=stations[slot],rank=count===1?.5:slot/(count-1),edge=Math.abs(2*rank-1);
  if(shape==='chevron')return {x:x+(rank-.5)*14,y:count===2?517-slot*23:497+19*edge};
  if(shape==='stagger')return {x:x+(slot%2?9:-9),y:slot%2?517:495};
  return {x,y:514};
}
function scoreFloorMark(plan,actor,beat){
  const {slot,wing}=actor,{totalBeats,routineId,stations}=plan;
  const a=formationMark(plan.formation,slot,stations);
  const b=formationMark(plan.nextFormation,slot,stations);
  const changeStart=Math.min(15,totalBeats-14),changeEnd=Math.min(20,totalBeats-9);
  const formationMix=smooth((beat-changeStart)/(changeEnd-changeStart));
  const mark={x:mix(a.x,b.x,formationMix),y:mix(a.y,b.y,formationMix)};
  const exitBeat=totalBeats-6,finale=totalBeats-8;
  if(beat<8){
    const t=clamp(beat/8),arrival=1-(1-t)**1.42;
    const first=scoreFloorMark(plan,actor,8);
    return {x:mix(wing.x,first.x,arrival),y:mix(wing.y,first.y,arrival)};
  }
  if(beat>=exitBeat){
    const travel=clamp((beat-exitBeat)/6)**1.22;
    return {x:mix(mark.x,wing.x,travel),y:mix(mark.y,wing.y,travel)};
  }
  if(beat>=finale)return mark;
  const phrase=Math.floor((beat-8)/8),answer=(slot+phrase)%2;
  const count=(beat-8)%8;
  const shifted=routineId==='corner-answer'&&answer?(count+4)%8:count;
  const [dx,dy]=floors[routineId][Math.floor(shifted)];
  const mirror=routineId==='corner-answer'&&answer||routineId==='compass-turn'&&slot<stations.length/2;
  const flank=routineId==='prism-relay'&&slot<stations.length/2;
  const grooveX=mark.x+dx*(mirror||flank?-1:1);
  // Keep both narrow windows clear as the gesture transfers weight.
  const x=stations[slot]===475?clamp(grooveX,464,485):stations[slot]===987?clamp(grooveX,981,1000):grooveX;
  return {x,y:mark.y+dy*(routineId==='prism-relay'&&slot%2?-1:1)};
}
function floorMark(plan,actor,beat){
  const mark=scoreFloorMark(plan,actor,beat);
  // At the native 1536 x 1000 review viewport, the 865-unit scene is
  // letterboxed by 67.5 px. Project stance, swing and tire contacts before
  // compiling the path so the opaque desk lip can hide only their lower edge.
  return {x:mark.x,y:performanceRearLip(mark.x)-1.1+(mark.y-505)*.05};
}
function gestureKeys(plan,actor){
  const keys=[];
  const add=(beat,name,flip=false)=>keys.push({beat,pose:flip?mirrored(poses[name]):poses[name]});
  for(let i=0;i<8;i++)add(i,i%2?'highSwing':'lowSwing');
  const end=plan.totalBeats-8;
  for(let start=8;start<end;start+=8){
    const phrase=(start-8)/8;
    for(const [count,name] of gestures[plan.routineId]){
      let at=count,label=name,flip=false;
      if(plan.routineId==='corner-answer'&&(actor.slot+phrase)%2){at=(count+4)%8;flip=true;}
      if(plan.routineId==='prism-relay'){
        if(count===0)at=actor.slot*.5;
        if(count===3&&actor.slot%2)label='tall';
      }
      if(plan.routineId==='compass-turn'&&actor.slot<plan.count/2)flip=true;
      add(start+at,label,flip);
    }
  }
  add(end,finales[plan.routineId]);add(end+2,'neutral');
  for(let i=end+3;i<=plan.totalBeats;i++)add(i,i%2?'highSwing':'lowSwing');
  const story=storyGestureKeys(plan,actor);
  if(story){
    for(let i=keys.length-1;i>=0;i--)if(keys[i].beat>=story.from&&keys[i].beat<story.to)keys.splice(i,1);
    for(const [beat,name,flip] of story.keys)add(beat,name,flip);
  }
  return keys.sort((a,b)=>a.beat-b.beat);
}

function compilePath(plan,actor){
  const keys=[],add=(beat,mark)=>keys.push({beat,...mark});
  const finale=plan.totalBeats-8,exit=finale+2;
  // Oversized wing-to-wing entrances need additional shuffle steps so a
  // walking chassis never stretches a leg across half the room.
  for(const [start,end] of [[0,8],[8,finale],[finale,exit],[exit,plan.totalBeats]]){
    if(start===8||start===finale){
      for(let j=start;j<end;j++)add(j,floorMark(plan,actor,j));
    }else{
      const distance=Math.abs(floorMark(plan,actor,start).x-floorMark(plan,actor,end).x);
      const stepsPerBeat=Math.max(2,Math.ceil(distance/((end-start)*17)));
      const n=stepsPerBeat*(end-start);
      for(let j=0;j<n;j++){
        const beat=start+(end-start)*j/n;
        add(beat,floorMark(plan,actor,beat));
      }
    }
  }
  add(plan.totalBeats,floorMark(plan,actor,plan.totalBeats));
  let travel=0,yaw=0,previousHeading=null;
  const makeAnchor=(key,i)=>({x:key.x+(i?1:-1)*actor.span*actor.scale,y:key.y});
  let anchors=[makeAnchor(keys[0],0),makeAnchor(keys[0],1)];
  const activeFootAt=(k)=>k%2;
  for(let k=0;k<keys.length-1;k++){
    const p=keys[k],next=keys[k+1],after=keys[k+2]??next;
    const dx=next.x-p.x,dy=next.y-p.y,length=Math.hypot(dx,dy);
    // Physical signed wheel arcs. The differential term steers the chassis
    // toward the next screen-space diagonal without inventing a footfall.
    const heading=length>.05?Math.atan2(dy,Math.max(.01,Math.abs(dx))):previousHeading??0;
    const steer=previousHeading===null?0:(heading-previousHeading)*7;
    const delta=length*Math.sign(Math.abs(dx)>.15?dx:dy);
    p.wheelFrom=travel;p.wheelTo=travel+delta;p.yawFrom=yaw;p.yawTo=yaw+steer;
    travel+=delta;yaw+=steer;if(length>.05)previousHeading=heading;
    p.swing=activeFootAt(k);p.anchors=anchors;
    // The support shoe stays on one scene-space point until its next swing.
    const target={x:length>.05?(next.x+after.x)/2:next.x,y:length>.05?(next.y+after.y)/2:next.y};
    const a=makeAnchor(target,p.swing);
    p.target=a;anchors=anchors.slice();anchors[p.swing]=a;
  }
  return keys;
}
function indexAt(keys,beat){
  let lo=0,hi=keys.length-1;
  while(lo<hi){const mid=Math.ceil((lo+hi)/2);if(keys[mid].beat<=beat)lo=mid;else hi=mid-1;}
  return Math.min(lo,keys.length-2);
}
export function makePerformanceScore(genre,options={},random=seeded(1),bpm=120){
  const routines=PERFORMANCE_ROUTINES[genre];
  if(!routines)return null;
  const variation=options.variation??'plain',effects=options.effects??'none';
  const entryStyle=options.entryStyle??'together',exitStyle=options.exitStyle??'together';
  if(!PERFORMANCE_VARIATIONS.includes(variation)||!PERFORMANCE_STYLES.includes(entryStyle)||
      !PERFORMANCE_STYLES.includes(exitStyle)||!PERFORMANCE_EFFECTS[genre].includes(effects))return null;
  const routineId=options.routineId??choose(routines,random);
  const count=variation==='solo'?1:options.count??choose([2,3,4],random);
  const formation=options.formation??choose(PERFORMANCE_FORMATIONS,random),entrance=options.entrance??choose(PERFORMANCE_ENTRANCES,random);
  if(!routines.includes(routineId)||!(variation==='solo'||[2,3,4].includes(count))||!PERFORMANCE_FORMATIONS.includes(formation)||!PERFORMANCE_ENTRANCES.includes(entrance))return null;
  const nextFormation=choose(PERFORMANCE_FORMATIONS.filter(v=>v!==formation),random);
  // Atlas's diagonal linkages and Aureus's wide sleeves hide the middle
  // of the rear aisle. The outer alcoves keep the entire cast readable.
  const broadWorker=options.character==='atlas'||options.character==='aureus';
  const lanes=broadWorker?[94,475,987,1412]:[475,600,925,997];
  const stations=count===1?[choose([1400,1430],random)]:count===4?lanes:count===2?(broadWorker?[475,987]:[475,972]):
    random()<.5?(broadWorker?lanes.slice(0,3):[475,600,972]):(broadWorker?lanes.slice(1):[475,925,997]);
  // Pair Bell with a right-wing colleague in the open aisle beyond the dispatch pipe.
  if(isBell(variation))stations[stations.length-1]=1380;
  // Three middle eights at normal pop tempos. Faster or slower tracks
  // receive whole extra/fewer phrases, preserving the shared finale.
  const plan={genre,routineId,count,formation,nextFormation,entrance,stations,totalBeats:beatsForScore(bpm),
    variation,effects,entryStyle,exitStyle,room:options.room??null,policy:options.policy??null};
  const cast=count===1?[choose(actorCast,random)]:casting(count,random);
  plan.actors=cast.map((design,slot)=>{
    const fromLeft=entrance==='left'||entrance==='split'&&slot<Math.ceil(count/2);
    const wing={x:fromLeft?-80-(count-1-slot)*82:1616+slot*82,y:512+(slot%2)*9};
    return {...design,slot,wing,scale:.70*BACKGROUND_COLLEAGUE_SCALE,role:count===1?'solo':routineId==='corner-answer'?(slot%2?'answer':'call'):routineId==='prism-relay'?'ripple-'+(slot+1):'ensemble'};
  });
  configureStory(plan,random);
  for(const actor of plan.actors){
    actor.path=compilePath(plan,actor);
    actor.gestures=gestureKeys(plan,actor);
  }
  return plan;
}
function blendGesture(actor,beat,genre){
  const keys=actor.gestures,i=indexAt(keys,beat),a=keys[i],b=keys[i+1];
  // Boy-band sweeps fill most of the count. K-pop accents finish sharply
  // and leave a longer still silhouette between the half-count cuts.
  const width=Math.min(b.beat-a.beat,genre==='k-pop'?.35:.8);
  const t=smooth((beat-b.beat+width)/width);
  function blendHand(p,q,sign){
    if(t===0)return p;
    if(t===1)return q;
    // Swing the wrist around its shoulder. Straight interpolation through
    // the bearing collapses reach and flips a two-link elbow on a fast cut.
    const ax=p.x-sign*3,ay=p.y-1,bx=q.x-sign*3,by=q.y-1;
    const angle=Math.atan2(ay,ax),delta=Math.atan2(ax*by-ay*bx,ax*bx+ay*by);
    const r=mix(Math.hypot(ax,ay),Math.hypot(bx,by),t),theta=angle+t*delta;
    return {x:sign*3+r*Math.cos(theta),y:1+r*Math.sin(theta),mode:t<.5?p.mode:q.mode};
  }
  const p=a.pose,q=b.pose;
  return {left:blendHand(p.left,q.left,-1),right:blendHand(p.right,q.right,1),lean:mix(p.lean,q.lean,t),
    headTilt:mix(p.headTilt,q.headTilt,t),leftLift:mix(p.leftLift,q.leftLift,t),rightLift:mix(p.rightLift,q.rightLift,t)};
}
function sampleActor(plan,actor,beat,phase){
  const travelBeat=routeBeat(plan,actor,beat);
  const {path,scale}=actor,i=indexAt(path,travelBeat),from=path[i],to=path[i+1];
  const t=clamp((travelBeat-from.beat)/(to.beat-from.beat));
  const movingWing=travelBeat<8||phase==='exit';
  // Travel maintains momentum across shuffle steps. Weight shifts inside
  // the phrase ease from foot to foot and settle exactly on each mark.
  const progress=movingWing?t:smooth(t),x=mix(from.x,to.x,progress),y=mix(from.y,to.y,progress);
  // A late actor walks to its own mark as the rest of the company keeps time.
  const armBeat=plan.variation==='late-arrival'&&actor.slot===plan.leadSlot&&beat<12?travelBeat:beat;
  const frame=blendGesture(actor,armBeat,plan.genre);
  const finish=plan.totalBeats-8,still=beat>=finish&&beat<finish+2;
  const stride=clamp(Math.hypot(to.x-from.x,to.y-from.y)/9);
  const liftEnvelope=Math.sin(Math.PI*t)**2;
  const leftDistance=mix(from.wheelFrom,from.wheelTo,progress)/scale;
  const steer=mix(from.yawFrom,from.yawTo,progress)/scale;
  const wheels=actor.walking?null:[leftDistance-steer,leftDistance+steer];
  const feet=actor.walking?from.anchors.map((foot,side)=>{
    const moving=side===from.swing,goal=moving?from.target:foot;
    const distance=Math.hypot(goal.x-foot.x,goal.y-foot.y);
    const lift=moving?liftEnvelope*Math.min(1,distance/6)*(movingWing?8:7):0;
    const fx=mix(foot.x,goal.x,smooth(t)),fy=mix(foot.y,goal.y,smooth(t));
    return {x:(fx-x)/scale,y:(fy-y)/scale-lift,angle:moving?4*Math.sin(2*Math.PI*t)*Math.min(1,distance/6):0,
      planted:!moving||lift<.00001,worldX:fx,worldY:fy-lift*scale,floorY:fy};
  }):null;
  return {...frame,x,y,scale,opacity:1,feet,wheels,slot:actor.slot,design:actor.design,service:actor.service,
    role:actor.role,walking:actor.walking,gaze:storyGaze(plan,actor,beat),bob:still?0:(actor.walking?-1.7:.7)*liftEnvelope*stride};
}
export function samplePerformanceScore(plan,scoreBeat){
  const beat=clamp(scoreBeat,0,plan.totalBeats),end=plan.totalBeats;
  const phase=scoreBeat<0?'waiting':beat<8?'entrance':beat<Math.min(15,end-14)?'phrase':beat<Math.min(20,end-9)?'transition':
    beat<end-8?'phrase':beat<end-6?'finale':'exit';
  const count=Math.floor(beat),pulse=scoreBeat<0?0:Math.exp(-6*(beat-count));
  const envelope=smooth((beat-2)/3)*smooth((end-beat)/3);
  const accent=pulse*envelope;
  const state={active:true,genre:plan.genre,routineId:plan.routineId,count:plan.count,entrance:plan.entrance,
    variation:plan.variation,entryStyle:plan.entryStyle,exitStyle:plan.exitStyle,room:plan.room,policy:plan.policy,
    event:storyEvent(plan,scoreBeat),bell:sampleStoryBell(plan,beat),workerCue:sampleWorkerCue(plan,beat),
    formation:plan.formation,nextFormation:plan.nextFormation,displayFormation:beat<(Math.min(15,end-14)+Math.min(20,end-9))/2?plan.formation:plan.nextFormation,
    scoreBeat,phase,totalBeats:end,actors:plan.actors.map(actor=>sampleActor(plan,actor,beat,phase)),
    groove:{left:count%2?0:accent,right:count%2?accent:0,accent}};
  state.effects=samplePerformanceEffects(plan.effects,state);
  return state;
}

function validPlayback(p){
  return !!p&&p.playing===true&&typeof p.trackId==='string'&&p.trackId.length>0&&p.deckId!=null&&
    Object.hasOwn(PERFORMANCE_ROUTINES,p.genre)&&Number.isFinite(p.position)&&Number.isFinite(p.beat)&&
    Number.isFinite(p.bpm)&&p.bpm>=48&&p.bpm<=240&&Number.isFinite(p.confidence)&&p.confidence>=.72;
}
function mountStage(parent,plan){
  const node=parent.ownerDocument.createElementNS('http://www.w3.org/2000/svg','g');
  node.setAttribute('data-music-performance',plan.routineId);
  node.setAttribute('data-genre',plan.genre);
  node.setAttribute('data-variation',plan.variation);
  node.setAttribute('data-entry-style',plan.entryStyle);
  node.setAttribute('data-exit-style',plan.exitStyle);
  node.setAttribute('data-entrance',plan.entrance);
  node.setAttribute('pointer-events','none');
  node.setAttribute('aria-hidden','true');
  // The fixed copier sits closer to the desk than this entire dance lane.
  // Its top and front must occlude passing shoes in the composed SVG.
  const fixtures=parent.querySelector?.('[data-life-layer="fixtures"]');
  if(fixtures?.parentNode===parent)parent.insertBefore(node,fixtures);
  else parent.append(node);
  const effects=mountPerformanceEffects(node,plan.effects);
  const bell=isBell(plan.variation)?mountBoss(node):null;
  bell?.node.setAttribute('data-dance-bell',plan.variation);
  const cast=plan.actors.map(actor=>{
    const rig=mountColleague(node,actor.design,{service:actor.service});
    rig.g.setAttribute('data-dance-slot',String(actor.slot));
    rig.g.setAttribute('data-dance-role',actor.role);
    if(plan.variation!=='plain'){
      const look=node.ownerDocument.createElementNS('http://www.w3.org/2000/svg','g');
      look.setAttribute('data-dance-look',actor.design);
      rig.head.parentNode.insertBefore(look,rig.head);look.append(rig.head);rig.look=look;
    }
    return rig;
  });
  let previousOrder='',previousPhase='',previousFormation='',previousEvent='';
  return {remove:()=>node.remove(),render(state){
    if(previousPhase!==state.phase){previousPhase=state.phase;node.setAttribute('data-phase',state.phase);}
    if(previousFormation!==state.displayFormation){previousFormation=state.displayFormation;node.setAttribute('data-formation',previousFormation);}
    if(state.event&&state.event.phase!==previousEvent){
      previousEvent=state.event.phase;node.setAttribute('data-event-phase',previousEvent);
    }
    if(bell){
      bell.node.setAttribute('display',state.bell.visible?'inline':'none');
      if(state.bell.visible)bell.set({...state.bell,scale:state.bell.scale*BACKGROUND_COLLEAGUE_SCALE});
    }
    effects?.render(state.effects);
    const order=state.actors.slice().sort((a,b)=>a.y-b.y||a.slot-b.slot);
    const orderKey=order.map(actor=>actor.slot).join('');
    if(orderKey!==previousOrder){
      for(const actor of order)node.append(cast[actor.slot].g);
      if(effects)node.append(effects.front);
      previousOrder=orderKey;
    }
    for(const actor of state.actors){
      const rig=cast[actor.slot];
      rig.g.setAttribute('transform','translate('+round(actor.x)+' '+round(actor.y)+') scale('+actor.scale+')');
      rig.g.setAttribute('opacity',String(round(actor.opacity)));
      rig.dance(actor);
      if(rig.look){
        // Slight horizontal head turn about the neck locates the gaze target.
        const g=actor.gaze;
        rig.look.setAttribute('transform','matrix('+round(1-.085*Math.abs(g))+' 0 '+round(-.065*g)+' 1 '+round(-4*g)+' 0)');
      }
    }
  }};
}
const beatsForScore=bpm=>16+8*clamp(Math.round((bpm*21/60-16)/8),1,8);

const empty=reason=>({active:false,phase:'idle',reason,routineId:null,genre:null,count:0,formation:null,entrance:null,
  beat:null,scoreBeat:null,totalBeats:0,actors:[],variation:null,entryStyle:null,exitStyle:null,
  event:null,workerCue:null,bell:null,effects:null,policy:null,groove:{left:0,right:0,accent:0}});

// This owner has no timer or sound source. Ordinary admission needs repeated
// samples of one audible, phase-qualified deck. Studio supplies its explicitly
// synthetic deck through start() and then samples the same score and renderer.
export function createMusicPerformance({parent=null,seed=Math.floor(Math.random()*4294967295)}={}){
  const random=seeded(performanceSeed(seed)),seen=new Set(),policy=createVariationPolicy();
  let task=null,state=empty('initial'),stage=null,candidate=null,nextAt=-Infinity,lastRoutine=null;
  function cancel(reason='cancelled'){
    stage?.remove();stage=null;task=null;candidate=null;
    if(state.active||state.reason!==reason)state=empty(reason);
    return state;
  }
  function start(playback,options={}){
    if(!validPlayback(playback))return false;
    const synthetic=options.synthetic===true;
    const local=synthetic&&options.seed!==undefined?seeded(performanceSeed(options.seed)):random;
    const remaining=synthetic&&options.seed!==undefined?PERFORMANCE_ROUTINES[playback.genre]:
      PERFORMANCE_ROUTINES[playback.genre].filter(id=>id!==lastRoutine);
    const elapsed=options.elapsedNow??options.now??0;
    const decision=synthetic?null:policy.select({genre:playback.genre,bpm:playback.bpm,now:elapsed},local);
    const args={...options,...decision,routineId:options.routineId??choose(remaining,local)};
    const plan=makePerformanceScore(playback.genre,args,local,playback.bpm);
    if(!plan)return false;
    cancel('replaced');
    task={deckId:playback.deckId,trackId:playback.trackId,genre:playback.genre,scope:options.scope,plan,
      firstBeat:Math.ceil(playback.beat-1e-7),lastBeat:playback.beat,lastPosition:playback.position,
      lastNow:options.now,synthetic:options.synthetic===true};
    lastRoutine=plan.routineId;
    if(!task.synthetic){
      policy.record(decision,elapsed);
      seen.add(playback.deckId);if(seen.size>96)seen.delete(seen.values().next().value);
    }
    if(parent)stage=mountStage(parent,plan);
    draw(playback);
    return true;
  }
  function draw(playback){
    state={...samplePerformanceScore(task.plan,playback.beat-task.firstBeat),beat:playback.beat,
      trackId:playback.trackId,deckId:playback.deckId,synthetic:task.synthetic,reason:null};
    stage?.render(state);
  }
  function step(playback,context={}){
    const {eligible=false,scope,reason,automatic=true}=context;
    const now=Number.isFinite(context.now)?context.now:undefined;
    if(!eligible)return cancel(reason??'ineligible');
    if(!validPlayback(playback))return cancel(reason??'playback');
    if(task){
      if(task.deckId!==playback.deckId||task.trackId!==playback.trackId||task.genre!==playback.genre)return cancel('deck-change');
      if(task.scope!==undefined&&scope!==task.scope)return cancel('scope-change');
      task.scope=scope;
      const delta=playback.position-task.lastPosition,beatDelta=playback.beat-task.lastBeat;
      const expected=now!==undefined&&Number.isFinite(task.lastNow)?(now-task.lastNow)/1000:null;
      if(delta<-.025||beatDelta<-.12||Math.abs(beatDelta-delta*playback.bpm/60)>1.25||
          expected!==null&&(expected<0||Math.abs(delta-expected)>Math.max(.9,expected*.3))){
        return cancel('playback-jump');
      }
      task.lastPosition=playback.position;task.lastBeat=playback.beat;task.lastNow=now;
      if(playback.beat-task.firstBeat>=task.plan.totalBeats)return cancel('finished');
      draw(playback);return state;
    }
    if(!automatic||now===undefined||seen.has(playback.deckId)||now<nextAt)return state;
    // Avoid spending this track's one appearance on a short intro sample.
    // The beat-qualified segment must cover the next beat and whole score.
    const bounded=Number.isFinite(playback.beatsRemaining);
    const margin=bounded?playback.beatsRemaining-beatsForScore(playback.bpm):Infinity;
    const phaseWait=Math.ceil(playback.beat-1e-7)-playback.beat;
    if(margin<phaseWait+.3){candidate=null;return state;}
    if(!candidate||candidate.deckId!==playback.deckId||candidate.scope!==scope){
      const base=6500+random()*7500;
      const remainingMs=Math.max(0,margin-1.3)*60000/playback.bpm;
      candidate={deckId:playback.deckId,scope,at:now+Math.min(base,remainingMs*.53)};
    }else if(now>=candidate.at){
      if(start(playback,{scope,now,elapsedNow:context.elapsedNow,character:context.character,room:context.room}))nextAt=now+90000+random()*60000;
    }
    return state;
  }
  return {start,step,cancel,snapshot:()=>state};
}
