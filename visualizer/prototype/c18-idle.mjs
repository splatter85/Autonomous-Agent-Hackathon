import {idlePose} from './personality.js';
import {pixelContact, solveContact, propAtGrip} from './motion.js';

const cast = ['pixel', 'nexus', 'atlas', 'aureus'];
const rhythm = {
  pixel:  {cycle:112, wake:85, fidget:1},
  nexus:  {cycle:130, wake:100, fidget:.62},
  atlas:  {cycle:108, wake:85, fidget:.82},
  aureus: {cycle:146, wake:109, fidget:.3}
};
const clamp = x => Math.max(0, Math.min(1, x));
const ease = x => { const t=clamp(x); return t*t*(3-2*t); };
const windowWeight = (t,start,hold,end) => ease((t-start)/hold)*ease((end-t)/hold);
const joints = ['rightShoulder','rightElbow','rightWrist','lean','recline','shiftX'];
const penPinch = {x:-26,y:0};
const idlePenStart = 32;
const taps = Array.from({length:15},(_,index)=>2.62+index*.13);
const scenePoint = (x,y) => ({x,y});
// The viewer-right elbow stays low while the forearm folds upward. The
// tabletop and the lower corner of the visor define the two contact points.
const pixelCheekRest = {rightShoulder:-12,rightElbow:155,rightWrist:-9,lean:8,recline:4,shiftX:32};
const sonnyHandRest = {x:910,y:588,angle:-17};
const atlasForearmRest = {x:820,y:590,angle:-20};

export function idleEvidence({observation,feedCurrent=false,demoState}={}) {
  if (observation) {
    const {quality,workload} = observation;
    return feedCurrent === true && quality?.activity === 'current' &&
      observation.phase === 'idle' && observation.activeItem === null &&
      workload?.pendingQuality === 'current' && workload.pending === 0;
  }
  return demoState?.phase === 'idle' && demoState.activeItem === null &&
    demoState.queued?.length === 0 && demoState.history?.some(event=>event.type==='idle') === true;
}

// A desk whose Run is simply off ("Stopped", not an owner stop) has nothing in
// flight. Quiet colleague life may continue there; it never invents work, jobs
// or state, and an owner STOP ("stopped.owner") still keeps the room still.
export function restingEvidence({observation,feedCurrent=false}={}) {
  if (!observation) return false;
  const {quality,workload} = observation;
  return feedCurrent === true && quality?.activity === 'current' &&
    observation.phase === 'stopped' && observation.activeItem === null &&
    workload?.pendingQuality === 'current' && workload.pending === 0;
}
export const ambientEvidence = args => idleEvidence(args) || restingEvidence(args);

// A producer can publish STOP and the next signed Start together, ending
// idle. Existing decoration still belongs to the interrupted presentation.
export function hardAmbientBoundary({status, observation, paperCuts=[]}={}){
  const ownerStopped=view=>view?.quality?.activity==='current'&&view.phase==='stopped.owner';
  return status!=='current'||ownerStopped(observation)||paperCuts.some(ownerStopped);
}

export function applyHardAmbientBoundary(context,cancel){
  const hard=hardAmbientBoundary(context);
  if(hard)cancel();
  return hard;
}

// A current but occupied desk may retain a witnessed completion until a quiet
// window. An imported, stale, or explicitly owner-stopped desk cannot do so.
export const lifeEvidence = ({observation,feedCurrent=false,freshIdle=false,busy=false,stopped=false}={})=>({
  fresh: !observation || (feedCurrent === true && observation.quality?.activity === 'current'),
  busy: busy || (!!observation && !freshIdle),
  stopped: stopped || observation?.phase === 'stopped.owner'
});

// This multiplier only changes presentation intervals during actual work.
export function workPace({observation,feedCurrent=false,demoState}={}) {
  let pending;
  if (observation) {
    const {quality,workload} = observation;
    if (!feedCurrent || quality?.activity!=='current' || observation.phase!=='working' ||
        !observation.activeItem || workload?.pendingQuality!=='current') return 1;
    pending=workload.pending;
  } else if (demoState?.phase==='working' && demoState.activeItem) {
    pending=demoState.queued?.length;
  }
  if (!Number.isSafeInteger(pending) || pending<2) return 1;
  return 1+.55*clamp((pending-1)/3);
}

