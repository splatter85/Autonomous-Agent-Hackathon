// Rendering coordinator driven exclusively by the host's existing animation clock.
import {createArrivalQueue} from './receiving-arrivals.mjs';
import {mountCourier,chooseCourier,COURIER_VARIANTS,COURIER_DURATION_MS,COURIER_GEOMETRY} from './receiving-couriers.mjs';
import {RECEIVING_GEOMETRY as G} from './receiving-equipment.mjs';
export const EMAIL_TRANSIT_MS=2400;
const clamp=n=>Math.max(0,Math.min(1,n));
const portion=(t,a,b)=>clamp((t-a)/(b-a));
const names={bolt:'Bolt',reginald:'Reginald',tank:'Tank',zip:'Zip'};

// The capsule enters through the tube. Its receipt settles at the machine;
// the host owns the order page from front-tray printing through dispatch.
export function emailFrame(progress=0,{reduced=false}={}){
 const t=clamp(progress);
 const routeProgress=reduced?1:t;
 return {phase:t===1?'finished':reduced?'received':'tube',progress:t,routeProgress,
  approach:reduced?0:routeProgress,paper:{owner:null,visible:false},reduced};
}
export function createReceivingDelivery({scene,equipment,onTravel=()=>{},onCue=()=>{},onStatus=()=>{},onPhase=()=>{}}){
 const queue=createArrivalQueue(),waiters=new Map();
 let active=null,renderer=null,frame=null,lastChoice=null,lastFunny=-Infinity,clock=0,outlet=0,activity={},status='',disposed=false;
 const styles={machine:'legacy',inbound:'legacy',outlet:'legacy'};
 function describe(text){if(status!==text){status=text;onStatus(text);}}
 function emit(name,id,options={}){onCue(name,{id:'receiving-'+id,x:167,intensity:.55,decorative:true,...options});}
 function applyActivity(values={}){activity=values;equipment.setActivity({...values,outlet});}
 function clearVisual(){
  renderer?.dispose();renderer=null;frame=null;onTravel(1);applyActivity({});
 }
 function settle(id,result){const resolve=waiters.get(id);if(resolve){waiters.delete(id);resolve(result);}}
 function finish(reason='completed'){
  const prior=active;clearVisual();queue.finish();active=null;
  if(prior)settle(prior.id,{completed:reason==='completed',reason});
 }
 function start(receipt,context){
  const reduced=!!context.reduced;
  const choice=receipt.route==='desk-drop'?(receipt.preview&&Object.hasOwn(COURIER_VARIANTS,receipt.courier)&&Object.hasOwn(COURIER_VARIANTS[receipt.courier],receipt.variant)?
   {courier:receipt.courier,variant:reduced?'normal':receipt.variant}:
   chooseCourier({seed:receipt.id,previous:lastChoice,allowComedy:!reduced&&!context.highWorkload&&!context.competing&&!context.cameraBusy&&clock-lastFunny>=45000})):null;
  if(choice){lastChoice=choice;if(choice.variant!=='normal')lastFunny=clock;}
  active={...receipt,courier:choice?.courier??null,variant:choice?.variant??null,started:clock,duration:receipt.route==='desk-drop'?(reduced?1900:COURIER_DURATION_MS):receipt.route==='email'?(reduced?320:EMAIL_TRANSIT_MS):700,
   progress:0,phase:'starting',allowCamera:false,reduced,lastStep:-1,lastBeat:'',cues:new Set()};
  if(receipt.route==='desk-drop')renderer=mountCourier({actorLayer:scene.officeLayer,handLayer:equipment.paperLayer,feederClip:equipment.feederClip,geometry:{...COURIER_GEOMETRY,standX:G.courierStand.x,groundY:G.courierStand.y,feederX:G.feeder.x,feederY:G.feeder.y},...choice,reducedMotion:reduced});
  const mode=receipt.mode==='demo'?'Demonstration':receipt.mode==='fixture'?'Observation fixture':'Observed receipt';
  describe(mode+' · '+(receipt.route==='email'?'Email arriving through the tube.':receipt.route==='desk-drop'?names[choice.courier]+' delivering a desk item.':'Arrival route unavailable; receipt recorded without a delivery animation.'));
 }
 function once(key,name,options={}){
  if(active.cues.has(key))return;
  active.cues.add(key);emit(name,active.id+'-'+key,options);
 }
 return {
  offer(receipt){
   if(disposed)return {accepted:false,reason:'disposed',done:Promise.resolve({completed:false,reason:'disposed'})};
   const accepted=queue.offer(receipt);
   const done=accepted.accepted?new Promise(resolve=>waiters.set(receipt.id,resolve)):Promise.resolve({completed:false,reason:accepted.reason});
   if(accepted.reason==='coalesced')describe('Additional observed receipts are shown in Work; delivery animations are coalesced.');
   return {...accepted,done};
  },
  step(now,context={}){
   if(disposed)return null;
   clock=Number.isFinite(now)?Math.max(clock,now):clock;
   if(context.hidden||context.stopped||context.enabled===false){
    if(active||renderer||queue.pendingCount)this.reset(context.hidden?'hidden':context.stopped?'stopped':'source-unavailable');
    return null;
   }
   if(context.paused)return frame;
   if(!active){const next=queue.next();if(next)start(next,context);}
   if(!active)return null;
   const p=clamp((clock-active.started)/active.duration);active.progress=p;
   if(active.route==='desk-drop'){
    frame=renderer.sample(p);
    if(frame.stepIndex!==active.lastStep){active.lastStep=frame.stepIndex;if(frame.visible&&['entry','exit'].includes(frame.phase)&&!active.reduced)emit('courier-'+active.courier+'-step',active.id+'-step-'+frame.stepIndex,{x:frame.body.hip.x,intensity:active.courier==='tank'?.48:.4});}
    if(frame.gripped)once('grip','latch-click',{intensity:.4});
    if(frame.released)once('feed','feed-'+(styles.machine==='legacy'?'retro':styles.machine),{intensity:.6});
    if(frame.paper.owner==='intake')once('scan','scanner',{intensity:.35});
    if(frame.beat!==active.lastBeat){
     active.lastBeat=frame.beat;
     if(['wipe-feeder','catch-the-sheet','dealer-slide','two-finger-pinch','notice-sheet'].includes(frame.beat))once(frame.beat,frame.beat==='wipe-feeder'?'paper':'servo',{intensity:.3});
    }
    applyActivity({hatch:frame.contact?1:0,feed:frame.paper.feed,scan:portion(p,.71,.765)});
   }else if(active.route==='email'){
    frame=emailFrame(p,{reduced:active.reduced});
    onTravel(frame.routeProgress);
    if(!active.reduced)once('tube','intake',{x:100,endX:G.tubeMouth.x,travelRoute:G.intakeRoute,easedTravel:true,intensity:.48,decorative:false});
    applyActivity({approach:frame.approach});
   }else{frame={phase:'neutral',progress:p,visible:false,paper:{owner:null,visible:false}};applyActivity({});}
   active.allowCamera=!active.reduced&&!context.highWorkload&&!context.competing&&context.allowCamera!==false&&active.route!=='unknown';
   if(active.phase!==frame.phase){active.phase=frame.phase;onPhase({id:active.id,route:active.route,courier:active.courier??null,variant:active.variant??null,phase:frame.phase,progress:p});}
   const sample={...frame,id:active.id,route:active.route,allowCamera:active.allowCamera,visible:active.route!=='unknown'&&p<1};
   if(p>=1){const mode=active.mode;finish();describe(mode==='demo'?'Demonstration delivery finished.':'Receipt presentation finished; Work retains the observed facts.');return null;}
   return sample;
  },
  setStyles(next){equipment.setStyles(next);Object.assign(styles,next);},
  setReceived(value){equipment.setReceived(value);},
  setOutlet(value){outlet=Number.isFinite(value)?clamp(value):0;equipment.setActivity({...activity,outlet});},
  reset(reason='reset',{forget=false}={}){
   const canceled=queue.clear({forget});
   clearVisual();outlet=0;equipment.reset();active=null;
   for(const receipt of canceled)settle(receipt.id,{completed:false,reason});
   if(canceled.length)describe('Delivery presentation cleared. Observed work facts are unchanged.');
  },
  get pendingCount(){return queue.pendingCount;},
  snapshot(){
   return {active:active?{id:active.id,item:active.item,mode:active.mode,route:active.route,courier:active.courier??null,variant:active.variant??null,progress:active.progress,phase:active.phase,allowCamera:active.allowCamera,preview:!!active.preview,frame:frame?structuredClone(frame):null}:null,
    queue:queue.snapshot(),styles:{...styles},status};
  },
  dispose(){if(disposed)return;this.reset('disposed');disposed=true;}
 };
}
