// Package F rehearsal orchestration. Rendering and motion remain in their canonical owners.
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';
import {createStudioPerformers} from './test-studio-performers.mjs';
import {bookmark, CAPTURE_RECIPES, createCaptureClock, createInspector} from './test-studio-inspector.mjs';

const registry = new Map(STUDIO_EVENTS.map(item => [item.id,item]));
const actions = new Set(['work','receiving','life','wardrobe','desk','idle','awareness','outdoor','environment','audio','camera','pose','dance']);
const speeds = Object.freeze([.5,1,2]);
function wardrobePhase(w) {
  if(w.state==='don')return w.owner==='head'?'Seat the brim and lower the hand':'Lift the hat to the crown';
  if(w.state==='doff')return w.owner==='head'?'Reach for the brim':'Carry the hat down';
  if(w.state==='worn')return 'Wearing the cowboy hat';
  return w.elapsedMs>6200?'Cowboy hat stowed':'Reach for the cowboy hat';
}

export function createStudioRuntime(env) {
  let ready=false, activeId=null, phase='Preparing the workshop', running=false, error=null;
  let generation=0, mode=null, started=0, intervention=null, seenActive=false;
  const inspector=createInspector(env.svg), captureClock=createCaptureClock();
  let repeat=false, admitted=false, iteration=1, runContext={}, deskPop=null;
  const canRepeat=()=>!!CAPTURE_RECIPES[activeId]&&!captureClock.state&&!env.snapshot().sound;
  const performers=createStudioPerformers({
    idlePerformance:env.idlePerformance,
    getContext:env.performerContext,
    onPose:env.setOverlay,
    onPhase(value){phase=value;if(value.startsWith('Finished'))finish(value);},
    onCue:env.cue
  });
  const supportedIds=Object.freeze(STUDIO_EVENTS.filter(item=>actions.has(item.action)).map(item=>item.id));
  // The foreground Worker releases its prop before the board finishes. Observe
  // both canonical owners after their render, preserving the same run origin.
  function observeDeskPop(time,life) {
    const shot=life.shot,board=life.scoreboard;
    if(!deskPop&&Number.isFinite(shot?.start))deskPop={id:shot.id,start:shot.start,variant:shot.variant,witness:null,retracting:false};
    if(!deskPop||!board)return;
    if(shot?.fired&&!deskPop.witness){
      const record=life.lastDeskPop;
      deskPop.witness={...(record?.id===shot.id?record:{}),id:shot.id,start:shot.start,variant:shot.variant,
        time:shot.shotTime,elapsedMs:shot.shotElapsedMs,count:life.deskPops};
    }
    if(board.phase==='retracting')deskPop.retracting=true;
    const boardStage={descending:'Scoreboard descends',holding:'Scoreboard holds the total',retracting:'Scoreboard retracts',absent:'Scoreboard stowed'};
    deskPop.view={id:deskPop.id,elapsedMs:Math.max(0,time-deskPop.start),variant:deskPop.variant,shot:shot??null,witness:deskPop.witness,
      scoreboard:board,count:life.deskPops,stage:shot?.stage??boardStage[board.phase]};
  }
  function status() {
    const context=env.snapshot();
    // Work tweens can render after the idle callback in the same native frame.
    const story=mode==='life'?context.life?.story??null:null;
    const wardrobe=mode==='wardrobe'?context.wardrobe??null:null;
    const observedPhase=running&&mode==='work'?context.phase:wardrobe?wardrobePhase(wardrobe):story?.stage??(running?deskPop?.view?.stage:null)??phase;
    return {version:1,ready,activeId,phase:observedPhase,running,paused:env.transport.paused,
      character:context.character,room:context.room,styles:context.styles,
      sound:context.sound,reducedMotion:context.reducedMotion,speed:env.transport.speed,
      generation,story,wardrobe,performance:context.performance??null,deskPop:deskPop?.view?structuredClone(deskPop.view):null,inspection:inspector.state,capture:captureClock.state?{...captureClock.state,generation}:null,
      repeat,iteration,
      capabilities:{repeat:running&&canRepeat(),capture:admitted&&registry.get(activeId)?.action!=='audio'&&(env.transport.paused||!running)&&!error,pause:running,resume:running&&env.transport.paused,stop:true,reset:true,speed:registry.get(activeId)?.action==='audio'?false:speeds},
      supportedIds,error,source:'synthetic-only'};
  }
  function clean(label) {
    admitted=false;deskPop=null;captureClock.clear();performers.clear();mode=null;intervention=null;seenActive=false;running=false;
    env.transport.paused=false;env.setPaused(false);env.reset();phase=label;
  }
  function finish(label='Finished') {
    running=false;mode=null;phase=label;
    if(!repeat)return;
    const token=generation;
    queueMicrotask(()=>{
      if(guard(token)&&repeat&&canRepeat())startRun(activeId,runContext,true).catch(()=>{});
    });
  }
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
    repeat=false;clean('Could not play this case');error=message;
  }
  async function launch(item,token) {
    const a=item.args??{};
    const s=env.snapshot();
    if((['life','wardrobe','desk','idle','outdoor','camera','dance'].includes(item.action)||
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
      case 'dance': {
        const options={...a};
        for(const key of ['count','formation','entrance','variation','effects','entryStyle','exitStyle','seed'])if(runContext[key]!==undefined)options[key]=runContext[key];
        mode='dance';running=true;
        if(env.dance(options)===false)throw new Error('The dance rehearsal could not start.');
        break;
      }
      case 'receiving': {
        mode='receiving';running=true;
        const result=env.receiving(a);
        if(!result.accepted)throw new Error('Delivery was not admitted: '+result.reason);
        result.done.then(value=>{
          if(guard(token))finish(value.completed?'Finished - '+item.label:'Delivery stopped');
        }).catch(reason=>fail(reason,token));break;
      }
      case 'wardrobe':
        mode='wardrobe';running=true;
        if(env.wardrobe()===false)throw new Error('The Worker could not start the hat rehearsal.');
        break;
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
  async function startRun(id,context={},loop=false) {
    const item=registry.get(id);
    if(!item||!actions.has(item.action))throw new Error('This entry has no independent playback action.');
    // This request supplies only the finite wardrobe signal, including when an
    // earlier audition left the parent sound control checked.
    if(item.action==='wardrobe')context={...context,sound:false};
    const point=context.captureAtMs===undefined?null:bookmark(id,context.captureAtMs);
    if(point&&(context.sound??env.snapshot().sound))throw new Error('Turn Preview sound off for a timed capture.');
    // Claim the request before yielding, so Stop, Reset or a newer play wins.
    const token=++generation;
    if(!ready)await initialized;
    if(!guard(token))return status();
    repeat=loop;iteration=loop?iteration+1:1;runContext={...context};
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
      if(guard(token)){
        admitted=true;
        if(point)captureClock.arm(point.ms,['idle','dance'].includes(item.action)?started:null);
      }
      return status();
    }catch(reason){
      if(guard(token)){fail(reason,token);throw reason;}
      return status();
    }
  }
  function command(name,value) {
    if(name==='inspect'){
      inspector.set(value);
    }else if(name==='capture-next'){
      const point=bookmark(activeId,value);
      if(!running||!env.transport.paused)throw new Error('Freeze a phase first.');
      captureClock.next(point.ms);
      env.transport.paused=false;env.setPaused(false);
    }else if(name==='repeat'){
      if(value&&(!running||!canRepeat()))throw new Error('Repeat needs a silent, running animation with capture phases.');
      repeat=!!value;
    }else if(name==='speed'){
      if(!speeds.includes(Number(value)))throw new RangeError('Choose 0.5x, 1x or 2x speed.');
      env.transport.speed=Number(value);runContext={...runContext,speed:env.transport.speed};
    }else if(name==='pause'||name==='resume'){
      if(!running)throw new Error('No running sequence to '+name+'.');
      if(name==='resume')captureClock.clear();
      env.transport.paused=name==='pause';env.setPaused(env.transport.paused);
    }else if(name==='stop'||name==='reset'){
      ++generation;repeat=false;iteration=1;
      inspector.set({view:'scene'});clean(name==='stop'?'Stopped - scene cleared':'Ready');error=null;
      if(name==='reset')activeId=null;
    }else throw new Error('Unsupported studio command: '+name);
    return status();
  }
  function frame(time,dt) {
    if(!ready||!running)return false;
    if(mode==='dance'){
      const owns=env.danceFrame(time,dt),snapshot=env.snapshot(),p=snapshot.performance;
      // Work rehearsals retain Studio transport while the ordinary frame owns
      // receiving, paper transfer and the actual work cycle.
      const needsWorkFrame=p?.rehearsal==='worker-working'||p?.rehearsal==='interrupt-work'&&snapshot.busy;
      phase=p?.phase??'Music performance';
      if(!owns){
        const clock=captureClock.state;
        if(clock&&!clock.reached)return !needsWorkFrame;
        finish('Finished - '+(registry.get(activeId)?.label??'music performance'));
      }
      return !needsWorkFrame;
    }
    if(mode==='performer'){
      const owns=performers.frame(time,dt);
      if(!owns&&running)finish('Finished - '+(registry.get(activeId)?.label??'worker behavior'));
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
    }else if(mode==='wardrobe'){
      const w=s.wardrobe;
      if(w?.error){fail(new Error(w.error),generation);return false;}
      if(Number.isFinite(w?.elapsedMs)){
        seenActive=true;phase=wardrobePhase(w);
        if(w.elapsedMs>=10000&&w.state==='absent')finish('Finished - '+registry.get(activeId).label);
      }else if(seenActive)finish('Finished - '+registry.get(activeId).label);
    }else if(mode==='life'){
      const task=s.life;
      if(activeId==='office.desk-pop'){
        const board=task.scoreboard;
        if(task.shotError){fail(new Error(task.shotError),generation);return false;}
        if(task.shot||task.foreground||task.pending||board&&board.phase!=='absent')seenActive=true;
        else if(seenActive){
          if(!deskPop?.witness||!deskPop.retracting){fail(new Error('The desk-pop rehearsal was interrupted before the scoreboard finished.'),generation);return false;}
          const clock=captureClock.state,stowed=CAPTURE_RECIPES[activeId].at(-1).ms;
          if(!(clock&&!clock.reached&&clock.targetMs===stowed))finish('Finished - '+registry.get(activeId).label);
        }
        return false;
      }
      if(activeId==='office.fireworks'&&task.rocketError){fail(new Error(task.rocketError),generation);return false;}
      if(activeId==='office.smoke-break'&&task.storyError){fail(new Error(task.storyError),generation);return false;}
      if(task.foreground||task.background||task.reaction||task.pending){seenActive=true;phase=task.occurrence?.phase??task.story?.stage??task.rocket?.stage??task.foreground??task.background??task.reaction??task.pending;}
      else if(seenActive)finish('Finished - '+registry.get(activeId).label);
    }else if(mode==='outdoor'){
      if(s.atmosphere?.event){seenActive=true;phase=s.atmosphere.event.label??s.atmosphere.event.id;}
      else if(seenActive)finish('Finished - '+registry.get(activeId).label);
    }else if(mode==='audio'&&time-started>4800)finish('Finished - '+registry.get(activeId).label);
    return false;
  }
  function afterFrame(time) {
    if(!running||env.transport.paused)return;
    const hasBoard=mode==='life'&&activeId==='office.desk-pop';
    if(!hasBoard&&!captureClock.state)return;
    const state=env.snapshot();
    if(hasBoard)observeDeskPop(time,state.life);
    if(!captureClock.state)return;
    const story=mode==='life'&&activeId==='office.smoke-break'?state.life.story:null;
    if(mode==='receiving'&&!state.receiving)return;
    if(mode==='life'&&!(hasBoard?deskPop:activeId==='office.smoke-break'?story:state.life.occurrence))return;
    const wardrobe=mode==='wardrobe'?state.wardrobe:null;
    if(mode==='wardrobe'&&!Number.isFinite(wardrobe?.elapsedMs))return;
    const elapsed=(mode==='dance'?state.performance?.elapsedMs:null)??deskPop?.view?.elapsedMs??story?.elapsedMs??wardrobe?.elapsedMs??(mode==='life'?state.life.occurrence?.elapsedMs:null);
    if(!captureClock.observe(time,Number.isFinite(elapsed)?time-elapsed:null))return;
    if(wardrobe)phase=wardrobePhase(wardrobe);
    if(mode==='receiving')phase=state.receiving.stage;
    if(mode==='life')phase=deskPop?.view?.stage??story?.stage??state.life.rocket?.stage??state.life.foreground??state.life.background;
    env.transport.paused=true;env.setPaused(true);
  }
  async function capture(){
    const state=status(), token=generation;
    if(!state.capabilities.capture)throw new Error('Pause the animation before capturing a frame.');
    const point=state.capture?.reached?bookmark(activeId,state.capture.targetMs):null;
    const metadata={version:1,source:state.source,eventId:activeId,phase:state.phase,
      bookmark:point?.label??null,targetMs:point?.ms??null,
      elapsedMs:state.capture?.elapsedMs??state.deskPop?.elapsedMs??Math.max(0,env.time()-started),generation,
      character:state.character,room:state.room,styles:{...state.styles},sound:state.sound,
      reducedMotion:state.reducedMotion,speed:state.speed,inspection:state.inspection,
      viewBox:env.svg.getAttribute('viewBox'),width:1536,height:865,ownership:{...env.ownership(),...(state.story?{story:state.story}:{}),...(state.wardrobe?{wardrobe:state.wardrobe}:{}),...(state.deskPop?{deskPop:state.deskPop}:{})}};
    const blob=await inspector.capture();
    if(!guard(token))throw new Error('Capture interrupted by another run.');
    return {blob,metadata};
  }
  const api=Object.freeze({version:1,run:(id,context)=>startRun(id,context),command,status,capture});
  const initialized=Promise.resolve().then(()=>env.initialize()).then(()=>{
    ready=true;if(phase==='Preparing the workshop')phase='Ready';
  }).catch(reason=>{error=reason.message;phase='Workshop could not load';throw reason;});
  // Keep a rejected boot visible in status without an unhandled rejection.
  initialized.catch(()=>{});
  return {api,frame,afterFrame,viewBox:inspector.viewBox,limitDelta:captureClock.limit,allowsAmbience:()=>running&&mode!=='performer'&&mode!=='audio'&&mode!=='dance'};
}