export function createCastRotation({random=Math.random}={}) {
  let remaining=[];
  return {next(current) {
    remaining=remaining.filter(id=>id!==current);
    if (!remaining.length) {
      remaining=cast.filter(id=>id!==current);
      for(let i=remaining.length-1;i>0;i--) {
        const j=Math.floor(clamp(random())*(i+1))%(i+1);
        [remaining[i],remaining[j]]=[remaining[j],remaining[i]];
      }
    }
    return remaining.pop();
  }};
}

function mixPose(a,b,fraction) {
  const pose={};
  for (const key of joints) {
    const from=a[key]??0;
    pose[key]=from+((b[key]??0)-from)*fraction;
  }
  return pose;
}

function sonnyHandPath(resolve,base) {
  // Sonny's desk is too far below his jaw for a planted elbow to support
  // his cheek. Let him settle the palm on the desktop and tip his head.
  const from=pixelContact(base,'right'),to=sonnyHandRest;
  function at(progress) {
    return {x:from.x+(to.x-from.x)*progress,y:from.y+(to.y-from.y)*progress,
      angle:from.angle+(to.angle-from.angle)*progress};
  }
  const reachable=Array.from({length:19},(_,i)=>resolve('right',at(i/18))?.error)
    .every(error=>Number.isFinite(error)&&error<=2);
  return reachable?at:null;
}

function pinchAtNib(nib,rotation,angle=12) {
  const a=rotation*Math.PI/180;
  return {x:nib.x+penPinch.x*Math.cos(a), y:nib.y+penPinch.x*Math.sin(a), angle};
}

function makePenPlan(base,restingPen) {
  const neutral={...base,recline:0,lean:0,shiftX:0};
  const parked=solveContact('right',pinchAtNib(restingPen,restingPen.rotation),neutral);
  // Keep the same elbow branch throughout a tap. Registered endpoints and a
  // short dwell let sound follow the first frame that really reaches the desk.
  const tapAngle=140;
  // The local result can remain on the mat. The exposed strip behind the
  // result leaves clearance for the nib between the sheet and the keyboard.
  const surface=scenePoint(restingPen.x-41,restingPen.y-27);
  const down=solveContact('right',pinchAtNib(surface,tapAngle,35),neutral);
  // Keep the pinch in place while the wrist turns the nib away from the desk.
  const up=solveContact('right',{...down.contact,angle:down.contact.angle+30},down.pose);
  const upAngle=tapAngle+up.contact.angle-down.contact.angle;
  if (Math.max(parked.error,up.error,down.error)>2) return null;
  return {parked:parked.pose,up:up.pose,down:down.pose,tapAngle,upAngle,surface};
}

function penFrame(t,base,plan,restingPen) {
  const {parked,up,down,tapAngle,upAngle}=plan;
  let pose, rotation=restingPen.rotation, tap=null;
  const held=t>=1.32 && t<6.5;
  if(t<1.32) pose=mixPose(base,parked,ease(t/1));
  else if(t<2.2) {
    const lift=ease((t-1.32)/.88);
    pose=mixPose(parked,up,lift);
    rotation+=(upAngle-rotation)*lift;
  } else if(t<5.6) {
    pose=mixPose(up,up,0);
    rotation=upAngle;
    for(const [index,at] of taps.entries()) {
      if(t<at-.03 || t>at+.10) continue;
      // A 70 ms contact dwell remains visible even with a 60 ms frame.
      const depth=ease((t-at+.03)/.03)*ease((at+.10-t)/.03);
      pose=mixPose(up,down,depth);
      rotation=upAngle+(tapAngle-upAngle)*depth;
      if(t>=at && t<=at+.07) tap=index;
      break;
    }
  } else if(t<6.5) {
    const lower=ease((t-5.6)/.88);
    pose=mixPose(up,parked,lower);
    rotation=upAngle+(restingPen.rotation-upAngle)*lower;
  } else pose=mixPose(parked,base,ease((t-6.82)/.95));
  pose.rightArmDepth='front';
  pose.rightGrip='pen';
  pose.rightGripAmount=ease((t-1)/.32)*ease((6.82-t)/.32);
  return {pose,rotation,tap,held};
}

