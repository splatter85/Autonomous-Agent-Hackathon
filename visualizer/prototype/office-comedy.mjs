import {smoothstep} from './motion.js';

export const DUCK_STORY = 'duck-squeak';
export const CART_STORY = 'cart-double-take';
export const CART_STORY_DURATION = 17000;

import {OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
const clamp = value => Math.max(0, Math.min(1, value));
const ease = (time, start, end) => smoothstep(clamp((time-start)/(end-start)));
const hold = (time, start, rise, fall, end) => ease(time,start,rise)*(1-ease(time,fall,end));
const lerp = (start,end,t) => start+(end-start)*t;

export const storyVariant = variant => variant === 1 ? 1 : 0;

const duckStyle = {
  pixel:  {delay:0,   roomGaze:-.78, tilt:-5, turn:3},
  nexus:  {delay:85,  roomGaze:-.57, tilt:-4, turn:-7},
  atlas:  {delay:170, roomGaze:-.88, tilt:0,  turn:0},
  aureus: {delay:200, roomGaze:-.48, tilt:-2, turn:3}
};

export function duckComedyFrame(time, character, variant, base={}) {
  const {delay,roomGaze,tilt,turn}=duckStyle[character];
  const first=4110+280*storyVariant(variant), retry=6360+210*storyVariant(variant);
  const checking=first+660+delay;
  const squeeze=hold(time,first-230,first,first+90,first+250);
  const playful=character==='pixel' ? hold(time,retry-215,retry,retry+85,retry+255) : 0;
  const aborted=character==='aureus' ? .36*hold(time,6180,6360,6400,6550) : 0;
  const inspect=hold(time,3070,3610,7430,8300);
  const listen=hold(time,checking,checking+290,checking+740,checking+1090);
  const reconsider=hold(time,5900,6260,6670,7240);
  // Atlas stays still. Its optic follows a single leftward check, then the duck.
  const gazeX=lerp(.47,roomGaze,listen);
  const gazeY=lerp(.32,-.11,listen);
  const surprised=character==='pixel'&&time>=first+55&&time<first+530;
  const pleased=character==='pixel'&&time>=retry+110&&time<retry+720;
  const pose=inspect>0 ? {
    gazeX:lerp(base.gazeX||0,gazeX,inspect),
    gazeY:lerp(base.gazeY||0,gazeY,inspect),
    tilt:(base.tilt||0)+tilt*listen+(character==='nexus'?4.5*reconsider:0),
    ...(surprised||pleased?{expression:surprised?'surprised':'delighted'}:{})
  } : {};
  const beat=time<3520||time>=7610 ? null :
    time<first-230 ? 'prepare' :
    time<first+250 ? 'squeeze' :
    time<checking ? 'listen' :
    time<5900 ? 'check-room' :
    time<7240 ? 'reconsider' : 'compose';
  return {
    beat,pose,wrist:turn*reconsider,pressure:Math.max(squeeze,playful*.82,aborted),
    cue:time>=first&&time<first+130 ? 1 : character==='pixel'&&time>=retry&&time<retry+130 ? 2 : 0,
    payoff:listen>.75
  };
}

function cartTravel(time, start, end) {
  const t=clamp((time-start)/(end-start));
  return t*t*(3-2*t);
}

const cartRoute=[
  {stop:515, creepAt:.47, far:547, farAt:.54, reverseAt:.575, seatedAt:.65, departAt:.71},
  {stop:546, creepAt:.505, far:546, farAt:.505, reverseAt:.505, seatedAt:.58, departAt:.71}
];
const cartStyle = {
  pixel:  {delay:0,    gaze:-.86, tilt:-5.6},
  nexus:  {delay:.012, gaze:-.75, tilt:-4.5},
  atlas:  {delay:.023, gaze:-.96, tilt:0},
  aureus: {delay:.031, gaze:-.60, tilt:-2.4}
};

export function cartComedyFrame(progress, variant, character, base={}) {
  const t=clamp(progress),repeat=storyVariant(variant)===1;
  const {stop,creepAt,far,farAt,reverseAt,seatedAt,departAt}=cartRoute[Number(repeat)];
  const x=t<.36 ? lerp(-70,stop,cartTravel(t,0,.36)) :
    t<creepAt ? stop :
    t<farAt ? lerp(stop,far,cartTravel(t,creepAt,farAt)) :
    t<reverseAt ? far :
    t<seatedAt ? lerp(far,515,cartTravel(t,reverseAt,seatedAt)) :
    lerp(515,1610,cartTravel(t,departAt,1));
  const phase=t<.36?'entry':t<creepAt?'stop':t<farAt?'creep':
    t<reverseAt?'hesitate':t<seatedAt?'reverse':t<departAt?'settle':'exit';
  const {delay,gaze,tilt}=cartStyle[character]??cartStyle.pixel;
  const glance=hold(t,.366+delay,.403+delay,.427+delay,repeat?.49:.507);
  const doubleTake=hold(t,reverseAt+delay,reverseAt+delay+.026,seatedAt+.024,.735+delay);
  const attention=Math.max(glance*(repeat?.9:.76),doubleTake);
  const pose=attention>0 ? {
    gazeX:lerp(base.gazeX||0,gaze,attention),
    gazeY:lerp(base.gazeY||0,.12,attention),
    tilt:(base.tilt||0)+tilt*attention,
    ...(character==='pixel'&&doubleTake>.65?{expression:'surprised'}:{})
  } : {};
  return {
    x,y:OFFICE_AISLE_FLOOR_Y,phase,variant:Number(repeat),facing:1,width:1,
    wheel:(x+70)/10*180/Math.PI,
    visible:(x>=470&&x<=550)||(x>=1320&&x<=1500),
    complete:t>=.98,payoff:t>=seatedAt&&t<departAt,pose
  };
}
