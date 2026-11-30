import {pixelContact, smoothstep} from './motion.js';
import {DUCK_STORY, duckComedyFrame, storyVariant} from './office-comedy.mjs';

// Original 1536 × 865 workshop registrations. These are ordinary right-arm
// joints shared by all four installed rigs. No per-frame IK is necessary.
const ARM = ['rightShoulder', 'rightElbow', 'rightWrist'];
const FRAME = [...ARM, 'lean', 'recline', 'shiftX'];
const neutral = Object.freeze(Object.fromEntries(FRAME.map(key => [key, 0])));
const joints = (shoulder, elbow, wrist) => ({...neutral, rightShoulder:shoulder, rightElbow:elbow, rightWrist:wrist});
const CLEAR = joints(-89, 73, -6);
const STORE = joints(-17, -16, 38);
const INSPECT = joints(-91, 99, -34);
// Gold holds the object farther from its chest and lowers the outward elbow.
const GOLD_INSPECT = joints(-65, 93, -94);
// At these grip angles the top's body emerges beside the cast's front fingers.
const CARRY_TILT = {pixel:0, nexus:-34, atlas:-52, aureus:40};
// The keyboard ends at x≈920. Keep the tip and its entire shadow on
// bare wood between the keyboard and the back of the review tray.
const SET_DOWN = joints(-35, -16, 6);
const WITHDRAW = joints(-55, -16, 19);
const STOWED = pixelContact(STORE, 'right');
const SURFACE = pixelContact(SET_DOWN, 'right');
const TIP = 27;
const RIM_Y = 530;
const EMPTY = Object.freeze({});
const DUCK_HEAD='M-22 -2 Q-26 -4 -25 -10 Q-25 -17 -18 -18 Q-10 -19 -8 -12 Q-7 -8 -10 -5';
const DUCK_BODY=DUCK_HEAD+' Q-1 -3 6 -8 Q9 -5 6 2 Q3 11 -11 11 Q-24 11 -27 5 Q-29 1 -22 -2Z';
const clamp = t => Math.max(0, Math.min(1, t));
const last = list => list[list.length - 1];
const lerp = (a, b, t) => a + (b - a) * t;

function step(end, stage, pose, depth, owner, grip) {
  return {end, stage, pose, depth, owner, grip};
}

function normalSequence(kind, base, character) {
  const inspection = character==='aureus' ? GOLD_INSPECT : INSPECT;
  const isTop = kind === 'desk-top';
  return [
    step(0, 'ready', base, 'front', 'storage', 0),
    step(740, 'reach', CLEAR, 'front', 'storage', 0),
    step(1580, 'storage-reach', STORE, 'behind', 'storage', 0),
    step(1850, 'grasp', STORE, 'behind', 'storage', 1),
    step(2780, 'lift', CLEAR, 'behind', 'hand', 1),
    step(3520, 'present', inspection, 'front', 'hand', 1),
    ...(isTop ? [
      step(4400, 'place', SET_DOWN, 'front', 'hand', 1),
      step(4640, 'release', SET_DOWN, 'front', 'desk', 0),
      step(5140, 'withdraw', WITHDRAW, 'front', 'desk', 0),
      step(6780, 'play', WITHDRAW, 'front', 'desk', 0),
      step(7360, 'retrieve', SET_DOWN, 'front', 'desk', 0),
      step(7610, 'regrasp', SET_DOWN, 'front', 'desk', 1)
    ] : [
      step(7610, 'inspect', inspection, 'front', 'hand', 1)
    ]),
    step(8390, 'raise-to-stow', CLEAR, 'front', 'hand', 1),
    step(9270, 'put-away', STORE, 'behind', 'hand', 1),
    step(9540, 'stored-release', STORE, 'behind', 'storage', 0),
    step(10330, 'empty-hand', CLEAR, 'behind', 'storage', 0),
    step(11100, 'rest', base, 'front', 'storage', 0)
  ];
}

