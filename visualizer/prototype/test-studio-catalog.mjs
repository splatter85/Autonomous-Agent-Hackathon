// Animation Lab inventory. IDs identify user-facing cases, while actions name the
// rehearsal adapters. A null action documents a coupled or source-owned effect.
import {GROUNDED} from './grounded-office.mjs';
import {SOUND_CUES} from './sound.js';
import {ROOM_EVENTS, TIME_PRESETS, WEATHER_PRESETS, weatherChoices} from './atmosphere.mjs';
import {ROOM_CHOICES, DESK_CHOICES, TUBE_CHOICES} from './environment.js';
import {MACHINE_CHOICES, PIPE_CHOICES} from './receiving-equipment.mjs';
import {COURIER_VARIANTS} from './receiving-couriers.mjs';

function freeze(value) {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) {
    for (const child of Object.values(value)) freeze(child);
    Object.freeze(value);
  }
  return value;
}

export const STUDIO_MODULES = freeze([
  {id:'work', label:'Work cycles'},
  {id:'receiving', label:'Receiving'},
  {id:'worker', label:'Worker behavior'},
  {id:'office', label:'Office life'},
  {id:'dance', label:'Music performance'},
  {id:'outdoors', label:'Outside the window'},
  {id:'environment', label:'Room and equipment'},
  {id:'audio', label:'Sound'},
  {id:'camera', label:'Camera'},
  {id:'pose', label:'Manual poses'}
]);

const rows = [];
function add(module, key, label, action, args, phases, requires, source) {
  rows.push({id:module+'.'+key, module, label, action, args, phases, requires, source});
}
const quiet = ['Quiet, visible rehearsal with a settled worker and free hands.'];
const decor = ['Office life on and reduced motion off.'];
const free = [...quiet, ...decor];
const attention = ['Working glances and personality on and reduced motion off.'];
const outdoors = [...free, 'Atmosphere on and a clear window without a competing event or storm.'];
const rooms = Object.fromEntries(ROOM_CHOICES.map(({id,label}) => [id,label]));

const intake = ['Tube or courier arrival', 'Intake prints a new assignment', 'Reach for the edge of the sheet'];
const read = ['Lift and read','Inspect sheet: tilt, closer or flatten','Lower sheet onto mat'];
const write = ['Pick up pen','Consider with nib clear','Write on the work sheet','Return pen'];
const stamp = type => ['Pick up rubber stamp','Ink on the desk pad','Lift clear','Position over '+type,'Press impression','Lift stamp','Return stamp to pad'];
const file = ['Take sheet by rear edge','Carry sheet to review','Release into unresolved pile'];
const dispatch = ['Retrieve empty carrier underneath desk','Lift above desk','Unscrew cap','Set cap down',
  'Fold and roll sheet','Align with carrier','Slide result inside','Pick up cap','Close and latch carrier',
  'Carry to outbound tube','Seat and release','Travel through tube','Confirm delivery separately'];
const work = 'app.js#playCycle';
const cycles = {
  dispatch:['Complete and send',[...read,...write,...stamp('result'),...dispatch]],
  local:['Complete locally',[...read,...write,...stamp('result'),'Take completed sheet by rear edge','Place in holding area']],
  review:['Flagged intake to review',['Lower sheet onto mat',...stamp('flagged sheet'),...file,'Director reviews and clears its role light']],
  split:['Send result and keep a review note',[...read,...write,...stamp('result'),'Prepare separate note',...stamp('review note'),...file,...dispatch]]
};
for (const [outcome,[label,phases]] of Object.entries(cycles)) {
  add('work',outcome,label,'work',{outcome,long:false},[...intake,...phases,'Return to rest'],[],work);
}
add('work','extended','Extended writing cycle','work',{outcome:'dispatch',long:true},
  [...intake,...read,'Eight consider-and-write passes',...stamp('result'),...dispatch,'Return to rest'],[],work);
