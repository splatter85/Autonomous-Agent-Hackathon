import {createScene,SCENE_ANCHORS as A} from './scene.js';
import {createPixelRig} from './pixel-rig.js';
import {createPixelHead} from './pixel-head.js';
import {createPreviewState,applyPreviewEvent,counters} from './preview-state.js';
import {solveContact,propAtGrip,routePoint,smoothstep} from './motion.js';
import {importObservations} from './observations.js';
import {idlePose} from './personality.js';
import {projectDemoWork,projectObservedWork} from './work-list.js';
import {createWorkshopSound} from './sound.js';
import {createAwareness} from './awareness.js';
import {stageCharacter,preloadArtwork} from './appearance.js';

const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
const svg=$('#workstation'),scene=createScene(svg,{assetBase:'../assets/'});
let rig=createPixelRig({...scene,assetBase:'../assets/'});
let head=createPixelHead(rig.headMount,{assetBase:'../assets/',neck:rig.getAnchors().neck,headWidth:rig.getAnchors().headWidth});
let character='pixel',room='bright',castModule=null,environment=null;
const names={pixel:'Pixel',nexus:'Nexus',atlas:'Atlas',aureus:'Aureus'};
const motionPreference=matchMedia('(prefers-reduced-motion: reduce)');
$('#reduced-motion').checked=motionPreference.matches;
const basePose={leftShoulder:0,leftElbow:0,leftWrist:0,rightShoulder:0,rightElbow:0,rightWrist:0,recline:0,lean:0,shiftX:0,armDepth:'front',leftArmDepth:'front',rightArmDepth:'front',leftGrip:'open',rightGrip:'open',leftGripAmount:0,rightGripAmount:0,view:'front',expression:'neutral',tilt:0,gazeX:0,gazeY:0,blink:false};
const presets={
 rest:{...basePose},
 working:{...basePose,lean:-2,leftShoulder:-35.8,leftElbow:41.5,leftWrist:-.5,rightShoulder:9,rightElbow:-4,rightWrist:4,view:'working',expression:'focused'},
 thinking:{...basePose,shiftX:-68,lean:-2,leftShoulder:-1.4,leftElbow:-84.1,leftWrist:-5.4,rightShoulder:-5,rightElbow:4,view:'thinking',expression:'focused'},
 relaxed:{...basePose,recline:18,lean:4,leftShoulder:12,leftElbow:-12,rightShoulder:-12,rightElbow:12,expression:'sleepy'}
};
let pose={...basePose},state=createPreviewState(),observation=null,epoch=0,runNumber=0,eventNumber=0,busy=false;
let held={},propPoses={},motion='At rest',idleStarted=0,paused=false,importRequest=0;
let manualOverride=false,idleApplied=false,idleLabel='';
const sound=createWorkshopSound();
let awareness=createAwareness({character,seed:1}),sensoryOverlay={},idleOverlay={},renderedPose={...basePose};
let animationTime=0,lastFrame=null,penClear=false,penProgress=null,cosmeticPenAngle=0,cueNumber=0,appearanceRequest=0,roomRequest=0;
let behaviorLabel='',extraIntakeBusy=false,extraIntakeNumber=0;
let penPerformer=null;
const visualTrace=[];
function trace(kind,detail={}){visualTrace.push({kind,epoch,visualMs:performance.now(),animationMs:animationTime,...detail});if(visualTrace.length>5000)visualTrace.splice(0,1000);}
function cue(name,options={}){const id=options.id??`cue-${++cueNumber}`;const visualMs=performance.now();trace('cue',{name,id});return sound.cue(name,{epoch,id,character,reduced:$('#reduced-motion').checked,visualMs,...options});}
function renderRig(){renderedPose={...pose,...idleOverlay,...sensoryOverlay};rig.setPose(renderedPose);head?.setPose(renderedPose);syncHeld();}
function clearSensory(){awareness.reset();sensoryOverlay={};idleOverlay={};cosmeticPenAngle=0;behaviorLabel='';svg.dataset.behavior='';renderRig();}
function targetForGaze(){
 if(observation||manualOverride||!busy)return null;
 if(propPoses.incoming?.visible)return {...propPoses.incoming,view:'left'};
 if(motion.startsWith('Assignment capsule')||motion.startsWith('The intake')||motion.startsWith('Reaching for the edge'))return {...A.intake,view:'left'};
 if(motion.startsWith('Capsule travelling')&&propPoses.capsule?.visible)return {...propPoses.capsule,view:'right'};
 if(motion.includes('Writing')&&propPoses.pen?.visible)return {...propPoses.pen,view:'working'};
 if(motion.includes('review')&&held.note)return {...propPoses.note,view:'right'};
 if(motion.includes('review'))return {...A.review,view:'right'};
 if(motion.startsWith('Carrying the closed capsule'))return {...A.outlet,view:'right'};
 if(motion.includes('cap')&&propPoses.cap?.visible)return {...propPoses.cap,view:'working'};
 if(motion.includes('carrier')||motion.includes('capsule'))return {...(propPoses.capsule??A.capsuleDock),view:'working'};
 if(propPoses.paper?.visible)return {...propPoses.paper,view:held.paper?'working':pose.view};
 return {...A.writing,view:pose.view};
}
const workRows=new Map(),demoTitles=new Map();
let workScope=null;
const cancelled=Symbol('cancelled'),lerp=(a,b,t)=>a+(b-a)*t;
const setter=name=>scene['set'+name[0].toUpperCase()+name.slice(1)];
function put(name,p){propPoses[name]={...p};setter(name)(p);scene.setPhysicalPresentation?.(name,p,held[name]?.side);}
function detach(name,layer=scene.deskPropsLayer){delete held[name];scene.placeProp(name,layer);}
function syncHeld(){for(const [name,h]of Object.entries(held)){
 const g=rig.getGripPose(h.side);scene.placeProp(name,svg.getAttribute('data-hide-character')==='true'?scene.propsLayer:rig.getGripLayer(h.side));
 const contact=name==='pen'&&penClear?{...h,rotation:h.rotation+cosmeticPenAngle}:h;
 put(name,{visible:true,...propAtGrip(g,contact),...h.render});
}}
function hold(name,side,point,rotation=0,scale=1){held[name]={side,point,rotation,scale,followAngle:false};syncHeld();trace('contact',{name,side});cue(name==='pen'?'pen':name==='paper'||name==='note'?'paper':'impact',{x:propPoses[name]?.x});}
function hide(name){detach(name);put(name,{visible:false});}
function phase(text){motion=text;svg.dataset.motion=text;$('#motion-phase').textContent=text;trace('phase',{phase:text});describeScene();}
function roleStatus(view,key){const q=view.quality[key];return q==='current'?(view[key]?'active':'inactive'):q==='stale'?'last known '+(view[key]?'active':'inactive'):'unavailable';}
function faceLabel(){return pose.view==='front'?pose.expression:pose.view==='thinking'?'thinking hard':pose.view==='working'?'working':'neutral';}
function describeScene(){const c=observation||counters(state);const freshness=key=>observation?.quality[key]==='stale'?' (last known)':observation?.quality[key]==='unavailable'?' (unavailable)':'';$('#scene-title').textContent=`${names[character]} in the ${room==='study'?'dark teal study':'bright studio'}`;$('#scene-description').textContent=`${names[character]} in the ${room==='study'?'dark teal study':'bright studio'}. ${observation?'Imported observation file':'Authored demonstration'}: ${observation?(observation.activity||'Activity unavailable')+freshness('activity'):state.status}. Received ${c.received??'unknown'}${freshness('received')}, completed ${c.completed??'unknown'}${freshness('completed')}, needs review ${c.reviewCount??'unknown'}${freshness('reviews')}. ${motion}. Head ${pose.view}, expression ${faceLabel()}.${observation?' Director '+roleStatus(observation,'director')+'. Continuity '+roleStatus(observation,'continuity')+'.':''}`;}
function showPose(next,updateControls=true){
 clearIdlePose();
 pose={...pose,...next};renderRig();
 if(updateControls)syncPoseControls();
}
function syncPoseControls(){
 for(const input of all('[data-pose]')){input.value=pose[input.dataset.pose];const o=$('#'+input.id+'-output');if(o)o.value=Math.round(pose[input.dataset.pose])+'°';}
 const caps=castModule?.CAST_CAPABILITIES?.[character];
 for(const b of all('[data-view]'))b.setAttribute('aria-pressed',String(b.dataset.view===pose.view));
 for(const b of all('[data-expression]')){b.setAttribute('aria-pressed',String(b.dataset.expression===pose.expression));b.disabled=pose.view!=='front'||(character!=='pixel'&&character!=='nexus');}
 $('#blink').disabled=pose.view!=='front'&&character!=='atlas';$('#gaze').disabled=caps?.gaze===false;$('#tilt').disabled=caps?.tilt===false;
 $('#gaze').value=pose.gazeX<0?'left':pose.gazeX>0?'right':pose.gazeY>0?'down':pose.gazeY<0?'up':'center';
 $('#expression-hint').textContent=character==='atlas'?'Atlas tracks through its fixed opening in every head direction.':character==='aureus'?'Aureus tracks with the mesh optics inside its brass eye sockets.':pose.view==='front'?(character==='nexus'?'Nexus coordinates its eyes and mouth.':'Pixel expresses itself through its eyes alone.'):'The eyes track within this authored head pose.';
 $('#arm-depth').checked=pose.leftArmDepth==='behind'&&pose.rightArmDepth==='behind';$('#left-arm-depth').checked=pose.leftArmDepth==='behind';$('#right-arm-depth').checked=pose.rightArmDepth==='behind';describeScene();
}
function choosePreset(name){for(const b of all('[data-preset]'))b.setAttribute('aria-pressed',String(b.dataset.preset===name));}
function renderWorkList(){
 const entries=observation?projectObservedWork(observation):projectDemoWork(state),list=$('#work-list');
 const scope=observation?.scope;
 const nextScope=scope?JSON.stringify([scope.source,scope.run,scope.worker,scope.queue]):null;
 if(nextScope!==workScope){
  list.replaceChildren();
  workRows.clear();
  workScope=nextScope;
 }
 const ids=new Set(entries.map(row=>row.id));
 for(const [id,row]of workRows){if(!ids.has(id)){row.el.remove();workRows.delete(id);}}
 const empty=$('#work-empty');if(empty)empty.remove();
 if(!entries.length){const p=document.createElement('p');p.id='work-empty';p.className='work-empty';p.textContent=observation?'No work items were reported.':'Work will appear here as assignments arrive.';list.replaceChildren(p);return;}
 for(let i=0;i<entries.length;i++){
  const entry=entries[i];let row=workRows.get(entry.id);
  if(!row){
   const el=document.createElement('details');el.className='work-item';el.dataset.workId=entry.id;
   const summary=document.createElement('summary'),icon=document.createElement('span'),text=document.createElement('span'),title=document.createElement('strong'),status=document.createElement('span'),detail=document.createElement('div');
   icon.className='work-icon';icon.setAttribute('aria-hidden','true');text.className='work-text';title.className='work-title';status.className='work-status';detail.className='work-detail';
   text.append(title);text.append(status);summary.append(icon);summary.append(text);el.append(summary);el.append(detail);
   row={el,title,status,detail};workRows.set(entry.id,row);
  }
  if(entry.review)row.el.dataset.status=entry.completed?'completed-review':'review';
  else row.el.dataset.status=entry.completed?'completed':'active';
  const demoTitle=observation?null:demoTitles.get(entry.id);
  row.title.textContent=demoTitle??entry.title;
  row.status.textContent=entry.status;
  row.detail.replaceChildren();
  const details=demoTitle?['Work item · '+entry.title,...entry.details]:entry.details;
  for(const line of details){const p=document.createElement('p');p.textContent=line;row.detail.append(p);}
  if(list.children[i]!==row.el)list.insertBefore(row.el,list.children[i]||null);
 }
}
function renderState(){
 const c=observation||counters(state),quality=observation?.quality;
 $('#source-mode').textContent=observation?'Saved observations · Not live':'Demonstration · No live connection';
 const source=$('#work-source-status');source.hidden=!observation;source.textContent=observation?'Director: '+roleStatus(observation,'director')+' · Continuity: '+roleStatus(observation,'continuity'):'';renderWorkList();
 scene.setState({...c,intake:observation?'off':state.intake,director:observation?(quality.director==='current'?observation.director:null):state.director,continuity:observation?(quality.continuity==='current'?observation.continuity:null):state.continuity});
 const label=(key,value,facet)=>`${key} ${value??'—'}${quality?.[facet]==='stale'?' (last known)':quality?.[facet]==='unavailable'?' (unknown)':''}`;
 $('#count-summary').textContent=[label('Received',c.received,'received'),label('Completed',c.completed,'completed'),label('Needs review',c.reviewCount,'reviews')].join(' · ');
 $('#activity').textContent=observation?`${observation.activity||'Activity unavailable'}${quality.activity==='stale'?' (last known)':''} · Imported file`:state.status;
 $('#activity-dot').dataset.phase=observation?'unknown':state.phase;
 $('#clear-review').disabled=!!observation||busy||!state.reviews.length;
 $('#event-count').textContent=observation?'Imported snapshot':state.history.length+' events';
 const list=$('#event-log');list.replaceChildren();
 const events=observation?[{label:`Source ${observation.source}; cursor ${observation.cursor??'unknown'}. No animation or live connection follows this import.`}]:state.history.slice(-16);
 if(!events.length){const li=document.createElement('li');li.className='empty';li.textContent='Run a sample to see its events.';list.append(li);}
 for(const e of events){const li=document.createElement('li');li.textContent=e.label;list.append(li);}describeScene();
}
function record(type,extra={}){
 const event={id:`run-${runNumber}-event-${++eventNumber}`,type,...extra},previous=state;
 state=applyPreviewEvent(state,event);renderState();trace('event',{event:{...event}});
 if(state===previous)return;
 if(type==='intake'&&!previous.received.includes(event.item)){
  awareness.observe({id:event.id,kind:'intake',point:A.intake});
  cue('impact',{id:event.id,x:A.intake.x});cue('scanner',{id:event.id,x:A.intake.x});
 }
 if(type==='role'&&event.active&&!previous[event.role]){
  awareness.observe({id:event.id,kind:event.consultation?'consultation':event.role,point:{x:event.role==='director'?457:1078,y:64}});
  cue(event.role,{id:event.id,x:event.role==='director'?457:1078});
 }
 updateDemoEventControls();
}
function updateDemoEventControls(){const enabled=busy&&!observation&&state.phase==='working'&&!paused;$('#demo-intake').disabled=!enabled||extraIntakeBusy;$('#demo-director').disabled=!enabled;$('#demo-continuity').disabled=!enabled;}
function setBusy(value){busy=value;$('#preview-demo').disabled=value;$('#preview-demo').textContent=value?'Working…':observation?'Back to demonstration':'Preview a work cycle';$('#play-cycle').disabled=value||!!observation;$('#stop-cycle').disabled=!value;$('#pause-cycle').disabled=!value;$('#outcome').disabled=value||!!observation;$('#long-work').disabled=value;$('#clear-review').disabled=value||!!observation||!state.reviews.length;updateDemoEventControls();}
function clearIdlePose(){if(!idleApplied)return;idleOverlay={};idleApplied=false;idleLabel='';renderRig();}
function pauseMotion(){const wasBusy=busy;clearIdlePose();manualOverride=true;++epoch;sound.reset(epoch);clearSensory();penClear=false;penProgress=null;penPerformer=null;extraIntakeBusy=false;paused=false;setBusy(false);if(motion.startsWith('Idle ·'))phase('At rest');if(pose.blink)showPose({blink:false});$('#pause-cycle').textContent='Pause';if(wasBusy){phase('Sample stopped — held objects stay in place');$('#activity').textContent=state.status+' · Sample stopped';}}
function tween(duration,draw,token,{linear=false}={}){
 return new Promise((resolve,reject)=>{
  let elapsed=0,last;
  function frame(time){
   if(token!==epoch){reject(cancelled);return;}
   const dt=last===undefined?0:Math.max(0,Math.min(60,time-last));last=time;
   if(paused||document.hidden){requestAnimationFrame(frame);return;}
   elapsed+=dt;
   const t=$('#reduced-motion').checked?1:Math.min(1,elapsed/duration);
   try {draw(linear?t:smoothstep(t));} catch(error){reject(error);return;}
   if(t<1)requestAnimationFrame(frame);else resolve();
  }
  requestAnimationFrame(frame);
 });
}
function movePose(target,duration,token,draw){const from={...pose},to={...pose,...target};return tween(duration,t=>{const step={...to};for(const k of Object.keys(to))if(typeof to[k]==='number')step[k]=lerp(from[k]??0,to[k],t);showPose(step,t===1);draw?.(t);},token);}
function contactPose(targets,body={}){
 let next={...pose,...body,recline:0,leftArmDepth:'front',rightArmDepth:'front',blink:false};
 for(const [side,target]of Object.entries(targets)){const result=solveContact(side,target,next);if(result.error>4)throw new Error(`${side} hand cannot reach this contact (${result.error.toFixed(1)} px)`);next=result.pose;}
 return next;
}
async function reach(targets,body,duration,token,draw){if(!motion.startsWith('Writing'))cue('servo',{x:Object.values(targets)[0]?.x});return movePose(contactPose(targets,body),duration,token,draw);}
async function closeGrip(side,mode,token){await movePose({[side+'Grip']:mode,[side+'GripAmount']:1},220,token);}
async function openGrip(side,token){await movePose({[side+'GripAmount']:0},220,token);showPose({[side+'Grip']:'open'});}
function deskReset(){for(const n of Object.keys(held))detach(n);held={};hide('paper');hide('note');hide('cap');hide('incoming');put('queued',{visible:!observation&&!!state.queued.length,...A.intake,rotation:0,scale:1});scene.setPaperShape(0);scene.setInk(0);scene.setCapsuleOpen(false);scene.setCapsuleLoaded(false);put('pen',{visible:true,...A.restingPen,scale:1});put('capsule',{visible:true,...A.capsuleDock,rotation:0,scale:1});}
function pointOnProp(name,point){const p=propPoses[name],r=p.rotation*Math.PI/180;return{x:p.x+p.scale*(point.x*Math.cos(r)-point.y*Math.sin(r)),y:p.y+p.scale*(point.x*Math.sin(r)+point.y*Math.cos(r))};}
const intakePinch={x:47,y:-22},rightPinch={x:30,y:-31},penPinch={x:-26,y:0};
async function layPaper(token){phase('Lowering the sheet onto the work mat');await reach({left:{x:A.writing.x+intakePinch.x,y:A.writing.y+intakePinch.y,angle:0}},{shiftX:40,lean:8,view:'working'},1150,token,t=>{held.paper.rotation=lerp(held.paper.startRotation??-12,0,t);syncHeld();});detach('paper');put('paper',{visible:true,...A.writing,rotation:0,scale:1});await openGrip('left',token);}
async function pickRight(name,token){phase('Taking the sheet by its rear edge');const contact=pointOnProp(name,rightPinch);await reach({right:{...contact,angle:15}},{shiftX:-30,lean:4,view:'working'},850,token);await closeGrip('right','sheet',token);hold(name,'right',rightPinch,0);}
async function fileReview(name,reviewId,item,token,retainedNote=false){
 if(!held[name])await pickRight(name,token);phase('Carrying the sheet to review');const y=A.review.y-Math.min(7,state.reviews.length)*2.7;
 await reach({right:{x:A.review.x+rightPinch.x,y:y+rightPinch.y,angle:-30}},{shiftX:180,lean:10,view:'right'},1450,token);
 detach(name);put(name,{visible:true,x:A.review.x,y,rotation:0,scale:1});await openGrip('right',token);hide(name);
 record('review.open',{item,reviewId,retainedNote,label:retainedNote?'Separate review note placed on the unresolved pile':'Flagged paper placed directly on the unresolved review pile'});
}
async function writePaper(token){
 phase('Picking up the pen');await reach({left:{x:665,y:607,angle:0},right:{...pointOnProp('pen',penPinch),angle:10}},{shiftX:-20,lean:4,view:'working'},1000,token);
 await closeGrip('right','pen',token);hold('pen','right',penPinch,A.restingPen.rotation);
 await movePose({leftGrip:'sheet',leftGripAmount:.7},200,token);
 const passes=$('#long-work').checked?8:1;
 for(let pass=0;pass<passes;pass++){
  phase('Considering the assignment with the pen clear of the paper');
  await reach({right:{x:800,y:564,angle:18}},{view:'thinking'},420,token);
  penPerformer=awareness;penProgress=0;penClear=true;if($('#working-personality').checked&&pass%3===0)cue('thought',{x:768});await tween(passes>1?3800:700,t=>{penProgress=t;},token);
  penClear=false;penProgress=null;penPerformer=null;cosmeticPenAngle=0;syncHeld();
  phase('Writing with the nib on the paper');
  for(let row=0;row<3;row++){
   // Land one stroke before the first endpoint so all four strokes move the nib.
   const nib={x:713,y:618+row*4},r=117*Math.PI/180,contact={x:nib.x-26*Math.cos(r),y:nib.y-26*Math.sin(r),angle:18};
   await reach({left:{x:665,y:607,angle:0},right:contact},{shiftX:-40,lean:4,view:'working'},350,token,t=>{held.pen.rotation=lerp(held.pen.rotation,117,t);syncHeld();});
   for(let stroke=0;stroke<4;stroke++){
    const x=720+stroke*7,nib={x,y:618+row*4+(stroke%2)*1.5};
    const strokeId=`nib-${pass}-${row}-${stroke}`;
    let priorNib={...propPoses.pen};
    await reach({right:{x:nib.x-26*Math.cos(r),y:nib.y-26*Math.sin(r),angle:18}},{},125,token,t=>{
     const nib=propPoses.pen,travel=Math.hypot(nib.x-priorNib.x,nib.y-priorNib.y);
     scene.addInkPoint(nib.x-A.writing.x,nib.y-A.writing.y,row,strokeId);
     if(travel>.02)cue('nib',{id:strokeId,x:nib.x});priorNib={...nib};
    });
   }
  }
 }
 penClear=false;cosmeticPenAngle=0;
 phase('Returning the pen to its resting place');
 const r=A.restingPen.rotation*Math.PI/180;await reach({right:{x:A.restingPen.x-26*Math.cos(r),y:A.restingPen.y-26*Math.sin(r),angle:10}},{shiftX:-20,lean:4},700,token,t=>{held.pen.rotation=lerp(117,A.restingPen.rotation,t);syncHeld();});
 detach('pen');put('pen',{visible:true,...A.restingPen,scale:1});await openGrip('right',token);await openGrip('left',token);
}
// The right hand supports the far half. In the native carrier pose the open
// end lies to viewer-left. These offsets rotate with the complete carrier.
const carrierSupport = {x:14,y:0};
function supportAt(center, angle=0) {
 const r=angle*Math.PI/180;
 return {x:center.x + carrierSupport.x*Math.cos(r),y:center.y + carrierSupport.x*Math.sin(r)};
}
async function loadCapsule(token) {
 const dock=A.capsuleDock, center=A.capsulePacking;
 const capOnDock={x:dock.x-30,y:dock.y};
 const mouth={x:center.x-30,y:center.y};
 const support={...supportAt(center),angle:15};
 const rollPinch={x:-25,y:0};
 phase('Holding the carrier and unscrewing its cap');
 await reach({right:{...supportAt(dock),angle:20},left:{...capOnDock,angle:-35}},
   {shiftX:118,lean:0,view:'working'},1050,token);
 await closeGrip('right','capsule',token);
 hold('capsule','right',carrierSupport,0);
 await closeGrip('left','capsule',token);
 scene.setCapsuleOpen(true);
 hold('cap','left',{x:0,y:0});
 await reach({left:{x:capOnDock.x-28,y:capOnDock.y-25,angle:-45}},{},500,token,
   t=>{held.cap.rotation=t*20;syncHeld();});
 phase('Setting the cap on the desk');
 await reach({left:{...A.capRest,angle:-30}},{},500,token,t=>{held.cap.rotation=20*(1-t);syncHeld();});
 detach('cap');
 put('cap',{visible:true,...A.capRest,rotation:0,scale:1});
 await openGrip('left',token);

 phase('Folding and rolling the finished sheet');
 await reach({left:{x:A.writing.x-45,y:A.writing.y-22,angle:0},right:support},
   {shiftX:20,lean:0,view:'working'},850,token);
 await closeGrip('left','sheet',token);
 const finishedRoll={x:A.writing.x+rollPinch.x,y:A.writing.y,angle:0};
 let rollSound=false;await reach({left:finishedRoll,right:support},{shiftX:15,lean:-10},850,token,t=>{scene.setPaperShape(t);if(t>0&&!rollSound){rollSound=true;cue('roll',{x:A.writing.x});}});
 await openGrip('left',token);
 await closeGrip('left','capsule',token);
 hold('paper','left',rollPinch);

 phase('Aligning the rolled result with the open carrier');
 // The right tip is 56 px ahead of the gripping fingers when held at -25.
 await reach({left:{x:mouth.x-56,y:mouth.y,angle:10},right:support},
   {shiftX:30,lean:0},850,token);
 phase('Sliding the result into the carrier');
 await reach({left:{x:center.x+rollPinch.x,y:center.y,angle:10},right:support},{},800,token,()=>{
   const leadingEdge=propPoses.paper.x+31;
   scene.setCapsuleLoaded((leadingEdge-mouth.x)/61);
 });
 hide('paper');
 scene.setCapsuleLoaded(1);
 await openGrip('left',token);

 phase('Picking up the cap');
 await reach({left:{...A.capRest,angle:-30}},{},500,token);
 await closeGrip('left','capsule',token);
 hold('cap','left',{x:0,y:0});
 phase('Closing the carrier');
 await reach({left:{...mouth,angle:10}},{},550,token,
   t=>{held.cap.rotation=15*Math.sin(Math.PI*t);syncHeld();});
 hide('cap');
 scene.setCapsuleOpen(false);
 cue('impact',{x:center.x});
 await openGrip('left',token);
}
async function playCycle(){
 if(observation)return;
 ++importRequest;
 pauseMotion();manualOverride=false;const token=epoch;
 if(state.activeItem!==null)record('sample.interrupted',{item:state.activeItem,label:'A new demonstration started after this sample was stopped'});
 setBusy(true);++runNumber;awareness=createAwareness({character,seed:runNumber});
 const item=`sample-${runNumber}`,reviewId=`review-${runNumber}`,outcome=$('#outcome').value;demoTitles.set('work:'+item,'Assignment '+runNumber);deskReset();choosePreset('');
 $('#sample-note').textContent={dispatch:'The sample will complete, load and send one result.',local:'The completed sheet will stay on the desk.',review:'This flagged sheet goes directly to the review pile.',split:'A safe result will be sent and a separate review note retained.'}[outcome];
 try{
  if(state.director)record('role',{role:'director',active:false,label:'Previous demonstration Director activity ended'});
  if(state.continuity)record('role',{role:'continuity',active:false,label:'Previous demonstration Continuity activity ended'});
  await movePose(presets.rest,650,token);phase('Assignment capsule travelling into INTAKE');detach('incoming',scene.propsLayer);
  let intakeSound=false,printerSound=false;
  await tween(1700,t=>{put('incoming',{visible:t<1,...routePoint(A.intakeRoute,t),scale:1});if(!intakeSound){intakeSound=true;cue('intake',{id:`intake-${item}`,x:A.intakeRoute[0][0],endX:A.intake.x});}},token,{linear:true});
  hide('incoming');phase('The intake prints a new assignment');record('intake',{item,flagged:outcome==='review',reviewRoute:outcome==='review',reviewId,label:outcome==='review'?'Flagged intake observed with an established review route':'New assignment received at INTAKE'});
  await tween(650,t=>{put('paper',{visible:true,x:A.intake.x,y:A.intake.y-22*(1-t),rotation:0,scale:1});if(!printerSound){printerSound=true;cue('printer',{id:`printer-${item}`,x:A.intake.x});}},token);
  phase('Reaching for the edge of the sheet');await reach({left:{x:A.intake.x+47,y:A.intake.y-22,angle:20}},{shiftX:-180,lean:-8,view:'left'},1300,token);
  await closeGrip('left','sheet',token);hold('paper','left',intakePinch,0);
  if(outcome==='review'){
   phase('Passing the flagged sheet directly to the other hand');await reach({left:{x:763,y:542}},{shiftX:-30,lean:0,view:'front',expression:'neutral'},1250,token);await reach({right:{x:746,y:533}},{},550,token);await closeGrip('right','sheet',token);hold('paper','right',rightPinch,0);await openGrip('left',token);await fileReview('paper',reviewId,item,token);record('role',{role:'director',active:true,label:'Director independently reviewing the flagged note'});await movePose(presets.rest,900,token);record('role',{role:'director',active:false,label:'Director activity ended; the review note remains unresolved'});
  }else{
   phase('Lifting and reading the assignment');await reach({left:{x:697,y:500},right:{x:788,y:564}},{shiftX:-64,lean:-2,view:'working'},1500,token,t=>{held.paper.rotation=-12*t;syncHeld();});
   record('work.started',{item,label:'Worker started reading the assignment'});await tween(850,()=>{},token);held.paper.startRotation=-12;await layPaper(token);await writePaper(token);
   record('work.completed',{item,label:'Work completed locally; sending is still separate'});
   if(outcome==='split'){
    phase('Preparing a separate review note');put('note',{visible:true,...A.writing,rotation:0,scale:1});await fileReview('note',reviewId,item,token,true);record('role',{role:'director',active:true,label:'Director activity observed on the separate review note'});
   }
   if(outcome==='local'){
    await pickRight('paper',token);phase('Placing the completed result in the holding area');await reach({right:{x:A.localResult.x+30,y:A.localResult.y-31,angle:5}},{shiftX:40,lean:8,view:'working'},950,token);detach('paper');put('paper',{visible:true,...A.localResult,rotation:0,scale:1});await openGrip('right',token);
   }else{
    await loadCapsule(token);phase('Carrying the closed capsule to the outbound tube');
    await reach({right:{...supportAt(A.outlet,-39),angle:-40}},{shiftX:180,lean:8,view:'right'},1600,token,t=>{held.capsule.rotation=-39*t;syncHeld();});
    detach('capsule',scene.propsLayer);put('capsule',{visible:true,...A.outlet,rotation:-39,scale:1});await openGrip('right',token);
    record('dispatch',{item,label:'One outbound dispatch observed at the tube release'});phase('Capsule travelling inside the outbound tube');
    const departurePose={...pose};let outletSound=false;
    await tween(1900,t=>{put('capsule',{visible:t<1,...routePoint(A.outboundRoute,t),scale:1});if(!outletSound){outletSound=true;cue('outlet',{id:`outlet-${item}`,x:A.outlet.x,endX:A.outboundRoute.at(-1)[0]});}if(t>.16){const k=smoothstep(Math.min(1,(t-.16)/.84));const returned={...departurePose,view:'right'};for(const key of Object.keys(presets.rest))if(typeof presets.rest[key]==='number'&&!['gazeX','gazeY','tilt'].includes(key))returned[key]=lerp(departurePose[key]??0,presets.rest[key],k);showPose(returned,false);}},token,{linear:true});hide('capsule');record('delivery',{item,label:'Delivery separately confirmed; no second departure'});
   }
   if(state.director)record('role',{role:'director',active:false,label:'Director activity ended independently'});
   await movePose(presets.rest,950,token);
  }
  record('idle',{label:'Worker explicitly idle; outstanding review membership preserved'});phase('At rest');idleStarted=animationTime;
  $('#sample-note').textContent=outcome==='review'?'The flagged sheet was filed without being completed or sent.':outcome==='local'?'The result is complete and still on the desk. No dispatch occurred.':outcome==='split'?'The safe result was sent once. Its separate review note remains.':'The result was completed, loaded and sent once. Delivery was a separate event.';
 }catch(error){if(error!==cancelled){console.error(error);phase('Contact needs correction — sample stopped');$('#activity').textContent=error.message;}}
 finally{if(token===epoch)setBusy(false);}
}