// Work takes the right hand back as soon as the prop is safely supported.
// The first move starts at the actual displayed hand, even halfway through
// lowering or lifting. A freely spinning top is caught before leaving the desk.
function stowSequence(frame, base) {
  const sequence = [step(0, 'interrupt', frame.pose, frame.depth, frame.owner, frame.grip)];
  function add(duration, stage, pose, depth, owner, grip) {
    sequence.push(step(last(sequence).end + duration, stage, pose, depth, owner, grip));
  }
  if (frame.owner === 'desk') {
    add(115, 'catch', SET_DOWN, 'front', 'desk', 0);
    add(65, 'regrasp', SET_DOWN, 'front', 'desk', 1);
  }
  if (frame.owner !== 'storage') {
    if (frame.depth === 'front') add(132, 'raise-to-stow', CLEAR, 'front', 'hand', 1);
    add(185, 'put-away', STORE, 'behind', 'hand', 1);
    add(45, 'stored-release', STORE, 'behind', 'storage', 0);
  }
  if (frame.depth === 'behind' || frame.owner !== 'storage')
    add(120, 'empty-hand', CLEAR, 'behind', 'storage', 0);
  add(85, 'rest', base, 'front', 'storage', 0);
  return sequence;
}

function readSequence(sequence, time, returnPose) {
  const index = sequence.findIndex((point, i) => i > 0 && time < point.end);
  if (index < 0) return null;
  const a = sequence[index-1], b = sequence[index];
  const fraction = smoothstep(clamp((time - a.end) / (b.end - a.end)));
  const target = b.stage === 'rest' && returnPose ? returnPose : b.pose;
  const pose = {};
  for (const key of FRAME) pose[key] = lerp(a.pose[key] || 0, target[key] || 0, fraction);
  return {stage:b.stage, depth:b.depth, owner:b.owner, grip:lerp(a.grip,b.grip,fraction), pose};
}

function element(parent, tag, attrs) {
  const node = parent.ownerDocument.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,String(value));
  parent.appendChild(node);
  return node;
}

function moveTo(node, parent) {
  if (node.parentNode !== parent) parent.appendChild(node);
}

function drawProp(scene, kind) {
  // The prop and its contact shadow exist only for the current occurrence.
  const shadow = element(scene.storageLayer, 'ellipse', {
    'data-desk-prop-shadow':kind, fill:'#46311e', 'pointer-events':'none', display:'none'
  });
  const prop = element(scene.storageLayer, 'g', {'data-desk-prop':kind,'pointer-events':'none'});
  const art = element(prop, 'g', {});
  if (kind === 'desk-top') {
    // Turned wood, an ivory spindle and a hand-painted turquoise band.
    // Origin is the pinched knob. The single supporting tip is (0,27).
    element(art,'path',{d:'M-2 18 L0 27 L2 18Z',fill:'#9c7852',stroke:'#5b4839','stroke-width':1.2});
    element(art,'path',{d:'M-16 9 Q-14 16 -4 21 Q0 24 4 21 Q14 16 16 9Z',fill:'#be7545',stroke:'#5b4534','stroke-width':1.2});
    element(art,'path',{d:'M-11 16 Q0 22 11 16 Q8 19 4 21 Q0 23 -4 21Z',fill:'#70492d',opacity:.68});
    element(art,'path',{d:'M-14 13 Q0 19 14 13 L11 16 Q0 20 -11 16Z',fill:'#4b8e88'});
    element(art,'path',{d:'M-12 14 Q-5 18 4 17',fill:'none',stroke:'#9ac6b0','stroke-width':.7,
      'stroke-linecap':'round'});
    element(art,'ellipse',{cx:0,cy:9,rx:16.2,ry:5.5,fill:'#deaa70',stroke:'#6f503a','stroke-width':1.3});
    element(art,'ellipse',{cx:0,cy:8.4,rx:10.8,ry:3.1,fill:'none',stroke:'#628a7c','stroke-width':1.55});
    element(art,'path',{d:'M-14.6 7.6 C-11 4.8 -4 4.3 0 4.4 M6.6 11.7 Q11.9 10.9 13.7 9.7',
      fill:'none',stroke:'#f8d399','stroke-width':.72,'stroke-linecap':'round'});
    const inlay = element(art,'ellipse',{cx:-7,cy:8,rx:2.1,ry:1.05,fill:'#fff0bd'});
    element(art,'path',{d:'M-2.3 8 L-2.6 -2 Q0 -4 2.6 -2 L2.3 8 Q0 10 -2.3 8Z',fill:'#e8c994',stroke:'#765a3d','stroke-width':1});
    element(art,'ellipse',{cx:0,cy:-2.2,rx:3.2,ry:1.4,fill:'#f3dbab'});
    return {prop, art, shadow, inlay};
  }
  // A worn yellow rubber duck, facing out of the palm. Origin is its
  // near flank. The beak and face project clear of the front fingers.
  const body=element(art,'path',{d:DUCK_BODY,fill:'#d9af4c',stroke:'#785c34','stroke-width':1.45});
  element(art,'path',{d:'M-24 -10 Q-28 -9 -34 -10 Q-33 -5 -24 -5Z',fill:'#c77942',stroke:'#825338','stroke-width':1.1});
  const wing=element(art,'g', {});
  element(wing,'path',{d:'M-14 0 Q-6 -3 1 -4 Q-1 4 -10 5 Q-15 5 -15 3',fill:'#e8c667',stroke:'#a67939','stroke-width':1.06});
  element(wing,'path',{d:'M-12 1.1 Q-8 1 -3 -1.7 M-11 3 Q-8.2 3.3 -6 1.8',fill:'none',
    stroke:'#ffe59a','stroke-width':.68,'stroke-linecap':'round',opacity:.87});
  element(art,'path',{d:'M-22 -13 Q-21 -15 -18 -15 M-31 -8.6 Q-29 -7.25 -25.6 -7.1',
    fill:'none',stroke:'#f7df85','stroke-linecap':'round','stroke-width':1.05});
  element(art,'ellipse',{cx:-17.5,cy:-8.3,rx:2.05,ry:1.12,fill:'#d08344',opacity:.48});
  element(art,'circle',{cx:-21,cy:-11.1,r:1.65,fill:'#453e31'});
  element(art,'circle',{cx:-21.4,cy:-11.6,r:.45,fill:'#fff6da'});
  return {prop, art, shadow, body, wing};
}