for (const [key,label,phases,requires,source] of [
  ['overlap','Receive another assignment while working',['Arrival through selected route','Queue paper prints','Active paper stays in place'],['Additional intake during an active, unpaused writing cycle.'],'app.js#demoIncoming'],
  ['consultation','Director consultation',['Role activates','Worker turns toward the Director and nods','Role clears','Historical receipt appears'],['Director inactive during an active writing cycle.'],'app.js#demoRole'],
  ['continuity','Continuity acknowledgment',['Role activates','Quieter cue and gaze','Role clears','Historical receipt appears'],['Continuity inactive during an active writing cycle.'],'app.js#demoRole'],
  ['resolve-review','Resolve one review slip',['Remove the first unresolved slip','Refresh work list and review counter'],['A review or split demonstration has left an unresolved slip.'],'app.js#clear-review'],
  ['ik','Cast-specific pickup and clearance',['Right-side intake for Pixel and Sonny','Left-side intake for Atlas and C-3PO','Cast-specific clearance around the head and outbound tube'],['Watch a full cycle with the chosen robot.'],work],
  ['workload','Workload pace',['Pressure rises with multiple queued assignments','Writing pace increases','Pressure settles when the queue drains'],['At least two pending during actual work.'],'c18-idle.mjs#workPace'],
  ['count','Physical count change',['Counter flips','Counter click','Updated count remains'],['An eligible counter increases in the same scope. Initial counters and settled snapshots stay quiet.'],'polish.mjs#createScenePolish'],
  ['travel','Tube and fixture effects',['Flow guides and capsule reflections','Valve opens and vents','Puff dissipates','Machinery settles'],['Observe pneumatic intake or an outbound dispatch with motion enabled.'],'mechanical-polish.mjs#createMechanicalEffects'],
  ['indicators','Machine and role indicators',['Inbound tube lights','Intake counter and activity light','Role lights follow accepted state'],['Work or role changes from the selected rehearsal.'],'polish.mjs#createScenePolish'],
  ['contacts','Grip, layering and shadows',['Open','Sheet pinch','Pen pinch','Capsule support','Pistol grip','Thumbs-up','Seated, desk and prop contact shadows'],['Hands follow the rig and choreographed ownership through work and celebration.'],'grips.js#GRIP_MODES']
]) {
  const intervention = {overlap:'incoming',consultation:'director',continuity:'continuity','resolve-review':'resolve-review'}[key];
  add('work',key,label,intervention ? 'work' : null,intervention ? {intervention} : {},phases,requires,source);
}

const courierBeats = {
  bolt:{normal:[], 'funny-a':['Square the deck','Dealer slide'], 'funny-b':['Double tap']},
  reginald:{normal:['Courteous nod'], 'funny-a':['Straighten','Courteous nod'], 'funny-b':['Draw cloth','Wipe feeder','Stow cloth','Courteous nod']},
  tank:{normal:[], 'funny-a':['Brace','Heave the light sheet'], 'funny-b':['Oversized grip','Two-finger pinch']},
  zip:{normal:[], 'funny-a':['Stumble','Catch the sheet'], 'funny-b':['Leave with sheet','Notice sheet','Return to feeder']}
};
for (const [courier,variants] of Object.entries(COURIER_VARIANTS)) {
  for (const [variant,label] of Object.entries(variants)) {
    const name = courier[0].toUpperCase()+courier.slice(1);
    add('receiving',courier+'-'+variant,name+' · '+label,'receiving',{route:'desk-drop',courier,variant},
      ['Entry','Carry','Insert','Contact','Release to rollers','Turn','Exit',...courierBeats[courier][variant]],
      ['Reduced motion uses the ordinary delivery and a shortened, stationary presentation.'],
      'receiving-couriers.mjs#courierFrame');
  }
}
add('receiving','email','Email through the tube','receiving',{route:'email'},
  ['Capsule descends the tube','Machine receives the email','Order prints from the front'],
  ['Reduced motion settles the receipt at the intake machine.'],'receiving-delivery.mjs#emailFrame');
add('receiving','unknown','Unknown route · neutral receipt','receiving',{route:'unknown'},
  ['Neutral status','Finish'],['Status only. Route, courier, sheet and travel remain unassigned.'],'receiving-delivery.mjs#createReceivingDelivery');
add('receiving','acknowledgment','Worker acknowledges a courier',null,{},
  ['Glance toward the delivery','Single affirmation at the feeder'],[...free,'Walking delivery reaches its handoff.'],'app.js#idleFrame');
add('receiving','admission','Observed arrival admission',null,{},
  ['Accept witnessed receipt once','Present an evidenced email or desk route, or neutral status','Coalesce visual backlog independently of source counts'],
  ['Current incremental receipt from the read-only adapter. Initial snapshots, stale cuts and saved imports stay settled; fixture occurrences retain their fixture provenance.'],
  'receiving-arrivals.mjs#arrivalFromObservation');
