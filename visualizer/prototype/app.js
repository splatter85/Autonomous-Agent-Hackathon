import {installReceivingEquipment,MACHINE_CHOICES,PIPE_CHOICES,RECEIVING_STYLE_PRESETS,DEFAULT_RECEIVING_STYLE_PRESET} from './receiving-equipment.mjs';
import {createReceivingDelivery} from './receiving-delivery.mjs';
import {arrivalFromObservation,createReceiptPresentation} from './receiving-arrivals.mjs';
import {createObservedPaper} from './observed-paper.mjs';
import {createIntakeLamp,paintIntakeLamp} from './intake-lamp.mjs';
import {observedDispatchFrame} from './observed-dispatch.mjs';
import {COURIER_VARIANTS} from './receiving-couriers.mjs';
import {createEntertainmentDirector,createDiscoveryJournal,createEncounterTracker,mountDiscoveryJournal,officeDiscovery} from './entertainment-director.mjs';
import {GROUNDED} from './grounded-office.mjs';
import {createDeskProps} from './desk-props.mjs';
import {createPresentationCamera} from './presentation-camera.mjs';
import {createPhysicalStatus} from './physical-status.mjs';
import {selectPresentationShot} from './presentation-shots.mjs';
import {samplePaperInspection,sampleMaintenance,PAPER_RUSTLE_PROGRESS,MAINTENANCE_DURATION_MS,MAINTENANCE_CUE_PROGRESS} from './desk-gestures.mjs';
import {deskSourceEligible,groundedOfficeSourceEligible,groundedOfficeCutEligible} from './desk-policy.mjs';
import {characterProgress,MOTION_STYLES,createPunctuationPolicy} from './character-audio-polish.mjs';
import {createAtmosphereDirector,createAtmosphereRenderer,ROOM_EVENTS,weatherChoices} from './atmosphere.mjs';
import {STAMP_REST,STAMP_GRIP,STAMP_INK_TRAVEL,stampContact,stampImpression,documentStroke,capsulePose,createMechanicalEffects,
 SONNY_PEN_ROTATION,SONNY_WRIST_ROTATION,SONNY_WRITING_DURATION,sonnyWriting} from './mechanical-polish.mjs';
import {createCountTracker,createScenePolish,createMicroActing,createPreferences,createCinema,duckDuration} from './polish.mjs';
import {mountSandboxControl} from './sandbox-control.mjs';
import {createScene,intakeSheetPose,projectIntakePoint,SCENE_ANCHORS as A} from './scene.js';
import {createPixelRig} from './pixel-rig.js';
import {createPixelHead} from './pixel-head.js';
import {createPreviewState,applyPreviewEvent,counters} from './preview-state.js';
import {createTimeline,demoTweenFrameDelta} from './animation-timeline.mjs';
import {mountScrubber} from './animation-scrubber.mjs';
import {solveContact,elbowOutward,pixelContact,propAtGrip,routePoint,smoothstep,penGripAtNib,
 PEN_PINCH as penPinch,writingPenAngles} from './motion.js';
import {createObservationState,importObservationText,MAX_OBSERVATION_BYTES,observationView} from './observations.js';
import {createIdlePerformance,ambientEvidence as idleEvidence,hardAmbientBoundary,applyHardAmbientBoundary,lifeEvidence,workPace} from './c18-idle.mjs';
import {projectDemoWork,projectObservedWorkPage,projectStatusWorkPage,OBSERVATION_PAGE_SIZE,compactWorkTitle,expandedWorkDetails,workRecordDetails} from './work-list.js';
import {projectDeskOrders,WORK_LIST_PATH} from './desk-orders.mjs';
import {mountDeskCalendar} from './desk-calendar.mjs';
import {createWorkshopSound} from './sound.js';
import {createAwareness} from './awareness.js';
import {stageCharacter,preloadArtwork,usesLocalArtworkFallback,CHARACTER_DISPLAY_NAMES as names} from './appearance.js';
import {installEnvironment,ROOM_CHOICES,DESK_CHOICES,TUBE_CHOICES} from './environment.js';
import {createLivingWorkshop} from './living-workshop.mjs';
import {readWorkerAttachments,attachmentSnapshot} from './worker-attachments.mjs';
import {createCountryWardrobe} from './country-wardrobe.mjs';
import {createAutomaticDj} from './automatic-dj.mjs';
import {createMusicPerformance} from './music-performance.mjs';
import {sampleSeatedGroove} from './worker-groove.mjs';
import {createObservationFeed,loadObservationSource} from './observation-feed.mjs';
import {anchorMusicVolume,mountUIStyle,createNativePreviewVolume} from './music-volume-control.mjs';
import {mountSceneChoiceTiles} from './scene-menu.mjs';
import {createSimArrivalClock} from './sim-arrival-clock.mjs';

// Explicit rehearsal mode is selected before any source, persistence or DJ startup.
const entryParams=new URLSearchParams(globalThis.location?.search??'');
const STUDIO_MODE=entryParams.get('studio')==='1';
const SIM_MODE=!STUDIO_MODE&&entryParams.get('sim')==='1';
let simArrivals=null, simJob=0;
if(SIM_MODE)document.documentElement.dataset.sim='true';
const studioTransport={paused:false,speed:1};
let studioRuntime=null,studioOverlay={},studioCameraOffset=0,studioCameraKind=null;
if(STUDIO_MODE){
 document.documentElement.dataset.studio='true';
 const style=document.createElement('style');
 style.textContent='html[data-studio],html[data-studio] body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#182421}html[data-studio] main{margin:0;padding:0;max-width:none;width:100%;height:100%}html[data-studio] main>:not(.workspace),html[data-studio] .workspace>:not(.stage-column),html[data-studio] .stage-column>:not(.stage-wrap),html[data-studio] .stage-wrap>:not(svg){display:none!important}html[data-studio] .workspace,html[data-studio] .stage-column{display:block;margin:0;padding:0;width:100%;height:100%}html[data-studio] .stage-wrap{margin:0;padding:0;width:100%;height:100%;border:0;border-radius:0;box-shadow:none}html[data-studio] #workstation{display:block;width:100%;height:100%;max-height:none;border:0;border-radius:0}';
 document.head.append(style);
}
function silentStudioDj(){
 const state={volume:0,status:'disabled',message:'Automatic soundtrack disabled in the test studio.',nextTrackAvailable:false,nextTrackPending:false};
 return {start(){},dispose(){},observe(){},duckFor(){},clearDuck(){},unlock(){},setVolume(){return 0;},requestNextTrack(){return false;},getBeatPhase(){return null;},getPerformancePlayback(){return null;},getAudibleTrack(){return null;},sampleMusicPulse(){return 0;},getState(){return {...state};},getVolume(){return 0;}};
}
const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
const uiLifetime=new AbortController();
if(!STUDIO_MODE){
 const stageFrame=$('.stage-wrap'),header=$('.page-header'),statusBar=$('.status-strip');
 anchorMusicVolume({control:$('.music-control'),frame:stageFrame,layoutAnchor:header,signal:uiLifetime.signal});
 // Fit the full camera to BOTH available axes. Read layout, not camera
 // nodes, so moving paper, characters and SVG effects cannot resize it.
 let queuedFit=0,lastFit;
 const visualViewport=globalThis.visualViewport;
 function fitStage(){
  queuedFit=0;
  const viewHeight=Math.min(innerHeight,visualViewport?.height??innerHeight);
  const top=stageFrame.getBoundingClientRect().top+scrollY;
  const style=getComputedStyle(stageFrame);
  const padding=(parseFloat(style.paddingTop)||0)+(parseFloat(style.paddingBottom)||0);
  const available=Math.max(viewHeight<350?40:76,Math.floor(viewHeight-top-statusBar.offsetHeight-padding-16));
  if(lastFit!==available){
   lastFit=available;stageFrame.style.setProperty('--workshop-scene-height',available+'px');
  }
 }
 const requestFit=()=>{if(!queuedFit)queuedFit=requestAnimationFrame(fitStage);};
 const fitObserver=globalThis.ResizeObserver ? new ResizeObserver(requestFit) : null;
 for(const element of [header,statusBar,stageFrame.parentElement])fitObserver?.observe(element);
 const fitOptions={passive:true,signal:uiLifetime.signal};
 globalThis.addEventListener('resize',requestFit,fitOptions);
 visualViewport?.addEventListener('resize',requestFit,fitOptions);
 uiLifetime.signal.addEventListener('abort',()=>{
  fitObserver?.disconnect();if(queuedFit)cancelAnimationFrame(queuedFit);
 },{once:true});
 requestFit();
}
function listen(target,type,callback,options={}){target?.addEventListener?.(type,callback,{...(typeof options==='boolean'?{capture:options}:options),signal:uiLifetime.signal});}
const svg=$('#workstation'),scene=createScene(svg,{assetBase:'../assets/'});
let rig=createPixelRig({...scene,assetBase:'../assets/'});
let head=createPixelHead(rig.headMount,{assetBase:'../assets/',neck:rig.getAnchors().neck,headWidth:rig.getAnchors().headWidth});
let character='pixel',room='bright',castModule=null;
const environment=installEnvironment(svg,{assetBase:'../assets/'});
const preferences=createPreferences(STUDIO_MODE?null:undefined),savedAppearance=preferences.get();
const polish=createScenePolish(svg,scene,A,routePoint),countTracker=createCountTracker(),microActing=createMicroActing();
let microOverlay={},musicHeadBob=0;
const musicPerformance=createMusicPerformance({parent:scene.officeLayer});
const musicGrooveFields=['leftShoulderLift','rightShoulderLift','shoulderRestDrop','torsoSway','headBob'];
let musicGroove=sampleSeatedGroove(null),musicGrooveSince=null,studioDance=null;
const hasMusicGroove=()=>musicGrooveFields.some(key=>musicGroove[key]);
const mechanical=createMechanicalEffects({tubeLayer:scene.tubeFxLayer,fixtureLayer:scene.fixtureFxLayer,anchors:A});
const atmosphere=createAtmosphereRenderer(svg),atmosphereDirector=createAtmosphereDirector();
const entertainmentDirector=createEntertainmentDirector();
let discoveryPanel;
const discoveryJournal=createDiscoveryJournal({storage:STUDIO_MODE?null:undefined,onChange:(state,event)=>discoveryPanel?.render(state,event)});
discoveryPanel=mountDiscoveryJournal({panel:$('#discovery-journal'),count:$('#discovery-count'),groups:$('#discovery-groups'),notice:$('#discovery-notice'),journal:discoveryJournal});
const encounter=createEncounterTracker({director:entertainmentDirector,journal:discoveryJournal,isVisible:()=>{
 if(STUDIO_MODE||document.hidden)return false;
 const box=svg.getBoundingClientRect(),w=Math.max(0,Math.min(innerWidth,box.right)-Math.max(0,box.left)),h=Math.max(0,Math.min(innerHeight,box.bottom)-Math.max(0,box.top));
 return box.width>0&&box.height>0&&w*h>=box.width*box.height*.25;
}});
function interruptEntertainment(workInterrupt=false){entertainmentDirector.interrupt(workInterrupt);atmosphereDirector.cancelEvent();encounter.clear();}
let atmosphereRoom=null,atmosphereStatus='',atmosphereEventAllowed=false;
function syncAtmosphereChoices(){
 if(atmosphereRoom===room)return;
 atmosphereRoom=room;
 const weatherSelect=$('#atmosphere-weather'),eventSelect=$('#atmosphere-event');
 const chosen=weatherSelect.value;
 weatherSelect.replaceChildren();
 for(const value of weatherChoices(room)){
  const option=document.createElement('option');option.value=value;
  option.textContent={auto:'Automatic',clear:'Clear',cloudy:room==='observatory'?'High cloud veil':'Passing clouds',rain:'Rain',snow:'Snow',storm:'Distant storm',rainbow:'Clearing rainbow'}[value];
  weatherSelect.append(option);
 }
 weatherSelect.value=weatherChoices(room).includes(chosen)?chosen:'auto';
 eventSelect.replaceChildren();
 for(const item of ROOM_EVENTS[room]||[]){const option=document.createElement('option');option.value=item.id;option.textContent=item.label;eventSelect.append(option);}
 atmosphereDirector.setPreview({time:$('#atmosphere-time').value,weather:weatherSelect.value});
}
function clearAtmosphere(){
 atmosphereDirector.suspend();atmosphere.clear();encounter.sample('window',null,null,animationTime);sound.setWeather(null);atmosphereEventAllowed=false;
 $('#preview-atmosphere-event').disabled=true;
 const text='Atmosphere paused or disabled. Work facts are unchanged.';
 if(atmosphereStatus!==text){atmosphereStatus=text;$('#atmosphere-status').textContent=text;}
}
function updateAtmosphere(dt,enabled,eventEligible){
 syncAtmosphereChoices();
 if(!enabled){clearAtmosphere();return;}
 const local=new Date(),localHour=local.getHours()+local.getMinutes()/60+local.getSeconds()/3600;
 const frame=atmosphereDirector.step({dt,room,enabled,eventEligible,localHour,automatic:false});
 const painted=atmosphere.draw(frame);
 if(painted||!frame?.event)encounter.sample('window',frame?.event?.id,frame?.event,animationTime);
 sound.setWeather(frame?.weather.sound??null,frame?.weather.soundStrength??0);
 for(const item of frame?.cues??[])cue(item.name,{...item,decorative:true});
 const rare=frame?.event;
 if(rare&&['meteor','satellite','fireflies'].includes(rare.id)&&rare.progress>=.40){
  const id='room-'+rare.id+'-'+rare.serial;
  if(id!==lastAtmospherePunctuation){lastAtmospherePunctuation=id;punctuate('wonder',id,eventEligible);}
 }
 atmosphereEventAllowed=!!frame&&eventEligible&&frame.weather.kind!=='storm'&&!frame.event;
 $('#preview-atmosphere-event').disabled=!atmosphereEventAllowed;
 if(frame){
  const hour=Math.floor(frame.light.hour),min=Math.floor((frame.light.hour-hour)*60);
  const clock=String(hour).padStart(2,'0')+':'+String(min).padStart(2,'0');
  const text='Decorative '+clock+' · '+frame.light.label+' · '+frame.weather.label+(frame.event?' · '+frame.event.label:'');
  if(atmosphereStatus!==text){atmosphereStatus=text;$('#atmosphere-status').textContent=text;}
 }
}
listen($('#atmosphere-enabled'),'change',()=>{if(!$('#atmosphere-enabled').checked){atmosphereDirector.cancelEvent();clearAtmosphere();}});
for(const id of ['atmosphere-time','atmosphere-weather'])listen($('#'+id),'change',()=>{
 atmosphereDirector.setPreview({time:$('#atmosphere-time').value,weather:$('#atmosphere-weather').value});
});
listen($('#preview-atmosphere-event'),'click',()=>{
 if(!atmosphereEventAllowed)return;
 entertainmentDirector.interrupt();
 atmosphereDirector.requestEvent($('#atmosphere-event').value,{preview:true});
});
const workshop=$('main'),cinemaButton=$('#cinema-toggle'),exitCinema=$('#exit-cinema');
mountUIStyle(workshop,$('#ui-style'),{signal:uiLifetime.signal});
const cowboyHatMode=$('#cowboy-hat-mode');
cowboyHatMode.value=savedAppearance.cowboyHat??'auto';
listen(cowboyHatMode,'change',()=>preferences.save({cowboyHat:cowboyHatMode.value}));
const cinema=createCinema({root:workshop,button:cinemaButton,preferences,signal:uiLifetime.signal});
const shellButtons=all('button[aria-controls$="-options"]').filter(button=>button.id.startsWith('show-'));
let openShellButton=null;
function closeShellOptions({restoreFocus=false}={}){
 if(!openShellButton)return;
 const button=openShellButton;
 $('#'+button.getAttribute('aria-controls')).hidden=true;
 button.setAttribute('aria-expanded','false');
 openShellButton=null;
 if(restoreFocus)button.focus();
}
for(const button of shellButtons){
 const panel=$('#'+button.getAttribute('aria-controls'));
 listen(button,'click',()=>{
  if(openShellButton===button){closeShellOptions();return;}
  closeShellOptions();
  openShellButton=button;
  panel.hidden=false;
  button.setAttribute('aria-expanded','true');
  const focusTarget=panel.id==='scene-options'
   ? panel.querySelector('details[open] > summary')??panel.querySelector('summary')
   : panel.querySelector('button:not(:disabled), select:not(:disabled), input:not(:disabled), a[href]');
  focusTarget?.focus();
 });
}
listen(document,'click',event=>{
 if(!openShellButton)return;
 const panel=$('#'+openShellButton.getAttribute('aria-controls'));
 if(!shellButtons.some(button=>button.contains(event.target))&&!panel.contains(event.target))closeShellOptions();
});
function leaveCinema(){
 cinema.set(false);
 $('#show-view').focus();
}
listen(cinemaButton,'click',()=>{
 if(workshop.classList.contains('workshop-cinema')){
  closeShellOptions();
  exitCinema.focus();
 }
});
listen(exitCinema,'click',leaveCinema);
listen(document,'keydown',event=>{
 if(event.key!=='Escape'||event.target.closest?.('#work-panel, #boss-calendar'))return;
 if(openShellButton)closeShellOptions({restoreFocus:true});
 else if(workshop.classList.contains('workshop-cinema'))leaveCinema();
 else return;
 event.preventDefault();event.stopImmediatePropagation();
},{capture:true});
const animationLab=$('#animation-lab'),previewButton=$('#show-preview');
listen(previewButton,'click',()=>{
 closeShellOptions();
 animationLab.open=!animationLab.open;
 if(animationLab.open){
  animationLab.querySelector('summary').focus({preventScroll:true});
  animationLab.scrollIntoView({block:'start'});
 }
});
listen(animationLab,'toggle',()=>previewButton.setAttribute('aria-expanded',String(animationLab.open)));
const sandboxControl=STUDIO_MODE||SIM_MODE?{dispose(){}}:mountSandboxControl({button:$('#sandbox-toggle'),status:$('#sandbox-status'),signal:uiLifetime.signal});
let pendingCharacter=null,appearanceLoading=false;
const motionPreference=matchMedia('(prefers-reduced-motion: reduce)');
$('#reduced-motion').checked=motionPreference.matches;
const basePose={leftShoulder:0,leftElbow:0,leftWrist:0,leftElbowInward:0,rightShoulder:0,rightElbow:0,rightWrist:0,rightElbowInward:0,writingElbowRoom:0,recline:0,lean:0,shiftX:0,armDepth:'front',leftArmDepth:'front',rightArmDepth:'front',leftGrip:'open',rightGrip:'open',leftGripAmount:0,rightGripAmount:0,view:'front',expression:'neutral',tilt:0,gazeX:0,gazeY:0,blink:false};
const presets={
 rest:{...basePose},
 working:{...basePose,lean:-2,leftShoulder:-35.8,leftElbow:41.5,leftWrist:-.5,rightShoulder:9,rightElbow:-4,rightWrist:4,view:'working',expression:'focused'},
 thinking:{...basePose,shiftX:-68,lean:-2,leftShoulder:-1.4,leftElbow:-84.1,leftWrist:-5.4,rightShoulder:-5,rightElbow:4,view:'thinking',expression:'focused'},
 relaxed:{...basePose,recline:18,lean:4,leftShoulder:12,leftElbow:-12,rightShoulder:-12,rightElbow:12,expression:'sleepy'}
};
let pose={...basePose},state=createPreviewState(),observation=null,epoch=0,runNumber=0,eventNumber=0,busy=false;
let held={},propPoses={},motion='At rest',idleStarted=0,paused=false,importRequest=0;
let attachedSource=null,observationFeed=null,feedStatus=null;
const observedPaper=createObservedPaper(A);
const celebratedDispatches=new Set();
let observedCompletionCount=0;
let focusProp=null,contactOverlay=null;
let observedPaperStage='empty',observedPaperItem=null,observedPaperParked=false,observedDispatchPhase=null,observedPaperPose={},observedPen=null;
function paperOwnsForeground(){return ['handoff','writing','return-pen','dispatch'].includes(observedPaperStage);}
const feedLabels={connecting:'Connecting',current:'Current',stale:'Last known',unavailable:'Unavailable'};
let manualOverride=false,idleApplied=false,idleLabel='';
const sound=createWorkshopSound(),punctuation=createPunctuationPolicy();
let lastAtmospherePunctuation=null;
let awareness=createAwareness({character,seed:1}),sensoryOverlay={},idleOverlay={},renderedPose={...basePose};
let animationTime=0,lastFrame=null,penClear=false,penDown=false,penProgress=null,cosmeticPenAngle=0,cueNumber=0,appearanceRequest=0,roomRequest=0;
let behaviorLabel='',extraIntakeBusy=false,extraIntakeNumber=0;
let penPerformer=null;
const activeRoleOccurrences=new Map();
const stampedReviewIds=new Set();
let presentationClock=0,workPage=0,workFacet='all',workInspectOpen=false,workReturnTarget=null;
let deskOrders=null,deskOrdersTimer=null,deskOrdersRequest=0,deskOrdersFailures=0;
const deskCards=new Map();
const DESK_ORDERS_POLL_MS=2000,DESK_ORDERS_STALE_AFTER=3;
const expandedWork=new Set();
let disposed=false,lifeOverlay={},workshopPressure=0,demoGeneration=0,demoProjectionSequence=0,lastDemoHeartbeat=0,demoTransport='idle';
const life=createLivingWorkshop({scene,svg,onCue:(name,options)=>cue(name,options),onCancelCue:()=>sound.cancelDecorative(),onCancelStory:prefix=>sound.cancelByPrefix(prefix)});
const countryWardrobe=createCountryWardrobe({scene});
let wardrobeOverlay={},wardrobeBasePose=null,studioWardrobe=null;
const deskProps=createDeskProps({scene,onCue:(name,options)=>cue(name,options)});
let deskOverlay={},maintenance=null,deskReturn=null,deskSerial=0,deskActionKey='';
const idlePerformance=createIdlePerformance({scene,restingPen:A.restingPen,putPen:p=>put('pen',p),onCue:({cue:name,position,...event})=>cue(name,{...event,x:position?.x})});
const nativeSimVolume=SIM_MODE?createNativePreviewVolume('sim'):null;
const dj=STUDIO_MODE?silentStudioDj():createAutomaticDj({storage:nativeSimVolume?.storage,onStatus(status){
 const control=$('#music-volume');
 if(control){control.value=Math.round(status.volume*100);$('#music-volume-value').value=Math.round(status.volume*100)+'%';$('#music-status').textContent=status.message;}
 const next=$('#music-next');
 if(next)next.disabled=!status.nextTrackAvailable;
}});
const visualTrace=[];
let receivingSample=null,receivingOverlay={},receivingSerial=0,lastReceivingAcknowledgment=null;
const presentingIntake=createReceiptPresentation({onStart:observedPaper.deliveryStarted,onEnd:observedPaper.deliveryEnded});
const intakeDeliveryPending=item=>presentingIntake.pending(item);
const sampleIntakeLamp=createIntakeLamp();
let intakeLamp=null;
function drawIntakeActivity(){
 if(STUDIO_MODE)return;
 intakeLamp??=svg.querySelector('[data-indicator="intake-lamp"]');
 if(!intakeLamp)return;
 paintIntakeLamp(intakeLamp,sampleIntakeLamp({source:attachedSource,status:feedStatus,observation,state,epoch,
  hidden:document.hidden||$('#hide-art').checked,reduced:$('#reduced-motion').checked,
  deliveryPending:intakeDeliveryPending}));
}
const receivingEquipment=installReceivingEquipment(svg);
const receiving=createReceivingDelivery({scene,equipment:receivingEquipment,
 onTravel:p=>travelCapsule('intake',p),
 onCue:(name,options)=>cue(name,options),
 onStatus:text=>{const output=$('#receiving-status');output.textContent=text;output.hidden=!text;},
 onPhase:sample=>trace('receiving.phase',sample)
});
function clearReceiving(reason,{forget=false}={}){
 presentingIntake.clear();
 sound.cancelByPrefix('receiving-');
 receiving.reset(reason,{forget});receivingSample=null;
 const had=Object.keys(receivingOverlay).length>0;receivingOverlay={};
 if(had)renderRig();
}
async function demonstrateReceipt(item,route,token){
 const request=receiving.offer({id:'demo-'+demoGeneration+'-'+item,item,route,mode:'demo'});
 const result=await request.done;
 // Room and motion preference changes may dismiss the cosmetic arrival while
 // the same demonstration remains valid. Stop, reset and stale epochs must
 // still cancel the work rather than manufacture a receipt.
 if(token!==epoch||(!result.completed&&!['room-change','reduced-motion','appearance-hidden','hidden','pagehide'].includes(result.reason)))throw cancelled;
}
// Standalone lab and studio receipts own a disposable preview sheet. The
// normal demonstration and the live source each print their own order sheet.
let previewPrintSerial=0;
function previewReceipt(receipt){
 const offer=receiving.offer(receipt);
 if(!offer.accepted||receipt.route!=='email')return offer;
 const token=epoch;
 const done=offer.done.then(async result=>{
  if(!result.completed||token!==epoch||observation||disposed)return result;
  const serial=++previewPrintSerial;
  try{
   scene.placeProp('queued',scene.intakePaperLayer);
   cue('printer',{id:'preview-print-'+receipt.id,x:A.intake.x});
   await tween(950,t=>{
    if(serial!==previewPrintSerial)throw cancelled;
    put('queued',{visible:true,...intakeSheetPose(A.intake,state.queued.length,t),scale:1});
   },token);
   await tween(450,()=>{},token);
   return result;
  }catch(error){
   if(error!==cancelled)throw error;
   return {completed:false,reason:'interrupted'};
  }finally{
   if(serial===previewPrintSerial&&token===epoch)hide('queued');
  }
 });
 return {...offer,done};
}
function trace(kind,detail={}){visualTrace.push({kind,epoch,visualMs:performance.now(),animationMs:animationTime,...detail});if(visualTrace.length>5000)visualTrace.splice(0,1000);}
function cue(name,options={}){
 const id=options.id??`cue-${++cueNumber}`,visualMs=performance.now(),reduced=$('#reduced-motion').checked;
 trace('cue',{name,id});
 const played=sound.cue(name,{epoch,id,character,reduced,visualMs,room,desk:svg.dataset.desk,tube:svg.dataset.tube,...options});
 if(played)dj.duckFor(name.startsWith('motif-')?1050:duckDuration(name,options.decorative));
 return played;
}
function punctuate(kind,id,allowed=true){
 const eligible=allowed&&$('#office-life').checked&&!paused&&!document.hidden&&!$('#reduced-motion').checked&&sound.enabled;
 const music=Boolean(dj.getAudibleTrack?.());
 const name=punctuation.consider({id,kind,now:animationTime,eligible,music});
 if(name)cue(name,{id:'punctuation-'+id,x:768,intensity:.72,decorative:true});
}

