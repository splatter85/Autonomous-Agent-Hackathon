import {createAwareness} from './awareness.js';
import {SCENE_ANCHORS} from './scene.js';

// Rehearsal edit points in seconds on the existing C18 performance. Distinct
// passes select spontaneous, alarm and bird wakes in the canonical sampler.
const cuts = {
  pixel:  {cycle:112, castIndex:0, relax:19, doze:74, wake:85},
  nexus:  {cycle:130, castIndex:1, relax:26, doze:88, wake:100},
  atlas:  {cycle:108, castIndex:2, relax:23, doze:67, wake:85},
  aureus: {cycle:146, castIndex:3, relax:22, doze:99, wake:109}
};
const wakeKinds = ['spontaneous','alarm','bird'];
const names = {patient:'Patient sitting', fidget:'Idle fidget', chin:'Hand-supported rest', relax:'Relaxing',
  pen:'Idle pen taps', doze:'Falling asleep', sleep:'Sleeping', wake:'Waking', intake:'Intake glance',
  director:'Director glance', consultation:'Director consultation', continuity:'Continuity glance',
  'look-up':'Look up from work', thinking:'Thinking glance'};
const targets = {intake:SCENE_ANCHORS.intake,director:SCENE_ANCHORS.director,
  consultation:SCENE_ANCHORS.director,continuity:SCENE_ANCHORS.continuity};

function idleCut(character,kind,wake) {
  const timing=cuts[character];
  if (!timing) throw new RangeError('Unknown rehearsal worker.');
  switch (kind) {
    case 'patient': return [2,4];
    case 'fidget': return [4,7.6];
    case 'chin':
      if (character==='aureus') throw new RangeError('C-3PO has no hand-supported idle rest. Choose Pixel, Sonny or Atlas.');
      return [8,17.1];
    case 'relax': return [timing.relax,Math.min(timing.relax+8,32)];
    case 'pen': return [32,39.85];
    case 'doze': return [timing.doze,timing.doze+3.05];
    case 'sleep': return [timing.doze+3.1,Math.min(timing.doze+7.1,timing.wake-.1)];
    case 'wake': {
      const index=wakeKinds.indexOf(wake);
      if (index<0) throw new RangeError('Choose a spontaneous, alarm or bird wake.');
      const pass=(index-timing.castIndex+6)%3;
      const at=pass*timing.cycle+timing.wake;
      return [at-1.2,at+2.4];
    }
    default: throw new RangeError('Unknown idle rehearsal.');
  }
}

// Each seed puts the requested natural behavior first. Pre-roll only the
// private awareness sampler, without drawing frames, emitting cues, or moving
// the application clock. The regular sampler owns all poses and variations.
const thinkingSeed = {pixel:1,nexus:5,atlas:3,aureus:2};
function awarenessRun(kind,context) {
  const {character,pose,eyeFrame}=context;
  if (!Object.hasOwn(cuts,character)) throw new RangeError('Unknown rehearsal worker.');
  if (kind==='pen-adjust') throw new RangeError('Pen adjustment needs a work cycle with a held pen.');
  const natural=kind==='look-up'||kind==='thinking';
  if (!natural && !Object.hasOwn(targets,kind)) throw new RangeError('Unknown attention rehearsal.');
  const sampler=createAwareness({character,seed:kind==='thinking'?thinkingSeed[character]:0});
  const base=natural?{...pose,view:'working'}:pose;
  const settings={base,eyeFrame,working:natural,cosmetic:true};
  let first;
  if (natural) {
    for (let elapsed=0; elapsed<10000; elapsed+=40) {
      const sample=sampler.sample({...settings,dtMs:40});
      if (sample.label===kind) {first=sample;break;}
    }
    if (!first) throw new Error('The requested natural attention beat was unavailable.');
  } else {
    sampler.observe({id:'studio-attention',kind,point:targets[kind]});
  }
  return {sampler,settings,first};
}

export function createStudioPerformers({idlePerformance,getContext,onPose,onPhase,onCue=()=>{}}) {
  let active=null, serial=0;
  function clear() {
    if (!active) return;
    if (active.action==='idle') idlePerformance.cancel();
    active=null;
    onPose({});
  }
  function phase(task,text) {
    if (task.phase!==text) {task.phase=text;onPhase(text);}
  }
  function sampleIdle(task,context,time) {
    return idlePerformance.sample({time,scope:task.scope,character:task.character,
      eligible:true,quiet:true,basePose:context.pose,neck:context.neck,resolveContact:context.resolveContact});
  }
  function start(action,args={}) {
    const context=getContext(),{character,time}=context,{kind,wake}=args;
    let task={action,kind,character,start:time,scope:'studio-performer-'+(++serial)};
    if (action==='idle') {
      const [from,to]=idleCut(character,kind,wake);
      task={...task,wake,offset:from*1000,duration:(to-from)*1000};
    } else if (action==='awareness') {
      Object.assign(task,awarenessRun(kind,context));
    } else throw new RangeError('Unsupported worker rehearsal.');
    clear();
    active=task;
    if (action==='idle') sampleIdle(task,context,0);
    phase(task,names[kind]+(wake?' · '+wake:''));
    return true;
  }
  function finish(task) {
    clear();
    onPhase('Finished · '+names[task.kind]);
    return true;
  }
  function frame(time,dt) {
    const task=active;
    if (!task) return false;
    const context=getContext();
    if (context.character!==task.character) return finish(task);
    const elapsed=Math.max(0,time-task.start);
    if (task.action==='idle') {
      if (elapsed>=task.duration) return finish(task);
      const local=task.offset+elapsed;
      const result=sampleIdle(task,context,local);
      onPose(result?.pose??{});
      if (result) {
        const detail=task.kind==='wake'?task.wake:task.kind==='sleep'?'Eyes closed':result.label;
        phase(task,names[task.kind]+' · '+detail);
      }
    } else {
      const result=task.first??task.sampler.sample({...task.settings,eyeFrame:context.eyeFrame,dtMs:dt});
      task.first=null;
      if (result.cue) onCue(result.cue,{x:context.neck?.x??768,decorative:true});
      if (result.label===task.kind) task.witnessed=true;
      // Keep the natural head/eye return from the same sampler for a short
      // settle, then relinquish the overlay and restore the exact base pose.
      if (task.witnessed && result.label!==task.kind) task.settleAt??=time;
      if ((task.settleAt!=null && time-task.settleAt>=360) || elapsed>4000) return finish(task);
      onPose(result.pose);
      if (task.settleAt!=null) phase(task,names[task.kind]+' · Returning to rest');
    }
    return true;
  }
  return {start,frame,clear};
}