const idleSource = 'c18-idle.mjs#createIdlePerformance';
for (const [kind,label,phases,extra] of [
  ['patient','Patient sitting',['Settle','Quiet glances and blinks'],[]],
  ['fidget','Idle wrist and shoulder fidget',['Small wrist movement','Shoulder settles'],[]],
  ['chin','Hand-supported rest',['Reach for support','Settle into the rest','Return'],['Pixel leans on his hand, Sonny rests his palm on the desk, and Atlas rests his forearm. C-3PO has no hand-supported rest.']],
  ['relax','Settle into the backrest',['Shoulder roll','Relax','Return to base pose'],['Atlas keeps its rigid shell planted.']],
  ['pen','Idle pen taps',['Reach for pen','Grip and lift','Fifteen quick contact-timed taps','Lower and return pen'],[]],
  ['doze','Fall asleep',['Lower gaze','Close eyes over three seconds'],[]],
  ['sleep','Sleeping pose',['Eyes closed','Hold until scheduled wake'],[]]
]) add('worker','idle-'+kind,label,'idle',{kind},phases,[...free,...extra],idleSource);
for (const [wake,label,phases] of [
  ['spontaneous','Spontaneous wake',['Doze','Open eyes','Soft wake voice','Settle']],
  ['alarm','Alarm-clock wake',['Alarm clock appears','Clock rings','Worker looks toward clock','Clock fades']],
  ['bird','Bird at the window wake',['Bird approaches','Bird calls','Worker looks toward the window','Bird banks away']]
]) add('worker','wake-'+wake,label,'idle',{kind:'wake',wake},phases,free,idleSource);

for (const [kind,label,phases] of [
  ['intake','Notice incoming work',['Look toward intake','Turn head after eye lead','Settle']],
  ['director','Notice Director activity',['Look toward Director panel','Settle']],
  ['consultation','Director consultation nod',['Look toward Director','Brief nod','Settle']],
  ['continuity','Notice Continuity activity',['Look toward Continuity panel','Settle']],
  ['look-up','Look up from work',['Lift gaze','Brief hold','Resume']],
  ['thinking','Thinking glance',['Look aside and up','Quiet hum','Resume']],
  ['pen-adjust','Pen adjustment during work',['Hold pen clear of paper','Rotate around held pinch','Restore before nib contact']]
]) add('worker','attention-'+kind,label,'awareness',{kind},phases,
  kind==='pen-adjust'?[...attention,'Starts a work cycle. The pen turns during the real nib-clear consideration phase.']:attention,
  'awareness.js#createAwareness');
for (const [kind,label,phases] of [
  ['arrival','Arrival reaction',['Glance left','Surprised expression','Return to base']],
  ['blocked','Blocked reaction',['Glance right','Concerned expression','Return to base']]
]) add('worker','reaction-'+kind,label,'life',{kind},phases,[...decor,
  'Pixel, Sonny or Atlas. C-3PO omits the expressive reaction.',
  ...(kind==='blocked'?['The rendering policy supports this reaction; ordinary work cycles do not emit it.']:[])],
  'living-workshop.mjs#createLivingWorkshop');
for (const [key,label,phases,requires,source] of [
  ['inspection','Paper inspection variants',['Tilt','Closer','Flatten'],['Inspect the reading phase of a writing cycle. Cast offset and successive work cycles rotate all three.'],'desk-gestures.mjs#samplePaperInspection'],
  ['track','Follow held and moving objects',['Incoming capsule','Intake','Paper edge','Nib','Review tray or note','Cap, carrier and outbound tube'],
    ['Watch an authored cycle with motion enabled.'],'app.js#targetForGaze'],
  ['working-blink','Working blink',['Short blink','Eyes reopen'],attention,'awareness.js#createAwareness'],
  ['waiting','Waiting glance',['Wait','Look up and to the left','Return to base'],['Current, non-fixture source in a waiting phase with an active item, empty hands and a quiet scene. C-3PO is excluded.'],'polish.mjs#createMicroActing'],
  ['front-blink','Front-facing idle blink',['Return to front','Blink','Resume'],[...free,'Quiet personality interval; Pixel, Sonny or Atlas.'],'polish.mjs#createMicroActing'],
  ['beat-nod','Music-bass head nod',['Follow repeated bass attacks','Return to the settled head pose'],['Actual music playback in the normal viewer; the studio remains silent.','Current quiet idle or safe head-down working evidence; all four Worker designs, with Atlas using its optic.','Suppressed during higher-priority interactions, reduced motion, manual posing, mute, pause, hiding or stale/unknown activity.'],'music-motion.mjs#createBassPulse'],
  ['recline-voice','Idle recline vocalization',['Recline','Occasional hum or C-3PO thought'],[...free,'Selected pass of the character’s idle rhythm and Sound on.'],idleSource],
  ['cast-rotation','Rotate the worker after a cycle',['Finish cycle','Wait for hands and desk to clear','Change to next cast member'],
    ['Automatic rotation enabled in an authored demo.'],'app.js#settleCharacterChoice']
]) add('worker',key,label,null,{},phases,requires,source);