function userPose(next){pauseMotion();choosePreset('');showPose(next);phase('Manual pose');}
for(const b of all('[data-preset]'))b.addEventListener('click',()=>{pauseMotion();choosePreset(b.dataset.preset);const target={...presets[b.dataset.preset]};for(const h of Object.values(held)){target[h.side+'Grip']=pose[h.side+'Grip'];target[h.side+'GripAmount']=pose[h.side+'GripAmount'];}showPose(target);phase('Manual pose');});
for(const b of all('[data-view]'))b.addEventListener('click',()=>userPose({view:b.dataset.view,expression:'neutral',blink:false,gazeX:0,gazeY:0}));
for(const b of all('[data-expression]'))b.addEventListener('click',()=>userPose({expression:b.dataset.expression,blink:false}));
for(const input of all('[data-pose]'))input.addEventListener('input',()=>userPose({[input.dataset.pose]:Number(input.value)}));
$('#arm-depth').addEventListener('change',e=>userPose({armDepth:e.target.checked?'behind':'front',leftArmDepth:e.target.checked?'behind':'front',rightArmDepth:e.target.checked?'behind':'front'}));
for(const side of ['left','right'])$('#'+side+'-arm-depth').addEventListener('change',e=>userPose({[side+'ArmDepth']:e.target.checked?'behind':'front'}));
$('#gaze').addEventListener('change',e=>{const g={center:[0,0],left:[-1,0],right:[1,0],down:[0,1],up:[0,-1]}[e.target.value];userPose({gazeX:g[0],gazeY:g[1]});});
$('#reset-pose').addEventListener('click',()=>{pauseMotion();choosePreset('rest');const next={...presets.rest};for(const h of Object.values(held)){next[h.side+'Grip']=pose[h.side+'Grip'];next[h.side+'GripAmount']=pose[h.side+'GripAmount'];}showPose(next);phase('Manual pose');});
$('#blink').addEventListener('click',async()=>{pauseMotion();const token=epoch;showPose({blink:true});await tween(180,()=>{},token).catch(()=>{});if(token===epoch)showPose({blink:false});});
$('#play-cycle').addEventListener('click',playCycle);$('#stop-cycle').addEventListener('click',pauseMotion);
$('#pause-cycle').addEventListener('click',()=>{paused=!paused;sound.setPaused(paused);$('#pause-cycle').textContent=paused?'Resume':'Pause';updateDemoEventControls();trace('pause',{paused});});
function resetSample(){demoTitles.clear();++importRequest;pauseMotion();observation=null;state=createPreviewState();deskReset();showPose(presets.rest);choosePreset('rest');phase('At rest');renderState();setBusy(false);$('#source-status').textContent='Demonstration mode. No runtime connection.';$('#sample-note').textContent='Completion and sending are separate steps. Review slips persist until explicitly resolved.';}
$('#reset-preview').addEventListener('click',resetSample);
$('#preview-demo').addEventListener('click',()=>{if(observation){resetSample();return;}if(busy)return;$('#outcome').value=['dispatch','review','split','local'][runNumber%4];playCycle();});
$('#clear-review').addEventListener('click',()=>{if(observation)return;const reviewId=state.reviews[0];if(reviewId)record('review.closed',{reviewId,label:'This specific demonstration review slip was explicitly resolved'});});
$('#show-guides').addEventListener('change',e=>scene.setGuides(e.target.checked));$('#hide-art').addEventListener('change',e=>{svg.setAttribute('data-hide-character',String(e.target.checked));syncHeld();});
function motionPreferenceChanged(){
 if(!$('#reduced-motion').checked)return;
 sound.cancel();
 if(!paused&&!document.hidden&&!busy){clearIdlePose();clearSensory();if(motion.startsWith('Idle ·'))phase('At rest');}
}
$('#reduced-motion').addEventListener('change',motionPreferenceChanged);
motionPreference.addEventListener('change',e=>{$('#reduced-motion').checked=e.matches;motionPreferenceChanged();});
$('#idle-motion').addEventListener('change',e=>{clearIdlePose();if(e.target.checked){manualOverride=false;idleStarted=animationTime;}if(motion.startsWith('Idle ·'))phase('At rest');});
function showImported(text){const view=importObservations(JSON.parse(text));pauseMotion();observation=view;deskReset();showPose(presets.rest);phase('Settled imported observations — no live connection');renderState();setBusy(false);$('#source-status').textContent=`Imported ${view.source} / ${view.scope.run}. ${view.availability} file; facets are labeled separately. Run ${view.scope.run}, worker ${view.scope.worker}, queue ${view.scope.queue}. This is not a live connection; — means unknown. Last-known values retain their source sequence. Director: ${roleStatus(view,'director')}. Continuity: ${roleStatus(view,'continuity')}.`;}
$('#load-observations').addEventListener('click',()=>{++importRequest;try{showImported($('#observation-json').value);}catch(e){$('#source-status').textContent='Could not import: '+e.message;}});
$('#load-example').addEventListener('click',async()=>{const request=++importRequest;try{const response=await fetch('./fixtures/observations-example.json');if(!response.ok)throw new Error('Example unavailable');const text=await response.text();if(request!==importRequest)return;$('#observation-json').value=text;showImported(text);}catch(e){if(request===importRequest)$('#source-status').textContent=e.message;}});
$('#observation-file').addEventListener('change',async e=>{const request=++importRequest;try{const file=e.target.files[0];if(!file)return;if(file.size>2_000_000)throw new Error('Choose a sanitized JSON file under 2 MB');const text=await file.text();if(request!==importRequest)return;$('#observation-json').value=text;showImported(text);}catch(error){if(request===importRequest)$('#source-status').textContent='Could not import: '+error.message;}});
const roomNames={bright:'Bright studio',study:'Teal study'};
const artworkWarnings=new Map();
const missingActiveArtwork=new Set();
function artworkStatus(kind,selection){
 if(selection)artworkWarnings.set(kind,selection);else artworkWarnings.delete(kind);
 const fallback=$('#media-fallback');
 fallback.hidden=artworkWarnings.size===0;
 fallback.textContent=[...artworkWarnings].map(([scope,key])=>{
  const name=(scope==='character'?names:roomNames)[key];
  return name+' artwork could not load. Select '+name+' to retry.';
 }).join(' ');
}
svg.addEventListener('error',event=>{
 const image=event.target;
 if(image.localName!=='image')return;
 if(image.parentNode.localName==='defs'&&image.id&&![...svg.querySelectorAll('use')].some(use=>use.getAttribute('href')==='#'+image.id))return;
 const scope=image.closest('[data-layer]')?'character':'room';
 missingActiveArtwork.add(scope);
 artworkStatus(scope,scope==='character'?character:room);
},true);
function closePicker(){
 $('#character-options').hidden=true;
 $('#character-toggle').setAttribute('aria-expanded','false');
}
$('#character-toggle').addEventListener('click',()=>{const expanded=$('#character-toggle').getAttribute('aria-expanded')==='true';$('#character-toggle').setAttribute('aria-expanded',String(!expanded));$('#character-options').hidden=expanded;});
for(const b of all('[data-character]'))b.addEventListener('click',async()=>{
 const selected=b.dataset.character,request=++appearanceRequest;
 if(selected===character&&!missingActiveArtwork.has('character')){artworkStatus('character');closePicker();return;}
 let candidate;
 try{
  if(selected!=='pixel'&&!castModule)castModule=await import('./cast-rig.js');
  if(request!==appearanceRequest)return;
  candidate=stageCharacter(selected,castModule?.instantiateCastRig,svg.ownerDocument,'../assets/');
  const portrait=b.querySelector('img').src;
  await preloadArtwork([...candidate.images,portrait]);
  if(request!==appearanceRequest)return;
  candidate.rig.setPose(renderedPose);candidate.head?.setPose(renderedPose);
  candidate.mount(scene);
  for(const name of Object.keys(held))scene.placeProp(name,scene.deskPropsLayer);
  head?.destroy();rig.destroy();
  rig=candidate.rig;head=candidate.head;candidate=null;
  character=selected;awareness=createAwareness({character,seed:runNumber});
  syncHeld();syncPoseControls();sound.cancel();trace('appearance',{character});
  $('#character-name').textContent=names[character];$('h1').textContent=names[character]+'’s desk';$('#character-portrait').src=portrait;
  for(const choice of all('[data-character]'))choice.setAttribute('aria-pressed',String(choice===b));
  missingActiveArtwork.delete('character');artworkStatus('character');closePicker();
 }catch(error){if(request===appearanceRequest)artworkStatus('character',selected);}
 finally{candidate?.destroy();}
});
for(const b of all('[data-room]'))b.addEventListener('click',async()=>{
 const selected=b.dataset.room,request=++roomRequest;
 if(selected===room&&!missingActiveArtwork.has('room')){artworkStatus('room');return;}
 try{
  if(!environment){
   const mod=await import('./environment.js');
   if(request!==roomRequest)return;
   environment=mod.installEnvironment(svg,{assetBase:'../assets/'});
  }
  await preloadArtwork([environment.imageURL(selected)]);
  if(request!==roomRequest)return;
  environment.setRoom(selected);room=selected;
  for(const choice of all('[data-room]'))choice.setAttribute('aria-pressed',String(choice===b));
  sound.cancel();missingActiveArtwork.delete('room');artworkStatus('room');trace('appearance',{room});describeScene();
 }catch(error){if(request===roomRequest)artworkStatus('room',selected);}
});

