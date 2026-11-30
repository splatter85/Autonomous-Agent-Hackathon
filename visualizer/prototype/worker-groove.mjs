// Package I: additive upper-body articulation with fixed wrist/hand targets.
// This module owns no timers, source facts, work poses, or prop transforms.
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const articulation={pixel:{lift:6,sway:3.2},nexus:{lift:4.5,sway:2.1},atlas:{lift:4.5,sway:2.6},aureus:{lift:1.75,sway:.55}};

export function sampleSeatedGroove(playback,{enabled=false,working=false,character='pixel',strength=1,cue=null}={}) {
  if(!enabled||!playback?.playing||!Number.isFinite(playback.beat)||!Number.isFinite(playback.confidence)||playback.confidence<.72)
    return {leftShoulderLift:0,rightShoulderLift:0,headBob:0,torsoSway:0};
  const amount=clamp(Number.isFinite(strength)?strength:0,0,1);
  const {lift,sway}=articulation[character]??articulation.pixel;
  const bodyWeight=(working?.29:1)*amount;
  const amplitude=lift*bodyWeight;
  const wave=Math.cos(Math.PI*playback.beat);
  let left=Math.max(0,wave)**2,right=Math.max(0,-wave)**2;
  // A finite score may ask for a held answering shoulder on a shared count.
  // Blend only the existing amplitude: hands, props and work poses remain owned
  // by their original rig, and writing keeps the same reduced motion budget.
  const answer=cue&&['left','right'].includes(cue.side)&&Number.isFinite(cue.amount)
    ?clamp(cue.amount,0,1):0;
  if(answer){
    left=left*(1-answer)+(cue.side==='left'?answer:0);
    right=right*(1-answer)+(cue.side==='right'?answer:0);
  }
  // Aureus spends longer near center and makes a smaller, stiff movement on each count.
  const swayWave=character==='aureus'?wave*Math.abs(wave):wave;
  const roll=swayWave*(1-answer)+(cue?.side==='left'?answer:-answer);
  return {leftShoulderLift:amplitude*left,rightShoulderLift:amplitude*right,
    headBob:(left+right)*(working?.07:.18)*amount*(character==='aureus'?.4:1),
    torsoSway:sway*roll*bodyWeight,
    // Nexus starts with nearly straight arms. A lowered active rest provides
    // real bend reserve; each shoulder lifts from it without extending a link.
    ...(character==='nexus'?{shoulderRestDrop:amplitude}:{})};
}

// Intersect the two existing link circles and retain the original elbow branch.
// If the shoulder would exceed reach, reduce its decorative displacement.
// The work wrist target and both measured link lengths are never changed.
export function liftShoulderKeepingWrist(shoulder,elbow,wrist,requestedLift=0,requestedShiftX=0) {
  const lift=clamp(Number.isFinite(requestedLift)?requestedLift:0,-12,12);
  const shift=clamp(Number.isFinite(requestedShiftX)?requestedShiftX:0,-12,12);
  if(!lift&&!shift)return {shoulder:{...shoulder},elbow:{...elbow},lift:0};
  const upper=distance(shoulder,elbow),lower=distance(elbow,wrist);
  if(!(upper>0&&lower>0))return {shoulder:{...shoulder},elbow:{...elbow},lift:0};
  const reachable=fraction=>{
    const d=Math.hypot(wrist.x-shoulder.x-shift*fraction,wrist.y-shoulder.y+lift*fraction);
    return d>1e-7&&d<=upper+lower-1e-7&&d>=Math.abs(upper-lower)+1e-7;
  };
  let fraction=1;
  if(!reachable(fraction)){
    let lo=0,hi=1;
    for(let i=0;i<28;i++){const mid=(lo+hi)/2;if(reachable(mid))lo=mid;else hi=mid;}
    fraction=lo;
  }
  if(Math.hypot(lift,shift)*fraction<1e-5)return {shoulder:{...shoulder},elbow:{...elbow},lift:0};
  const raised={x:shoulder.x+shift*fraction,y:shoulder.y-lift*fraction};
  const dx=wrist.x-raised.x,dy=wrist.y-raised.y,d=Math.hypot(dx,dy);
  const along=(upper*upper-lower*lower+d*d)/(2*d),across=Math.sqrt(Math.max(0,upper*upper-along*along));
  const center={x:raised.x+along*dx/d,y:raised.y+along*dy/d};
  const a={x:center.x-across*dy/d,y:center.y+across*dx/d};
  const b={x:center.x+across*dy/d,y:center.y-across*dx/d};
  return {shoulder:raised,elbow:distance(a,elbow)<=distance(b,elbow)?a:b,lift:lift*fraction};
}

export function linkRotation(fromA,fromB,toA,toB) {
  return (Math.atan2(toB.y-toA.y,toB.x-toA.x)-Math.atan2(fromB.y-fromA.y,fromB.x-fromA.x))*180/Math.PI;
}