const lifeSource = 'living-workshop.mjs#createLivingWorkshop';
add('office','country-hat','Country cowboy hat','wardrobe',{},
  ['Lift the brim','Seat the hat','Wear it','Remove it','Put it away'],
  ['All four Workers. This silent rehearsal follows the same hand and head attachments as a Country-tagged song.'],
  'country-wardrobe.mjs#createCountryWardrobe');
add('office','smoke-break','Smoke break with Bell','life',{kind:'smoke-break'},
  ['Place the ashtray','Light the cigarette','Stow the lighter','Take a drag','Bell enters and reprimands','Extinguish the stub','Stow everything'],
  [...free,'A rare settled desk moment, available to all four Workers.'],'office-stories.mjs#createOfficeStories');
for (const [kind,label,phases] of [
  ['thumbs','Approval gesture',['Raise hand','Thumbs up and affirmation','Lower']],
  ['hat','Party hat',['Lift hat','Seat it on the head','Remove','Lower']],
  ['popper','Party popper',['Raise popper','Release confetti','Confetti falls','Lower']],
  ['blower','Paper blower',['Raise pump','Compress bellows','Paper ribbon unfolds','Retract and lower']],
  ['fireworks','Fireworks',['Retrieve rocket and lighter','Anticipation','Rocket flies','Sharp report','Return to rest']],
  ['desk-pop','Fictional desk pop',['Raise prop','Flash and recoil','Fragments fall from above','Fine dust drifts and fades','Lower the prop','Scoreboard descends','Hold the total','Retract the board']],
  ['coffee','Copier coffee break',['Two colleagues enter','Lean on copier','First sip','Second sip','Leave']],
  ['birthday','Birthday gathering',['Enter','Bring table and cake','Raise banner','Gather','Lower banner','Remove table and cake','Exit']]
]) add('office',kind,label,'life',{kind},phases,free,lifeSource);
for (const locomotion of ['rolling','walking']) {
  add('office','passer-'+locomotion,locomotion==='walking'?'Walking colleague':'Rolling colleague','life',{kind:'passer',locomotion},
    ['Enter','Pause','Wave and greet','Worker looks and replies','Exit'],free,'colleague-exchange.mjs#colleagueFrame');
}
for (const [kind,label,phases] of [
  ['cleaner','Cleaning robot',['Docked','Departure','Cleaning','Turn','Return','Docking']],
  ['delivery-cart','Delivery cart',['Enter','Stop','Chime','Exit']]
]) add('office',kind,label,'life',{kind},phases,free,'office-vehicles.mjs#vehicleFrame');
for (const [variant,label,phases] of [
  [0,'Cart double take · creep and reverse',['Entry','Stop','Creep','Hesitate','Reverse','Settle','Exit']],
  [1,'Cart double take · overshoot and reverse',['Entry','Stop','Reverse','Settle','Exit']]
]) add('office','cart-double-take-'+variant,label,'life',{kind:'cart-double-take',variant},
  phases,free,'office-comedy.mjs#cartComedyFrame');

for(const [kind,entry] of Object.entries(GROUNDED)){
  entry.variants.forEach((variant,index)=>add('office',entry.variants.length===1?kind:kind+'-'+index,entry.label+(entry.variants.length>1?' / '+variant:''),'life',{kind,variant:index},['Enter','Meet','Payoff','Leave'],free,'grounded-office.mjs#createGroundedOffice'));
}

const storage = ['Reach','Reach behind desk','Grasp','Lift','Present'];
const stow = ['Raise to stow','Put away','Release in storage','Withdraw empty hand','Rest'];
add('office','desk-top','Spinning top','desk',{kind:'desk-top'},
  [...storage,'Place','Release','Withdraw','Spin','Retrieve','Regrasp',...stow],free,'desk-props.mjs#createDeskProps');
add('office','desk-keepsake','Rubber duck keepsake','desk',{kind:'desk-keepsake'},
  [...storage,'Inspect',...stow],free,'desk-props.mjs#createDeskProps');
add('office','wrist-check','Wrist maintenance','desk',{kind:'wrist-check'},
  ['Raise','Inspect knuckles and turn wrist','Lower','Rest'],free,'desk-gestures.mjs#sampleMaintenance');
