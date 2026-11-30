import {pixelContact, smoothstep, solveContact} from './motion.js';

const clamp = x => Math.min(1, Math.max(0, x));
const mix = (a, b, t) => a + (b - a) * t;
const ramp = (t, a, b) => smoothstep(clamp((t - a) / (b - a)));
const NS = 'http://www.w3.org/2000/svg';
const joints = ['rightShoulder', 'rightElbow', 'rightWrist', 'lean', 'shiftX', 'recline'];

function poseAt(frames, amount) {
  const index = Math.min(frames.length - 2, Math.floor(amount * (frames.length - 1)));
  const blend = smoothstep(amount * (frames.length - 1) - index);
  return Object.fromEntries(joints.map(key => [key,
    mix(frames[index][key] || 0, frames[index + 1][key] || 0, blend)]));
}

/** Build the fixed-link Pixel reach once. The clip supplies the remaining span. */
export function planHatDressing({basePose = {}, crown, brim = {x:34, y:0}}) {
  if (![crown?.x, crown?.y, brim?.x, brim?.y].every(Number.isFinite)) {
    throw new TypeError('A crown and brim registration are required.');
  }
  // The real shoulder cannot reach Pixel's upper shell. The wrist rises on the
  // outside of the face. A physical extendible shaft carries the brim inboard.
  const working = {...basePose, recline:0};
  const targets = [[202,282], [175,190], [137,114]];
  const frames = [basePose];
  for (const [x,y] of targets) {
    const solved = solveContact('right', {x:crown.x+x, y:crown.y+y}, working, {preferElbowOut:true});
    if (solved.error > 2) return null;
    frames.push(solved.pose);
  }
  const handleAtCrown = pixelContact(frames.at(-1), 'right');
  const nominalTip = {x:crown.x+brim.x, y:crown.y+brim.y};
  const reach = Math.hypot(nominalTip.x-handleAtCrown.x, nominalTip.y-handleAtCrown.y);
  if (reach > 190 || reach < 24) return null;

  function sample(progress) {
    const t = clamp(progress);
    // Place, release, stow the empty tool, retrieve it, re-grasp and lower.
    const don = ramp(t,0,.31);
    const emptyStow = ramp(t,.35,.49);
    const emptyReturn = ramp(t,.55,.69);
    const remove = ramp(t,.73,1);
    const lift = don - emptyStow + emptyReturn - remove;
    const extension = ramp(lift,.12,.94);
    const headOwned = t >= .31 && t <= .73;
    const closed = 1 - ramp(t,.31,.35) + ramp(t,.69,.73);
    const visible = t > 0 && t < 1;
    const clipVisible = visible && !(t >= .49 && t <= .55);
    const pose = poseAt(frames, lift);
    pose.rightArmDepth = pixelContact(pose,'right').y > 533 ? 'behind' : 'front';
    pose.rightGrip = 'capsule';
    pose.rightGripAmount = clipVisible ? ramp(lift,0,.10) : 0;

    function placement(grip, crownNow = crown) {
      const dock = {x:crownNow.x+brim.x, y:crownNow.y+brim.y};
      const register = ramp(lift,.94,1);
      // Swing the brim outside the face before passing above the shell. The
      // last few units descend onto the crown like an actual dressing aid.
      const swing = ramp(lift,.18,.53) * (1-ramp(lift,.66,.98));
      const over = ramp(lift,.46,.78) * (1-ramp(lift,.88,1));
      const dx = mix(-6, dock.x-handleAtCrown.x, extension) + (65+brim.x*.8)*swing;
      const dy = mix(34, dock.y-handleAtCrown.y, extension) - 24*over;
      const tip = {x:mix(grip.x+dx,dock.x,register), y:mix(grip.y+dy,dock.y,register)};
      const hat = headOwned ? {x:crownNow.x, y:crownNow.y, angle:0}
                            : {x:tip.x-brim.x, y:tip.y-brim.y, angle:0};
      return {handle:{x:grip.x,y:grip.y}, tip, closed, visible:clipVisible, hat};
    }
    return {pose, visible, clipVisible, headOwned, lift, extension, closed, placement};
  }
  return {sample, handleAtCrown};
}

function svg(parent,tag,attrs) {
  const node = parent.ownerDocument.createElementNS(NS,tag);
  for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,String(value));
  parent.append(node);
  return node;
}

/** The handle belongs between the real palm and fingers. Coordinates are scene units. */
export function mountDressingClip(parent) {
  const node = svg(parent,'g',{'data-hat-dressing':'clip',display:'none','pointer-events':'none'});
  const shaft = svg(node,'g',{'data-dressing-part':'shaft'});
  const rods = [
    ['#2e3838',9], ['#918573',6.5], ['#d3ceb5',2]
  ].map(([stroke,width]) => svg(shaft,'line',{x1:5,y1:0,x2:28,y2:0,stroke,'stroke-width':width,'stroke-linecap':'round'}));
  const sleeve = svg(shaft,'g',{'data-dressing-part':'sleeve'});
  svg(sleeve,'path',{d:'M0 -5 L18 -5 L23 -3 V3 L17 5 H0Z',fill:'#778781',stroke:'#263b3a','stroke-width':1.7});
  svg(sleeve,'path',{d:'M2 -3 H16 L20 -1',fill:'none',stroke:'#d6ded0','stroke-width':1.5});
  svg(shaft,'path',{d:'M-12 -4 Q-13 -6 -8 -7 L10 -7 L15 -4 V4 L10 7 H-8 Q-13 6 -12 2Z',fill:'#314b4b',stroke:'#1f2e30','stroke-width':2});
  svg(shaft,'path',{d:'M-7 -4 H8 M-5 4 H8',stroke:'#9eada2','stroke-width':1.8});
  svg(shaft,'circle',{cx:8,cy:-2,r:2.2,fill:'#dfbc71'});
  const jaw = svg(node,'g',{'data-dressing-part':'fork'});
  const upper = svg(jaw,'path',{d:'M10 1 Q8 -3 4 -3 L-3 -2 L-3 -.6 L3 -.7 L8 2Z',fill:'#c0cbc1',stroke:'#35433e','stroke-width':1});
  const lower = svg(jaw,'path',{d:'M10 2 L7 4 L-1 2.4 L-3 .6 L3 .7 L8 1Z',fill:'#cbaa6e',stroke:'#564833','stroke-width':1});
  svg(jaw,'circle',{cx:9,cy:1.5,r:3.2,fill:'#b8a782',stroke:'#34413e','stroke-width':1});
  svg(jaw,'circle',{cx:9,cy:1.5,r:1.1,fill:'#445751'});
  function set({handle,tip,closed,visible}) {
    node.setAttribute('display',visible?'inline':'none');
    if (!visible) return;
    const dx=tip.x+9-handle.x, dy=tip.y+1.5-handle.y;
    const length=Math.hypot(dx,dy), angle=Math.atan2(dy,dx)*180/Math.PI;
    shaft.setAttribute('transform','translate('+handle.x+' '+handle.y+') rotate('+angle+')');
    for(const rod of rods)rod.setAttribute('x2',length);
    sleeve.setAttribute('transform','translate('+Math.max(0,(length-22)*.36)+' 0)');
    jaw.setAttribute('transform','translate('+tip.x+' '+tip.y+')');
    upper.setAttribute('transform','rotate('+((1-closed)*24)+' 9 1.5)');
    lower.setAttribute('transform','rotate('+((closed-1)*22)+' 9 1.5)');
    node.setAttribute('data-clamped',closed>.98?'true':'false');
  }
  return {node,set,remove:()=>node.remove()};
}
