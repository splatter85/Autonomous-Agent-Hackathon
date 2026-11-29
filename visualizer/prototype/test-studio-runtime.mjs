// Package F rehearsal orchestration. Rendering and motion remain in their canonical owners.
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';
import {createStudioPerformers} from './test-studio-performers.mjs';

const registry = new Map(STUDIO_EVENTS.map(item => [item.id,item]));
const actions = new Set(['work','receiving','life','desk','idle','awareness','outdoor','environment','audio','camera','pose']);
const speeds = Object.freeze([.5,1,2]);

export function createStudioRuntime(env) {
  let ready=false, activeId=null, phase='Preparing the workshop', running=false, error=null;
  let generation=0, mode=null, started=0, intervention=null, seenActive=false;
  const performers=createStudioPerformers({
    idlePerformance:env.idlePerformance,
    getContext:env.performerContext,
    onPose:env.setOverlay,
    onPhase(value){phase=value;if(value.startsWith('Finished')){running=false;mode=null;}},
    onCue:env.cue
  });
  const supportedIds=Object.freeze(STUDIO_EVENTS.filter(item=>actions.has(item.action)).map(item=>item.id));
  function status() {
    const context=env.snapshot();
    return {version:1,ready,activeId,phase,running,paused:env.transport.paused,
      character:context.character,room:context.room,styles:context.styles,
      sound:context.sound,reducedMotion:context.reducedMotion,speed:env.transport.speed,
      capabilities:{pause:running,resume:running&&env.transport.paused,stop:true,reset:true,speed:registry.get(activeId)?.action==='audio'?false:speeds},
      supportedIds,error,source:'synthetic-only'};
  }
  function clean(label) {
    performers.clear();mode=null;intervention=null;seenActive=false;running=false;
    env.transport.paused=false;env.setPaused(false);env.reset();phase=label;
  }
  function finish(label='Finished') {running=false;mode=null;phase=label;}
  function guard(token) {return token===generation;}
  async function work(args,token) {
    mode='work';running=true;
    intervention=args.intervention??null;
    env.work({outcome:intervention==='resolve-review'?'review':args.outcome??'dispatch',
      long:!!args.long||!!intervention}).then(()=>{
        if(!guard(token))return;
        if(intervention==='resolve-review'){env.intervene('resolve-review');intervention=null;}
        finish('Finished - '+(registry.get(activeId)?.label??'work cycle'));
      }).catch(reason=>fail(reason,token));
  }
  function fail(reason,token) {
    if(!guard(token))return;
    const message=reason?.message??String(reason);
    clean('Could not play this case');error=message;
  }
  async function launch(item,token) {
    const a=item.args??{};
    const s=env.snapshot();
    if((['life','desk','idle','outdoor','camera'].includes(item.action)||
      item.action==='awareness'&&a.kind!=='pen-adjust')&&s.reducedMotion)
      throw new Error('This decorative case needs reduced motion off. Work and receiving cases can test reduced motion.');
    if(item.action==='idle'&&a.kind==='chin'&&s.character==='aureus')
      throw new Error('Aureus has no chin-in-hand performance. Choose Pixel, Sonny or Atlas.');
    if(item.action==='life'&&['arrival','blocked'].includes(a.kind)&&s.character==='aureus')
      throw new Error('Aureus does not use this reaction. Choose another worker.');
    if(item.action==='pose'&&a.kind==='expression'&&s.character==='aureus')
      throw new Error('Aureus has no expression swaps. Its head views and body poses remain available.');
    if(item.action==='pose'&&a.kind==='tilt'&&s.character==='atlas')
      throw new Error('Atlas keeps its shell planted. Use its gaze controls.');
    switch(item.action) {
      case 'work': await work(a,token);break;
      case 'receiving': {
        mode='receiving';running=true;
        const result=env.receiving(a);
        if(!result.accepted)throw new Error('Delivery was not admitted: '+result.reason);
        result.done.then(value=>{
          if(guard(token))finish(value.completed?'Finished - '+item.label:'Delivery stopped');
        }).catch(reason=>fail(reason,token));break;
      }
      case 'life':
        mode='life';running=true;
        if(!env.life(a))throw new Error('Office scene is not currently eligible.');
        break;
      case 'desk':
        mode='desk';running=true;
        if(!env.desk(a))throw new Error('Desk action needs an unoccupied, settled worker.');
        break;
      case 'idle':
        performers.start('idle',a);mode='performer';running=true;break;
      case 'awareness':
        if(a.kind==='pen-adjust')await work({outcome:'dispatch',long:false},token);
        else {performers.start('awareness',a);mode='performer';running=true;}
        break;
      case 'outdoor':
        mode='outdoor';running=true;
        if(!env.outdoor(a))throw new Error('The room event is not currently eligible.');
        break;
      case 'environment':
        if(['time','weather'].includes(a.setting)&&s.reducedMotion)throw new Error('Atmosphere is suppressed by reduced motion. Turn reduced motion off to inspect this case.');
        await env.environment(a,()=>guard(token));
        if(!guard(token))return;
        mode=['time','weather'].includes(a.setting)?'environment':null;
        running=!!mode;phase='Inspecting - '+item.label;break;
      case 'audio':
        if(!s.sound)throw new Error('Turn on Preview sound to audition this cue.');
        if(!env.audio(a.cue,{decorative:false,id:'studio-audio-'+token}))
          throw new Error('Audio could not start. Toggle Preview sound and try again.');
        finish('Cue triggered at natural speed - '+item.label);break;
      case 'camera': {
        if(s.cameraReduced)throw new Error('Camera visits are disabled by the system or preview reduced-motion preference.');
        env.primeCamera(a.kind);
        if(a.kind==='pen-work')await work({outcome:'dispatch'},token);
        else if(a.kind.startsWith('receiving-')){
          mode='receiving';running=true;
          const receipt=env.receiving({route:a.kind==='receiving-email'?'email':'desk-drop',courier:'bolt',variant:'normal'});
          if(!receipt.accepted)throw new Error('Delivery was not admitted: '+receipt.reason);
          receipt.done.then(value=>{if(guard(token))finish(value.completed?'Finished - '+item.label:'Delivery stopped');}).catch(reason=>fail(reason,token));
        }else if(a.kind==='window-event'){
          mode='outdoor';running=true;
          if(!env.outdoor({room:s.room,kind:env.defaultOutdoor(s.room)}))throw new Error('Window event was not admitted.');
        }else{
          mode='desk';running=true;
          if(!env.desk({kind:a.kind,variant:0}))throw new Error('Camera subject was not admitted.');
        }
        break;
      }
      case 'pose':
        await env.pose(a);
        if(guard(token))finish('Inspecting - '+item.label);
        break;
      default:throw new Error('This entry describes a coupled effect. Read its conditions.');
    }
  }
  async function run(id,context={}) {
    await initialized;
    const item=registry.get(id);
    if(!item||!actions.has(item.action))throw new Error('This entry has no independent playback action.');
    const token=++generation;
    clean('Loading - '+item.label);activeId=id;error=null;
    try {
      // Configuration belongs to this one synthetic child. A newer command wins.
      await env.prepare(context,()=>guard(token));
      if(!guard(token))return status();
      if(item.action==='outdoor'&&item.args.room!==env.snapshot().room)
        await env.prepare({room:item.args.room},()=>guard(token));
      if(!guard(token))return status();
      started=env.time();phase='Playing - '+item.label;
      await launch(item,token);
      return status();
    }catch(reason){
      if(guard(token)){fail(reason,token);throw reason;}
      return status();
    }
  }
  function command(name,value) {
    if(name==='speed'){
      if(!speeds.includes(Number(value)))throw new RangeError('Choose 0.5x, 1x or 2x speed.');
      env.transport.speed=Number(value);
    }else if(name==='pause'||name==='resume'){
      if(!running)throw new Error('No running sequence to '+name+'.');
      env.transport.paused=name==='pause';env.setPaused(env.transport.paused);
    }else if(name==='stop'||name==='reset'){
      ++generation;clean(name==='stop'?'Stopped - scene cleared':'Ready');error=null;
      if(name==='reset')activeId=null;
    }else throw new Error('Unsupported studio command: '+name);
    return status();
  }
  function frame(time,dt) {
    if(!ready||!running)return false;
    if(mode==='performer'){
      const owns=performers.frame(time,dt);
      if(!owns)finish('Finished - '+(registry.get(activeId)?.label??'worker behavior'));
      return owns;
    }
    const s=env.snapshot();
    if(mode==='work'){
      phase=s.phase;
      if(intervention&&intervention!=='resolve-review'&&s.workPhase==='working'&&!env.transport.paused){
        env.intervene(intervention);intervention=null;
      }
    }else if(mode==='receiving')phase=s.receiving?.stage??'Receiving';
    else if(mode==='desk'){
      if(s.desk){seenActive=true;phase=s.desk.stage??'Desk moment';}
      else if(seenActive)finish('Finished - '+registry.get(activeId).label);
    }else if(mode==='life'){
      const task=s.life;
      if(task.foreground||task.background||task.reaction||task.pending){seenActive=true;phase=task.foreground??task.background??task.reaction??task.pending;}
      else if(seenActive)finish('Finished - '+registry.get(activeId).label);
    }else if(mode==='outdoor'){
      if(s.atmosphere?.event){seenActive=true;phase=s.atmosphere.event.label??s.atmosphere.event.id;}
      else if(seenActive)finish('Finished - '+registry.get(activeId).label);
    }else if(mode==='audio'&&time-started>4800)finish('Finished - '+registry.get(activeId).label);
    return false;
  }
  const api=Object.freeze({version:1,run,command,status});
  const initialized=Promise.resolve().then(()=>env.initialize()).then(()=>{
    ready=true;phase='Ready';
  }).catch(reason=>{error=reason.message;phase='Workshop could not load';throw reason;});
  // Keep a rejected boot visible in status without an unhandled rejection.
  initialized.catch(()=>{});
  return {api,frame,allowsAmbience:()=>running&&mode!=='performer'&&mode!=='audio'};
}