// Presentation reads witnessed animation only; it never writes work or discoveries.
let presentationCamera=createPresentationCamera();
const statusButtons=all('[data-status-target]');
const physicalStatus=createPhysicalStatus({svg,container:$('.stage-wrap'),buttons:statusButtons});
// The normal Viewer stays wide. Studio may explicitly rehearse a closeup.
let autoCinematics=false,presentationWork=null;
let presentationPointer=null,presentationReleaseAt=Infinity,presentationHover=false;
function presentationReduced(){return motionPreference.matches||$('#reduced-motion').checked;}
function syncPresentationControl(){
 const button=$('#auto-cinematics'),reduced=presentationReduced();
 button.hidden=!STUDIO_MODE;
 button.setAttribute('aria-pressed',String(autoCinematics));
 button.textContent=autoCinematics?(reduced?'Auto closeups paused':'Auto closeups on'):'Auto closeups off';
 button.title=reduced?'Automatic closeups pause for reduced motion.':autoCinematics?'Occasional closeups. Turn off to keep the wide view.':'Turn on occasional closeups during work and quiet desk moments.';
}
function applyPresentation(frame){
 const viewBox=STUDIO_MODE&&studioRuntime?studioRuntime.viewBox(frame.viewBox):frame.viewBox;
 const changed=svg.getAttribute('viewBox')!==viewBox;
 if(changed)svg.setAttribute('viewBox',viewBox);
 if(svg.dataset.cameraPhase!==frame.phase||svg.dataset.cameraShot!==(frame.shot??'')){
  svg.dataset.cameraPhase=frame.phase;svg.dataset.cameraShot=frame.shot??'';
  trace('camera.phase',{phase:frame.phase,shot:frame.shot,occurrence:frame.occurrence,reason:frame.reason});
 }
 // The existing HTML button must use this frame's world-to-screen transform.
 if(changed){syncDeskAction(deskSnapshot());physicalStatus.project();}
}
function interruptPresentation(reason,{force=false}={}){
 presentationPointer=null;presentationReleaseAt=Infinity;presentationHover=false;
 // Ordinary input while already wide does not restart the initial quiet dwell.
 if(force||presentationCamera.snapshot().phase!=='wide')applyPresentation(presentationCamera.reset(animationTime,reason));
}
function physicalPresentationTarget(target){return target?.closest?.('#desk-object-action,[data-desk-prop],[data-status-target]');}
function presentationInteraction(){const button=$('#desk-object-action');return presentationPointer!==null||!!presentationHover||!button.hidden&&document.activeElement===button||!!document.activeElement?.matches?.('[data-status-target]');}
function updatePresentation({ambientIdle=false,officeQuiet=false}={}){
 if(presentationPointer!==null&&animationTime>=presentationReleaseAt)interruptPresentation('pointer-release');
 const enabled=STUDIO_MODE&&autoCinematics&&!presentationReduced()&&!disposed&&!paused&&!document.hidden&&!manualOverride&&!appearanceLoading&&!workInspectOpen&&missingActiveArtwork.size===0&&demoTransport!=='stopped'&&!$('#hide-art').checked&&
  (observation||!state.director&&!state.continuity&&!extraIntakeBusy)&&
  (!observation&&!attachedSource||!!attachedSource&&feedStatus==='current'&&deskSourceReady());
 const safeWork=enabled&&busy&&!observation&&!extraIntakeBusy&&presentationWork&&workPace({demoState:state})===1&&held.pen&&propPoses.pen?.visible&&propPoses.paper?.visible&&!held.paper?presentationWork:null;
 const desk=enabled&&!busy?deskSnapshot():null;
 const windowEvent=enabled&&!busy&&ambientIdle&&officeQuiet&&!desk&&!idlePerformance.ownsPen?atmosphere.snapshot()?.event:null;
 const receivingVisit=enabled&&!extraIntakeBusy&&!held.paper&&!held.pen&&officeQuiet?receivingSample:null;
 let shot=enabled?selectPresentationShot({character,room,work:safeWork,desk,receiving:receivingVisit,windowEvent}):null;
 if(STUDIO_MODE&&studioCameraKind&&shot?.kind!==studioCameraKind)shot=null;
 applyPresentation(presentationCamera.step(animationTime+studioCameraOffset,{character,room,enabled,shot,interactionActive:presentationInteraction()}));
}
listen($('#auto-cinematics'),'click',()=>{
 if(!STUDIO_MODE)return;
 autoCinematics=!autoCinematics;syncPresentationControl();
 interruptPresentation('preference',{force:true});
});
listen(document,'pointerdown',event=>{
 if(physicalPresentationTarget(event.target)){presentationPointer=event.pointerId;presentationReleaseAt=Infinity;}
 else interruptPresentation('pointer');
},{capture:true});
listen(document,'pointerup',event=>{
 // Click activation follows pointerup. Retain its coordinates through that event;
 // a drag with no click is released on the existing animation clock.
 if(event.pointerId===presentationPointer)presentationReleaseAt=animationTime+100;
},{capture:true});
listen(document,'pointercancel',()=>interruptPresentation('pointer-cancel'),{capture:true});
listen(document,'click',event=>{
 if(physicalPresentationTarget(event.target)||presentationPointer!==null)interruptPresentation('activation');
});
for(const button of [$('#desk-object-action'),...statusButtons]){
 listen(button,'pointerenter',()=>{presentationHover=button;});
 listen(button,'pointerleave',()=>{if(presentationHover===button)presentationHover=false;if(presentationPointer===null&&document.activeElement!==button)interruptPresentation('pointer-leave');});
 listen(button,'blur',()=>interruptPresentation('focus-release'));
}
listen(document,'keydown',event=>{
 if(physicalPresentationTarget(event.target)&&(event.key==='Enter'||event.key===' '))return;
 interruptPresentation('keyboard');
},{capture:true});
listen(document,'focusin',event=>{if(!physicalPresentationTarget(event.target)&&!(presentationPointer!==null&&event.target===svg))interruptPresentation('focus');});
listen(document,'wheel',()=>interruptPresentation('scroll'),{passive:true,capture:true});
listen(document,'input',()=>interruptPresentation('control'));
listen(document,'change',()=>interruptPresentation('control'));
listen(globalThis.window,'blur',()=>interruptPresentation('window-blur'));
listen(globalThis.window,'resize',()=>{interruptPresentation('resize');syncDeskAction(deskSnapshot());physicalStatus.project({force:true});});
const statusResizeObserver=globalThis.ResizeObserver?new ResizeObserver(()=>{physicalStatus.project({force:true});syncDeskAction(deskSnapshot());}):null;
statusResizeObserver?.observe($('.stage-wrap'));
syncPresentationControl();