sound.subscribe(status=>{
 const enabled=status.enabled,button=$('#sound-toggle');
 button.setAttribute('aria-pressed',String(enabled));button.textContent=enabled?'Sound on':'Sound off';
 $('#sound-status').textContent=status.failure?'Audio is unavailable in this browser. The workshop can continue silently; try Sound on again.':
  !enabled?'Sound is off.':status.context==='running'?'Workshop sounds enabled. Continuity uses a quieter cue.':'Audio is paused until the output resumes.';
});
$('#sound-toggle').addEventListener('click',()=>sound.setEnabled(!sound.enabled));
for(const input of all('[data-sound-gain]'))input.addEventListener('input',()=>sound.setGain(input.dataset.soundGain,Number(input.value)/100));
document.addEventListener?.('visibilitychange',()=>{sound.setHidden(document.hidden);lastFrame=null;trace('visibility',{hidden:document.hidden});});
async function demoIncoming(){
 if(!busy||paused||observation||state.phase!=='working'||extraIntakeBusy)return;
 const token=epoch,item=`overlap-${runNumber}-${++extraIntakeNumber}`;extraIntakeBusy=true;updateDemoEventControls();
 try{
  let intakeSound=false,printerSound=false;
  await tween(1700,t=>{put('incoming',{visible:t<1,...routePoint(A.intakeRoute,t),scale:1});if(!intakeSound){intakeSound=true;cue('intake',{id:`intake-${item}`,x:100,endX:A.intake.x});}},token,{linear:true});hide('incoming');
  demoTitles.set('work:'+item,'Incoming assignment '+extraIntakeNumber);
  record('intake',{item,queued:true,label:'Additional demonstration assignment received while the current paper remains in progress'});
  await tween(650,t=>{put('queued',{visible:true,x:A.intake.x,y:A.intake.y-22*(1-t),rotation:0,scale:1});if(!printerSound){printerSound=true;cue('printer',{id:`printer-${item}`,x:A.intake.x});}},token);
 }catch(error){if(error!==cancelled)console.error(error);}finally{if(token===epoch){extraIntakeBusy=false;updateDemoEventControls();}}
}
async function demoRole(role){
 if(!busy||paused||observation||state.phase!=='working'||state[role])return;
 const token=epoch;
 record('role',{role,active:true,consultation:role==='director',label:role==='director'?'Demonstration Director consultation began':'Demonstration Continuity activity observed'});
 try{await tween(role==='director'?1800:700,()=>{},token);if(token===epoch)record('role',{role,active:false,label:`Demonstration ${role} activity ended`});}catch(error){if(error!==cancelled)console.error(error);}
}
$('#demo-intake').addEventListener('click',demoIncoming);
$('#demo-director').addEventListener('click',()=>demoRole('director'));
$('#demo-continuity').addEventListener('click',()=>demoRole('continuity'));