for (const [variant,label] of [[0,'First timing'],[1,'Later timing']]) {
  add('office','duck-squeak-'+variant,'Confidential squeak · '+label,'desk',{kind:'duck-squeak',variant},
    [...storage,'Prepare','Squeeze','Listen','Check room','Reconsider','Compose',...stow],
    [...free,'Pixel tries a second squeeze. C-3PO starts to reconsider and stops.'],'office-comedy.mjs#duckComedyFrame');
}
add('office','prop-interaction','Interact with a presented object',null,{},
  ['Top reacts to a tap during play','Keepsake reacts during inspection','Resume and stow'],
  ['In the standard viewer, tap the top while it spins or tap the keepsake during inspection. This studio entry records the interaction for reference.'],'desk-props.mjs#createDeskProps');
add('office','prop-interrupt','Interrupt and safely stow a prop',null,{},
  ['Catch and regrasp a spinning top if needed','Raise and stow','Release','Empty hand returns'],
  ['Incoming work interrupts the current object according to its actual owner and depth.'],'desk-props.mjs#stowSequence');
add('office','vehicle-retire','Yield the rear aisle to work',null,{},
  ['Interrupt','Brief retirement where supported','Clear vehicle and decorative sound'],
  ['Work interrupts a visible rear-aisle vehicle.'],'office-vehicles.mjs#mountOfficeVehicle');
const outsideBeats = {
  balloon:'Float across the window', birds:'Wingbeats in formation and flock call',
  leaf:'Tumble and drift', fireflies:'Hover and pulse', satellite:'Traverse the window',
  meteor:'Trace a diagonal light trail', butterfly:'Flutter across the glass', dragonfly:'Dart and flutter'
};
for (const [room,events] of Object.entries(ROOM_EVENTS)) {
  for (const {id,label,light} of events) {
    add('outdoors',id,label,'outdoor',{kind:id,room},['Appear',outsideBeats[id],'Fade'],
      [...outdoors,rooms[room]+'.'+(light?' Natural scheduling uses '+light+' light.':'')],'atmosphere.mjs#ROOM_EVENTS');
  }
}

const timeLabels = {auto:'Automatic 18-minute day',local:'Local clock',dawn:'Dawn',day:'Daylight',dusk:'Sunset',night:'Night'};
for (const value of Object.keys(TIME_PRESETS)) {
  add('environment','time-'+value,timeLabels[value],'environment',{setting:'time',value},
    value==='auto'?['Night','Dawn','Morning','Afternoon','Golden hour','Night']:['Apply '+timeLabels[value].toLowerCase()+' lighting'],
    ['Atmosphere and office life on; reduced motion off.'],'atmosphere.mjs#TIME_PRESETS');
}
const weatherLabels = {auto:'Automatic weather',clear:'Clear sky',cloudy:'Passing clouds',rain:'Rain',snow:'Snow',storm:'Distant storm',rainbow:'Clearing rainbow'};
const weatherBeats = {auto:['Cycle through the room’s weather sequence'],clear:['Clear sky'],
  cloudy:['Cloud drift','Wind bed'],rain:['Moving rain','Rain bed'],snow:['Falling snow','Snow bed'],
  storm:['Storm cloud','Rain','Lightning flash','Delayed thunder'],rainbow:['Clearing sky','Rainbow arcs']};
for (const value of WEATHER_PRESETS) {
  const allowed = ROOM_CHOICES.filter(({id}) => weatherChoices(id).includes(value)).map(({label})=>label);
  add('environment','weather-'+value,weatherLabels[value],'environment',{setting:'weather',value},weatherBeats[value],
    ['Available in '+allowed.join(', ')+'.',...(value==='rainbow'?['Sufficient daylight.']:[])],'atmosphere.mjs#weatherAt');
}
for (const [setting,label,choices,source] of [
  ['room','Room',ROOM_CHOICES,'environment.js#ROOM_CHOICES'],
  ['desk','Desk finish',DESK_CHOICES,'environment.js#DESK_CHOICES'],
  ['tube','Tube finish',TUBE_CHOICES,'environment.js#TUBE_CHOICES'],
  ['machine','Intake machine',MACHINE_CHOICES,'receiving-equipment.mjs#MACHINE_CHOICES'],
  ['inbound','Inbound pipe',PIPE_CHOICES,'receiving-equipment.mjs#PIPE_CHOICES'],
  ['outlet','Outbound pipe',PIPE_CHOICES,'receiving-equipment.mjs#PIPE_CHOICES']
]) {
  for (const {id:value,label:choice} of choices) {
    add('environment',setting+'-'+value,label+' · '+choice,'environment',{setting,value},[],
      ['Inspect this appearance in the rehearsal. Machine and pipe activity follows a delivery.'],source);
  }
}
for (const [key,label,phases,requires,source] of [
  ['window-light','Sun, stars, beams and dust',['Sun and sky shift with time','Sunbeams illuminate drifting dust','Stars appear with darkness'],
    ['Atmosphere enabled; visibility follows room, daylight and cloud cover.'],'atmosphere.mjs#createAtmosphereRenderer'],
  ['motes','Room motes with atmosphere off',['Star shimmer in the observatory','Drifting motes in the other rooms'],
    ['Office life on, atmosphere off and reduced motion off.'],'polish.mjs#createScenePolish']
]) add('environment',key,label,null,{},phases,requires,source);