function wakeDrawing(scene,kind) {
  const parent=kind==='bird'?scene.officeLayer:scene.deskPropsLayer;
  if(!parent?.ownerDocument) return null;
  function add(host,tag,attrs) {
    const el=parent.ownerDocument.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [key,value] of Object.entries(attrs)) el.setAttribute(key,String(value));
    host.appendChild(el); return el;
  }
  const group=add(parent,'g',{'data-idle-wake':kind,'aria-hidden':'true','pointer-events':'none'});
  if(kind==='bird') {
    const bird=add(group,'g',{fill:'#485b59'});
    add(bird,'path',{d:'M-15 0 Q-4 -5 1 -2 Q6 -9 11 -3 L15 -2 L11 0 Q4 6 -3 4Z'});
    const wing=add(bird,'path',{d:'M3 0 Q-7 -18 -13 -12 Q-8 -2 0 3Z',fill:'#72847c'});
    return {group,draw(t) {
      // A distant bird banks against the window and leaves on the same path.
      const inbound=t<=0, travel=ease(inbound?(t+1.2)/1.2:t/1.35);
      const x=inbound?1015+85*travel:1100-100*travel, y=inbound?187+33*travel:220-56*travel;
      bird.setAttribute('transform','translate('+x+' '+y+') scale('+(inbound?1:-1)+' 1)');
      wing.setAttribute('transform','rotate('+(17*Math.sin(t*24))+')');
      group.setAttribute('opacity',String(.75*ease((t+1.2)/.22)*ease((1.35-t)/.25)));
    }};
  }
  const clock=add(group,'g',{transform:'translate(552 598)'});
  add(clock,'ellipse',{cx:0,cy:3,rx:11,ry:3,fill:'#403a31',opacity:.3});
  add(clock,'circle',{cx:0,cy:-5,r:8,fill:'#d5c6a3',stroke:'#695e4c','stroke-width':2});
  add(clock,'path',{d:'M0 -10 V-5 H4',fill:'none',stroke:'#554d41','stroke-width':1.4});
  const ring=add(clock,'path',{d:'M-11 -12 Q-14 -9 -13 -5 M11 -12 Q14 -9 13 -5',fill:'none',stroke:'#a48142','stroke-width':1.4});
  return {group,draw(t) {
    group.setAttribute('opacity',String(ease((t+1.2)/.3)*ease((1.35-t)/.3)));
    ring.setAttribute('opacity',String(t<0?0:Math.max(0,Math.cos(t*15))*ease((1-t)/.7)));
  }};
}

/** One visual owner for the existing pen. Use after final rig composition for
 * contact placement. cancel() synchronously returns a decorative grip to rest. */