// Quiet decoration is permitted only after an explicit idle event in this demo.
// Imported files remain settled: a saved idle observation is not fresh runtime proof.
function idleFrame(now){
 const dt=lastFrame===null?0:Math.min(60,Math.max(0,now-lastFrame));lastFrame=now;
 if(paused||document.hidden){requestAnimationFrame(idleFrame);return;}
 animationTime+=dt;
 const eligible=$('#idle-motion').checked&&!manualOverride&&!busy&&!observation&&state.phase==='idle'&&state.history.some(e=>e.type==='idle')&&!Object.keys(held).length;
 if(!busy&&!eligible){if(Object.keys(sensoryOverlay).length||idleApplied)clearSensory();requestAnimationFrame(idleFrame);return;}
 if(observation||manualOverride||(!busy&&(!eligible||$('#reduced-motion').checked)&&!Object.keys(sensoryOverlay).length&&!idleApplied)){requestAnimationFrame(idleFrame);return;}
 const sample=idlePose({character,elapsedSeconds:awareness.idleSeconds((animationTime-idleStarted)/1000),eligible,reducedMotion:$('#reduced-motion').checked});
 idleOverlay=sample?.pose??{};
 if(sample){idleApplied=true;if(idleLabel!==sample.label){idleLabel=sample.label;phase('Idle · '+sample.label);}}
 else if(idleApplied){idleApplied=false;idleLabel='';if(motion.startsWith('Idle ·'))phase('At rest');}
 const working=busy&&!observation&&state.phase==='working';
 const sensory=manualOverride||observation?{pose:{},label:null,penAngle:0}:awareness.sample({dtMs:dt,base:{...pose,...idleOverlay},target:targetForGaze(),eyeFrame:(head??rig).getGazeFrame?.(),working,cosmetic:$('#working-personality').checked,reducedMotion:$('#reduced-motion').checked,penHeld:!!held.pen,penClear,penProgress});
 sensoryOverlay=sensory.pose;cosmeticPenAngle=penClear?sensory.penAngle:0;
 if(penClear&&penPerformer!==null&&penPerformer!==awareness&&working&&held.pen&&$('#working-personality').checked&&!$('#reduced-motion').checked){
  cosmeticPenAngle=penPerformer.penAngleAt(penProgress);
 }
 if(behaviorLabel!==(sensory.label??'')){behaviorLabel=sensory.label??'';svg.dataset.behavior=behaviorLabel;trace('behavior',{behavior:behaviorLabel});}
 if(sensory.cue)cue(sensory.cue,{x:768});
 renderRig();
 requestAnimationFrame(idleFrame);
}
showPose(presets.rest);deskReset();renderState();phase('At rest');requestAnimationFrame(idleFrame);
window.pixelPreview=Object.freeze({sound,getState:()=>structuredClone(state),getPose:()=>({...pose}),getAnchors:()=>rig.getAnchors(),getObservation:()=>observation?structuredClone(observation):null,getMotion:()=>({phase:motion,busy,paused,character,room,held:structuredClone(held),props:structuredClone(propPoses)}),getSensory:()=>({renderedPose:structuredClone(renderedPose),behavior:behaviorLabel,penClear,cosmeticPenAngle,animationTime}),trace:()=>structuredClone(visualTrace)});