const audioNames = {
  intake:'Inbound capsule', outlet:'Outbound capsule', impact:'Intake impact', 'counter-click':'Counter click',
  'feed-retro':'Retro feeder','feed-industrial':'Industrial feeder','feed-smart':'Smart feeder',
  'weather-thunder':'Distant thunder','weather-birds':'Flock call','valve-hiss':'Valve hiss','latch-click':'Latch click',
  'stamp-thunk':'Stamp contact', scanner:'Scanner', printer:'Printer',paper:'Paper rustle',roll:'Paper roll',
  nib:'Writing nib',pen:'Pen contact', servo:'Robot servo',thought:'Thinking voice',hum:'Robot hum',
  affirmation:'Affirmation',surprise:'Surprise', 'cleaner-motor':'Cleaner motor','cleaner-dock':'Cleaner docks',
  'cart-roll':'Cart wheels','cart-chime':'Cart chime','top-contact':'Spinning top contact',
  'keepsake-contact':'Keepsake contact','joint-check':'Wrist check','duck-squeak':'Duck squeak',
  'pen-tap':'Pen tap','wake-soft':'Soft wake voice','wake-alarm':'Alarm clock','wake-bird':'Wake bird',
  hat:'Party hat',fireworks:'Fireworks (combined audition)','rocket-flight':'Rocket whistle','rocket-report':'Rocket report','desk-pop':'Fictional desk pop','desk-pop-impact':'Offscreen thud and grit','desk-pop-casing':'Casing floor clinks',popper:'Party popper',blower:'Paper blower',
  'office-lighter':'Lighter strike','office-drag':'Quiet drag','office-boss':'Bell’s reprimand','office-extinguish':'Stub extinguishes',
  'motif-success':'Success motif','motif-wonder':'Wonder motif','motif-rhythm':'Rhythm motif',
  director:'Director cue',continuity:'Continuity cue'
};
for (const cue of SOUND_CUES) {
  const foot = /^courier-(\w+)-step$/.exec(cue);
  const label = audioNames[cue] ?? (foot ? foot[1][0].toUpperCase()+foot[1].slice(1)+' footstep' : cue);
  add('audio',cue,label,'audio',{cue},['One synthesized cue'],
    ['Enable Preview sound under Scene settings. Cue variants follow occurrence identity, and playback observes mute, gain and spacing.'],'sound.js#SOUND_CUES');
}
for (const [key,label,phases,requires,source] of [
  ['room-bed','Room ambience',['Bright studio','Teal study','Orbit observatory','Glasshouse atelier'],['Selected room, Sound and quiet office life enabled.'],'polish.mjs#synthesizeAmbience'],
  ['weather-beds','Weather ambience',['Wind','Rain','Snow'],['Select the relevant weather with Sound enabled. Bed strength follows the rendered weather.'],'atmosphere.mjs#synthesizeWeatherBed'],
  ['music','Automatic soundtrack',['Calm','Ramp','High','Return to calm'],['Owner-configured music, nonzero music volume and a trusted playback gesture. Workload controls the energy.'],'automatic-dj-core.mjs#createWorkloadEnergy'],
  ['handoff','Music transitions and cue ducking',['Sequential','Fade','Beat-aligned EQ','Beat-aligned EQ with echo','Duck beneath a workshop cue'],['Suitable configured tracks and timing metadata for beat alignment.'],'automatic-dj-core.mjs#planHandoff'],
  ['punctuation','Occasional musical punctuation',['Work milestone','Window wonder','Rhythmic accent with music'],
    ['Audible office life and cooldown admission. A milestone or eligible window event supplies the occurrence.'],'character-audio-polish.mjs#createPunctuationPolicy']
]) add('audio',key,label,null,{},phases,requires,source);

