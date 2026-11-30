// Rendering coordinator driven exclusively by the host's existing animation clock.
import {createArrivalQueue} from './receiving-arrivals.mjs';
import {mountCourier,chooseCourier,COURIER_VARIANTS,COURIER_DURATION_MS,COURIER_GEOMETRY} from './receiving-couriers.mjs';
import {RECEIVING_GEOMETRY as G} from './receiving-equipment.mjs';
const SVG='http://www.w3.org/2000/svg';
const clamp=n=>Math.max(0,Math.min(1,n));
const lerp=(a,b,t)=>a+(b-a)*t;
const ease=t=>{t=clamp(t);return t*t*(3-2*t);};
const portion=(t,a,b)=>clamp((t-a)/(b-a));
const names={bolt:'Bolt',reginald:'Reginald',tank:'Tank',zip:'Zip'};
function node(parent,tag,attrs={}){const n=parent.ownerDocument.createElementNS(SVG,tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,String(v));parent.append(n);return n;}

/** The one visible email sheet is first owned by the hatch, then its mechanical
 * gripper, then the feeder rollers. It never creates an assignment or output. */
export function emailFrame(progress=0,{reduced=false}={}){
 const t=clamp(progress);
 if(reduced){
  const feed=ease(portion(t,.55,.8));
  return {phase:t<.5?'contact':t<.8?'release':t<1?'scan':'finished',progress:t,routeProgress:1,
   paper:{tip:{x:G.feeder.x+64*feed,y:G.feeder.y},angle:0,visible:t>=.1&&t<.8,length:54,feed,owner:t<.55?'feeder':t<.8?'rollers':'intake'},
   grip:{x:188,y:468},base:{x:188,y:468},gripperVisible:false,gripperOpacity:0,gripped:t>=.5,released:t>=.55,
   approach:0,hatch:0,scan:portion(t,.8,.98),reduced:true};
 }
 const extract=ease(portion(t,.34,.46)),move=ease(portion(t,.46,.65));
 let tip={...G.hatchExit},angle=-17;
 if(t>=.46){
  if(move<.52){const k=move/.52;tip={x:lerp(G.hatchExit.x,119,k),y:lerp(G.hatchExit.y,469,k)};}
  else{const k=(move-.52)/.48;tip={x:lerp(119,G.feeder.x,k),y:lerp(469,G.feeder.y,k)};}
  angle=lerp(-17,0,move);
 }
 const feed=ease(portion(t,.68,.85));tip.x+=64*feed;
 const r=angle*Math.PI/180;
 const localGrip={x:-44+.65*4.5,y:.65*11.5};
 const held={x:tip.x+localGrip.x*Math.cos(r)-localGrip.y*Math.sin(r),y:tip.y+localGrip.x*Math.sin(r)+localGrip.y*Math.cos(r)};
 const release={x:G.feeder.x+localGrip.x,y:G.feeder.y+localGrip.y};
 const retract=ease(portion(t,.68,.79)),base={x:188,y:468};
 const extend=ease(portion(t,.36,.44));
 const grip=t<.68?{x:lerp(base.x,held.x,extend),y:lerp(base.y,held.y,extend)}:{x:lerp(release.x,base.x,retract),y:lerp(release.y,base.y,retract)};
 return {phase:t<.34?'tube':t<.46?'hatch':t<.65?'transfer':t<.68?'contact':t<.85?'release':t<1?'scan':'finished',
  progress:t,routeProgress:clamp(t/.34),paper:{tip,angle,visible:t>=.34&&t<.85,length:54*extract,feed,owner:t<.46?'hatch':t<.68?'gripper':t<.85?'rollers':'intake'},
  grip,base,gripperVisible:t>=.33&&t<.91,gripperOpacity:ease(portion(t,.33,.36))*(1-ease(portion(t,.86,.91))),gripped:t>=.65,released:t>=.68,
  approach:t<.34?clamp(t/.34):0,hatch:t>=.30&&t<.65?1:0,scan:portion(t,.85,.98),reduced};
}
function mountEmail(equipment){
 const g=node(equipment.paperLayer,'g',{'data-receiving-email':'true','pointer-events':'none','aria-hidden':'true'});
 const arm=node(g,'g',{'data-receiving-transfer-gripper':'true'});
 const link=node(arm,'path',{fill:'none',stroke:'#657c79','stroke-width':7,'stroke-linejoin':'round','stroke-linecap':'round'});
 const shine=node(arm,'path',{fill:'none',stroke:'#e1e7c7','stroke-width':1.7,'stroke-linejoin':'round'});
 const joint=node(arm,'circle',{r:4.5,fill:'#c7ae7d',stroke:'#4e5a56','stroke-width':1.3});
 const fingers=node(arm,'path',{fill:'none',stroke:'#8c9c91','stroke-width':2.4,'stroke-linejoin':'round'});
 const clipped=node(g,'g');
 const paper=node(clipped,'g',{'data-receiving-email-paper':'true'});
 const sheet=node(paper,'path',{fill:'#fff4d5',stroke:'#b39b70','stroke-width':.8});
 const ink=node(paper,'path',{fill:'none',stroke:'#687d79','stroke-width':1.2,opacity:.75});
 // Rear linkage stays behind the sheet; the near jaw visibly closes over its edge.
 g.append(fingers);
 return {sample(f){
  const p=f.paper;
  clipped.setAttribute('clip-path',f.reduced||f.progress>=.65?equipment.feederClip:'none');
  paper.setAttribute('display',p.visible?'inline':'none');
  paper.setAttribute('transform','translate('+p.tip.x+' '+p.tip.y+') rotate('+p.angle+')');
  const l=p.length;
  sheet.setAttribute('d','M-4.5 -11.5 L4.5 11.5 L'+(4.5-l)+' 11.5 L'+(-4.5-l)+' -11.5Z');
  ink.setAttribute('d',l>30?'M-36 -5 h22 M-33 0 h23 M-30 5 h15':'');
  arm.setAttribute('display',f.gripperVisible?'inline':'none');
  fingers.setAttribute('display',f.gripperVisible?'inline':'none');
  arm.setAttribute('opacity',f.gripperOpacity??1);fingers.setAttribute('opacity',f.gripperOpacity??1);
  const elbow={x:(f.base.x+f.grip.x)/2,y:Math.min(f.base.y,f.grip.y)-15};
  const d='M'+f.base.x+' '+f.base.y+' L'+elbow.x+' '+elbow.y+' L'+f.grip.x+' '+f.grip.y;
  link.setAttribute('d',d);shine.setAttribute('d',d);
  joint.setAttribute('cx',elbow.x);joint.setAttribute('cy',elbow.y);
  fingers.setAttribute('d','M'+(f.grip.x-3)+' '+(f.grip.y-4)+' l6 0 l0 7 l-6 0');
 },dispose(){g.remove();}};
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
  active={...receipt,courier:choice?.courier??null,variant:choice?.variant??null,started:clock,duration:receipt.route==='desk-drop'?(reduced?1900:COURIER_DURATION_MS):receipt.route==='email'?(reduced?1600:4800):700,
   progress:0,phase:'starting',allowCamera:false,reduced,lastStep:-1,lastBeat:'',cues:new Set()};
  if(receipt.route==='desk-drop')renderer=mountCourier({actorLayer:scene.officeLayer,handLayer:equipment.paperLayer,feederClip:equipment.feederClip,geometry:{...COURIER_GEOMETRY,standX:G.courierStand.x,groundY:G.courierStand.y,feederX:G.feeder.x,feederY:G.feeder.y},...choice,reducedMotion:reduced});
  else if(receipt.route==='email')renderer=mountEmail(equipment);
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
    frame=emailFrame(p,{reduced:active.reduced});renderer.sample(frame);
    onTravel(frame.routeProgress);
    if(p<.34)once('tube','intake',{x:100,endX:276,travelRoute:G.intakeRoute,easedTravel:true,intensity:.48,decorative:false});
    if(p>=.34)once('hatch','valve-hiss',{intensity:.35});
    if(p>=.46)once('extract','paper',{intensity:.4});
    if(frame.gripped)once('grip','latch-click',{intensity:.35,decorative:false});
    if(frame.released)once('feed','feed-'+(styles.machine==='legacy'?'retro':styles.machine),{intensity:.6});
    if(p>=.85)once('scan','scanner',{intensity:.35});
    applyActivity({approach:frame.approach,hatch:frame.hatch,feed:frame.paper.feed,scan:frame.scan});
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