function squeezeDuck({body,wing}, pressure) {
  // The scene grip stays at (0,0). Keep the head, eye and beak registered
  // while the finger pressure folds the hollow tail and belly inward.
  const tail=1-.64*pressure, belly=1-.48*pressure;
  const shape=pressure===0 ? DUCK_BODY : DUCK_HEAD+
    ` Q-1 -3 ${6*tail} ${-8*tail} Q${9*tail} ${-5*tail} ${6*tail} ${2*belly}`+
    ` Q${3*tail} ${11*belly} -11 ${11*belly} Q-24 ${11*belly} -27 ${5*belly} Q-29 1 -22 -2Z`;
  body.setAttribute('d',shape);
  wing.setAttribute('transform',`scale(${1-.28*pressure} ${belly})`);
}

export function createDeskProps({scene, onCue = () => {}}) {
  let active = null;

  function cancel() {
    if (!active) return;
    active.art.prop.remove();
    active.art.shadow.remove();
    active = null;
  }

  function begin(kind, now, {id, preview=false, character, basePose=neutral, variant=0} = {}) {
    if (active || !['desk-top','desk-keepsake',DUCK_STORY].includes(kind) ||
        !['pixel','nexus','atlas','aureus'].includes(character) || !Number.isFinite(now)) return false;
    const base = Object.fromEntries(FRAME.map(key => [key, Number(basePose[key]) || 0]));
    const sequence = normalSequence(kind, base, character);
    active = {kind,id,preview,character,base,sequence,start:now,art:drawProp(scene,kind),
      queuedCue:null,reactedAt:null,interrupted:false,progress:0,
      frame:readSequence(sequence,0),position:{...STOWED},visible:false,canInteract:false};
    if (kind===DUCK_STORY) {
      active.story={variant:storyVariant(variant),basePose,squeaks:new Set(),payoff:false};
      active.art.prop.setAttribute('data-story-variant',active.story.variant);
    }
    active.art.prop.setAttribute('transform',`translate(${STOWED.x} ${STOWED.y})`);
    return true;
  }

  function interrupt(now) {
    if (!active || active.interrupted) return false;
    active.sequence = stowSequence(active.frame,active.base);
    active.interrupted = true;
    active.canInteract = false;
    active.queuedCue = null;
    if (active.story) {
      active.story.stowPressure=active.story.frame?.pressure??0;
      active.story.stowRotation=active.story.frame?.wrist??0;
    }
    active.start = now;
    active.art.prop.setAttribute('pointer-events','none');
    return true;
  }

  function sample(now, currentBase) {
    if (!active) return EMPTY;
    const time = Math.max(0, now - active.start);
    const frame = readSequence(active.sequence,time,active.interrupted ? currentBase : null);
    if (!frame) { cancel(); return EMPTY; }
    const previous = active.frame;
    if (!active.interrupted) {
      active.progress = time / last(active.sequence).end;
      if (previous.owner === 'storage' && frame.owner === 'hand') active.queuedCue='pickup';
      if (previous.owner === 'hand' && frame.owner === 'desk') active.queuedCue='placement';
      if (previous.owner === 'hand' && frame.owner === 'storage') active.queuedCue='return';
    }
    const story=active.story;
    if (story&&!active.interrupted) {
      story.frame=duckComedyFrame(time,active.character,story.variant,story.basePose);
      if (story.frame.beat) {
        frame.pose.rightWrist+=story.frame.wrist;
        frame.grip=1-.25*smoothstep(clamp((time-3520)/220))*
          (1-smoothstep(clamp((time-7380)/230)))*(1-story.frame.pressure);
      }
    }
    active.frame = frame;
    active.now = now;
    active.canInteract = !story && !active.interrupted && ['play','inspect'].includes(frame.stage) && active.reactedAt === null;
    // Only the right arm remains owned during a work interrupt.
    const overlay = active.interrupted
      ? Object.fromEntries(ARM.map(key=>[key,frame.pose[key]]))
      : {...frame.pose,...(story?story.frame.pose:{gazeX:.24,gazeY:.34})};
    return {...overlay,rightGrip:frame.grip>0?'capsule':'open',rightGripAmount:frame.grip,rightArmDepth:frame.depth};
  }

  function updateContact(grip, gripLayer) {
    if (!active || !grip || !gripLayer) return;
    const {kind,frame,art,story} = active;
    const isTop = kind === 'desk-top', inHand = frame.owner === 'hand';
    const anchor = inHand ? grip : frame.owner === 'desk' ? SURFACE : STOWED;
    const behind = frame.owner === 'storage' || (inHand && frame.depth === 'behind');
    const layer = inHand ? gripLayer : frame.owner === 'desk' ? scene.deskPropsLayer : scene.storageLayer;
    moveTo(art.prop, layer);
    // All three layers use scene coordinates. Keep the shadow immediately
    // below its toy so a depth change cannot leave it above the desk edge.
    if (art.shadow.parentNode !== layer || art.shadow.nextSibling !== art.prop)
      layer.insertBefore(art.shadow, art.prop);
    art.prop.setAttribute('transform',`translate(${anchor.x} ${anchor.y})`);
    active.position = {x:anchor.x, y:anchor.y};
    active.visible = !behind || anchor.y - (isTop ? 4 : 19) < RIM_Y;
    art.prop.setAttribute('data-owner',frame.owner);
    art.prop.setAttribute('data-stage',(!active.interrupted&&story?.frame?.beat)||frame.stage);
    art.prop.setAttribute('pointer-events',active.canInteract ? 'all' : 'none');

    const elapsed = Math.max(0,(active.now || active.start)-active.start);
    const reaction = active.reactedAt === null || active.interrupted ? 0 :
      Math.sin(Math.PI * clamp((active.now-active.reactedAt)/620)) ** 2;
    if (isTop) {
      // Paint moves around a vertical spindle while the pointed foot stays
      // fixed on the support. Both the small precession and spin wind down.
      const u = clamp((elapsed-4400)/(7360-4400));
      if (!active.interrupted) active.spin = frame.owner === 'desk' ? u*(2-u)*12*Math.PI : 0;
      const spin = active.spin || 0;
      const wobble = !active.interrupted && spin ? (1+.9*u+1.8*reaction)*Math.sin(spin)*Math.sin(Math.PI*u) : 0;
      // The knob stays exactly between the fingers while lifting the body
      // out beside each character's palm. It is vertical before desk support.
      if (!active.interrupted) {
        const emerging=smoothstep(clamp((elapsed-1850)/680));
        const upright=1-smoothstep(clamp((elapsed-3520)/880));
        const returnTilt=smoothstep(clamp((elapsed-7610)/450))*(1-smoothstep(clamp((elapsed-8390)/710)));
        active.carryAngle=CARRY_TILT[active.character]*Math.max(emerging*upright,returnTilt);
      }
      art.art.setAttribute('transform',inHand ? `rotate(${active.carryAngle || 0})` : `rotate(${wobble} 0 ${TIP})`);
      art.inlay.setAttribute('cx',String(-7*Math.cos(spin)));
      art.inlay.setAttribute('cy',String(8+2*Math.sin(spin)));
    } else if (story) {
      const comedy=story.frame;
      const relax=1-smoothstep(clamp(elapsed/130));
      const pressure=active.interrupted ? story.stowPressure*relax : comedy?.pressure??0;
      squeezeDuck(art,pressure);
      const wrist=active.interrupted ? story.stowRotation*relax : comedy?.wrist??0;
      art.art.setAttribute('transform',`rotate(${wrist})`);
      if (inHand&&active.visible&&!active.interrupted&&comedy) {
        if (comedy.cue&&!story.squeaks.has(comedy.cue)) {
          story.squeaks.add(comedy.cue);
          onCue(DUCK_STORY,{id:active.id+'-squeak-'+comedy.cue,x:anchor.x,
            intensity:comedy.cue===1?.45:.28,decorative:true});
        }
        if (comedy.payoff&&story.squeaks.has(1)) story.payoff=true;
      }
    } else {
      const inspect = frame.stage === 'inspect' && !active.interrupted;
      const u = clamp((elapsed-3520)/(7610-3520));
      const turn = inspect ? (active.character==='aureus'?3:7)*Math.sin(2*Math.PI*u)*Math.sin(Math.PI*u)+4*reaction : 0;
      art.art.setAttribute('transform',`rotate(${turn})`);
    }

    const bottomY = anchor.y + (isTop ? TIP : 11);
    const height = Math.max(0, SURFACE.y + TIP - bottomY);
    const strength = behind ? 0 : clamp(1-height/110);
    art.shadow.setAttribute('display',strength>0 ? 'inline' : 'none');
    if (strength>0) {
      art.shadow.setAttribute('cx',String(anchor.x+(isTop?0:-10)+height*.055));
      art.shadow.setAttribute('cy',String(SURFACE.y+TIP+.65));
      art.shadow.setAttribute('rx',String((isTop?11:14)+(1-strength)*4));
      art.shadow.setAttribute('ry',String(2.0+(1-strength)*2.4));
      art.shadow.setAttribute('opacity',String(.30*strength));
    }
    if (active.queuedCue==='interact' && !['play','inspect'].includes(frame.stage)) active.queuedCue=null;
    if (active.queuedCue && (active.queuedCue!=='interact' || reaction>0)) {
      // Cues follow the rendered support transfer. Repeated renderRig calls
      // in the same animation frame cannot replay this occurrence.
      const beat = active.queuedCue;
      active.queuedCue = null;
      onCue(isTop?'top-contact':'keepsake-contact',{id:active.id+'-'+beat,
        x:anchor.x,intensity:{pickup:.30,return:.35,placement:.52,interact:.32}[beat],decorative:true});
    }
  }

  function interact(now) {
    if (!active?.canInteract || !active.visible) return false;
    active.reactedAt = now;
    active.queuedCue = 'interact';
    active.canInteract = false;
    active.art.prop.setAttribute('pointer-events','none');
    return true;
  }

  function snapshot() {
    if (!active) return null;
    const {id,kind,preview,character,progress,visible,canInteract,interrupted,position,frame,story}=active;
    const stage=(!interrupted&&story?.frame?.beat)||frame.stage;
    return {id,kind,preview,character,stage,progress,visible,canInteract,
      interrupted,owner:frame.owner,depth:frame.depth,position:{...position},
      ...(story?{variant:story.variant,payoff:story.payoff}:{})};
  }

  return {begin,sample,updateContact,interact,interrupt,cancel,snapshot,dispose:cancel};
}