for (const [kind,label,prerequisite] of [
  ['pen-work','Writing closeup','An actual landed nib during the writing passage.'],
  ['wrist-check','Wrist-check closeup','Robot-owned wrist in the raise or check stage.'],
  ['desk-keepsake','Keepsake closeup','Visible front-layer duck held during inspection.'],
  ['duck-squeak','Duck story closeup','Visible front-layer duck during its story beat.'],
  ['receiving-email','Email receiving closeup','A visible email transfer in the camera-eligible passage.'],
  ['receiving-desk-drop','Walking delivery closeup','A visible physical delivery in the camera-eligible passage.'],
  ['window-event','Window-event closeup','An active event belonging to the visible room.']
]) add('camera',kind,label,'camera',{kind},['Wide','Enter','Hold','Return','Wide'],
  [prerequisite,'Automatic closeups, visible artwork and motion enabled. Natural visits also honor cooldown and interaction.'],
  'presentation-shots.mjs#selectPresentationShot');
add('camera','wide','Wide view and camera interruption',null,{},['Return to wide','Opening delay or cooldown'],
  ['The normal camera resets on direct interaction, hidden/paused presentation, preference or context changes.'],
  'presentation-camera.mjs#createPresentationCamera');

const manual = 'app.js#userPose';
for (const [kind,choices] of Object.entries({
  preset:{rest:'At rest',working:'Working',thinking:'Thinking hard',relaxed:'Lean back'},
  view:{left:'Face left',front:'Face forward',right:'Face right',working:'Working head view',thinking:'Thinking head view'},
  expression:{neutral:'Neutral',focused:'Focused',curious:'Curious',happy:'Happy',concerned:'Concerned',sleepy:'Sleepy',
    surprised:'Surprised',delighted:'Delighted',determined:'Determined',wake:'Wide awake'},
  gaze:{center:'Look forward',left:'Look left',right:'Look right',down:'Look down at desk',up:'Look up'}
})) {
  for (const [value,label] of Object.entries(choices)) {
    add('pose',kind+'-'+value,label,'pose',{kind,value},[],
      kind==='expression'?['Front view. Pixel, Sonny or Atlas; C-3PO has no expression control.']:[],manual);
  }
}
add('pose','blink','Blink','pose',{kind:'blink',value:true},['Close eyes','Open eyes'],['Front view, or Atlas in any direction.'],manual);
for (const [kind,label,value,range] of [
  ['tilt','Head tilt',8,'−12 to 12 degrees; fixed Atlas shell excludes tilt.'],
  ['recline','Backrest recline',12,'0 to 18 degrees.'],['lean','Body lean',6,'−10 to 10 degrees.'],
  ['leftShoulder','Left shoulder',-35,'−135 to 135 degrees.'],['rightShoulder','Right shoulder',35,'−135 to 135 degrees.'],
  ['leftElbow','Left elbow',52,'−145 to 145 degrees.'],['rightElbow','Right elbow',-52,'−145 to 145 degrees.'],
  ['leftWrist','Left wrist',-22,'−95 to 95 degrees.'],['rightWrist','Right wrist',22,'−95 to 95 degrees.']
]) add('pose',kind,label+' · '+value+'°','pose',{kind,value},[],['Manual range '+range],manual);
for (const [kind,label] of [['armDepth','Both arms'],['leftArmDepth','Left arm'],['rightArmDepth','Right arm']]) {
  for (const value of ['front','behind']) {
    add('pose',kind+'-'+value,label+(value==='front'?' in front of desk':' behind desk'),'pose',{kind,value},[],[],manual);
  }
}

const dancePhases=['Rhythmic entrance','Plant in formation','Original phrase','Formation transition','Finale pose','Rhythmic exit','Clear the floor'];
const danceRequires=['Explicit synthetic 120 BPM rehearsal; owner music and source feeds stay disabled.','Ordinary performances need an actually audible, measured Boy Band or K-Pop track.'];
for(const [id,label,genre,count,formation,entrance] of [
 ['side-pocket','Boy Band · Side Pocket','boy-band',2,'line','split'],
 ['walk-up','Boy Band · Walk-Up','boy-band',3,'chevron','left'],
 ['corner-answer','Boy Band · Corner Answer','boy-band',4,'stagger','right'],
 ['switchframe','K-Pop · Switchframe','k-pop',2,'stagger','right'],
 ['prism-relay','K-Pop · Prism Relay','k-pop',3,'line','split'],
 ['compass-turn','K-Pop · Compass Turn','k-pop',4,'chevron','left']
])add('dance',id,label,'dance',{routineId:id,genre,count,formation,entrance},dancePhases,danceRequires,'music-performance.mjs#createMusicPerformance');
for(const [word,count] of [['two',2],['three',3],['four',4]])
 add('dance','formation-'+word,count+' performers · formation change','dance',{routineId:'switchframe',genre:'k-pop',count,formation:'chevron',entrance:'split'},dancePhases,danceRequires,'music-performance.mjs#createMusicPerformance');