function getWorkerAttachments(){return readWorkerAttachments(rig,head,character);}
function syncDeskPopCount(){
 const count=life.snapshot().deskPops,label=count?'Desk pops '+count:'',output=$('#desk-pop-count');
 if(output.textContent!==label)output.textContent=label;
}
function solveWorkerContact(side,target,base=pose,options){
 const native=rig.solveDecorativeContact?.(side,{angle:0,...target});
 return native?{...native,pose:{[side+'Contact']:{...native.contact}}}:solveContact(side,target,base,options);
}
function renderRig(){
 renderedPose={...pose,...idleOverlay,...sensoryOverlay,...microOverlay,...wardrobeOverlay,...lifeOverlay,...deskOverlay,...receivingOverlay,...observedPaperPose,...studioOverlay,...musicGroove,...contactOverlay,headBob:Math.max(musicHeadBob,musicGroove.headBob??0)};
 if(contactOverlay)renderedPose.idleHeadY=0;
 rig.setPose(renderedPose);head?.setPose(renderedPose);syncHeld();
 if(observedPen){
  const pinched=observedPaperPose.rightGripAmount===1&&svg.dataset.hideCharacter!=='true';
  scene.placeProp('pen',pinched?rig.getGripLayer('right'):scene.deskPropsLayer);
  put('pen',{visible:true,scale:1,...(pinched?propAtGrip(rig.getGripPose('right'),{point:penPinch,rotation:observedPen.rotation}):observedPen)});
 }
 const attachments=getWorkerAttachments(),right=attachments?.right;
 countryWardrobe.updateContacts(attachments);
 life.updateContacts(right?.grip,right?.layer,attachments);syncDeskPopCount();
 idlePerformance.updateContact(right?.grip,right?.layer);deskProps.updateContact(right?.grip,right?.layer);
 scene.setCastContact?.(rig.getAnchors(),renderedPose,$('#hide-art').checked);
}
function cancelWardrobe(){countryWardrobe.cancel();wardrobeOverlay={};wardrobeBasePose=null;studioWardrobe=null;}
function wardrobeSnapshot(){return studioWardrobe?{...countryWardrobe.snapshot(),elapsedMs:Math.max(0,animationTime-studioWardrobe.start),error:studioWardrobe.error??null}:null;}
function cancelLife({preserveDesk=false,workInterrupt=false,preserveAmbientDue=workInterrupt}={}){
 const hadGroove=hasMusicGroove();
 clearDance(workInterrupt?'work-priority':'interruption');
 if(hadGroove)renderRig();
 interruptEntertainment(preserveAmbientDue);
 const visible=Object.keys(lifeOverlay).length>0||Object.keys(deskOverlay).length>0||Object.keys(wardrobeOverlay).length>0;
 const keepHat=(preserveDesk||workInterrupt)&&countryWardrobe.snapshot().state==='worn'&&
  (!observation||!!attachedSource&&feedStatus==='current'&&observation.quality.activity==='current');
 if(!keepHat)cancelWardrobe();
 life.cancel({retire:workInterrupt});lifeOverlay={};
 if(!preserveDesk)cancelDesk();if(visible)renderRig();
}
function wantsCowboyHats(){
 if(STUDIO_MODE)return !!studioWardrobe&&animationTime-studioWardrobe.start<6200;
 return cowboyHatMode.value==='on'||(cowboyHatMode.value==='auto'&&dj.getAudibleTrack?.()?.country===true);
}
function sampleWardrobe({ambientIdle,handsFree,deskActive,lastOffice,lastWindow,reduced}){
 const before=countryWardrobe.snapshot(),elapsed=studioWardrobe?animationTime-studioWardrobe.start:0;
 const manualHat=cowboyHatMode.value,wanted=wantsCowboyHats();
 const blocked=disposed||paused||document.hidden||manualOverride||reduced||presentationReduced()||
  demoTransport==='stopped'||appearanceLoading||(!$('#office-life').checked&&manualHat!=='on')||
  (!!observation&&(!attachedSource||feedStatus!=='current'||observation.quality.activity!=='current'))||
  (STUDIO_MODE&&!studioWardrobe);
 const free=ambientIdle&&!busy&&handsFree&&!deskActive&&!receivingSample&&!idlePerformance.ownsPen&&
  !lastOffice.foreground&&!lastOffice.background&&!lastOffice.reaction&&!lastOffice.pending&&lastOffice.scoreboard?.phase==='absent'&&!lastWindow?.event;
 const canHandle=free&&(before.handling||deskPoseSettled()&&Math.abs(renderedPose.recline??0)<.05);
 if(canHandle&&!blocked&&(before.handling||wanted&&before.state==='absent'||!wanted&&before.state==='worn')){
  clearMusicMotion({render:false});
  if(!wardrobeBasePose){renderRig();wardrobeBasePose={...renderedPose,headBob:0};}
 }
 const frame=countryWardrobe.sample(animationTime,{wanted,blocked,canHandle,character,
  basePose:wardrobeBasePose??pose,attachments:getWorkerAttachments(),resolveContact:solveWorkerContact});
 if(frame.handling){
  idlePerformance.cancel();idleOverlay={};sensoryOverlay={};microOverlay={};idleApplied=false;
  wardrobeOverlay={...wardrobeBasePose,...frame.pose};
 }else{wardrobeOverlay={};wardrobeBasePose=null;}
 if(before.handling||frame.handling||before.state!==frame.state)renderRig();
 if(studioWardrobe){
  if(frame.state!=='absent')studioWardrobe.started=true;
  if(elapsed>1000&&!studioWardrobe.started)studioWardrobe.error='The cowboy hat could not reach this Worker’s crown.';
  if(elapsed>=10000&&frame.state==='absent'&&studioWardrobe.started)studioWardrobe=null;
 }
 return countryWardrobe.snapshot();
}
function deskSourceReady(){return !paperOwnsForeground()&&deskSourceEligible({observation,attached:!!attachedSource,feedCurrent:feedStatus==='current',demoState:state});}
function groundedSourceReady(){return !paperOwnsForeground()&&groundedOfficeSourceEligible({observation,attached:!!attachedSource,feedCurrent:feedStatus==='current',demoState:state});}
function interruptGrounded(){
 if(life.interruptGrounded()){lifeOverlay={};encounter.sample('office',null,null,animationTime);renderRig();}
}
function choreographyRolesQuiet(){
 return observation?['director','continuity'].every(key=>observation.quality[key]==='current'&&observation[key]===false):!state.director&&!state.continuity;
}
// Reuse the bounded persisted discovery count; previews never advance a story.
function comedyVariant(kind){return (discoveryJournal.snapshot().entries[kind]?.count??0)%2;}
function deskAllowed(){return life.snapshot().scoreboard.phase==='absent'&&!countryWardrobe.snapshot().handling&&!disposed&&!receivingSample&&!busy&&!paused&&!document.hidden&&!manualOverride&&!appearanceLoading&&demoTransport!=='stopped'&&$('#office-life').checked&&!$('#reduced-motion').checked&&!Object.keys(held).length&&deskSourceReady();}
function deskPoseSettled(){return ['leftShoulder','leftElbow','leftWrist','rightShoulder','rightElbow','rightWrist','lean','recline','shiftX'].every(key=>Math.abs((renderedPose[key]??0)-(pose[key]??0))<=2);}
function deskSnapshot(){return deskProps.snapshot()??(maintenance?{id:maintenance.id,kind:'wrist-check',preview:maintenance.preview,character,stage:maintenance.stage,progress:maintenance.progress,visible:true,canInteract:false,owner:'robot'}:deskReturn?{kind:'wrist-check',stage:'interrupt-return',interrupted:true,visible:true,canInteract:false}:null);}
function syncDeskAction(task){
 const button=$('#desk-object-action'),visible=!!task?.canInteract&&deskAllowed();
 if(!visible){if(!button.hidden){if(document.activeElement===button)svg.focus({preventScroll:true});button.hidden=true;}deskActionKey='';return;}
 const label=task.kind==='desk-top'?'Give the spinning top a gentle nudge':'Gently bob the rubber duck';
 if(deskActionKey!==task.id){button.setAttribute('aria-label',label);button.title=label;deskActionKey=task.id;}
 button.hidden=false;
 if(task.position){
  const matrix=svg.getScreenCTM(),parent=button.offsetParent;
  if(matrix&&parent){const point=new DOMPoint(task.position.x,task.position.y).matrixTransform(matrix),box=parent.getBoundingClientRect();button.style.left=(point.x-box.left-parent.clientLeft)+'px';button.style.top=(point.y-box.top-parent.clientTop)+'px';}
 }
}
function cancelDesk(){deskProps.cancel();maintenance=null;deskReturn=null;deskOverlay={};syncDeskAction(null);encounter.sample('desk',null,null,animationTime);}
function interruptDesk(){
 const current=deskSnapshot();if(current&&!current.interrupted){sound.cancelDecorative();entertainmentDirector.interrupt();}
 if(maintenance){deskReturn={from:{...deskOverlay},at:animationTime};maintenance=null;}
 deskProps.interrupt(animationTime);syncDeskAction(null);encounter.sample('desk',null,null,animationTime);
}
function beginDesk(kind,{id='desk-preview-'+(++deskSerial),preview=false,variant}={}){
 const office=life.snapshot();
 if(!deskAllowed()||!deskPoseSettled()||deskSnapshot()||office.foreground||office.background||office.reaction||office.pending||atmosphere.snapshot()?.event||idlePerformance.ownsPen)return false;
 // Capture the visible starting pose so a natural idle gesture never jumps.
 const frozen={...renderedPose};idlePerformance.cancel();idleOverlay={};sensoryOverlay={};microOverlay={};idleApplied=false;
 if(kind==='wrist-check')maintenance={id,preview,basePose:frozen,at:animationTime,progress:0,stage:'raise',cued:false};
 else if(!deskProps.begin(kind,animationTime,{id,preview,character,basePose:frozen,variant:variant??(preview?0:comedyVariant(kind))}))return false;
 trace('desk.begin',{id,propKind:kind,preview});return true;
}
function sampleDesk(){
 const wasActive=!!deskSnapshot();
 if(wasActive&&!deskAllowed())interruptDesk();
 deskOverlay=deskProps.sample(animationTime,pose)??{};
 if(maintenance){
  const task=maintenance,p=Math.min(1,(animationTime-task.at)/MAINTENANCE_DURATION_MS),sample=sampleMaintenance({character,progress:p,basePose:task.basePose});
  task.progress=p;task.stage=sample.stage;deskOverlay=sample.pose;
  if(!task.cued&&p>=MAINTENANCE_CUE_PROGRESS){task.cued=true;if(p<1)cue('joint-check',{id:task.id+'-joint',x:rig.getGripPose('right').x,decorative:true});}
  if(p>=1){maintenance=null;deskOverlay={};}
 }else if(deskReturn){
  deskOverlay={};
  const t=smoothstep(Math.min(1,(animationTime-deskReturn.at)/350));
  for(const [key,value] of Object.entries(deskReturn.from))deskOverlay[key]=typeof value==='number'?lerp(value,typeof pose[key]==='number'?pose[key]:0,t):t<1?value:pose[key];
  if(t>=1){deskReturn=null;deskOverlay={};}
 }
 if(wasActive||deskSnapshot())renderRig();
 const task=deskSnapshot();
 encounter.sample('desk',task&&!task.interrupted?task.kind:null,task&&!task.interrupted?task:null,animationTime);
 syncDeskAction(task);return !!task;
}
function interactDesk(){
 const task=deskProps.snapshot();
 if(!deskAllowed()||!task?.canInteract)return false;
 const changed=deskProps.interact(animationTime);
 if(changed){trace('desk.interact',{id:task.id,propKind:task.kind,preview:task.preview});syncDeskAction(deskProps.snapshot());}
 return changed;
}
listen($('#desk-object-action'),'click',interactDesk);
listen(svg,'click',event=>{if(event.target.closest?.('[data-desk-prop]'))interactDesk();});
function clearDance(reason='interruption'){
 musicPerformance.cancel(reason);musicGroove=sampleSeatedGroove(null);musicGrooveSince=null;
}
function clearMusicMotion({render=true}={}){
 dj.sampleMusicPulse?.(false);const changed=musicHeadBob||hasMusicGroove();
 musicHeadBob=0;musicGroove=sampleSeatedGroove(null);musicGrooveSince=null;if(changed&&render)renderRig();
}
function performanceSnapshot(){
 const state=musicPerformance.snapshot();
 if(!studioDance)return {...state,worker:{...musicGroove}};
 return {...state,active:state.active||studioDance.kind!=='ensemble'&&!studioDance.done,
  phase:studioDance.kind==='worker-working'?motion:studioDance.kind==='worker-idle'?'Seated sway':state.phase,
  rehearsal:studioDance.kind,elapsedMs:animationTime-studioDance.start,worker:{...musicGroove},synthetic:true};
}
function studioPlayback(task,time){
 const position=Math.max(0,(time-task.start)/1000);
 return {trackId:'studio-choreography',deckId:task.id,genre:task.genre,position,beat:position*2,bpm:120,confidence:1,playing:true};
}
function beginStudioDance(args={}){
 const kind=args.kind??'ensemble',genre=args.genre??'boy-band';
 if(!['ensemble','worker-idle','worker-working','interrupt-work'].includes(kind))throw new Error('Unknown dance rehearsal.');
 for(const [key,allowed]of [['count',[1,2,3,4]],['formation',['line','chevron','stagger']],['entrance',['left','right','split']]])
  if(args[key]!==undefined&&!allowed.includes(args[key]))throw new Error('Unknown dance '+key+'.');
 clearDance('rehearsal');studioDance=null;
 if(kind==='worker-working'){
  $('#outcome').value='local';$('#long-work').checked=false;
  const done=playCycle();
  studioDance={kind,genre,start:animationTime,id:'studio-dance-'+(++presentationClock),done:false};
  const task=studioDance;
  done.then(()=>{if(studioDance===task)task.done=true;}).catch(error=>{if(studioDance===task){task.done=true;task.error=String(error);}});
 }else{
  studioDance={kind,genre,start:animationTime,id:'studio-dance-'+(++presentationClock),done:false};
  if(kind!=='worker-idle'&&!musicPerformance.start(studioPlayback(studioDance,animationTime),{...args,character,room,synthetic:true,now:animationTime,scope:studioDance.id})){
   studioDance=null;return false;
  }
 }
 return true;
}
function frameStudioDance(time){
 const task=studioDance;if(!task)return false;
 const elapsed=time-task.start,p=studioPlayback(task,time);
 if(task.kind==='worker-working'){
  // The ordinary frame advances receiving/work and applies this rehearsal's groove.
  if(task.done){musicGroove=sampleSeatedGroove(null);return false;}
  return true;
 }
 if(task.kind==='worker-idle'){
  const fade=Math.max(0,Math.min(1,elapsed/350,(8000-elapsed)/350));
  musicGroove=sampleSeatedGroove(p,{enabled:elapsed<8000,character,strength:fade*fade*(3-2*fade)});
  if(elapsed>=8000){task.done=true;return false;}return true;
 }
 if(task.kind==='interrupt-work'&&elapsed>=10000){
  if(!task.interrupted){
   task.interrupted=true;clearDance('work-priority');$('#outcome').value='local';void playCycle();
  }
  if(elapsed>=11800){task.done=true;return false;}return true;
 }
 const ensembleState=musicPerformance.step(p,{eligible:true,scope:task.id,now:time,automatic:false});
 musicGroove=sampleSeatedGroove(p,{enabled:ensembleState.active,character,cue:ensembleState.workerCue,strength:Math.min(1,Math.max(0,ensembleState.scoreBeat??0)/3)});
 if(!ensembleState.active){task.done=true;musicGroove=sampleSeatedGroove(null);return false;}
 return true;
}
function clearSensory(){contactOverlay=null;clearMusicMotion({render:false});awareness.reset();sensoryOverlay={};idleOverlay={};microOverlay={};cosmeticPenAngle=0;behaviorLabel='';svg.dataset.behavior='';renderRig();}
// Use only props visible in this presentation. A snapshot cannot start a trip.
function paintedWorkTarget(){
 if(observedPaperStage==='dispatch')return null;
 if(character!=='pixel'&&character!=='nexus'||manualOverride||paused||document.hidden||
    $('#reduced-motion').checked||$('#hide-art').checked||demoTransport==='stopped')return null;
 if(observation&&(!attachedSource||feedStatus!=='current'||observation.quality.activity!=='current'))return null;
 if(observation&&observedPaperStage==='handoff')return {...propPoses.paper,contact:'sheet'};
 if(observation&&observation.phase!=='idle')return null;
 if(!observation&&busy&&focusProp){
  const prop=propPoses[focusProp];
  if(!prop?.visible)return null;
  if(focusProp==='capsule')return prop.y>=A.outboundRoute.at(-2)[1]?{...prop,contact:'right'}:null;
  const grip=held[focusProp]&&rig.getGripPose(held[focusProp].side);
  // Look between the printed face and the fingers carrying its edge.
  return {x:grip?(prop.x+grip.x)/2:prop.x,y:grip?(prop.y+grip.y)/2:prop.y,contact:'sheet'};
 }
 if(receivingSample?.visible&&!held.pen&&!held.paper&&!held.note&&!extraIntakeBusy){
  if(receivingSample.route==='email'&&propPoses.incoming?.visible)return {...propPoses.incoming,contact:'left'};
  if(receivingSample.paper?.visible)return {...receivingSample.paper.tip,contact:'left'};
 }
 return null;
}
function targetForGaze(){
 if(observation||manualOverride||!busy)return null;
 if(propPoses.incoming?.visible)return {...propPoses.incoming,view:'left'};
 if(motion.startsWith('Assignment capsule')||motion.startsWith('The intake')||motion.startsWith('Reaching for the edge'))return {...A.intake,view:'left'};
 if(focusProp==='capsule'&&(character==='pixel'||character==='nexus'))return null;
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
function hold(name,side,point,rotation=0,scale=1,render){idlePerformance.cancel();held[name]={side,point,rotation,scale,followAngle:false,...(render?{render}:{})};syncHeld();trace('contact',{name,side});cue(name==='pen'?'pen':name==='paper'||name==='note'?'paper':'impact',{x:propPoses[name]?.x});}
function hide(name){detach(name);put(name,{visible:false});if(name==='incoming'||name==='capsule')polish.clearTravel();}
function phase(text,prop=null){focusProp=prop;const leftWriting=motion.startsWith('Writing')&&!text.startsWith('Writing');motion=text;if(leftWriting)clearMusicMotion();svg.dataset.motion=text;$('#motion-phase').textContent=text;trace('phase',{phase:text});describeScene();}
function roleStatus(view,key){const q=view.quality[key];return q==='current'?(view[key]?'active':'inactive'):q==='stale'?'last known '+(view[key]?'active':'inactive'):'unavailable';}
function faceLabel(){return pose.view==='front'?pose.expression:pose.view==='thinking'?'thinking hard':pose.view==='working'?'working':'neutral';}
function feedLabel(){return attachedSource.provenance==='fixture'?'Observation fixture':'ETHOS observations';}
function describeScene(){const c=observation||counters(state);const freshness=key=>observation?.quality[key]==='stale'?' (last known)':observation?.quality[key]==='unavailable'?' (unavailable)':'';svg.setAttribute('aria-label',`${names[character]} in the ${roomNames[room]??room}`);$('#scene-description').textContent=`${names[character]} in the ${roomNames[room]??room}. ${attachedSource?feedLabel():observation?'Imported observation file':'Authored demonstration'}: ${observation?(observation.activity||'Activity unavailable')+freshness('activity'):state.status}. Received ${c.received??'unknown'}${freshness('received')}, completed ${c.completed??'unknown'}${freshness('completed')}, needs review ${c.reviewCount??'unknown'}${freshness('reviews')}. ${motion}. Head ${pose.view}, expression ${faceLabel()}.${observation?' Director '+roleStatus(observation,'director')+'. Continuity '+roleStatus(observation,'continuity')+'.':''}`;}
function showPose(next,updateControls=true){
 idlePerformance.cancel();clearIdlePose();
 pose={...pose,...next};
 // Stop holds a composed view; a new explicit head view takes ownership of it.
 if(Object.hasOwn(next,'view')&&!Object.hasOwn(next,'viewWeights'))delete pose.viewWeights;
 renderRig();
 if(updateControls)syncPoseControls();
}
function syncPoseControls(){
 for(const input of all('[data-pose]')){input.value=pose[input.dataset.pose];const o=$('#'+input.id+'-output');if(o)o.value=Math.round(pose[input.dataset.pose])+'°';}
 const caps=castModule?.CAST_CAPABILITIES?.[character];
 for(const b of all('[data-view]'))b.setAttribute('aria-pressed',String(b.dataset.view===pose.view));
 for(const b of all('[data-expression]')){b.setAttribute('aria-pressed',String(b.dataset.expression===pose.expression));b.disabled=pose.view!=='front'||character==='aureus';}
 $('#blink').disabled=pose.view!=='front'&&character!=='atlas';$('#gaze').disabled=caps?.gaze===false;$('#tilt').disabled=caps?.tilt===false;
 $('#gaze').value=pose.gazeX<0?'left':pose.gazeX>0?'right':pose.gazeY>0?'down':pose.gazeY<0?'up':'center';
 $('#expression-hint').textContent=character==='atlas'?'Atlas tracks through its fixed opening in every head direction.':character==='aureus'?'C-3PO tracks with the mesh optics inside its brass eye sockets.':pose.view==='front'?(character==='nexus'?'Sonny coordinates its eyes and mouth.':'Pixel expresses itself through its eyes alone.'):'The eyes track within this authored head pose.';
 $('#arm-depth').checked=pose.leftArmDepth==='behind'&&pose.rightArmDepth==='behind';$('#left-arm-depth').checked=pose.leftArmDepth==='behind';$('#right-arm-depth').checked=pose.rightArmDepth==='behind';describeScene();
}
function choosePreset(name){for(const b of all('[data-preset]'))b.setAttribute('aria-pressed',String(b.dataset.preset===name));}
function statusSourceText(){
 if(!observation)return 'Demonstration · No live connection';
 const mode=attachedSource?feedLabel()+' · '+feedLabels[observation.workRecordsQuality==='current'?'current':feedStatus]:'Saved observations · Not live';
 const scope=observation.scope;
 return mode+' · Source '+scope.source+' · Run '+scope.run+' · Worker '+scope.worker+' · Queue '+scope.queue+' · Position '+(observation.cursor??'unknown')+(workFacet==='all'?' · Director: '+roleStatus(observation,'director')+' · Continuity: '+roleStatus(observation,'continuity'):'');
}
function syncStatusLabels(){
 const c=observation||counters(state),q=observation?.quality;
 const qualify=(value,quality)=>quality==='unavailable'||value==null?'unavailable':String(value)+(quality==='stale'?' (last known)':'');
 const role=key=>observation?roleStatus(observation,key):(state[key]?'active':'inactive')+' in demonstration';
 physicalStatus.labels({
  intake:'pending '+qualify(observation?observation.workload?.pending:state.queued.length,observation?.workload?.pendingQuality)+'; received '+qualify(c.received,q?.received),
  completed:qualify(c.completed,q?.completed),
  dispatch:qualify(observation?observation.dispatched?.length:state.dispatched.length,q?.dispatched)+' dispatches',
  review:qualify(c.reviewCount,q?.reviews)+' review slips',director:role('director'),continuity:role('continuity')
 },workInspectOpen?workFacet:null);
}
function openWorkInspection(facet='all',origin=null,{focusHeading=true}={}){
 if(facet!=='all'&&!statusButtons.some(button=>button.dataset.statusTarget===facet))return;
 if(origin&&!origin.closest?.('#work-panel'))workReturnTarget=origin;
 else if(!workInspectOpen)workReturnTarget=origin??svg;
 closeShellOptions();
 workInspectOpen=true;workFacet=facet;workPage=0;
 $('#work-panel').hidden=false;
 workshop.dataset.inspectingWork='true';
 $('#inspect-work').setAttribute('aria-expanded','true');
 renderWorkList();syncStatusLabels();
 // Consume the physical activation before restoring the wide camera.
 interruptPresentation('status-inspection',{force:true});
 physicalStatus.project({force:true});
 // The Work overlay owns keyboard focus, not the page's scroll position.
 if(focusHeading)$('#work-heading').focus({preventScroll:true});
 void pollDeskOrders();
}
function returnToWorkstation(origin){
 const target=origin?.nodeType===1?origin:workReturnTarget;
 workInspectOpen=false;workFacet='all';workPage=0;workReturnTarget=null;clearTimeout(deskOrdersTimer);deskOrdersTimer=null;
 $('#work-panel').hidden=true;
 delete workshop.dataset.inspectingWork;
 $('#inspect-work').setAttribute('aria-expanded','false');
 renderWorkList();syncStatusLabels();
 interruptPresentation('status-return',{force:true});physicalStatus.project({force:true});
 const destination=target?.isConnected&&!target.hidden&&target.getClientRects().length?target:svg;
 destination.focus({preventScroll:true});
}
for(const button of statusButtons)listen(button,'click',()=>openWorkInspection(button.dataset.statusTarget,button));
listen($('#inspect-work'),'click',event=>{
 if(workInspectOpen)returnToWorkstation(event.currentTarget);
 else openWorkInspection('all',event.currentTarget);
});
listen($('#work-view'),'change',event=>openWorkInspection(event.target.value,event.target,{focusHeading:false}));
listen($('#work-all'),'click',()=>openWorkInspection('all'));
listen($('#work-return'),'click',returnToWorkstation);
listen(document,'keydown',event=>{
 if(event.key==='Escape'&&workInspectOpen&&(
  $('#work-panel').contains(event.target)||event.target===workReturnTarget||event.target===document.body
 )){
  event.preventDefault();event.stopImmediatePropagation();returnToWorkstation();
 }
},{capture:true});
// The desk's own work list (served by tools/desk_view.py only): polled while the work panel is open.
async function pollDeskOrders(){
 clearTimeout(deskOrdersTimer);deskOrdersTimer=null;
 if(disposed||STUDIO_MODE||SIM_MODE)return;
 const request=++deskOrdersRequest;
 let next=null,missing=false;
 try{
  const deadline=AbortSignal.any([uiLifetime.signal,AbortSignal.timeout(4000)]);
  const response=await fetch(WORK_LIST_PATH,{cache:'no-store',signal:deadline});
  if(response.status===404)missing=true;
  else if(response.ok){
   const candidate=await response.json(),stamp=Date.parse(candidate?.generatedAt??'');
   if(Number.isFinite(stamp)&&stamp<=Date.now()+3000&&Date.now()-stamp<=15000)next=candidate;
  }
 }catch{}
 if(disposed||request!==deskOrdersRequest)return;
 if(missing){deskOrders=null;deskOrdersFailures=0;renderWorkList();return;} // not served by the desk view: nothing to poll
 // A failed check keeps the last list; after a few in a row it is shown as last known, links withheld.
 if(next){deskOrders=next;deskOrdersFailures=0;}else deskOrdersFailures++;
 renderWorkList();
 if(workInspectOpen)deskOrdersTimer=setTimeout(()=>void pollDeskOrders(),DESK_ORDERS_POLL_MS);
}
function deskTime(text,iso){const node=document.createElement(iso?'time':'span');node.textContent=text;if(iso){node.dateTime=iso;node.title=iso;}return node;}
mountDeskCalendar({
 button:$('#inspect-calendar'), dialog:$('#boss-calendar'), source:()=>attachedSource,
 lifetime:uiLifetime.signal, studio:STUDIO_MODE,
 openOrder(number,orders){
  deskOrders=orders;deskOrdersFailures=0;
  openWorkInspection('all',$('#inspect-calendar'),{focusHeading:false});
  const card=deskCards.get(number)?.el;
  if(card){card.tabIndex=-1;card.focus();card.scrollIntoView({block:'nearest'});}
  else $('#work-heading').focus();
 }
});
function deskOrderCard(row){
 const card=document.createElement('article');card.className='desk-order';card.dataset.state=row.state;card.dataset.waiting=String(row.waiting);card.dataset.number=row.number;
 const head=document.createElement('header'),number=document.createElement('strong'),state=document.createElement('span');
 number.className='desk-order-number';number.textContent=row.number;state.className='desk-order-state';state.textContent=row.stateText;
 head.append(number,state);card.append(head);
 if(row.times.length){const p=document.createElement('p');p.className='desk-order-times';row.times.forEach((time,i)=>{if(i)p.append(' · ');p.append(deskTime(time.text,time.iso));});card.append(p);}
 for(const line of row.wake){
  const p=document.createElement('p');p.className='desk-order-wake';p.dataset.role=line.role;p.dataset.waiting=String(line.waiting);
  line.parts.forEach((part,i)=>{if(i)p.append(' · ');p.append(deskTime(part.text,part.iso));});
  if(line.waiting)p.setAttribute('role','status');
  card.append(p);
 }
 if(row.links.length){
  const p=document.createElement('p');p.className='desk-order-links';
  for(const group of row.links){
   const label=document.createElement('span');label.className='desk-order-group';label.textContent=group.title;p.append(label);
   for(const file of group.files){const a=document.createElement('a');a.href=file.href;a.target='_blank';a.rel='noopener noreferrer';a.textContent=file.label;a.dataset.kind=file.kind;a.title=row.number+' '+file.label;p.append(a);}
  }
  card.append(p);
 }
 return card;
}
function renderDeskOrders(){
 const box=$('#desk-orders');if(!box)return false;
 const view=projectDeskOrders(deskOrders,{stale:deskOrdersFailures>=DESK_ORDERS_STALE_AFTER});
 const shown=view.available&&workFacet==='all';
 box.hidden=!shown;
 if(shown)workshop.dataset.deskOrders='true';else delete workshop.dataset.deskOrders;
 if(!shown){box.replaceChildren();deskCards.clear();return false;}
 const items=[];
 const note=text=>{const p=document.createElement('p');p.className='work-empty';p.textContent=text;items.push(p);};
 if(view.stale)note('Last known list: the desk has not answered the last '+deskOrdersFailures+' checks, so file links are withheld until it does.');
 if(view.unreadable)note('The desk work list could not be read just now.');
 else if(!view.rows.length)note('No work orders on this desk yet.');
 // Cards are rebuilt only when their content changes, so a link is never swapped out under a click or focus.
 const keep=new Set();
 for(const row of view.rows){
  const key=JSON.stringify(row);let card=deskCards.get(row.number);
  if(!card||card.key!==key){card={key,el:deskOrderCard(row)};deskCards.set(row.number,card);}
  keep.add(row.number);items.push(card.el);
 }
 for(const number of deskCards.keys())if(!keep.has(number))deskCards.delete(number);
 if(items.length!==box.children.length||items.some((node,i)=>box.children[i]!==node))box.replaceChildren(...items);
 return true;
}
function renderWorkList(){
 const list=$('#work-list');
 const deskShown=renderDeskOrders();list.hidden=deskShown;
 const scope=observation?.scope;
 const nextScope=scope?JSON.stringify([scope.source,scope.run,scope.worker,scope.queue]):null;
 if(nextScope!==workScope){
  list.replaceChildren();
  workRows.clear();
  expandedWork.clear();workPage=0;
  workScope=nextScope;
 }
 const scoped=workFacet==='all'?null:projectStatusWorkPage({observation,demoState:state},workFacet,workPage);
 const demo=observation||scoped?null:projectDemoWork(state);
 const page=scoped||(observation?projectObservedWorkPage(observation,workPage):{page:Math.min(workPage,Math.max(0,Math.ceil(demo.length/OBSERVATION_PAGE_SIZE)-1)),pageCount:Math.max(1,Math.ceil(demo.length/OBSERVATION_PAGE_SIZE)),total:demo.length});
 workPage=page.page;
 const entries=scoped||observation?page.rows:demo.slice(workPage*OBSERVATION_PAGE_SIZE,(workPage+1)*OBSERVATION_PAGE_SIZE);
 $('#work-heading').textContent=scoped?.title??'Work';
 $('#work-view').value=workFacet;
 $('#work-all').hidden=workFacet==='all';$('#work-return').hidden=!workInspectOpen;
 const summary=$('#work-inspection-summary');summary.hidden=!scoped;summary.textContent=scoped?.summary??'';
 const details=$('#work-inspection-details');details.hidden=!scoped;details.replaceChildren();
 for(const text of scoped?.details??[]){const line=document.createElement('p');line.textContent=text;details.append(line);}
 const source=$('#work-source-status');source.hidden=false;source.textContent=statusSourceText();
 $('#work-paging').hidden=page.pageCount<2;$('#work-page').textContent=`${workPage+1} / ${page.pageCount} · ${page.total} entries`;
 $('#work-previous').disabled=workPage===0;$('#work-next').disabled=workPage+1>=page.pageCount;
 if(deskShown)$('#work-paging').hidden=true;
 const ids=new Set(entries.map(row=>row.id));
 for(const [id,row]of workRows){if(!ids.has(id)){row.el.remove();workRows.delete(id);}}
 const empty=$('#work-empty');if(empty)empty.remove();
 if(!entries.length){const text=scoped?scoped.emptyText:observation?'No work items were reported.':'Work will appear here as assignments arrive.';list.replaceChildren();if(text){const p=document.createElement('p');p.id='work-empty';p.className='work-empty';p.textContent=text;list.append(p);}return;}
 for(let i=0;i<entries.length;i++){
  const entry=entries[i];let row=workRows.get(entry.id);
  if(!row){
   const el=document.createElement('details');el.className='work-item';el.dataset.workId=entry.id;
   el.open=expandedWork.has(entry.id);listen(el,'toggle',()=>{if(el.open)expandedWork.add(entry.id);else expandedWork.delete(entry.id);});
   const summary=document.createElement('summary'),icon=document.createElement('span'),text=document.createElement('span'),title=document.createElement('strong'),status=document.createElement('span'),detail=document.createElement('div');
   icon.className='work-icon';icon.setAttribute('aria-hidden','true');text.className='work-text';title.className='work-title';status.className='work-status';detail.className='work-detail';
   text.append(title);text.append(status);summary.append(icon);summary.append(text);el.append(summary);el.append(detail);
   row={el,title,status,detail,icon};workRows.set(entry.id,row);
  }
  if(entry.review)row.el.dataset.status=entry.completed?'completed-review':'review';
  else row.el.dataset.status=entry.completed?'completed':'active';
  row.el.dataset.completionQuality=entry.completionQuality??'current';
  row.icon.setAttribute('title',entry.completed?(entry.completionQuality==='stale'?'Completion previously recorded · last known':'Completion recorded'):entry.review?'Needs review':'Work status');
  const demoTitle=observation?null:demoTitles.get(entry.id);
  row.title.textContent=compactWorkTitle(entry,{demoTitle});
  row.title.title=row.title.textContent;
  row.el.querySelector('summary').setAttribute('aria-label',row.title.textContent+', '+entry.status);
  row.el.dataset.showStatus=String(entry.status.includes('(last known)') || (entry.completed && !['Completed','Completed · Needs review'].includes(entry.status)));
  row.status.textContent=entry.status;
  const details=expandedWorkDetails(entry,{demoTitle});
  const record=workRecordDetails(entry);
  const detailKey=JSON.stringify([details,record]);
  if(detailKey!==row.detailKey){
   row.detailKey=detailKey;
   row.detail.replaceChildren();
   for(const {label,value} of record.times){
    const line=document.createElement('p');
    line.append(label+(value?' · ':' time unavailable'));
    if(value){
     const time=document.createElement('time');time.dateTime=value;
     time.textContent=value.replace('T',' ').replace(/(?:Z|\+00:00)$/,' UTC');line.append(time);
     if(!record.current)line.append(' (last known)');
    }
    row.detail.append(line);
   }
   for(const {label,href} of record.links){
    const line=document.createElement('p'),link=document.createElement('a');
    link.className='work-artifact';link.href=href;link.target='_blank';link.rel='noopener noreferrer';link.textContent=label;
    line.append(link);row.detail.append(line);
   }
   for(const line of details){const p=document.createElement('p');p.textContent=line;row.detail.append(p);}
  }
  if(list.children[i]!==row.el)list.insertBefore(row.el,list.children[i]||null);
 }
}
function renderState(){
 const c=observation||counters(state),quality=observation?.quality;
 $('#source-mode').textContent=attachedSource?`${feedLabel()} \u00b7 ${feedLabels[feedStatus]}`:observation?'Saved observations · Not live':'Demonstration · No live connection';
 const sourceButton=$('#show-source'),sourceState=attachedSource?(attachedSource.provenance==='fixture'?'Replay':'Live'):observation?'Saved':'Demo';
 // Indicate a configured but noncurrent producer without claiming live data.
 $('#source-label').textContent=sourceState==='Live'&&feedStatus!=='current'?(feedLabels[feedStatus]??'Unavailable'):sourceState;
 sourceButton.dataset.mode=sourceState.toLowerCase();
 sourceButton.dataset.freshness=feedStatus??'';
 sourceButton.title=$('#source-mode').textContent;
 sourceButton.setAttribute('aria-label','Source mode: '+sourceButton.title);
 renderWorkList();syncStatusLabels();
 receiving.setReceived(c.received);
 paintPending();
 scene.setState({...c,intake:observation?'off':state.intake,director:observation?(quality.director==='current'?observation.director:null):state.director,continuity:observation?(quality.continuity==='current'?observation.continuity:null):state.continuity});
 drawIntakeActivity();
 const live=!!attachedSource&&attachedSource.provenance!=='fixture'&&feedStatus==='current';
 scene.setReviewStampFlags(observation?[]:state.reviews.slice(0,8).map(id=>stampedReviewIds.has(id)));
 const increases=countTracker(observation?JSON.stringify(observation.scope):'demo-'+demoGeneration,c,quality,!observation||live);
 if(increases.length){polish.count(increases,$('#reduced-motion').checked);if(!observation||live)cue('counter-click',{x:768,intensity:.25});}
 const label=(key,value,facet)=>`${key} ${value??'—'}${quality?.[facet]==='stale'?' (last known)':quality?.[facet]==='unavailable'?' (unknown)':''}`;
 $('#count-summary').textContent=[label('Pending',observation?observation.workload?.pending:state.queued.length,'workerQueue'),label('Received',c.received,'received'),label('Completed',c.completed,'completed'),label('Needs review',c.reviewCount,'reviews')].join(' · ');
 $('#activity').textContent=observation?`${observation.activity||'Activity unavailable'}${quality.activity==='stale'?' (last known)':''} · ${attachedSource?feedLabel():'Imported file'}`:state.status;
 $('#activity-dot').dataset.phase=observation?'unknown':state.phase;
 $('#clear-review').disabled=!!observation||busy||!state.reviews.length;
 $('#event-count').textContent=attachedSource?'Source snapshot':observation?'Imported snapshot':state.history.length+' events';
 const list=$('#event-log');list.replaceChildren();
 const events=attachedSource?[{label:`${feedLabel()}. Source ${observation.source}; cursor ${observation.cursor??'unknown'}. ${feedLabels[feedStatus]}.`}]:observation?[{label:`Source ${observation.source}; cursor ${observation.cursor??'unknown'}. No animation or live connection follows this import.`}]:state.history.slice(-16);
 if(!events.length){const li=document.createElement('li');li.className='empty';li.textContent='Run a sample to see its events.';list.append(li);}
 for(const e of events){const li=document.createElement('li');li.textContent=e.label;list.append(li);}describeScene();
}
function paintPending(){
 const count=observation?observation.workload?.pending:state.queued.length;
 const quality=observation?observation.workload?.pendingQuality:'demonstration';
 const visibleCount=attachedSource?.provenance==='producer'&&feedStatus==='current'&&quality==='current'?
  observedPaper.visiblePendingCount():count;
 scene.setPending({count,quality,visibleCount});
}
function record(type,extra={}){
 const event={id:`run-${runNumber}-event-${++eventNumber}`,type,...extra},previous=state;
 state=applyPreviewEvent(state,event);if(state!==previous&&(type==='intake'||type==='work.started'||type==='role'&&event.active))interruptDesk();renderState();trace('event',{event:{...event}});
 if(state===previous)return;
 if(type==='intake'||type==='work.started'||type==='role'&&event.active){clearDance('accepted-work');interruptPresentation('accepted-work');}
 if(!groundedSourceReady())interruptGrounded();
 if(type==='idle')demoTransport='idle';
 updateWorkload();
 if(type==='intake'&&!previous.received.includes(event.item)){
  awareness.observe({id:event.id,kind:'intake',point:A.intake});
  if(!STUDIO_MODE)life.observe('arrival',event.id);
  cue('impact',{id:event.id,x:A.intake.x});cue('scanner',{id:event.id,x:A.intake.x});
 }
 if(type==='role'){
  if(event.active)activeRoleOccurrences.set(event.role,event.id);
  else activeRoleOccurrences.delete(event.role);
 }
 if(type==='role'&&event.active&&!previous[event.role]){
  awareness.observe({id:event.id,kind:event.consultation?'consultation':event.role,point:{x:event.role==='director'?457:1078,y:64}});
  cue(event.role,{id:event.id,x:event.role==='director'?457:1078});
 }
 if(type==='role'&&!event.active&&previous[event.role]){
  const receipt=$('#role-receipt');receipt.hidden=false;
  receipt.textContent=`Demonstration history · ${event.role==='director'?'Director':'Continuity'} activity ended. Current role lights reflect the latest state.`;
 }
 if(!STUDIO_MODE&&type==='work.completed'&&!previous.completed.includes(event.item))life.observe('completion',event.id,{major:state.completed.length%5===0});
 updateDemoEventControls();
 return event.id;
}
function updateDemoEventControls(){const enabled=busy&&!observation&&state.phase==='working'&&!paused;$('#demo-intake').disabled=!enabled||extraIntakeBusy;$('#demo-director').disabled=!enabled;$('#demo-continuity').disabled=!enabled;}
function setBusy(value){busy=value;if(value)demoTransport='active';$('#preview-demo').disabled=value||!!attachedSource;$('#preview-demo').title=attachedSource?'Off while a live desk is connected: a demonstration would replace the real work shown here.':'';$('#preview-demo').textContent=value?'Working…':attachedSource?'Preview a work cycle':observation?'Back to demonstration':'Preview a work cycle';$('#play-cycle').disabled=value||!!observation;$('#stop-cycle').disabled=!value;$('#pause-cycle').disabled=!value;$('#outcome').disabled=value||!!observation;$('#long-work').disabled=value||!!attachedSource;$('#clear-review').disabled=value||!!observation||!state.reviews.length;updateDemoEventControls();}
function clearIdlePose(){if(!idleApplied)return;idleOverlay={};idleApplied=false;idleLabel='';renderRig();}
function pauseMotion({preserveDesk=false,workInterrupt=false}={}){
 clearMusicMotion({render:false});
 clearReceiving(workInterrupt?'new-work':'stop');
 presentationWork=null;interruptPresentation(workInterrupt?'work-priority':'stop');
 mechanical.clear();polish.clear();if(workInterrupt){atmosphereDirector.cancelEvent();encounter.sample('window',null,null,animationTime);}else clearAtmosphere();microOverlay={};sound.setAmbientRoom(null);dj.clearDuck();
 const wasBusy=busy;
 const idleWasActive=idleApplied||idlePerformance.ownsPen;
 idlePerformance.cancel();
 if(idleWasActive&&!wasBusy){
  idleOverlay={};sensoryOverlay={};idleApplied=false;
  renderRig();
 }
 cancelLife({preserveDesk,workInterrupt});
 if(wasBusy){
  demoTransport='stopped';
  pose={...renderedPose};
  if(character==='nexus'&&held.pen&&pose.rightContact&&motion.startsWith('Writing')){
   pose=solveContact('right',pose.rightContact,pose).pose;
  }
  for(const key of musicGrooveFields)delete pose[key];
  delete pose.rightContact;
  delete pose.leftContact;
 }
 if(held.pen&&penClear)held.pen.rotation+=cosmeticPenAngle;
 penClear=false;penDown=false;idleApplied=false;manualOverride=true;
 dj.observe(null);++epoch;++presentationClock;sound.reset(epoch,{preserveWeather:workInterrupt});
 clearSensory();penProgress=null;penPerformer=null;extraIntakeBusy=false;paused=false;setBusy(false);
 if(wasBusy&&!observation){
  for(const role of ['director','continuity']){
   if(state[role])record('role',{role,active:false,label:'Demonstration '+role+' activity canceled by Stop'});
  }
 }
 if(wasBusy)updateWorkload();
 if(motion.startsWith('Idle ·'))phase('At rest');
 $('#pause-cycle').textContent='Pause';
 if(wasBusy){
  phase('Sample stopped — held objects stay in place');
  $('#activity').textContent=state.status+' · Sample stopped';
 }
}
// Animation lab scrubber: while active it meters every tween; a rewind replays the same sample.
let scrubRun=null,scrubber=null,scrubReceivingTime=0;
const timeline=createTimeline({restart(){pauseMotion();if(scrubRun===null)scrubRun=runNumber;runNumber=scrubRun;++demoGeneration;void playCycle();},onChange:s=>{if(!s.active&&scrubRun!==null){scrubRun=null;}scrubber?.render(s);}});
function tween(duration,draw,token,{linear=false,semantic=false}={}){
 return new Promise((resolve,reject)=>{
  let elapsed=0,last,clock=presentationClock,drawn=false;
  function frame(time){
   if(token!==epoch){reject(cancelled);return;}
   const previous=clock===presentationClock?last:undefined;
   const dt=STUDIO_MODE?(previous===undefined?0:Math.max(0,time-previous)):demoTweenFrameDelta(time,previous);
   last=time;clock=presentationClock;
   const scrubbing=timeline.active;
   if(!scrubbing&&(paused||studioTransport.paused||document.hidden)){requestAnimationFrame(frame);return;}
   elapsed+=scrubbing?timeline.take(Math.max(0,duration-elapsed)):dt*studioTransport.speed;
   const reduced=$('#reduced-motion').checked&&!semantic;
   const t=reduced?(elapsed>=Math.min(180,duration)?1:0):Math.min(1,elapsed/duration);
   if(reduced&&t===0&&drawn){requestAnimationFrame(frame);return;}
   try {draw(linear?t:smoothstep(t));} catch(error){reject(error);return;}
   drawn=true;
   if(t<1)requestAnimationFrame(frame);else resolve();
  }
  requestAnimationFrame(frame);
 });
}
function movePose(target,duration,token,draw){
 const from={...pose},to={...pose,...target},style=$('#working-personality').checked?character:null;
 if(Object.hasOwn(target,'view')&&!Object.hasOwn(target,'viewWeights'))delete to.viewWeights;
 const precision=motion.startsWith('Writing')||motion.includes('rolling')||motion.includes('Sliding the result')||motion.includes('Closing the carrier')||Object.keys(target).every(k=>k.endsWith('Grip')||k.endsWith('GripAmount'));
 if(style&&!precision&&!$('#reduced-motion').checked)trace('motion.style',{style:MOTION_STYLES[style],character:style,phase:motion});
 return tween(duration,t=>{const q=characterProgress(style,t,{precision,reduced:$('#reduced-motion').checked});const step={...to};for(const k of Object.keys(to))if(typeof to[k]==='number')step[k]=lerp(from[k]??0,to[k],q);showPose(step,t===1);draw?.(q);},token);
}
function solveTargets(targets,body,shiftX,preferElbowOut=character==='pixel'){
 // A slid body keeps the idle hand where it already rests.
 if(shiftX!==undefined)for(const side of ['left','right'])if(!targets[side]){const here=pixelContact({...pose,recline:0},side);targets={...targets,[side]:{x:here.x,y:here.y,angle:here.angle}};}
 let next={...pose,...body,...(shiftX===undefined?{}:{shiftX}),recline:0,leftArmDepth:body.leftArmDepth??'front',rightArmDepth:body.rightArmDepth??'front',blink:false};
 let worst=0;
 for(const [side,target]of Object.entries(targets)){const result=solveContact(side,target,next,{preferElbowOut});worst=Math.max(worst,result.error);next=result.pose;}
 return {pose:next,error:worst};
}
// Pixel keeps both elbows out at a natural shoulder width. The desk props are
// fixed, so the body slides a little sideways (at most 48 px) to put the
// hands on their own side of the chest. Hand contact stays as exact as before.
let slideMemory=null;
function contactPose(targets,body={}){
 const first=solveTargets(targets,body);
 if(first.error>4)throw new Error(`hand cannot reach this contact (${first.error.toFixed(1)} px)`);
 const view=body.view??pose.view;
 if(character!=='pixel'||view!=='working'||body.rightArmDepth==='behind'||body.leftArmDepth==='behind'||(!body.leftArmDepth&&pose.leftArmDepth==='behind')||(!body.rightArmDepth&&pose.rightArmDepth==='behind'))return first.pose;
 // The requested shift: explicit, else what the choreography last intended.
 const intended=body.shiftX!==undefined?body.shiftX:(slideMemory&&slideMemory.applied===pose.shiftX?slideMemory.intended:pose.shiftX??0);
 const sides=['left','right'],width=p=>Math.min(100,...sides.map(side=>elbowOutward(p,side)));
 let best={...first,shift:intended,score:width(first.pose)};
 if(best.score<80)for(const slide of [-12,12,-24,24,-36,36,-48,48]){
  const shift=intended+slide,trial=solveTargets(targets,body,shift);
  if(trial.error>Math.max(2,first.error+.5))continue;
  const score=width(trial.pose)-.25*Math.abs(slide);
  if(score>best.score+3)best={...trial,shift,score};
 }
 const finalShift=best.pose.shiftX;
 slideMemory={intended,applied:finalShift};
 return best.pose;
}
async function reach(targets,body,duration,token,draw){if(!motion.startsWith('Writing'))cue('servo',{x:Object.values(targets)[0]?.x});return movePose(contactPose(targets,body),duration,token,draw);}
function writingStance(character) {
 return {shiftX:character==='pixel'?-88:-80,lean:character==='pixel'?2:1,
  view:'working',leftElbowInward:0,rightElbowInward:0,writingElbowRoom:1};
}
// Rest the fingertips on the paper margin with the palm supported by the mat.
const writingSupport=paper=>character==='nexus'?{x:paper.x-63,y:paper.y-11,angle:-12}:{x:paper.x-76,y:paper.y-20,angle:-7};
const writingSupportAmount=.25;
function reachWriting(targets,body,duration,token,draw){
 // Maintain one stance through the stroke so the left hand and seat stay put.
 const solved=solveTargets(targets,body,undefined,true);
 if(solved.error>4)throw new Error(`hand cannot reach this contact (${solved.error.toFixed(1)} px)`);
 return movePose(solved.pose,duration,token,draw);
}
async function closeGrip(side,mode,token){await movePose({[side+'Grip']:mode,[side+'GripAmount']:1},220,token);}
async function openGrip(side,token){await movePose({[side+'GripAmount']:0},220,token);showPose({[side+'Grip']:'open'});}
function deskReset(){for(const n of Object.keys(held))detach(n);held={};hide('paper');hide('note');hide('cap');hide('incoming');put('queued',{visible:false,...A.intake,rotation:0,scale:1});scene.setPaperShape(0);scene.setInk(0);scene.setDocumentStamp('paper',null);scene.setDocumentStamp('note',null);put('stamp',{visible:true,...STAMP_REST});scene.setCapsuleGlint('intake',0);scene.setCapsuleGlint('outlet',0);scene.setCapsuleOpen(false);scene.setCapsuleLoaded(false);put('pen',{visible:true,...A.restingPen,scale:1});scene.placeProp('capsule',scene.storageLayer);put('capsule',{visible:true,...A.capsuleStorage,rotation:0,scale:1});}
function canAnimateObservedPaper(){
 return attachedSource?.provenance==='producer'&&feedStatus==='current'&&
  !['stopped','stopped.owner'].includes(observation?.phase)&&!document.hidden&&!paused&&!manualOverride&&
  !$('#reduced-motion').checked&&!$('#hide-art').checked;
}
function observedFoley(item,key,name,x,intensity){
 if(observedPaper.takeCue(item,key))cue(name,{id:'observed-'+item+'-'+key,x,intensity});
}
function drawObservedPaper(){
 const penAngles=writingPenAngles(character);
 const sample=observedPaper.sample(animationTime,{animate:canAnimateObservedPaper(),character,penRotation:penAngles.barrel});
 const finishedItems=observedPaper.takeFinished();
 if(attachedSource?.provenance==='producer'&&feedStatus==='current'&&observation?.quality.completed==='current'
    &&!['stopped','stopped.owner'].includes(observation.phase)){
  for(const item of finishedItems){
   if(!observation.completedItems?.includes(item))continue;
   const occurrence=JSON.stringify([observation.scope.source,observation.scope.run,item]);
   if(celebratedDispatches.has(occurrence))continue;
   celebratedDispatches.add(occurrence);
   if(celebratedDispatches.size>512)celebratedDispatches.delete(celebratedDispatches.values().next().value);
   life.observe('completion','confirmed-output-'+occurrence,{major:++observedCompletionCount%5===0});
  }
 }
 const {stage,paper,pen}=sample;
 const parked=sample.parked===true;
 const changed=stage!==observedPaperStage||(sample.item??null)!==observedPaperItem||parked!==observedPaperParked;
 if(!changed&&['empty','settled','tray'].includes(stage))return;
 if(observedPaperStage==='dispatch'&&(stage!=='dispatch'||observedPaperItem!==sample.item)){
  hide('cap');scene.setPaperShape(0);scene.setCapsuleOpen(false);scene.setCapsuleLoaded(0);
  scene.setCapsuleGlint('outlet',0);receiving.setOutlet(0);
  scene.placeProp('capsule',scene.storageLayer);
  put('capsule',{visible:true,...A.capsuleStorage,rotation:0,scale:1});
  observedDispatchPhase=null;
 }
 const previousItem=observedPaperItem;
 observedPaperStage=stage;observedPaperItem=sample.item??null;observedPaperParked=parked;
 if(changed){paintPending();trace('observed.paper',{item:observedPaperItem,stage,parked});}
 observedPaperPose={};
 observedPen=pen??null;
 if(stage!=='dispatch'||sample.item!==previousItem)
  scene.setInkStrokes(sample.ink??[],sample.inkMark==null?undefined:`observed-sonny-${sample.inkMark}`);
 if(stage==='empty')hide('paper');
 else if(paper){
  const inTray=['print','tray'].includes(stage)||stage==='handoff'&&sample.travel===0;
  scene.placeProp('paper',inTray?scene.intakePaperLayer:scene.deskPropsLayer);
  put('paper',{visible:true,...paper,scale:1});
 }
 if(changed&&!pen){
  scene.placeProp('pen',scene.deskPropsLayer);
  put('pen',{visible:true,...A.restingPen,scale:1});
 }
 if(stage==='handoff'){
  if(sample.reach>=.98)observedFoley(sample.item,'pickup','paper',paper.x,.58);
  const side=['pixel','nexus'].includes(character)?'right':'left';
  const {x,y}=pointOnProp('paper',{x:49,y:-12});
  const shift=side==='right'?-248:-172;
  const body={...presets.working,shiftX:shift*sample.reach*(1-sample.travel),view:sample.travel<.38?'left':'working'};
  const target={x:lerp(side==='right'?805:635,x,sample.reach),y:lerp(578,y,sample.reach),angle:lerp(30,6,sample.travel)};
  observedPaperPose={...body,...solveWorkerContact(side,target,body).pose,
   [side+'Grip']:'sheet',[side+'GripAmount']:sample.reach};
 }else if(stage==='dispatch'){
  const frame=observedDispatchFrame(sample.progress,A);
  if(changed){
   // Put the shell in front of the rolling sheet so the inserted length is
   // represented only by its matching segment inside the carrier window.
   scene.placeProp('paper',scene.deskPropsLayer,true);
   scene.placeProp('capsule',scene.deskPropsLayer,true);
   scene.placeProp('cap',scene.deskPropsLayer,true);
  }
  put('paper',frame.paper);put('cap',frame.cap);
  scene.setPaperShape(frame.roll);scene.setCapsuleOpen(frame.open);scene.setCapsuleLoaded(frame.loaded);
  if(frame.outletProgress===null)put('capsule',frame.capsule);
  else{
   scene.placeProp('capsule',scene.propsLayer);
   travelCapsule('outlet',frame.outletProgress);
  }
  const shift=frame.outletProgress===null?Math.max(0,frame.capsule.x-A.capsulePacking.x):0;
  const body={...presets.working,shiftX:Math.min(180,shift),view:frame.phase==='carry'||frame.phase==='outlet'?'right':'working'};
  observedPaperPose={...body};
  for(const side of ['left','right']){
   const contact=frame[side+'Contact'];
   if(!contact)continue;
   const {grip,...target}=contact;
   Object.assign(observedPaperPose,solveWorkerContact(side,target,observedPaperPose).pose,
    {[side+'Grip']:grip,[side+'GripAmount']:grip==='open'?0:1});
  }
  if(frame.phase!==observedDispatchPhase){
   observedDispatchPhase=frame.phase;
   trace('observed.output',{item:sample.item,phase:frame.phase});
   if(frame.phase==='roll')observedFoley(sample.item,'output-roll','roll',A.writing.x,.75);
   if(frame.phase==='insert')observedFoley(sample.item,'output-insert','paper',frame.paper.x,.45);
   if(frame.phase==='carry')observedFoley(sample.item,'output-latch','latch-click',frame.capsule.x,.8);
   if(frame.phase==='outlet'){
    vent('outlet','observed-vent-'+sample.item);
    cue('outlet',{id:'observed-outlet-'+sample.item,x:A.outlet.x,endX:A.outboundRoute.at(-1)[0],travelRoute:A.outboundRoute,easedTravel:true});
   }
  }
 }else if(stage==='writing'||stage==='return-pen'){
  if(stage==='writing'&&sample.pickup>=.95)observedFoley(sample.item,'pen-pickup','pen',pen.x,.55);
  if(stage==='writing'&&sample.nibBeat!=null)observedFoley(sample.item,'nib-'+sample.nibBeat,'nib',pen.x,.65);
  const writingBody=writingStance(character);
  const body={...presets.working,...writingBody,shiftX:writingBody.shiftX*sample.pickup,writingElbowRoom:sample.pickup};
  const from=pixelContact(presets.working,'left'),support=writingSupport(paper);
  const left={x:lerp(from.x,support.x,sample.pickup),y:lerp(from.y,support.y,sample.pickup),angle:lerp(from.angle,support.angle,sample.pickup)};
  const handAngle=character==='nexus'?SONNY_WRIST_ROTATION:penAngles.hand;
  const target=penGripAtNib(pen,pen.rotation,lerp(18,handAngle,sample.pickup));
  const supported=solveWorkerContact('left',left,body,{preferElbowOut:true}).pose;
  observedPaperPose={...body,...supported,...solveWorkerContact('right',target,{...body,...supported},{preferElbowOut:true}).pose,
   leftGrip:'sheet',leftGripAmount:writingSupportAmount*sample.pickup,rightGrip:'pen',rightGripAmount:sample.pickup};
 }
 if(changed){
  const trayWaiting=observation?.quality.workerQueue==='current' &&
   observation.pending?.some(row=>row.item===sample.item) && observation.activeItem!==sample.item;
  const label={print:'Printing the observed order',tray:trayWaiting?'Order '+sample.item+' on the tray · waiting for Worker':'Order on the intake tray',handoff:'Moving the active sheet to the work mat',
   writing:'Writing on the work mat','return-pen':'Returning the pen',dispatch:'Packing the completed report for the output tube'};
  if(stage==='print')observedFoley(sample.item,'print','printer',A.intake.x,.8);
  showPose(['empty','print','tray'].includes(stage)?presets.rest:presets.working);
  phase(label[stage]??'Settled source observations');
 }else renderRig();
}
function pointOnProp(name,point){
 const p=propPoses[name],r=p.rotation*Math.PI/180;
 const {x,y}=p.tray?projectIntakePoint(point,p.tray):point;
 return {x:p.x+p.scale*(x*Math.cos(r)-y*Math.sin(r)),y:p.y+p.scale*(x*Math.sin(r)+y*Math.cos(r))};
}
// All side IDs are viewer-relative: the robot's left arm is 'right'.
const intakePinch={x:-58,y:-18},nearIntakePinch={x:50,y:-15},rightIntakePinch={x:55,y:-12};
const rightPinch={x:30,y:-31},reviewPinch={x:-40,y:-31};
const outletClearance={x:930,y:470,angle:-15};
const clearOutletBody={shiftX:60,lean:0};
function intakeBendPoint(pinch,amount){
 if(pinch===intakePinch)return pinch;
 // Match the flat sheet's skew and scale around its far edge in scene.js.
 const dx=(pinch.x-intakePinch.x)*(1-.08*amount);
 return {x:intakePinch.x+dx,y:pinch.y+Math.tan(-8*amount*Math.PI/180)*dx};
}
function gripIntakePaper(side,pinch){
 hold('paper',side,projectIntakePoint(pinch,1),0,1,{tray:1});
}
function bendIntakePaper(pinch,amount,tray=0){
 scene.setPaperBend(amount);
 held.paper.point=projectIntakePoint(intakeBendPoint(pinch,amount),tray);
 held.paper.render={tray};
}
// The spare hand stays on the far side of the desk during the cross-body reach.
const sparePaperHand=(shiftX,y)=>({x:703+shiftX,y,angle:0});
const rightPaperBody=(shiftX,lean,view)=>({shiftX,lean,view,leftArmDepth:'behind'});

async function retrievePaperWithRightHand(token){
 await movePose(contactPose({left:sparePaperHand(0,494)},{view:'left'}),420,token);
 const reachWithSpare=(right,shiftX,lean,view,duration,draw)=>
  reach({right,left:sparePaperHand(shiftX,625)},rightPaperBody(shiftX,lean,view),duration,token,draw);
 await reachWithSpare({x:583,y:548,angle:35},-126,-3,'left',520);
 await reachWithSpare({x:481,y:539,angle:45},-225,-6,'left',440);
 await reachWithSpare({...pointOnProp('paper',rightIntakePinch),angle:39},-286,-10,'left',430);
 await closeGrip('right','sheet',token);
 gripIntakePaper('right',rightIntakePinch);
 await reachWithSpare({x:467,y:520,angle:56},-245,-6,'working',430,t=>{
  bendIntakePaper(rightIntakePinch,.7*t,1-t);syncHeld();
 });
 await reachWithSpare({x:587,y:536,angle:55},-139,-3,'working',520);
}

async function layPaper(token,pinch){
 if(pinch===rightIntakePinch){
  phase('Lowering the sheet onto the work mat','paper');
  await reach({right:{x:745,y:545,angle:36}},rightPaperBody(-45,-2,'working'),480,token,t=>{
   held.paper.rotation=lerp(held.paper.startRotation??-12,-6,t);
   bendIntakePaper(pinch,lerp(.7,.25,t));syncHeld();
  });
  await reach({right:{x:A.writing.x+pinch.x,y:A.writing.y+pinch.y,angle:12}},
   rightPaperBody(-35,3,'working'),670,token,t=>{
    held.paper.rotation=lerp(-6,0,t);
    bendIntakePaper(pinch,.25*(1-t));syncHeld();
   });
  detach('paper');put('paper',{visible:true,...A.writing,rotation:0,scale:1});await openGrip('right',token);
  await movePose(contactPose({left:sparePaperHand(-35,494)},rightPaperBody(-35,3,'working')),280,token);
  showPose({leftArmDepth:'front'});
  return;
 }
 phase('Lowering the sheet onto the work mat','paper');
 await reach({left:{x:A.writing.x+pinch.x,y:A.writing.y+pinch.y,angle:0}},
   {shiftX:pinch===nearIntakePinch?65:-48,lean:pinch===nearIntakePinch?-6:4,view:'working',leftElbowInward:0},1150,token,t=>{
    held.paper.rotation=lerp(held.paper.startRotation??-12,0,t);
    bendIntakePaper(pinch,.7*(1-t));syncHeld();
   });
 detach('paper');put('paper',{visible:true,...A.writing,rotation:0,scale:1});await openGrip('left',token);
}
async function pickRight(name,token,pinch=rightPinch){
 phase('Taking the sheet by its rear edge',name);
 const contact=pointOnProp(name,pinch);
 const routing=pinch===reviewPinch;
 const inward=routing&&character==='atlas'&&name==='note'?1:0;
 const body=inward?{shiftX:55,lean:10}
   :name==='note'?{shiftX:routing?100:128,lean:4}:{shiftX:routing?-100:-30,lean:4};
 if(inward){
  await reach({right:outletClearance},{...clearOutletBody,view:'working',rightElbowInward:1},350,token);
 }
 await reach({right:{...contact,angle:inward?-30:15}},{...body,view:'working',rightElbowInward:inward},850,token);
 await closeGrip('right','sheet',token);hold(name,'right',pinch,0);
}
async function fileReview(name,reviewId,item,token,retainedNote=false,stamped=false){
 const atlas=character==='atlas',aureus=character==='aureus';
 if(!held[name])await pickRight(name,token,atlas||aureus?reviewPinch:rightPinch);
 phase('Carrying the sheet to review',name);
 const turnClear=atlas&&!pose.rightElbowInward;
 if(turnClear){
  // Leave the mat with the usual bend and swivel alongside the shell.
  await reach({right:{x:920,y:490,angle:-65}},{shiftX:40,lean:0,view:'right'},540,token);
  await movePose({rightElbowInward:1},220,token);
 }
 const y=A.review.y-Math.min(7,state.reviews.length)*2.7;
 const pinch=held[name].point;
 // Atlas reaches past the shell along the clear tabletop before lowering into the tray.
 const approach=atlas?{shiftX:85,lean:8,rightElbowInward:.8}:aureus?{shiftX:110,lean:-5}:{shiftX:180,lean:8};
 const seat=atlas?{shiftX:105,lean:10,rightElbowInward:.6}:aureus?{shiftX:120,lean:5}:{};
 await reach({right:{x:A.review.x+pinch.x,y:y+pinch.y-24,angle:atlas?0:aureus?-40:-16}},
   {...approach,view:'right'},turnClear?680:1120,token,t=>{held[name].rotation=-8*Math.sin(Math.PI*t);if(name==='paper')scene.setPaperBend?.(.45*t);syncHeld();});
 await reach({right:{x:A.review.x+pinch.x,y:y+pinch.y,angle:atlas?-20:aureus?-100:-8}},
   seat,330,token,t=>{if(name==='paper')scene.setPaperBend?.(.45*(1-t));syncHeld();});
 detach(name);put(name,{visible:true,x:A.review.x,y,rotation:0,scale:1});await openGrip('right',token);hide(name);
 if(stamped)stampedReviewIds.add(reviewId);
 record('review.open',{item,reviewId,retainedNote,label:retainedNote?'Separate review note placed on the unresolved pile':'Flagged paper placed directly on the unresolved review pile'});
}
async function stampPaper(name,type,token){
 const sheet=propPoses[name],target=stampContact(sheet);
 if(!target||Object.keys(held).length)return false;
 const park={x:STAMP_REST.x+STAMP_GRIP.x,y:STAMP_REST.y+STAMP_GRIP.y,angle:12};
 const atlasNote=name==='note'&&character==='atlas';
 const aureusNote=name==='note'&&character==='aureus';
 const down={x:target.x+STAMP_GRIP.x,y:target.y+STAMP_GRIP.y,angle:atlasNote?20:aureusNote?-40:12};
 const ink={...park,y:park.y+STAMP_INK_TRAVEL};
 const lift={...park,y:park.y-30},above={...down,y:down.y-30,angle:atlasNote?80:down.angle};
 const home={shiftX:30,lean:4,view:'working',rightElbowInward:0};
 const liftBody={...home,rightElbowInward:atlasNote?1:0};
 const work=atlasNote?{shiftX:100,lean:5,view:'working',rightElbowInward:1}
   :aureusNote?{shiftX:80,lean:0,view:'working'}
   :{shiftX:name==='note'?128:-60,lean:4,view:'working'};
 // Preflight the same canonical contacts used by the established cast rigs.
 let planned={...pose};
 try{
  for(const [point,body]of [[park,home],[ink,home],[lift,liftBody],[above,work],[down,work],[above,work],[lift,home],[park,home]]){
   const solved=solveContact('right',point,{...planned,...body,recline:0},{preferElbowOut:character==='pixel'});
   if(solved.error>3)throw Error('Stamp contact outside registered reach');
   planned=solved.pose;
  }
 }catch(error){trace('stamp.skipped',{name,reason:error.message});return false;}
 phase('Picking up the rubber stamp');
 await reach({right:park},home,680,token);
 await closeGrip('right','capsule',token);
 hold('stamp','right',STAMP_GRIP,0);
 phase('Inking the rubber stamp on the desk pad','stamp');
 await reach({right:ink},home,170,token);
 await tween(100,()=>{},token);
 phase('Lifting the stamp clear of the desk');
 await reach({right:lift},liftBody,320,token);
 phase('Positioning the stamp above the document');
 await reach({right:above},work,570,token);
 phase('Pressing the rubber stamp against the paper');
 await reach({right:down},work,280,token);
 const mark=stampImpression(propPoses[name],propPoses.stamp);
 if(mark){
  scene.setDocumentStamp(name,type,mark);
  trace('stamp.contact',{name,disposition:type,mark,stamp:{...propPoses.stamp},paper:{...propPoses[name]}});
  cue('stamp-thunk',{x:target.x,intensity:.85});
 }else trace('stamp.skipped',{name,reason:'Rendered pad missed the page contact'});
 await tween(140,()=>{},token);
 phase('Lifting the stamped pad');
 await reach({right:above},work,300,token);
 await reach({right:lift},home,570,token);
 phase('Returning the rubber stamp to its resting place');
 await reach({right:park},home,340,token);
 detach('stamp');put('stamp',{visible:true,...STAMP_REST});await openGrip('right',token);
 return !!mark;
}
function travelCapsule(kind,time){
 const reduced=$('#reduced-motion').checked,route=kind==='intake'?A.intakeRoute:A.outboundRoute;
 const {progress,...carrier}=capsulePose(route,time,{reduced});
 polish.travel(kind,progress,reduced);mechanical.travel(kind,progress,reduced);scene.setCapsuleGlint(kind,reduced?0:progress);
 put(kind==='intake'?'incoming':'capsule',{visible:time<1,...carrier,scale:kind==='outlet'&&time>0?1.4:1});
 if(kind==='outlet')receiving.setOutlet(time<1?1:0);
}
function vent(kind,id){
 const reduced=$('#reduced-motion').checked;
 mechanical.vent(kind,animationTime,reduced);
 cue('valve-hiss',{id,x:kind==='intake'?A.intake.x:A.outlet.x,intensity:.6});
}
async function writeSonnyMarks(token,pass,writingBody){
 const initial=sonnyWriting(0);
 const grip=({nib})=>penGripAtNib({x:A.writing.x+nib.x,y:A.writing.y+nib.y},SONNY_PEN_ROTATION,SONNY_WRIST_ROTATION);
 const rotation=held.pen.rotation;
 presentationWork={kind:'pen-work',id:demoGeneration+'/'+runNumber};
 await reachWriting({left:writingSupport(A.writing),right:grip(initial)},writingBody,530,token,t=>{
  held.pen.rotation=lerp(rotation,SONNY_PEN_ROTATION,t);syncHeld();
 });
 const pace=Math.min(workPace({observation,feedCurrent:!!attachedSource&&feedStatus==='current',demoState:state}),1+workshopPressure*.55);
 let sounded=null;
 await tween(SONNY_WRITING_DURATION/pace,t=>{
  const sample=sonnyWriting(t*SONNY_WRITING_DURATION);
  penDown=sample.down;
  showPose({rightContact:grip(sample)},false);
  const strokeId=sample.down?`sonny-nib-${pass}-${sample.mark}`:undefined;
  if(pass===0)scene.setInkStrokes(sample.ink,strokeId);
  if(strokeId&&strokeId!==sounded){sounded=strokeId;cue('nib',{id:strokeId,x:propPoses.pen.x});}
 },token,{linear:true});
 const contact=grip(sonnyWriting(SONNY_WRITING_DURATION));
 const settled=solveTargets({right:contact},{});
 showPose({...settled.pose,rightContact:undefined});
}
async function writePaper(token){
 const penAngles=writingPenAngles(character),writingBody=writingStance(character);
 const penContact=nib=>penGripAtNib(nib,penAngles.barrel,penAngles.hand);
 phase('Picking up the pen');await reach({right:{...pointOnProp('pen',penPinch),angle:10}},{shiftX:-20,lean:4,view:'working'},1000,token);
 await closeGrip('right','pen',token);hold('pen','right',penPinch,A.restingPen.rotation);
 await movePose({leftGrip:'sheet',leftGripAmount:writingSupportAmount},200,token);
 const passes=$('#long-work').checked?8:1;
 for(let pass=0;pass<passes;pass++){
  presentationWork=null;
  penDown=false;phase('Considering the assignment with the pen clear of the paper');
  await reach({right:{x:800,y:564,angle:18}},{view:'thinking',writingElbowRoom:0},420,token);
  penPerformer=awareness;penProgress=0;penClear=true;if($('#working-personality').checked&&pass%3===0)cue('thought',{x:768});await tween((passes>1?3800:700)/Math.min(workPace({observation,feedCurrent:!!attachedSource&&feedStatus==='current',demoState:state}),1+workshopPressure*.55),t=>{penProgress=t;},token);
  penClear=false;penProgress=null;penPerformer=null;cosmeticPenAngle=0;syncHeld();
  phase('Writing with the nib on the paper');
  if(character==='nexus'){await writeSonnyMarks(token,pass,writingBody);continue;}
  for(let row=0;row<3;row++){
   // Land one stroke before the first endpoint so all four strokes move the nib.
   const first=documentStroke(row,0),contact=penContact({x:A.writing.x+first.x,y:A.writing.y+first.y});
   // The demo camera can approach while the pen is already moving to the page.
   if(row===0)presentationWork={kind:'pen-work',id:demoGeneration+'/'+runNumber};
   const initialRotation=held.pen.rotation;
   await reachWriting(row===0?{left:writingSupport(A.writing),right:contact}:{right:contact},writingBody,350,token,t=>{held.pen.rotation=lerp(initialRotation,penAngles.barrel,t);syncHeld();});
   // Seed the landed nib before the first endpoint, including settled motion.
   scene.addInkPoint(propPoses.pen.x-A.writing.x,propPoses.pen.y-A.writing.y,row);
   penDown=true;
   for(let stroke=0;stroke<4;stroke++){
    const point=documentStroke(row,stroke+1),nib={x:A.writing.x+point.x,y:A.writing.y+point.y};
    const strokeId=`nib-${pass}-${row}-${stroke}`;
    let priorNib={...propPoses.pen};
    await reachWriting({right:penContact(nib)},{},125/Math.min(workPace({observation,feedCurrent:!!attachedSource&&feedStatus==='current',demoState:state}),1+workshopPressure*.55),token,t=>{
     const nib=propPoses.pen,travel=Math.hypot(nib.x-priorNib.x,nib.y-priorNib.y);
     scene.addInkPoint(nib.x-A.writing.x,nib.y-A.writing.y,row,strokeId);
     if(travel>.02)cue('nib',{id:strokeId,x:nib.x});priorNib={...nib};
    });
   }
  }
 }
 presentationWork=null;
 penClear=false;penDown=false;cosmeticPenAngle=0;
 phase('Returning the pen to its resting place');
 const returnRotation=held.pen.rotation;
 await reach({right:penGripAtNib(A.restingPen,A.restingPen.rotation,10)},{shiftX:-20,lean:4,writingElbowRoom:0},700,token,t=>{held.pen.rotation=lerp(returnRotation,A.restingPen.rotation,t);syncHeld();});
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
 phase('Retrieving the empty carrier from beneath the desk');
 // The elbow and fingers both clear the painted desktop at this waypoint.
 // Change depth there so the same arm can lower behind the desk and rise again.
 const clearance={x:892,y:482,angle:-15};
 await reach({right:clearance},{shiftX:90,lean:0,view:'working',rightArmDepth:'front',rightElbowInward:0},1000,token);
 showPose({rightArmDepth:'behind'});
 await reach({right:{...supportAt(A.capsuleStorage),angle:20}},
   {rightArmDepth:'behind'},510,token);
 await closeGrip('right','capsule',token);
 hold('capsule','right',carrierSupport,0);
 phase('Lifting the empty carrier above the desk');
 await reach({right:clearance},{rightArmDepth:'behind'},680,token);
 showPose({rightArmDepth:'front'});
 phase('Holding the carrier and unscrewing its cap');
 await reach({right:{...supportAt(dock),angle:20},left:{...capOnDock,angle:-35}},
   {shiftX:118,lean:0,view:'working'},850,token);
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
 const rollStart=scene.getPaperRollContact(0);
 await reach({left:{x:A.writing.x+rollStart.x,y:A.writing.y+rollStart.y,angle:0},right:support},
   {shiftX:20,lean:0,view:'working'},850,token);
 await closeGrip('left','sheet',token);
 let rollSound=false;
 // Keyframe the winding edge and the contacting fingers together. Explicitly
 // settle the final shape even if reduced motion skipped intermediate frames.
 for(let i=1;i<=5;i++){
  const from=(i-1)/5,to=i/5;
  const grip=scene.getPaperRollContact(to);
  await reach({left:{x:A.writing.x+grip.x,y:A.writing.y+grip.y,angle:0},right:support},
    {shiftX:15,lean:-10},170,token,t=>{scene.setPaperShape(lerp(from,to,t));if(t>0&&!rollSound){rollSound=true;cue('roll',{x:A.writing.x});}});
 }
 scene.setPaperShape(1);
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
 cue('latch-click',{x:center.x});
 await openGrip('left',token);
}
async function playCycle(){
 if(observation)return;
 ++importRequest;
 const hadDesk=!!deskSnapshot();if(hadDesk)interruptDesk();
 pauseMotion({preserveDesk:hadDesk,workInterrupt:true});manualOverride=false;const token=epoch;
 if(state.activeItem!==null)record('sample.interrupted',{item:state.activeItem,label:'A new demonstration started after this sample was stopped'});
 setBusy(true);++runNumber;awareness=createAwareness({character,seed:runNumber});
 const item=`sample-${runNumber}`,reviewId=`review-${runNumber}`,outcome=$('#outcome').value;demoTitles.set('work:'+item,'Assignment '+runNumber);deskReset();choosePreset('');
 // The split review slip is desk stationery. Its marked face stays beside the result until pickup.
 if(outcome==='split')put('note',{visible:true,x:995,y:569,rotation:0,scale:1});
 $('#sample-note').textContent={dispatch:'The sample will complete, load and send one result.',local:'The completed sheet will stay on the desk.',review:'This flagged sheet goes directly to the review pile.',split:'A safe result will be sent and a separate review note retained.'}[outcome];
 try{
  if(state.director)record('role',{role:'director',active:false,label:'Previous demonstration Director activity ended'});
  if(state.continuity)record('role',{role:'continuity',active:false,label:'Previous demonstration Continuity activity ended'});
  await movePose({...presets.rest,...($('#reduced-motion').checked?{}:{view:'left',gazeX:-.55})},650,token);detach('incoming',scene.propsLayer);
  let printerSound=false;
  const arrivalRoute=$('#sample-arrival').value==='desk-drop'?'desk-drop':'email';
  phase(arrivalRoute==='email'?'Assignment capsule travelling into INTAKE':'Courier bringing a receiving-desk item');
  await demonstrateReceipt(item,arrivalRoute,token);
  hide('incoming');if(arrivalRoute==='email')vent('intake','vent-'+item);phase('The intake prints a new assignment','paper');record('intake',{item,flagged:outcome==='review',reviewRoute:outcome==='review',reviewId,label:outcome==='review'?'Flagged intake observed with an established review route':'New assignment received at INTAKE'});
  const atlas=character==='atlas',aureus=character==='aureus',rightIntake=!atlas&&!aureus;
  scene.placeProp('paper',scene.intakePaperLayer);
  await tween(1100,t=>{put('paper',{visible:true,...intakeSheetPose(A.intake,0,t),scale:1});if(!printerSound){printerSound=true;cue('printer',{id:`printer-${item}`,x:A.intake.x});}},token);
  phase('Reaching for the edge of the sheet','paper');
  const pinch=rightIntake?rightIntakePinch:nearIntakePinch;
  if(rightIntake){
   await retrievePaperWithRightHand(token);
  }else{
   // Atlas optic clearance and Aureus's shorter seated reach retain their qualified route.
   const intakeBody=atlas?{shiftX:-175,lean:-5,leftElbowInward:1}:{shiftX:-180,lean:5};
   await reach({left:{x:490,y:568,angle:atlas?20:65}},
    {shiftX:-130,lean:0,view:'left',leftElbowInward:atlas?1:0},690,token);
   await reach({left:{...pointOnProp('paper',pinch),angle:atlas?140:120}},
    {...intakeBody,view:'left'},610,token);
   await closeGrip('left','sheet',token);gripIntakePaper('left',pinch);
   await reach({left:{x:490,y:568,angle:atlas?20:65}},
    {shiftX:-130,lean:0,view:'working'},400,token,t=>{
     bendIntakePaper(pinch,.7*t,1-t);syncHeld();
    });
  }
  if(outcome==='review'){
   held.paper.startRotation=0;await layPaper(token,pinch);const stamped=await stampPaper('paper','review',token);await fileReview('paper',reviewId,item,token,false,stamped);record('role',{role:'director',active:true,label:'Director independently reviewing the flagged note'});await movePose(presets.rest,900,token);await tween(900,()=>{},token,{semantic:true});record('role',{role:'director',active:false,label:'Director activity ended; the review note remains unresolved'});
  }else{
   const readingGrip=atlas
    ? {x:A.reading.x-98,y:A.reading.y+40,angle:10}
    : {x:A.reading.x-60,y:A.reading.y-5,angle:10};
   const bentPinch=intakeBendPoint(pinch,.7);
   const dx=bentPinch.x-intakePinch.x,dy=bentPinch.y-intakePinch.y,r=-12*Math.PI/180;
   readingGrip.x+=dx*Math.cos(r)-dy*Math.sin(r);
   readingGrip.y+=dx*Math.sin(r)+dy*Math.cos(r);
   phase('Lifting and reading the assignment','paper');
   const readTargets=rightIntake?{right:{...readingGrip,angle:72}}:{left:readingGrip,right:{x:788,y:564}};
   const readBody=rightIntake?rightPaperBody(-35,-3,'working'):{shiftX:-64,lean:-2,view:'working',leftElbowInward:0};
   await reach(readTargets,readBody,rightIntake?1050:1500,token,t=>{held.paper.rotation=lerp(0,-12,t);bendIntakePaper(pinch,.7);syncHeld();});
   record('work.started',{item,label:'Worker started reading the assignment'});
   const readingBase={...pose};let paperRustled=false,inspectionVariant;
   await tween(850,p=>{
    const inspection=samplePaperInspection({character,sequence:runNumber-1,progress:p,basePose:readingBase,side:rightIntake?'right':'left'});
    if(inspectionVariant!==inspection.variant){inspectionVariant=inspection.variant;trace('paper.inspection',{item,variant:inspectionVariant});}
    held.paper.rotation=inspection.rotation;bendIntakePaper(pinch,inspection.bend);showPose({...readingBase,...inspection.pose},false);
    if(!paperRustled&&p>=PAPER_RUSTLE_PROGRESS){paperRustled=true;if(p<1&&!$('#reduced-motion').checked)cue('paper',{id:'inspect-'+item,x:propPoses.paper.x,intensity:.5});}
   },token,{linear:true});
   held.paper.startRotation=-12;await layPaper(token,pinch);await writePaper(token);
   record('work.completed',{item,label:'Work completed locally; sending is still separate'});
   await stampPaper('paper','done',token);
   if(outcome==='split'){
    phase('Preparing a separate review note');const stamped=await stampPaper('note','review',token);await fileReview('note',reviewId,item,token,true,stamped);record('role',{role:'director',active:true,label:'Director activity observed on the separate review note'});
   }
   if(outcome==='local'){
    await pickRight('paper',token);phase('Placing the completed result in the holding area');await reach({right:{x:A.localResult.x+30,y:A.localResult.y-31,angle:5}},{shiftX:40,lean:8,view:'working'},950,token);detach('paper');put('paper',{visible:true,...A.localResult,rotation:0,scale:1});await openGrip('right',token);
   }else{
    await loadCapsule(token);phase('Carrying the closed capsule to the outbound tube');
    if(atlas)await reach({right:outletClearance},{...clearOutletBody,view:'right',rightElbowInward:1},420,token);
    const approachCenter=atlas?{x:1042,y:523}:aureus?{x:1042,y:515}:{x:1070,y:512};
    const approach={...supportAt(approachCenter,-24),angle:atlas?-80:aureus?-60:-24};
    const approachBody=atlas?{shiftX:130,lean:-5}:aureus?{shiftX:80,lean:0}:{shiftX:180,lean:6};
    const seatBody=atlas?{shiftX:170,lean:-10}:aureus?{shiftX:170,lean:0}:{shiftX:180,lean:8};
    await reach({right:approach},{...approachBody,view:'right'},1000,token,t=>{held.capsule.rotation=-24*t;syncHeld();});
    await reach({right:{...supportAt(A.outlet,-39),angle:atlas?-160:-40}},
      {...seatBody,view:'right'},600,token,t=>{held.capsule.rotation=lerp(-24,-39,t);syncHeld();});
    detach('capsule',scene.propsLayer);put('capsule',{visible:true,...A.outlet,rotation:-39,scale:1});await openGrip('right',token);
    record('dispatch',{item,label:'One outbound dispatch observed at the tube release'});vent('outlet','vent-outlet-'+item);phase('Capsule travelling inside the outbound tube','capsule');
    const departurePose={...pose};let outletSound=false;
    const retreatPose=atlas||aureus?contactPose({right:approach},{...approachBody,view:'right'}):null;
    await tween(3200,t=>{
      travelCapsule('outlet',t);
      if(!outletSound){
       outletSound=true;cue('outlet',{id:`outlet-${item}`,x:A.outlet.x,endX:A.outboundRoute.at(-1)[0],travelRoute:A.outboundRoute,easedTravel:true});
      }
      if(t>.16){
       const progress=(t-.16)/.84;
       const retreating=retreatPose&&progress<.42;
       const from=retreatPose&&!retreating?retreatPose:departurePose;
       const to=retreating?retreatPose:presets.rest;
       const k=smoothstep(!retreatPose?progress:retreating?progress/.42:(progress-.42)/.58);
       const watching=atlas||aureus||propPoses.capsule.y>=A.outboundRoute.at(-2)[1];
       const returned=watching?{...departurePose,view:'right'}:{...departurePose,view:'front',gazeX:0,gazeY:0};
       for(const key of Object.keys(presets.rest))
        if(typeof presets.rest[key]==='number'&&!['gazeX','gazeY','tilt'].includes(key))returned[key]=lerp(from[key]??0,to[key]??0,k);
       showPose(returned,false);
      }
    },token,{linear:true});hide('capsule');record('delivery',{item,label:'Delivery separately confirmed; no second departure'});
   }
   if(state.director)record('role',{role:'director',active:false,label:'Director activity ended independently'});
   await movePose(presets.rest,950,token);
  }
  timeline.finished();
  record('idle',{label:'Worker explicitly idle; outstanding review membership preserved'});phase('At rest');idleStarted=animationTime;
  if(state.completed.includes(item)&&state.completed.length%5===0)punctuate('milestone','demo-'+demoGeneration+'-'+item,true);
  $('#sample-note').textContent=outcome==='review'?'The flagged sheet was filed without being completed or sent.':outcome==='local'?'The result is complete and still on the desk. No dispatch occurred.':outcome==='split'?'The safe result was sent once. Its separate review note remains.':'The result was completed, loaded and sent once. Delivery was a separate event.';
 }catch(error){if(error!==cancelled){console.error(error);phase('Contact needs correction — sample stopped');$('#activity').textContent=error.message;}}
 finally{if(token===epoch){setBusy(false);void settleCharacterChoice(true);}}
}

function userPose(next){pauseMotion();choosePreset('');showPose(next);phase('Manual pose');}
for(const b of all('[data-preset]'))listen(b,'click',()=>{pauseMotion();choosePreset(b.dataset.preset);const target={...presets[b.dataset.preset]};for(const h of Object.values(held)){target[h.side+'Grip']=pose[h.side+'Grip'];target[h.side+'GripAmount']=pose[h.side+'GripAmount'];}showPose(target);phase('Manual pose');});
for(const b of all('[data-view]'))listen(b,'click',()=>userPose({view:b.dataset.view,expression:'neutral',blink:false,gazeX:0,gazeY:0}));
for(const b of all('[data-expression]'))listen(b,'click',()=>userPose({expression:b.dataset.expression,blink:false}));
for(const input of all('[data-pose]'))listen(input,'input',()=>userPose({[input.dataset.pose]:Number(input.value)}));
listen($('#arm-depth'),'change',e=>userPose({armDepth:e.target.checked?'behind':'front',leftArmDepth:e.target.checked?'behind':'front',rightArmDepth:e.target.checked?'behind':'front'}));
for(const side of ['left','right'])listen($('#'+side+'-arm-depth'),'change',e=>userPose({[side+'ArmDepth']:e.target.checked?'behind':'front'}));
listen($('#gaze'),'change',e=>{const g={center:[0,0],left:[-1,0],right:[1,0],down:[0,1],up:[0,-1]}[e.target.value];userPose({gazeX:g[0],gazeY:g[1]});});
listen($('#reset-pose'),'click',()=>{pauseMotion();choosePreset('rest');const next={...presets.rest};for(const h of Object.values(held)){next[h.side+'Grip']=pose[h.side+'Grip'];next[h.side+'GripAmount']=pose[h.side+'GripAmount'];}showPose(next);phase('Manual pose');});
listen($('#blink'),'click',async()=>{pauseMotion();const token=epoch;showPose({blink:true});await tween(180,()=>{},token).catch(()=>{});if(token===epoch)showPose({blink:false});});
scrubber=mountScrubber({root:$('#animation-scrubber'),timeline,signal:uiLifetime.signal});
listen($('#play-cycle'),'click',playCycle);listen($('#stop-cycle'),'click',pauseMotion);
listen($('#pause-cycle'),'click',()=>{if(attachedSource)return;paused=!paused;clearMusicMotion();interruptPresentation('pause');demoTransport=paused?'paused':'active';++presentationClock;sound.setPaused(paused);cancelLife();updateWorkload();$('#pause-cycle').textContent=paused?'Resume':'Pause';updateDemoEventControls();trace('pause',{paused});});
function resetSample(){if(attachedSource)return;idlePerformance.cancel();++demoGeneration;demoProjectionSequence=0;demoTitles.clear();workPage=0;expandedWork.clear();$('#role-receipt').hidden=true;++importRequest;pauseMotion();clearReceiving('demo-reset',{forget:true});observation=null;demoTransport='idle';state=createPreviewState();stampedReviewIds.clear();manualOverride=false;updateWorkload();deskReset();showPose(presets.rest);choosePreset('rest');phase('At rest');renderState();setBusy(false);$('#source-status').textContent='Demonstration mode. No runtime connection.';$('#sample-note').textContent='Completion and sending are separate steps. Review slips persist until explicitly resolved.';void settleCharacterChoice(false);}
listen($('#reset-preview'),'click',resetSample);
listen($('#preview-demo'),'click',()=>{if(attachedSource)return;if(busy)return;closeShellOptions({restoreFocus:true});if(observation){resetSample();return;}$('#outcome').value=['dispatch','review','split','local'][runNumber%4];playCycle();});
listen($('#clear-review'),'click',()=>{if(observation)return;const reviewId=state.reviews[0];if(reviewId){stampedReviewIds.delete(reviewId);record('review.closed',{reviewId,label:'This specific demonstration review slip was explicitly resolved'});}});
listen($('#show-guides'),'change',e=>scene.setGuides(e.target.checked));listen($('#hide-art'),'change',e=>{svg.setAttribute('data-hide-character',String(e.target.checked));if(e.target.checked)clearReceiving('appearance-hidden');renderRig();if(attachedSource)drawObservedPaper();});
function motionPreferenceChanged(){
 syncPresentationControl();if(presentationReduced())interruptPresentation('reduced-motion',{force:true});
 if(attachedSource)drawObservedPaper();
 if(!$('#reduced-motion').checked)return;
 clearReceiving('reduced-motion');
 idlePerformance.cancel();cancelLife();sound.cancel();mechanical.clear();polish.clear();clearAtmosphere();microOverlay={};dj.clearDuck();
 if(!paused&&!document.hidden&&!busy){clearIdlePose();clearSensory();if(motion.startsWith('Idle ·'))phase('At rest');}
}
listen($('#reduced-motion'),'change',motionPreferenceChanged);
listen(motionPreference,'change',e=>{$('#reduced-motion').checked=e.matches;motionPreferenceChanged();});
listen($('#idle-motion'),'change',e=>{idlePerformance.cancel();sound.cancelDecorative();clearIdlePose();if(e.target.checked){manualOverride=false;idleStarted=animationTime;}if(motion.startsWith('Idle ·'))phase('At rest');});
function showImported(text){if(attachedSource)return;const view=importObservationText(text);pauseMotion();workPage=0;$('#role-receipt').hidden=true;observation=view;updateWorkload();deskReset();showPose(presets.rest);phase('Settled imported observations — no live connection');renderState();setBusy(false);$('#source-status').textContent=`Imported ${view.source} / ${view.scope.run}. ${view.availability} file; facets are labeled separately. Run ${view.scope.run}, worker ${view.scope.worker}, queue ${view.scope.queue}. This is not a live connection; — means unknown. Last-known values retain their source sequence. Director: ${roleStatus(view,'director')}. Continuity: ${roleStatus(view,'continuity')}.`;}
listen($('#load-observations'),'click',()=>{if(attachedSource)return;++importRequest;try{showImported($('#observation-json').value);}catch(e){$('#source-status').textContent='Could not import: '+e.message;}});
listen($('#load-example'),'click',async()=>{if(attachedSource)return;const request=++importRequest;try{const response=await fetch('./fixtures/observations-example.json');if(!response.ok)throw new Error('Example unavailable');const text=await response.text();if(request!==importRequest)return;$('#observation-json').value=text;showImported(text);}catch(e){if(request===importRequest)$('#source-status').textContent=e.message;}});
listen($('#observation-file'),'change',async e=>{if(attachedSource)return;const request=++importRequest;try{const file=e.target.files[0];if(!file)return;if(file.size>MAX_OBSERVATION_BYTES)throw new Error('Choose a sanitized JSON file under 2 MB');const text=await file.text();if(request!==importRequest)return;$('#observation-json').value=text;showImported(text);}catch(error){if(request===importRequest)$('#source-status').textContent='Could not import: '+error.message;}});
async function connectObservationSource(){
 if(STUDIO_MODE||SIM_MODE)return;
 let source;
 try{
  source=await loadObservationSource({signal:uiLifetime.signal});
 }catch{
  if(!disposed&&!observation)$('#source-status').textContent='Observation source settings could not be loaded. Demonstration is available.';
  return;
 }
 if(!source||disposed)return;
 ++importRequest;
 pauseMotion();
 clearReceiving('source-attachment',{forget:true});
 attachedSource=source;
 manualOverride=false;demoTransport='idle';
 feedStatus='connecting';
 const emptyView=observationView(createObservationState(source.scope,source.version));
 observation=emptyView;
 workPage=0;
 $('#role-receipt').hidden=true;
 for(const id of ['reset-preview','long-work','preview-life','preview-receiving','load-observations','load-example','observation-file','observation-json']){
  $('#'+id).disabled=true;
 }
 updateWorkload();
 deskReset();
 showPose(presets.rest);
 phase('Settled source observations');
 setBusy(false);
 observationFeed=createObservationFeed(source,{onUpdate({view,status,cue:occurrence,cues=[],continuedFrom=null,paperCuts=[]}){
   const occurrences=cues.length?cues:(occurrence?[occurrence]:[]);
  if(disposed)return;
  contactOverlay=null;
  const wasFreshIdle=idleEvidence({observation,feedCurrent:feedStatus==='current'});
  const previousObservation=observation,previousFeedStatus=feedStatus;
  observation=view??emptyView;
  feedStatus=status;
  // A new accepted work occurrence or activity change owns the foreground even
  // when both source cuts say working. Equal-state heartbeats are not arrivals.
  const activityChanged=previousFeedStatus==='current'&&previousObservation?.quality.activity==='current'&&
   observation.quality.activity==='current'&&(previousObservation.activeItem!==observation.activeItem||previousObservation.phase!==observation.phase);
  if(status==='current'&&(occurrences.some(item=>['receipt','intake','outbound'].includes(item.type))||activityChanged)){
   const hadGroove=hasMusicGroove();
   clearDance('source-work-priority');if(hadGroove)renderRig();
  }
  if(!choreographyRolesQuiet()){
   const hadGroove=hasMusicGroove();
   clearDance('role-priority');if(hadGroove)renderRig();
  }
  const sourceStopped=['stopped','stopped.owner'].includes(observation.phase)&&observation.quality.activity==='current';
  const crossedStop=paperCuts.some(cut=>cut.quality.activity==='current'&&['stopped','stopped.owner'].includes(cut.phase));
  const ambientHardStop=applyHardAmbientBoundary({status,observation,paperCuts},()=>{
   // Clear actors and props, not just the next scheduled cameo. A STOP and
   // immediate Start in one publication must still end the old performance.
   idlePerformance.cancel();
   sound.cancelDecorative();
   clearMusicMotion();
   clearIdlePose();
   cancelLife();
   clearAtmosphere();
   mechanical.clear();polish.clear();
   sound.setAmbientRoom(null);
   if(motion.startsWith('Idle ·'))phase('Settled source observations');
  });
  if(status!=='current'||sourceStopped||crossedStop){
   sound.cancelByPrefix('observed-');
   clearReceiving(sourceStopped||crossedStop?'source-stopped':'source-'+status,{forget:status==='connecting'});
  }else {
   for(const occurrence of occurrences){
    const arrival=arrivalFromObservation(observation,{status,provenance:source.provenance,cue:occurrence});
    if(arrival&&!document.hidden&&!manualOverride&&!$('#hide-art').checked){
     cancelLife({preserveDesk:true,preserveAmbientDue:true});if(deskSnapshot())interruptDesk();
     const offer=receiving.offer(arrival);
     if(offer.accepted&&source.provenance==='producer'){
      const registration=presentingIntake.start(arrival);
      void offer.done.then(result=>{
       if(disposed||attachedSource!==source)return;
       if(presentingIntake.settle(arrival.id,registration,result.completed)){
        drawObservedPaper();
        drawIntakeActivity();
       }
      });
     }
    }
   }
  }
  // Accepted source cuts preempt optional stories before the next render tick.
  if(!groundedSourceReady()||paperCuts.some(cut=>!groundedOfficeCutEligible({...cut,queueCount:cut.pending?.length}))){
   // A role/review can begin and clear within one poll. Never carry an old
   // performance across an intervening authoritative cut, or replay its payoff.
   interruptGrounded();
  }
  if(!deskSourceReady()){
   interruptPresentation('source-priority');
   if(deskSnapshot())interruptDesk();
   const office=life.snapshot();
   if(office.background==='cart-double-take'||office.pending==='cart-double-take'){
    cancelLife({preserveDesk:true});
    sound.cancelDecorative();
   }
  }
  if(!ambientHardStop&&wasFreshIdle&&!idleEvidence({observation,feedCurrent:status==='current'})){
   idlePerformance.cancel();
   sound.cancelDecorative();
   clearIdlePose();
   cancelLife({preserveDesk:true,preserveAmbientDue:true});
   if(motion.startsWith('Idle ·'))phase('Settled source observations');
  }
  observedPaper.observe(view,{status,animate:canAnimateObservedPaper(),time:animationTime,continuedFrom,paperCuts});
  drawObservedPaper();
  const sourceScope=observation.scope??source.scope;
  $('#source-status').textContent=`${feedLabel()} ${sourceScope.source} / ${sourceScope.run}. ${feedLabels[status]}. Worker ${sourceScope.worker}, queue ${sourceScope.queue}. Facets have separate availability.`;
  renderState();
  if(status==='current'&&paperCuts.some(cut=>cut.quality.activity==='current'&&cut.phase==='stopped.owner'))
   dj.cancelPendingPressure?.(); // interrupt the fade, but project the final accepted workload
  updateWorkload();
 }});
 observationFeed.start();
}
const roomNames=Object.fromEntries(ROOM_CHOICES.map(item=>[item.id,item.label]));
for(const choice of ROOM_CHOICES){
 if($('[data-room="'+choice.id+'"]'))continue;
 const button=document.createElement('button');button.type='button';button.dataset.room=choice.id;button.setAttribute('aria-pressed','false');
 const image=document.createElement('img');image.src=environment.imageURL(choice.id);image.alt='';const label=document.createElement('span');label.textContent=choice.label;button.append(image,label);$('.room-picker').append(button);
}
const materialNames={}, sceneTileViews=new Map();
function addSceneTiles(select,kind){
 if(!STUDIO_MODE&&!select.closest('label')?.hidden)sceneTileViews.set(select.id,mountSceneChoiceTiles(select,kind,{signal:uiLifetime.signal}));
}
function syncSceneTiles(id){sceneTileViews.get(id)?.();}
const receivingStyle=$('#receiving-style');
const equipmentOptions=[
 ['machine','intake','intakeStyle',MACHINE_CHOICES],
 ['inbound','inbound','inboundStyle',PIPE_CHOICES],
 ['outlet','outlet','outletStyle',PIPE_CHOICES],
];
const defaultStyle=RECEIVING_STYLE_PRESETS.find(({id})=>id===DEFAULT_RECEIVING_STYLE_PRESET);
receiving.setStyles({machine:savedAppearance.intakeStyle??defaultStyle.machine,
 inbound:savedAppearance.inboundStyle??defaultStyle.inbound,outlet:savedAppearance.outletStyle??defaultStyle.outlet});
for(const {id,label} of RECEIVING_STYLE_PRESETS){
 const option=document.createElement('option');option.value=id;option.textContent=label;receivingStyle.append(option);
}
function syncReceivingStyle(){
 const {machine,inbound,outlet}=receiving.snapshot().styles;
 const preset=RECEIVING_STYLE_PRESETS.find(style=>style.machine===machine&&style.inbound===inbound&&style.outlet===outlet);
 $('#receiving-style-custom').hidden=!!preset;
 receivingStyle.value=preset?.id??'custom';
 for(const [part,id] of equipmentOptions){
  $('#'+id+'-style').value={machine,inbound,outlet}[part];
  syncSceneTiles(id+'-style');
 }
 syncSceneTiles('receiving-style');
}
for(const [part,id,key,choices] of equipmentOptions){
 const select=$('#'+id+'-style');
 for(const {id:value,label} of choices){
  const option=document.createElement('option');option.value=value;option.textContent=label;select.append(option);
 }
 addSceneTiles(select,part);
 listen(select,'change',()=>{
  if(!choices.some(choice=>choice.id===select.value))return;
  receiving.setStyles({[part]:select.value});
  preferences.save({[key]:select.value});
  syncReceivingStyle();
  trace('receiving.style',{part,value:select.value});
 });
}
syncReceivingStyle();
addSceneTiles(receivingStyle,'preset');
listen(receivingStyle,'change',()=>{
 const preset=RECEIVING_STYLE_PRESETS.find(({id})=>id===receivingStyle.value);
 if(!preset)return;
 const {machine,inbound,outlet}=preset;
 receiving.setStyles({machine,inbound,outlet});
 preferences.save({intakeStyle:machine,inboundStyle:inbound,outletStyle:outlet});
 syncReceivingStyle();
 trace('receiving.style',{preset:preset.id,machine,inbound,outlet});
});
for(const [courier,variants]of Object.entries(COURIER_VARIANTS))for(const [variant,label]of Object.entries(variants)){
 const option=document.createElement('option');option.value=courier+':'+variant;option.textContent=courier[0].toUpperCase()+courier.slice(1)+' · '+label;$('#courier-variant').append(option);
}
listen($('#preview-receiving'),'click',()=>{
 if(attachedSource||observation||busy||paused||manualOverride||demoTransport==='stopped'){
  $('#receiving-preview-status').textContent='Reset the demonstration before previewing a delivery.';return;
 }
 cancelLife();idlePerformance.cancel();const [courier,variant]=$('#courier-variant').value.split(':');
 const item='receipt-preview-'+(++receivingSerial);
 const offered=previewReceipt({id:'lab-'+demoGeneration+'-'+item,item,route:$('#receiving-route').value,mode:'demo',preview:true,courier,variant});
 $('#receiving-preview-status').textContent=offered.accepted?'Animation lab demonstration only. This preview does not add a receipt or work item.':offered.reason==='capacity'?'Reset the demonstration to begin a new preview session.':'The delivery preview queue is full; let its current deliveries finish.';
});
for(const [kind,choices]of [['desk',DESK_CHOICES],['tube',TUBE_CHOICES]]){
 const select=$('#'+kind+'-style');
 const setMaterial=kind==='desk'?environment.setDesk:environment.setTube;
 const imageURL=kind==='desk'?environment.deskURL:environment.tubeURL;
 materialNames[kind]=Object.fromEntries(choices.map(choice=>[choice.id,choice.label]));
 for(const choice of choices){const option=document.createElement('option');option.value=choice.id;option.textContent=choice.label;select.append(option);}
 addSceneTiles(select,kind);
 let latestRequest=0;
 listen(select,'change',async()=>{
  const selection=select.value,request=++latestRequest;
  try{
   const url=imageURL(selection);
   if(url)await preloadArtwork([url]);
   if(disposed||request!==latestRequest)return;
   idlePerformance.cancel();cancelLife();sound.cancelDecorative();
   setMaterial(selection);preferences.save({[kind]:selection});artworkStatus(kind);trace('material',{kind,value:selection});
  }catch{
   if(disposed||request!==latestRequest)return;
   select.value=svg.getAttribute('data-'+kind);
   syncSceneTiles(select.id);
   artworkStatus(kind,selection);
  }
 });
}
const artworkWarnings=new Map();
const missingActiveArtwork=new Set();
const artworkFallback=$('#media-fallback'),artworkMessage=document.createElement('span');
const retryActiveCast=document.createElement('button');
retryActiveCast.type='button';retryActiveCast.hidden=true;
artworkFallback.replaceChildren(artworkMessage,' ',retryActiveCast);
let pendingArtworkRetry=null;
listen(retryActiveCast,'click',()=>selectCharacter(character,{retryArtwork:true}));
function artworkStatus(kind,selection){
 if(selection)artworkWarnings.set(kind,selection);else artworkWarnings.delete(kind);
 const canRetryCast=artworkWarnings.get('character')===character&&missingActiveArtwork.has('character');
 if(!canRetryCast&&document.activeElement===retryActiveCast)$('#character-toggle').focus();
 retryActiveCast.hidden=!canRetryCast;
 if(canRetryCast)retryActiveCast.textContent='Retry '+names[character]+' artwork';
 artworkMessage.textContent=[...artworkWarnings].map(([scope,key])=>{
  const name=(scope==='character'?names:scope==='room'?roomNames:materialNames[scope])[key];
  if(scope==='character'&&canRetryCast)return name+' artwork could not load.';
  return name+' artwork could not load. Select '+name+' to retry.';
 }).join(' ');
 artworkFallback.hidden=artworkWarnings.size===0;
}
listen(svg,'error',event=>{
 const image=event.target;
 if(image.localName!=='image'||usesLocalArtworkFallback(image))return;
 if(image.parentNode.localName==='defs'&&image.id&&![...svg.querySelectorAll('use')].some(use=>use.getAttribute('href')==='#'+image.id))return;
 const material=image.getAttribute('data-environment-plate');
 if(material==='desk'||material==='tube'){
  const selection=svg.getAttribute('data-'+material);
  if(selection!=='original'){
   (material==='desk'?environment.setDesk:environment.setTube)('original');
   $('#'+material+'-style').value='original';
   syncSceneTiles(material+'-style');
   artworkStatus(material,selection);
  }
  return;
 }
 const scope=image.closest('[data-layer]')?'character':'room';
 missingActiveArtwork.add(scope);interruptPresentation('missing-artwork',{force:true});
 artworkStatus(scope,scope==='character'?character:room);
},true);
function closePicker(){
 const options=$('#character-options'),toggle=$('#character-toggle');
 const restoreFocus=document.activeElement?.closest('#character-options')===options;
 options.hidden=true;
 toggle.setAttribute('aria-expanded','false');
 if(restoreFocus)toggle.focus();
}
function characterSafe(){
 return !disposed&&!receivingSample&&!busy&&!paused&&!document.hidden&&!Object.keys(held).length&&!extraIntakeBusy&&
  !paperOwnsForeground()&&!observedPaperParked;
}
function selectionStatus(message=''){$('#character-status').textContent=message;}
function openPicker(){
 const expanded=$('#character-toggle').getAttribute('aria-expanded')==='true';
 $('#character-toggle').setAttribute('aria-expanded',String(!expanded));$('#character-options').hidden=expanded;
 if(!expanded)all('[data-character]').find(b=>b.dataset.character!==character)?.focus();
}
listen($('#character-toggle'),'click',openPicker);
listen(document,'click',event=>{if(!event.target.closest('.character-picker'))closePicker();});
listen($('.character-picker'),'keydown',event=>{
 if(event.key==='Escape'){closePicker();$('#character-toggle').focus();}
 if(['ArrowLeft','ArrowRight','Home','End'].includes(event.key)&&!$('#character-options').hidden){
  const choices=all('[data-character]').filter(b=>b.dataset.character!==character),i=choices.indexOf(document.activeElement);
  const next=event.key==='Home'?0:event.key==='End'?choices.length-1:(i+(event.key==='ArrowRight'?1:-1)+choices.length)%choices.length;
  event.preventDefault();choices[next]?.focus();
 }
});
async function selectCharacter(selected,{retryArtwork=false}={}){
 const b=$('[data-character="'+selected+'"]');if(!b)return false;
 if(retryArtwork&&(selected!==character||pendingCharacter||appearanceLoading))return false;
 if(!retryArtwork){pendingArtworkRetry=null;pendingCharacter=selected;}
 if(!characterSafe()){
  if(retryArtwork)pendingArtworkRetry=selected;
  selectionStatus(names[selected]+' will take the next safe turn.');
  closePicker();return false;
 }
 const request=++appearanceRequest;appearanceLoading=true;interruptPresentation('appearance');
 if(selected===character&&!missingActiveArtwork.has('character')){pendingCharacter=null;appearanceLoading=false;artworkStatus('character');selectionStatus();closePicker();return true;}
 let candidate;
 try{
  if(selected!=='pixel'&&!castModule)castModule=await import('./cast-rig.js');
  if(request!==appearanceRequest||disposed)return false;
  candidate=stageCharacter(selected,castModule?.instantiateCastRig,svg.ownerDocument,'../assets/');
  const portrait=b.querySelector('img').src;await preloadArtwork([...candidate.images,portrait]);
  if(request!==appearanceRequest||disposed)return false;
  if(!characterSafe()){
   if(retryArtwork)pendingArtworkRetry=selected;
   selectionStatus(names[selected]+' will take the next safe turn.');
   closePicker();
   return false;
  }
  idlePerformance.cancel();cancelLife();idleOverlay={};sensoryOverlay={};lifeOverlay={};idleApplied=false;
  candidate.rig.setPose(pose);candidate.head?.setPose(pose);candidate.mount(scene);
  for(const name of Object.keys(held))scene.placeProp(name,scene.deskPropsLayer);
  if(observedPen)scene.placeProp('pen',scene.deskPropsLayer);
  head?.destroy();rig.destroy();rig=candidate.rig;head=candidate.head;candidate=null;
  character=selected;preferences.save({character});awareness=createAwareness({character,seed:runNumber});idleStarted=animationTime;
  renderRig();syncPoseControls();sound.cancel();trace('appearance',{character,automatic:false});
  $('#character-name').textContent=names[character];$('h1').textContent=names[character]+'’s desk';$('#character-portrait').src=portrait;
  $('#character-toggle').setAttribute('aria-label','Choose a robot. Current appearance: '+names[character]);
  closePicker();
  for(const choice of all('[data-character]'))choice.setAttribute('aria-pressed',String(choice===b));
  if(pendingCharacter===selected)pendingCharacter=null;
  missingActiveArtwork.delete('character');artworkStatus('character');selectionStatus();return true;
 }catch(error){
  if(request===appearanceRequest){
   // A decode rejection is terminal for this selection, not an unsafe-pose
   // deferral. Keep the old cast; only the user's next selection retries.
   if(pendingCharacter===selected)pendingCharacter=null;
   selectionStatus();
   artworkStatus('character',selected);
  }
  return false;
 }
 finally{candidate?.destroy();if(request===appearanceRequest)appearanceLoading=false;}
}
async function settleCharacterChoice(){
 if(appearanceLoading||!characterSafe())return;
 if(pendingCharacter){await selectCharacter(pendingCharacter);return;}
 if(pendingArtworkRetry===character){
  pendingArtworkRetry=null;
  if(missingActiveArtwork.has('character'))await selectCharacter(character,{retryArtwork:true});
 }
}
for(const b of all('[data-character]'))listen(b,'click',()=>selectCharacter(b.dataset.character));
async function selectRoom(selected){
 const b=$('.room-picker button[data-room="'+selected+'"]');if(!b)return false;
 const request=++roomRequest;
 if(selected===room&&!missingActiveArtwork.has('room')){artworkStatus('room');return true;}
 try{
  await preloadArtwork([environment.imageURL(selected)]);
  if(request!==roomRequest||disposed)return;
  idlePerformance.cancel();cancelLife();clearReceiving('room-change');interruptPresentation('room');environment.setRoom(selected);room=selected;preferences.save({room});
  for(const choice of all('.room-picker button[data-room]'))choice.setAttribute('aria-pressed',String(choice===b));
  sound.cancel();missingActiveArtwork.delete('room');artworkStatus('room');trace('appearance',{room});describeScene();return true;
 }catch(error){if(request===roomRequest)artworkStatus('room',selected);return false;}
}
for(const b of all('.room-picker button[data-room]'))listen(b,'click',()=>selectRoom(b.dataset.room));

const unsubscribeSound=sound.subscribe(status=>{
 const enabled=status.enabled,button=$('#sound-toggle');
 button.setAttribute('aria-pressed',String(enabled));button.textContent=enabled?'Sound on':'Sound off';
 $('#sound-status').textContent=status.failure?'Audio is unavailable in this browser. The workshop can continue silently; try Sound on again.':
  !enabled?'Sound is off.':status.context==='running'?'Workshop sounds enabled. Continuity uses a quieter cue.':'Audio is paused until the output resumes.';
});
listen($('#sound-toggle'),'click',()=>sound.setEnabled(!sound.enabled));
if(!STUDIO_MODE){
 void sound.setEnabled(true);
 function unlockWorkshopAudio(event){
  if(!event.isTrusted)return;
  if(!event.target.closest?.('#sound-toggle')&&sound.enabled&&sound.snapshot().context!=='running')void sound.setEnabled(true);
  dj.unlock();
 }
 listen(document,'click',unlockWorkshopAudio,true);
 listen(document,'keydown',unlockWorkshopAudio,true);
}
for(const input of all('[data-sound-gain]'))listen(input,'input',()=>sound.setGain(input.dataset.soundGain,Number(input.value)/100));
listen(document,'visibilitychange',()=>{
 ++presentationClock;sound.setHidden(document.hidden);
 if(!document.hidden)observationFeed?.resumePresentation();
 if(attachedSource)drawObservedPaper();
 if(document.hidden){clearMusicMotion();if(STUDIO_MODE)studioRuntime?.api.command('stop');clearReceiving('hidden');interruptPresentation('hidden',{force:true});idlePerformance.cancel();cancelLife();mechanical.clear();polish.clear();clearAtmosphere();microOverlay={};sound.setAmbientRoom(null);dj.clearDuck();}
 else void settleCharacterChoice(false);
 lastFrame=null;trace('visibility',{hidden:document.hidden});
});
async function demoIncoming(){
 if(!busy||paused||observation||state.phase!=='working'||extraIntakeBusy)return;
 const token=epoch,item=`overlap-${runNumber}-${++extraIntakeNumber}`;extraIntakeBusy=true;updateDemoEventControls();
 try{
  let printerSound=false;
  const arrivalRoute=$('#sample-arrival').value==='desk-drop'?'desk-drop':'email';
  await demonstrateReceipt(item,arrivalRoute,token);
  hide('incoming');if(arrivalRoute==='email')vent('intake','vent-'+item);
  demoTitles.set('work:'+item,'Incoming assignment '+extraIntakeNumber);
  record('intake',{item,queued:true,label:'Additional demonstration assignment received while the current paper remains in progress'});
  scene.placeProp('queued',scene.intakePaperLayer);
  const stackIndex=state.queued.length-1;
  await tween(650,t=>{put('queued',{visible:true,...intakeSheetPose(A.intake,stackIndex,t),scale:1});if(!printerSound){printerSound=true;cue('printer',{id:`printer-${item}`,x:A.intake.x});}},token);hide('queued');
 }catch(error){if(error!==cancelled)console.error(error);}finally{if(token===epoch){extraIntakeBusy=false;updateDemoEventControls();}}
}
function changeWorkPage(nextPage){
 workPage=nextPage;
 renderWorkList();
 $('#work-list').scrollTop=0;
}
listen($('#work-previous'),'click',()=>{if(workPage>0)changeWorkPage(workPage-1);});
listen($('#work-next'),'click',()=>changeWorkPage(workPage+1));
async function demoRole(role){
 if(!busy||paused||observation||state.phase!=='working'||state[role])return;
 const token=epoch;
 const occurrence=record('role',{role,active:true,consultation:role==='director',label:role==='director'?'Demonstration Director consultation began':'Demonstration Continuity activity observed'});
 try{
  await tween(role==='director'?1800:900,()=>{},token,{semantic:true});
  if(token===epoch&&activeRoleOccurrences.get(role)===occurrence){
   record('role',{role,active:false,label:`Demonstration ${role} activity ended`});
  }
 }catch(error){if(error!==cancelled)console.error(error);}
}
listen($('#demo-intake'),'click',demoIncoming);
listen($('#demo-director'),'click',()=>demoRole('director'));
listen($('#demo-continuity'),'click',()=>demoRole('continuity'));

// Quiet decoration is permitted only after an explicit idle event in this demo.
// Imported files remain settled: a saved idle observation is not fresh runtime proof.
function idleFrame(now){
 if(disposed)return;
 drawIntakeActivity();
 let dt=(lastFrame===null?0:Math.min(60,Math.max(0,now-lastFrame)))*studioTransport.speed;lastFrame=now;
 if(STUDIO_MODE&&studioRuntime)dt=studioRuntime.limitDelta(dt);
 if(STUDIO_MODE&&studioTransport.paused){requestAnimationFrame(idleFrame);return;}
 if(paused||document.hidden){clearMusicMotion();interruptPresentation(paused?'paused':'hidden');idlePerformance.cancel();cancelLife();mechanical.clear();polish.clear();clearAtmosphere();microOverlay={};sound.setAmbientRoom(null);dj.clearDuck();requestAnimationFrame(idleFrame);return;}
 animationTime+=dt;
 if(STUDIO_MODE&&studioRuntime?.frame(animationTime,dt)){renderRig();studioRuntime.afterFrame(animationTime);requestAnimationFrame(idleFrame);return;}
 if(attachedSource?.provenance==='producer'&&feedStatus==='current')drawObservedPaper();
 const reduced=$('#reduced-motion').checked,decorativeAllowed=(!STUDIO_MODE||studioRuntime?.allowsAmbience())&&$('#office-life').checked&&!manualOverride&&demoTransport!=='stopped'&&(!observation||(!!attachedSource&&!hardAmbientBoundary({status:feedStatus,observation})&&observation.quality.activity==='current'));
 polish.tick(animationTime,room,{visible:!document.hidden,reduced,environment:decorativeAllowed&&!$('#atmosphere-enabled').checked});mechanical.tick(animationTime,reduced);
 sound.setAmbientRoom(decorativeAllowed&&!reduced?room:null);
 // This clock belongs only to the explicitly authored demo source.
 if(!observation&&!manualOverride&&animationTime-lastDemoHeartbeat>=5000){lastDemoHeartbeat=animationTime;updateWorkload();}
 const pace=workPace({observation,feedCurrent:!!attachedSource&&feedStatus==='current',demoState:state});
 const targetPressure=manualOverride?0:Math.max(0,Math.min(1,(pace-1)/.55));
 workshopPressure+=(targetPressure-workshopPressure)*(1-Math.exp(-dt/(targetPressure>workshopPressure?2200:6500)));
 const previousReceiving=receivingSample;
 const receivingContext=life.snapshot();
 // The scrubber meters the delivery wait like a tween so its time is part of the timeline.
 if(timeline.active&&(receivingSample||receiving.pendingCount>0))scrubReceivingTime+=timeline.take(64)??0;
 receivingSample=receiving.step(timeline.active?scrubReceivingTime:animationTime,{enabled:!manualOverride&&!$('#hide-art').checked&&(!observation||!!attachedSource&&feedStatus==='current'),reduced,
  highWorkload:workshopPressure>.3||extraIntakeBusy||receiving.pendingCount>1,
  competing:!$('#office-life').checked||countryWardrobe.snapshot().handling||!!(receivingContext.foreground||receivingContext.background||receivingContext.scoreboard?.phase!=='absent'||deskSnapshot()),
  cameraBusy:presentationCamera.snapshot().phase!=='wide',allowCamera:!busy||!held.paper&&!held.pen});
 if(presentingIntake.step(receivingSample)){drawObservedPaper();drawIntakeActivity();}
 // Drain a request only after the paper and receipt release their cast.
 // Preloading still rechecks characterSafe before mounting a new rig.
 const mayDrainCharacter=!attachedSource||feedStatus==='current'&&observation?.quality.activity==='current';
 if(!receivingSample&&mayDrainCharacter&&(previousReceiving||pendingCharacter||pendingArtworkRetry))
  void settleCharacterChoice(false);
 const freshIdle=!paperOwnsForeground()&&idleEvidence({observation,feedCurrent:!!attachedSource&&feedStatus==='current',demoState:state});
 let deskActive=sampleDesk();
 const hadLife=Object.keys(lifeOverlay).length>0;
 const ambientIdle=freshIdle||(!observation&&!attachedSource&&state.phase==='idle'&&state.activeItem===null&&!state.queued.length);
 const handsFree=Object.keys(held).length===0;
 const hadReceivingOverlay=Object.keys(receivingOverlay).length>0;
 const mayAcknowledge=receivingSample?.visible&&receivingSample.route==='desk-drop'&&!reduced&&!busy&&ambientIdle&&handsFree&&!deskActive&&$('#office-life').checked;
 receivingOverlay=mayAcknowledge&&receivingSample.progress>=.23&&receivingSample.progress<.72?
  {view:character==='atlas'?'front':'left',gazeX:character==='atlas'?-.95:-.65,gazeY:.15,tilt:{pixel:-3,nexus:2,atlas:0,aureus:1}[character]}:{};
 if(mayAcknowledge&&receivingSample.route==='desk-drop'&&receivingSample.gripped&&lastReceivingAcknowledgment!==receivingSample.id){
  lastReceivingAcknowledgment=receivingSample.id;cue('affirmation',{id:'receiving-ack-'+receivingSample.id,x:768,intensity:.24,decorative:true});
 }
 if(hadReceivingOverlay||Object.keys(receivingOverlay).length)renderRig();
 const atmosphereEnabled=decorativeAllowed&&!reduced&&$('#atmosphere-enabled').checked;
 const lastWindow=atmosphere.snapshot(),lastOffice=life.snapshot();
 if(lastOffice.background==='cart-double-take'&&!deskAllowed()){
  cancelLife({preserveDesk:true,workInterrupt:busy});sound.cancelDecorative();
 }
 const scope=observation?JSON.stringify(observation.scope):'demo-'+demoGeneration;
 const wardrobe=sampleWardrobe({ambientIdle,handsFree,deskActive,lastOffice,lastWindow,reduced});
 const country=wantsCowboyHats();
 const planned=entertainmentDirector.step(animationTime,{
  keepAmbientDue:true,showcase:!observation&&!attachedSource,dozing:idleApplied&&idleLabel==='Dozing'&&!!idleOverlay.blink,
  enabled:!STUDIO_MODE&&decorativeAllowed&&!reduced, idle:ambientIdle,handsFree,busy,hidden:document.hidden,paused,reduced,stopped:demoTransport==='stopped',
  scope:scope+'|'+room+'|'+character,room,peripheralEligible:ambientIdle&&handsFree&&!busy,deskEligible:deskAllowed()&&deskPoseSettled(),comedyEligible:deskAllowed()&&deskPoseSettled(),occupied:!!(musicPerformance.snapshot().active||wardrobe.handling||lastOffice.scoreboard?.phase!=='absent'||receivingSample||deskActive||lastOffice.foreground||lastOffice.background||lastOffice.reaction||lastWindow?.event||idlePerformance.ownsPen),
  groundedEligible:groundedSourceReady()&&deskPoseSettled(),pending:!!lastOffice.pending,windowAllowed:atmosphereEnabled&&lastWindow?.room===room,weather:lastWindow?.weather.kind,
  night:lastWindow?.light.night,daylight:lastWindow?.light.daylight,birthdayUsed:lastOffice.birthdayUsed,nextPasserWalking:lastOffice.nextPasserWalking
 });
 if(planned){
  if(planned.channel==='window')atmosphereDirector.requestEvent(planned.kind,{preview:false});
  else if(planned.channel==='desk'){if(beginDesk(planned.kind,{id:planned.occurrence,preview:false}))deskActive=sampleDesk();}
  else life.observe(planned.kind,planned.occurrence,{variant:planned.kind==='cart-double-take'?comedyVariant(planned.kind):undefined,preview:planned.preview});
 }
 const anchors=rig.getAnchors(),neck=anchors.sceneNeck??{x:768,y:450};
 if(life.snapshot().pending||lastOffice.foreground)clearMusicMotion({render:false});
 const lifeSample=life.sample(animationTime,{pose,character,room,quiet:handsFree&&!busy&&!deskActive&&!receivingSample&&!paperOwnsForeground(),resolveContact:rig.solveDecorativeContact,solveHand:solveWorkerContact,attachments:getWorkerAttachments(),country,headwearOccupied:wardrobe.state!=='absent',scope,enabled:$('#office-life').checked&&!manualOverride,reduced:$('#reduced-motion').checked,hidden:document.hidden,paused,...lifeEvidence({observation,feedCurrent:!!attachedSource&&feedStatus==='current',freshIdle,busy,stopped:demoTransport==='stopped'}),handsFree:handsFree&&!deskActive&&!wardrobe.handling,pressure:workshopPressure,automatic:false,admit:!musicPerformance.snapshot().active&&!wardrobe.handling&&!receivingSample&&!deskActive&&!lastWindow?.event&&!idlePerformance.ownsPen,crown:{x:neck.x,y:neck.y-({pixel:227,nexus:150,atlas:81,aureus:106}[character])}});
 lifeOverlay=lifeSample.pose;
 if(hadLife||Object.keys(lifeOverlay).length)renderRig();
 const officeTask=lifeSample.foreground??lifeSample.background;
 // Bell's wake-up ends this idle vignette too, not just the visitor overlay.
 if(lastOffice.background==='boss-nap'&&officeTask?.kind!=='boss-nap'){idlePerformance.cancel();idleApplied=false;idleLabel='';idleOverlay={};}
 if(encounter.sample('office',officeDiscovery(officeTask),officeTask,animationTime)&&officeTask.kind==='birthday')
  life.recordBirthday(officeTask.id);
 const eligible=!wardrobe.handling&&!STUDIO_MODE&&$('#idle-motion').checked&&!receivingSample&&!manualOverride&&!busy&&freshIdle&&!Object.keys(held).length&&!deskActive;
 const officeQuiet=!wardrobe.handling&&lifeSample.scoreboard?.phase==='absent'&&!lifeSample.foreground&&!lifeSample.background&&!lifeSample.reaction;
 updateAtmosphere(dt,atmosphereEnabled,!musicPerformance.snapshot().active&&!receivingSample&&ambientIdle&&!busy&&handsFree&&officeQuiet&&!deskActive&&!idlePerformance.ownsPen&&!life.snapshot().pending);
 updatePresentation({ambientIdle,officeQuiet});
 const quiet=officeQuiet&&!deskActive&&!atmosphere.snapshot()?.event;
 const waiting=!!attachedSource&&attachedSource.provenance!=='fixture'&&feedStatus==='current'&&observation?.quality.activity==='current'&&observation.activeItem!==null&&String(observation.phase).startsWith('waiting');
 const previousMicro=Object.keys(microOverlay).length;
 if(waiting&&!busy&&!manualOverride&&!reduced&&!Object.keys(held).length&&quiet&&$('#working-personality').checked){
  microOverlay=microActing({time:animationTime,identity:JSON.stringify(observation.scope)+'/'+observation.activeItem,character,eligible:true,waiting:true,quiet,base:pose});
  if(previousMicro||Object.keys(microOverlay).length)renderRig();
 }else if(!eligible){microOverlay=microActing({time:animationTime,eligible:false});if(previousMicro)renderRig();}
 const sample=idlePerformance.sample({time:animationTime,character,scope:observation?JSON.stringify(observation.scope):'demo-'+demoGeneration,eligible:eligible&&!musicPerformance.snapshot().active&&!$('#reduced-motion').checked,quiet,basePose:pose,neck,resolveContact:rig.solveDecorativeContact});
 // Losing the idle sample parks its props and retires its pose before any foreground render.
 if(!sample&&idleApplied){
  clearIdlePose();
  if(motion.startsWith('Idle ·'))phase(observation?'Settled source observations':'At rest');
 }
 // The beat adds a seated sway to eligible poses. The rigs retain the authored
 // hand contacts and give foreground reaches and wardrobe changes priority.
 const musicIdle=eligible&&quiet&&(!sample||sample.label==='Patient sitting')&&!idlePerformance.ownsPen;
 const observedWorkOwnsForeground=['handoff','dispatch','return-pen'].includes(observedPaperStage)||
  (observedPaperStage==='writing'&&observedPaperPose.rightGripAmount<1);
 const musicWorking=$('#working-personality').checked&&pose.view==='working'&&(
  busy&&!observation&&state.phase==='working'&&!!held.pen&&penDown&&!penClear&&motion.startsWith('Writing')||
  !busy&&!observedWorkOwnsForeground&&!!attachedSource&&feedStatus==='current'&&observation?.quality.activity==='current'&&observation.phase==='working'&&observation.activeItem!==null);
 const musicEligible=!STUDIO_MODE&&!disposed&&!paused&&!document.hidden&&!manualOverride&&!presentationReduced()&&demoTransport!=='stopped'&&!appearanceLoading&&!workInspectOpen&&!receivingSample&&!deskActive&&officeQuiet&&!idlePerformance.ownsPen&&(musicIdle||musicWorking);
 const playback=dj.getPerformancePlayback?.({includeUntagged:true})??null;
 const stableWork=busy&&!observation&&state.phase==='working'||!observedWorkOwnsForeground&&!!attachedSource&&feedStatus==='current'&&observation?.quality.activity==='current'&&observation.phase==='working'&&observation.activeItem!==null;
 const danceEligible=!STUDIO_MODE&&choreographyRolesQuiet()&&decorativeAllowed&&!reduced&&!presentationReduced()&&!appearanceLoading&&!workInspectOpen&&!receivingSample&&!deskActive&&officeQuiet&&!lastOffice.pending&&!lastWindow?.event&&!idlePerformance.ownsPen&&!wardrobe.handling&&(ambientIdle||stableWork);
 const dance=musicPerformance.step(playback?.genre?playback:null,{eligible:danceEligible,scope:scope+'|'+room+'|'+character,character,room,now:animationTime,elapsedNow:now});
 const rehearsingWork=STUDIO_MODE&&studioDance?.kind==='worker-working'&&!studioDance.done;
 const rehearsalWriting=rehearsingWork&&busy&&state.phase==='working'&&!!held.pen&&penDown&&!penClear&&motion.startsWith('Writing');
 const groovePlayback=rehearsingWork?studioPlayback(studioDance,animationTime):playback;
 const grooveEligible=choreographyRolesQuiet()&&(rehearsingWork?rehearsalWriting:musicEligible)&&groovePlayback?.playing&&Number.isFinite(groovePlayback.beat)&&Number.isFinite(groovePlayback.confidence)&&groovePlayback.confidence>=.72;
 if(!grooveEligible)musicGrooveSince=null;else musicGrooveSince??=animationTime;
 const fade=grooveEligible?Math.min(1,Math.max(0,(animationTime-musicGrooveSince)/350)):0;
 const nextGroove=sampleSeatedGroove(groovePlayback,
  {enabled:grooveEligible,working:rehearsingWork||musicWorking,character,cue:dance.active?dance.workerCue:null,strength:fade*fade*(3-2*fade)});
 const grooveChanged=musicGrooveFields.some(key=>Math.abs((nextGroove[key]??0)-(musicGroove[key]??0))>.00001);
 musicGroove=nextGroove;
 const pulse=dj.sampleMusicPulse?.(musicEligible)??0;
 const nextHeadBob=musicEligible&&Number.isFinite(pulse)?Math.max(0,Math.min(1,pulse))*(musicWorking?.65:1):0;
 let musicNeedsRender=grooveChanged||Math.abs(nextHeadBob-musicHeadBob)>.000001;
 if(musicNeedsRender)musicHeadBob=nextHeadBob;
 $('#stop-cycle').disabled=!dance.active&&lifeSample.scoreboard?.phase==='absent'&&!wardrobe.handling&&!receivingSample&&!busy&&!deskActive&&!sample&&!lifeSample.foreground&&!lifeSample.background&&!lifeSample.reaction&&!atmosphere.snapshot()?.event;
 const workTarget=paintedWorkTarget();
 if(workTarget){
  const base=observedPaperStage==='handoff'?observedPaperPose:pose;
  contactOverlay=awareness.sample({dtMs:dt,base,eyeFrame:(head??rig).getGazeFrame(),target:workTarget}).pose;
  sensoryOverlay={};renderRig();
  if(STUDIO_MODE)studioRuntime?.afterFrame(animationTime);requestAnimationFrame(idleFrame);return;
 }
 if(contactOverlay){contactOverlay=null;renderRig();}
 if(!busy&&!eligible){if(Object.keys(sensoryOverlay).length||idleApplied){const keepMicro=microOverlay;clearSensory();musicNeedsRender=false;microOverlay=keepMicro;if(Object.keys(microOverlay).length)renderRig();}if(musicNeedsRender)renderRig();if(motion.startsWith('Idle ·'))phase(observation?'Settled source observations':'At rest');if(STUDIO_MODE)studioRuntime?.afterFrame(animationTime);requestAnimationFrame(idleFrame);return;}
 if((observation&&!eligible)||manualOverride||(!busy&&(!eligible||$('#reduced-motion').checked)&&!Object.keys(sensoryOverlay).length&&!idleApplied)){if(musicNeedsRender)renderRig();if(STUDIO_MODE)studioRuntime?.afterFrame(animationTime);requestAnimationFrame(idleFrame);return;}
 idleOverlay=sample?.pose??{};
 if(sample){idleApplied=true;if(idleLabel!==sample.label){idleLabel=sample.label;phase('Idle · '+sample.label);}}
 const working=busy&&!observation&&state.phase==='working';
 const sensory=manualOverride||observation?{pose:{},label:null,penAngle:0}:awareness.sample({dtMs:dt,base:{...pose,...idleOverlay},target:targetForGaze(),eyeFrame:(head??rig).getGazeFrame?.(),working,cosmetic:$('#working-personality').checked,reducedMotion:$('#reduced-motion').checked,penHeld:!!held.pen,penClear,penProgress});
 sensoryOverlay=sensory.pose;cosmeticPenAngle=penClear?sensory.penAngle:0;
 if(eligible)microOverlay=microActing({time:animationTime,identity:observation?JSON.stringify(observation.scope):'demo-'+demoGeneration,character,eligible:!reduced&&$('#working-personality').checked&&(sample?.label==='Patient sitting'||!sample)&&!idlePerformance.ownsPen,quiet,base:{...pose,...idleOverlay}});
 if(penClear&&penPerformer!==null&&penPerformer!==awareness&&working&&held.pen&&$('#working-personality').checked&&!$('#reduced-motion').checked){
  cosmeticPenAngle=penPerformer.penAngleAt(penProgress);
 }
 if(behaviorLabel!==(sensory.label??'')){behaviorLabel=sensory.label??'';svg.dataset.behavior=behaviorLabel;trace('behavior',{behavior:behaviorLabel});}
 if(sensory.cue)cue(sensory.cue,{x:768});
 renderRig();
 if(STUDIO_MODE)studioRuntime?.afterFrame(animationTime);
 requestAnimationFrame(idleFrame);
}
function updateWorkload(){
 if(observation){
  const accepted=observationFeed?.getState?.(),stamp=Date.parse(accepted?.generatedAt),expires=Date.parse(accepted?.expiresAt),ttlMs=Math.min(60000,expires-Date.now());
  const known=!!attachedSource&&feedStatus==='current'&&observation.quality.activity==='current';
  const active=['working','reviewing'].includes(observation.phase)&&observation.activeItem!==null;
  const idle=observation.phase==='idle'&&observation.activeItem===null;
  const quiet=['stopped','stopped.owner'].includes(observation.phase)?'stopped':
   ['waiting','waiting.input','waiting.approval','waiting.dependency'].includes(observation.phase)?'paused':null;
  if(!known||(!quiet&&(!active&&!idle||observation.workload?.pendingQuality!=='current'))||!Number.isSafeInteger(stamp)||!(ttlMs>0)){dj.observe(null);return;}
  const scope=[observation.scope.source,observation.scope.run,observation.scope.worker,observation.scope.queue].join('/');
  dj.observe({version:1,scope,sequence:stamp,mode:attachedSource.provenance==='fixture'?'replay':'live',
   state:quiet??(active?'active':'idle'),pending:quiet?0:observation.workload.pending,ttlMs});
  return;
 }
 const active=demoTransport==='active'&&busy&&state.activeItem!==null&&!['idle','stopped'].includes(state.phase);
 dj.observe({version:1,scope:'demo-'+demoGeneration,sequence:++demoProjectionSequence,mode:'demo',state:['paused','stopped'].includes(demoTransport)?demoTransport:active?'active':'idle',pending:state.queued.length,ttlMs:60000});
}
listen($('#music-volume'),'input',event=>{const value=dj.setVolume(Number(event.target.value)/100);if(value===0){clearDance('muted');clearMusicMotion();renderRig();}$('#music-volume-value').value=Math.round(value*100)+'%';if(value>0)dj.unlock();});
listen($('#music-next'),'click',()=>dj.requestNextTrack());
listen($('#office-life'),'change',()=>{cancelLife();sound.cancelDecorative();sound.setAmbientRoom(null);if(!$('#office-life').checked)clearAtmosphere();microOverlay={};renderRig();});
// Use the same registry as Studio and the live director. New office encounters
// otherwise existed in the shipped engine but were missing from Sim's preview picker.
const lifeKind=$('#life-kind');
if(SIM_MODE){
 // Sim deliberately hides the developer animation lab. Move only this harmless
 // picker into its real Scene menu; never expose manual controls on a live desk.
 const picker=lifeKind.closest('details');
 picker.querySelector('summary').textContent='Preview an office scene';
 $('#scene-options').append(picker);
}
for(const [kind,{label}] of Object.entries(GROUNDED)){
 if(![...lifeKind.options].some(option=>option.value===kind))lifeKind.add(new Option(label,kind));
}
listen($('#preview-life'),'click',()=>{if(deskSnapshot()){$('#life-preview-status').textContent='Let this desk moment finish, or use Stop to put it away.';return;}if(observation||busy||paused||demoTransport==='stopped'||Object.keys(held).length){$('#life-preview-status').textContent='Finish or reset the sample before a decorative preview.';return;}if(!$('#office-life').checked||$('#reduced-motion').checked){$('#life-preview-status').textContent='Scene previews need Quiet office life on and Reduced motion off.';return;}manualOverride=false;cancelLife();sound.cancelDecorative();const kind=lifeKind.value;if(GROUNDED[kind]?.requiresWindow&&!$('#atmosphere-enabled').checked){$('#life-preview-status').textContent='Enable Animated sunlight and weather to preview this window scene.';return;}if(['desk-top','desk-keepsake','wrist-check','duck-squeak'].includes(kind)){if(!beginDesk(kind,{preview:true})){$('#life-preview-status').textContent='Desk play waits for a clear, quiet idle desk. Reset the sample to preview.';return;}}else life.preview(kind);$('#life-preview-status').textContent='Decorative demonstration only. Work facts stay unchanged; previews do not unlock discoveries.';});
function dispose(){if(disposed)return;if(STUDIO_MODE)studioRuntime?.api.command('stop');clearMusicMotion();clearDance('disposed');studioDance=null;receiving.dispose();receivingEquipment.dispose();statusResizeObserver?.disconnect();interruptPresentation('disposed',{force:true});cancelDesk();deskProps.dispose();clearAtmosphere();atmosphere.dispose();mechanical.dispose();polish.dispose();sandboxControl.dispose();idlePerformance.cancel();disposed=true;++epoch;++appearanceRequest;++roomRequest;++importRequest;uiLifetime.abort();observationFeed?.stop();unsubscribeSound();life.dispose();countryWardrobe.dispose();dj.dispose();sound.dispose();}
listen(globalThis.window,'pagehide',event=>{clearMusicMotion();if(STUDIO_MODE)studioRuntime?.api.command('stop');if(!event.persisted)dispose();else{clearReceiving('pagehide');interruptPresentation('pagehide',{force:true});observationFeed?.stop();idlePerformance.cancel();cancelLife();clearAtmosphere();sound.setHidden(true);}});
listen(globalThis.window,'pageshow',()=>{
 if(disposed)return;
 ++presentationClock;lastFrame=null;sound.setHidden(document.hidden);observationFeed?.start();
 void settleCharacterChoice(false);
});
showPose(presets.rest);deskReset();renderState();phase('At rest');requestAnimationFrame(idleFrame);if(!STUDIO_MODE)dj.start();updateWorkload();if(!STUDIO_MODE)void connectObservationSource();
if(SIM_MODE){
 const toggle=$('#sandbox-toggle'),rate=$('#sim-arrival-rate'),label=$('#sandbox-status'),send=$('#sim-send-job');
 let simState={running:false,rate:1,waiting:false,skipped:false};
 const canOffer=()=>!disposed&&!document.hidden&&!busy&&!paused&&!observation&&!appearanceLoading;
 const paint=(next=simState)=>{
  simState=next;
  const single=!next.running&&busy&&simJob===runNumber;
  toggle.textContent=next.running||single?'Stop SIM':'Start SIM';
  toggle.dataset.running=String(next.running||single);
  send.disabled=!canOffer();
  label.textContent=single?'Playing one synthetic job. Automatic arrivals are off.':
   !next.running?'SIM stopped · Synthetic work only; no harness connected.':next.waiting?
   'SIM at '+next.rate+'x · One arrival waiting'+(next.skipped?'; extra arrivals skipped.':'.'):'SIM at '+next.rate+'x · Synthetic arrivals only.';
 };
 const stop=()=>{
  simArrivals.stop();
  if(simJob===runNumber&&busy)pauseMotion();
  simJob=0;paint();
 };
 const offer=()=>{
   if(!canOffer())return false;
   $('#sample-arrival').value=runNumber%2?'desk-drop':'email';
   $('#outcome').value=['dispatch','dispatch','split','review'][runNumber%4];
   const admitted=simJob=runNumber+1;
   void playCycle().then(()=>{
    if(simJob===admitted){simArrivals.ready();paint();}
   },()=>{
    if(simJob===admitted){simArrivals.stop();paint();}
   });
   return true;
 };
 simArrivals=createSimArrivalClock({offer,onChange:paint});
 paint();
 $('#sim-rate-control').hidden=false;toggle.disabled=false;
 listen(toggle,'click',()=>simArrivals.running()||(busy&&simJob===runNumber)?stop():simArrivals.start());
 listen(send,'click',()=>{if(offer())paint();});
 listen(rate,'change',()=>simArrivals.setRate(Number(rate.value)));
 listen($('#stop-cycle'),'click',stop);
 listen($('#reset-preview'),'click',stop);
 listen(document,'visibilitychange',()=>{if(document.hidden)stop();});
 listen(globalThis.window,'pagehide',stop);
 uiLifetime.signal.addEventListener('abort',()=>simArrivals.stop(),{once:true});
}
// ?work=open opens the work list on load (for a recording of the desk's work-order proof).
if(!STUDIO_MODE&&new URLSearchParams(globalThis.location?.search??'').get('work')==='open')openWorkInspection('all',null,{focusHeading:false});
async function restoreAppearance(){
 if(savedAppearance.character&&savedAppearance.character!==character)await selectCharacter(savedAppearance.character);
 if(savedAppearance.room&&savedAppearance.room!==room)$('[data-room="'+savedAppearance.room+'"]')?.click();
 for(const kind of ['desk','tube'])if(savedAppearance[kind]){
  const select=$('#'+kind+'-style');select.value=savedAppearance[kind];select.dispatchEvent(new Event('change'));
 }
}
if(!STUDIO_MODE)void restoreAppearance();
window.pixelPreview=Object.freeze({sound,dj,dispose,getMusicPerformance:performanceSnapshot,getReceiving:()=>receiving.snapshot(),getCamera:()=>({...presentationCamera.snapshot(),preference:autoCinematics,reduced:presentationReduced(),interactionActive:presentationInteraction()}),getDesk:()=>structuredClone(deskSnapshot()),getAtmosphere:()=>structuredClone(atmosphere.snapshot()),getEntertainment:()=>entertainmentDirector.snapshot(),getDiscoveries:()=>discoveryJournal.snapshot(),getLife:()=>life.snapshot(),getWardrobe:()=>countryWardrobe.snapshot(),getIdle:()=>({ownsPen:idlePerformance.ownsPen,eligible:idleEvidence({observation,feedCurrent:!!attachedSource&&feedStatus==='current',demoState:state}),pendingCharacter,appearanceLoading,pressure:workshopPressure}),getState:()=>structuredClone(state),getPose:()=>({...pose}),getAnchors:()=>rig.getAnchors(),getAttachments:()=>attachmentSnapshot(getWorkerAttachments()),getObservation:()=>observation?structuredClone(observation):null,getMotion:()=>({phase:motion,busy,paused,character,room,held:structuredClone(held),props:structuredClone(propPoses)}),getSensory:()=>({renderedPose:structuredClone(renderedPose),behavior:behaviorLabel,penClear,penDown,cosmeticPenAngle,animationTime}),trace:()=>structuredClone(visualTrace)});

// The adapter only exists in the explicitly labeled synthetic child.
if(STUDIO_MODE)void import('./test-studio-runtime.mjs').then(({createStudioRuntime})=>{
 const validChoice=(choices,id)=>choices.some(value=>value.id===id);
 const preparedMaterial=async(kind,value,isCurrent)=>{
  if(!isCurrent())return;
  const choices=kind==='desk'?DESK_CHOICES:TUBE_CHOICES;
  if(!validChoice(choices,value))throw new Error('Unknown '+kind+' finish');
  const url=(kind==='desk'?environment.deskURL:environment.tubeURL)(value);
  if(url)await preloadArtwork([url]);
  if(!isCurrent())return;
  (kind==='desk'?environment.setDesk:environment.setTube)(value);
  $('#'+kind+'-style').value=value;artworkStatus(kind);
 };
 const resetStudio=()=>{
  ++appearanceRequest;++roomRequest;appearanceLoading=false;pendingCharacter=null;pendingArtworkRetry=null;
  studioDance=null;clearDance('studio-reset');studioOverlay={};studioCameraOffset=0;studioCameraKind=null;autoCinematics=false;syncPresentationControl();
  resetSample();life.resetDeskPops();syncDeskPopCount();$('#office-life').checked=false;$('#idle-motion').checked=false;$('#auto-rotate').checked=false;
  $('#working-personality').checked=true;$('#atmosphere-enabled').checked=false;
  clearAtmosphere();sound.setAmbientRoom(null);$('#hide-art').checked=false;svg.setAttribute('data-hide-character','false');renderRig();
 };
 const snapshot=()=>({character,room,phase:motion,workPhase:state.phase,busy,desk:deskSnapshot(),
  performance:performanceSnapshot(),life:life.snapshot(),wardrobe:wardrobeSnapshot(),atmosphere:atmosphere.snapshot(),receiving:receivingSample?{...receivingSample,stage:receivingSample.phase}:null,
  styles:receiving.snapshot().styles,sound:sound.enabled,reducedMotion:$('#reduced-motion').checked,cameraReduced:presentationReduced()});
 const prepare=async(context,isCurrent=()=>true)=>{
  if(context.character!==undefined){
   if(!Object.hasOwn(names,context.character))throw new Error('Unknown worker');
   if(!await selectCharacter(context.character))throw new Error('Worker artwork could not load');
  }
  if(!isCurrent())return;
  if(context.room!==undefined){
   if(!validChoice(ROOM_CHOICES,context.room))throw new Error('Unknown room');
   if(!await selectRoom(context.room))throw new Error('Room artwork could not load');
  }
  if(!isCurrent())return;
  for(const kind of ['desk','tube'])if(context[kind]!==undefined)await preparedMaterial(kind,context[kind],isCurrent);
  if(!isCurrent())return;
  const styles={};
  for(const [key,choice]of [['machine',MACHINE_CHOICES],['inbound',PIPE_CHOICES],['outlet',PIPE_CHOICES]]){
   const value=context[key]??(key==='outlet'?context.outbound:undefined);
   if(value!==undefined){if(!validChoice(choice,value))throw new Error('Unknown '+key+' style');styles[key]=value;}
  }
  receiving.setStyles(styles);syncReceivingStyle();
  if(context.reducedMotion!==undefined)$('#reduced-motion').checked=!!context.reducedMotion;
  if(context.speed!==undefined){if(![.5,1,2].includes(Number(context.speed)))throw new Error('Unsupported playback speed');studioTransport.speed=Number(context.speed);}
  if(context.sound!==undefined){
   const enabled=await sound.setEnabled(!!context.sound);
   if(!isCurrent())return;
   if(context.sound&&!enabled)throw new Error('Audio could not start; enable Preview sound again.');
  }
  if(!isCurrent())return;
  manualOverride=false;demoTransport='idle';$('#office-life').checked=true;
 };
 const environmentCase=async({setting,value},isCurrent)=>{
  if(setting==='room')return prepare({room:value},isCurrent);
  if(setting==='desk'||setting==='tube')return preparedMaterial(setting,value,isCurrent);
  if(['machine','inbound','outlet'].includes(setting))return prepare({[setting]:value},isCurrent);
  $('#atmosphere-enabled').checked=true;$('#office-life').checked=true;syncAtmosphereChoices();
  if(setting==='weather'){
   if(!weatherChoices(room).includes(value))throw new Error('This weather is unavailable in '+roomNames[room]+'. Choose a compatible room.');
   $('#atmosphere-weather').value=value;
   if(value==='rainbow')$('#atmosphere-time').value='day';
  }else if(setting==='time')$('#atmosphere-time').value=value;
  else throw new Error('Unknown environment setting');
  atmosphereDirector.setPreview({time:$('#atmosphere-time').value,weather:$('#atmosphere-weather').value});
 };
 const outdoor=({kind,room:expectedRoom})=>{
  if(expectedRoom&&room!==expectedRoom)throw new Error('This event belongs to another room.');
  if(!ROOM_EVENTS[room].some(value=>value.id===kind))throw new Error('Unknown room event');
  $('#office-life').checked=true;$('#atmosphere-enabled').checked=true;syncAtmosphereChoices();
  $('#atmosphere-time').value=['fireflies','meteor'].includes(kind)?'night':'day';
  $('#atmosphere-weather').value='clear';
  atmosphereDirector.setPreview({time:$('#atmosphere-time').value,weather:'clear'});
  updateAtmosphere(0,true,true);
  return atmosphereDirector.requestEvent(kind,{preview:true});
 };
 const poseCase=async({kind,value})=>{
  if(kind==='blink'){
   userPose({view:'front',blink:true});const token=epoch;
   await tween(180,()=>{},token);if(token===epoch)showPose({blink:false});return;
  }
  const next=kind==='preset'?presets[value]:kind==='gaze'?(()=>{
   const g={center:[0,0],left:[-1,0],right:[1,0],down:[0,1],up:[0,-1]}[value];
   return {gazeX:g[0],gazeY:g[1]};
  })():kind==='armDepth'?{leftArmDepth:value,rightArmDepth:value}:{[kind]:value,...(kind==='expression'?{view:'front'}:{})};
  userPose(next);
 };
 studioRuntime=createStudioRuntime({
  svg,transport:studioTransport,time:()=>animationTime,snapshot,reset:resetStudio,prepare,
  ownership:()=>({performance:performanceSnapshot(),held:Object.keys(held),idlePen:idlePerformance.ownsPen,receivingPaper:receivingSample?.paper?.owner??null}),
  initialize:async()=>{
   resetStudio();await preloadArtwork([...svg.querySelectorAll('image')]
    .filter(node=>!usesLocalArtworkFallback(node)).map(node=>node.getAttribute('href')).filter(url=>url&&!url.startsWith('#')));
  },
  setPaused(value){++presentationClock;lastFrame=null;sound.setPaused(value);},
  idlePerformance,dance:beginStudioDance,danceFrame:frameStudioDance,
  performerContext:()=>({time:animationTime,character,pose:{...pose},neck:rig.getAnchors().sceneNeck??{x:768,y:450},eyeFrame:(head??rig).getGazeFrame?.(),resolveContact:rig.solveDecorativeContact}),
  setOverlay(value){studioOverlay=value;},
  cue,
  audio(name,options){$('#office-life').checked=false;sound.setAmbientRoom(null);sound.setWeather(null);return cue(name,options);},
  work({outcome,long}){$('#outcome').value=outcome;$('#long-work').checked=long;return playCycle().then(()=>{if(motion.startsWith('Contact needs correction'))throw new Error(motion);});},
  intervene(kind){
   if(kind==='incoming')void demoIncoming();
   else if(kind==='director'||kind==='continuity')void demoRole(kind);
   else if(kind==='resolve-review')$('#clear-review').click();
  },
  receiving(args){const item='studio-'+(++receivingSerial);return previewReceipt({id:item,item,route:args.route,mode:'demo',preview:true,courier:args.courier,variant:args.variant});},
  life:args=>life.preview(args.kind,{variant:args.variant,walking:args.locomotion===undefined?undefined:args.locomotion==='walking'}),
  wardrobe(){cancelWardrobe();studioWardrobe={start:animationTime,started:false,error:null};return true;},
  desk:args=>beginDesk(args.kind,{preview:true,variant:args.variant}),
  outdoor,defaultOutdoor:value=>ROOM_EVENTS[value][0].id,environment:environmentCase,pose:poseCase,
  primeCamera(kind){studioCameraKind=kind.startsWith('receiving-')?'receiving':kind;presentationCamera=createPresentationCamera();presentationCamera.step(0,{character,room,enabled:true});studioCameraOffset=21000;autoCinematics=true;syncPresentationControl();}
 });
 window.visualizerStudio=studioRuntime.api;
}).catch(error=>{
 console.error(error);
 window.visualizerStudio={version:1,status:()=>({ready:false,error:error.message,phase:'Studio could not load',source:'synthetic-only'})};
});