export function createIdlePerformance({scene,restingPen,putPen,onCue=()=>{}}) {
  let start=null,identity=null,serial=0,pass=-1,blocked=new Set(),sent=new Set();
  let penPlan,deskRestPlan,pen=null,ownsPen=false,wake=null,frame=null;
  function returnPen() {
    if(ownsPen) {
      scene.placeProp('pen',scene.deskPropsLayer);
      putPen({visible:true,...restingPen,scale:1});
    }
    pen=null; ownsPen=false;
  }
  function clearWake() {wake?.group.remove(); wake=null;}
  function cancel() {
    returnPen(); clearWake(); start=null; identity=null; frame=null;
    pass=-1; blocked.clear(); sent.clear(); penPlan=deskRestPlan=undefined;
  }
  function emit(cue,tag,position,intensity) {
    if(sent.has(tag)||!frame) return;
    sent.add(tag);
    onCue({id:'idle-'+serial+'-'+pass+'-'+tag,cue,robotId:frame.character,at:frame.time,
      position,intensity,decorative:true});
  }
  function sample({time,character,scope,eligible,quiet,basePose={},neck,resolveContact}={}) {
    if(eligible!==true || !rhythm[character] || !Number.isFinite(time)) {cancel();return null;}
    const key=JSON.stringify([character,scope]);
    if(identity!==key || time<start) {cancel();identity=key;start=time;serial++;}
    const profile=rhythm[character],elapsed=(time-start)/1000;
    const cycle=Math.floor(elapsed/profile.cycle),t=elapsed%profile.cycle;
    if(cycle!==pass) {
      pass=cycle; blocked.clear(); sent.clear(); deskRestPlan=penPlan=undefined;
    }
    frame={character,time};
    const resting=t>=8 && t<=17, playing=t>=idlePenStart && t<idlePenStart+7.8;
    const wakeTime=t-profile.wake, waking=wakeTime>=-1.2 && wakeTime<1.35;
    if(quiet!==true) {
      if(resting) blocked.add('rest');
      if(playing) blocked.add('pen');
      if(waking || (wakeTime>=-20 && wakeTime<0)) blocked.add('wake');
      returnPen(); clearWake(); return null;
    }
    const original=idlePose({character,elapsedSeconds:elapsed,eligible:true,reducedMotion:false,
      plantedHead:character==='pixel'&&resting&&!blocked.has('rest')});
    if(!original) {returnPen();clearWake();return null;}
    const result={label:original.label,pose:{...original.pose}};
    const pose=result.pose;
    // A small shoulder roll eases toward the reclined backrest. Keep Atlas's
    // fixed shell seated and let its forearms and optic carry the movement.
    const settle=windowWeight(t,19,2.6,29)*profile.fidget;
    const weight=windowWeight(t,4,1.1,7.5)*profile.fidget;
    pose.leftShoulder=(basePose.leftShoulder??0)+settle*4.2;
    pose.leftElbow=(basePose.leftElbow??0)-settle*6.6;
    pose.leftWrist=(basePose.leftWrist??0)+weight*Math.sin((t-4)*3.3)*4;
    if(character==='aureus') pose.gazeX=.13*Math.sin(t*.42)*windowWeight(t,4,1.5,18);
    if(resting && !blocked.has('rest')) {
      const arm=windowWeight(t,8,1.55,17);
      const head=windowWeight(t,8.7,1.4,16.3);
      const openHand={rightArmDepth:'front',rightGrip:'open'};
      if(character==='pixel') {
        Object.assign(pose,mixPose(basePose,pixelCheekRest,arm),openHand,{tilt:12*head,restHeadTilt:6*head,restHeadDrop:12*head,restDeskWeight:ease((arm-.93)/.07)});
        result.label='Chin in hand';
      } else if(character==='nexus' && resolveContact) {
        if(deskRestPlan===undefined) deskRestPlan=sonnyHandPath(resolveContact,basePose);
        if(deskRestPlan) {
          Object.assign(pose,openHand,{rightContact:deskRestPlan(arm),lean:3*head,tilt:8*head,gazeY:.38*head});
          result.label='Resting a hand on the desk';
        }
      } else if(character==='atlas') {
        // Atlas has a fixed shell and optic. Rest the forearm on the tabletop.
        if(deskRestPlan===undefined) {
          const solved=solveContact('right',atlasForearmRest,basePose);
          deskRestPlan=solved.error<=2?solved.pose:null;
        }
        if(deskRestPlan) {
          Object.assign(pose,mixPose(basePose,deskRestPlan,arm),openHand);
          result.label='Resting a forearm on the desk';
        }
      }
    }
    if(playing && !blocked.has('pen')) {
      if(penPlan===undefined) penPlan=makePenPlan(basePose,restingPen);
      if(penPlan) {
        const state=penFrame(t-idlePenStart,basePose,penPlan,restingPen);
        if(state.held) {ownsPen=true;pen=state;} else returnPen();
        Object.assign(pose,state.pose,{gazeX:.29,gazeY:.42});
        result.label=state.held?'Tapping the pen':t-idlePenStart>6.5?'Returning the pen':'Reaching for the pen';
      }
    } else returnPen();
    // A quiet vocalization on selected reclines shares the same admission and
    // audio budget as the hand work. Each source episode can emit it only once.
    const humTime={pixel:22,nexus:29,atlas:26,aureus:25}[character];
    if ((pass+cast.indexOf(character))%3===0 && t>=humTime && t<humTime+.25) {
      emit(character==='aureus'?'thought':'hum','recline',neck??scenePoint(768,425),.38);
    }
    const kind=['spontaneous','alarm','bird'][(pass+cast.indexOf(character))%3];
    if(waking && kind!=='spontaneous' && !blocked.has('wake')) {
      wake??=wakeDrawing(scene,kind);
      wake?.draw(wakeTime);
      if(wakeTime>=0) {
        const position=kind==='bird'?scenePoint(1100,220):scenePoint(552,593);
        emit('wake-'+kind,'wake',position,.45);
        pose.gazeX=(kind==='bird'?.48:-.48)*windowWeight(wakeTime,-.1,.23,1.35);
      }
    } else clearWake();
    if(wakeTime>=0 && wakeTime<.85 && kind==='spontaneous' && !blocked.has('wake'))
      emit('wake-soft','wake',neck??scenePoint(768,425),.38);
    return result;
  }
  function updateContact(grip,gripLayer) {
    if(!ownsPen || !pen || !grip || !gripLayer) return;
    const at=propAtGrip(grip,{point:penPinch,rotation:pen.rotation});
    scene.placeProp('pen',gripLayer); putPen({visible:true,...at});
    if(pen.tap!==null && Math.hypot(at.x-penPlan.surface.x,at.y-penPlan.surface.y)<=2)
      emit('pen-tap','tap-'+pen.tap,scenePoint(at.x,at.y),.48);
  }
  return {sample,updateContact,cancel,get ownsPen(){return ownsPen;}};
}