for(const entrance of ['left','right','split'])
 add('dance','entrance-'+entrance,'Shuffle entrance · '+entrance,'dance',{routineId:'side-pocket',genre:'boy-band',count:4,formation:'line',entrance},dancePhases,danceRequires,'music-performance.mjs#createMusicPerformance');
add('dance','worker-idle','Worker · seated shoulder groove','dance',{kind:'worker-idle',genre:'boy-band'},['Left shoulder lift','Right shoulder lift','Quiet hand contacts','Settle'],danceRequires,'worker-groove.mjs#sampleSeatedGroove');
add('dance','worker-working','Worker · subtle groove during writing','dance',{kind:'worker-working',genre:'k-pop'},['Actual authored intake and reading','Alternating shoulder articulation during writing','Pen and paper contacts preserved','Local completion'],danceRequires,'worker-groove.mjs#sampleSeatedGroove');
add('dance','interrupt-work','Work arrives · dancers clear immediately','dance',{kind:'interrupt-work',routineId:'prism-relay',genre:'k-pop',count:4,formation:'stagger',entrance:'split'},['Dance','New authored work at ten seconds','Release temporary performers','Work intake'],danceRequires,'app.js#frameStudioDance');
const theaterGenres = {
  'boy-band': {routineId:'side-pocket', formation:'line'},
  'k-pop': {routineId:'switchframe', formation:'chevron'}
};
for (const [genre, recipes] of Object.entries({
  'boy-band': [['none','Unlit rehearsal'],['amber-arc','Amber arc'],['rose-fan','Rose fan'],['velvet-mist','Velvet mist']],
  'k-pop': [['prism-cross','Prism cross'],['relay-blades','Relay blades'],['neon-tide','Neon tide']]
})) {
  for (const [effects,label] of recipes) {
    add('dance','fx-'+effects,label,'dance',
      {...theaterGenres[genre],genre,effects,variation:'plain',count:4,entrance:'split'},
      dancePhases,danceRequires,'music-performance.mjs#createMusicPerformance');
  }
}
for (const [variation,label,genre,effects,count,entryStyle,exitStyle] of [
  ['late-arrival','Late arrival','boy-band','amber-arc',3,'cascade','together'],
  ['wrong-count','Missed count and recovery','k-pop','prism-cross',3,'together','cascade'],
  ['solo','Solo spotlight','boy-band','rose-fan',1,'together','together'],
  ['bell-investigate','Bell investigates','boy-band','velvet-mist',2,'together','together'],
  ['bell-interrupt','Bell interrupts','k-pop','relay-blades',3,'together','cascade'],
  ['bell-join','Bell joins the phrase','k-pop','neon-tide',2,'cascade','together'],
  ['worker-answer','The seated Worker answers','boy-band','none',2,'together','together']
]) {
  add('dance','story-'+variation,label,'dance',
    {...theaterGenres[genre],genre,variation,effects,count,entrance:'split',entryStyle,exitStyle},
    dancePhases,danceRequires,'music-performance.mjs#createMusicPerformance');
}
for (const [entryStyle,exitStyle] of [['cascade','together'],['together','cascade'],['cascade','cascade']])
  add('dance','travel-'+entryStyle+'-'+exitStyle,'Entrance '+entryStyle+' / exit '+exitStyle,'dance',
    {routineId:'walk-up',genre:'boy-band',variation:'plain',effects:'none',count:4,
      entrance:'split',formation:'line',entryStyle,exitStyle},dancePhases,danceRequires,'music-performance.mjs#createMusicPerformance');
add('dance','story-work-interruption','Work interrupts the performance','dance',
  {kind:'interrupt-work',routineId:'prism-relay',genre:'k-pop',variation:'bell-join',effects:'neon-tide',
    count:3,formation:'stagger',entrance:'split'},
  ['Entrance and lighting','Bell joins','Incoming work','Clear performers and effects','Recover work'],
  danceRequires,'app.js#frameStudioDance');
export const STUDIO_EVENTS = freeze(rows);
