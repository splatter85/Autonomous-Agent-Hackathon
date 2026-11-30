// Animation lab scrubber. Decides how much of a sample's own clock each tween
// may consume, so the lab can pause, step, rewind and scrub one sample cycle.
// It only meters time; all motion still comes from the canonical tweens.
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
export const STEP_FRAME_MS=1000/30;

// Ordinary demo tweens count visible frame time, not a sleeping browser's
// elapsed clock. Treat the first frame after a long stall as a fresh anchor.
export function demoTweenFrameDelta(time, previous){
  if(!Number.isFinite(time)||!Number.isFinite(previous))return 0;
  const elapsed=time-previous;
  return elapsed>250?0:Math.max(0,elapsed);
}

export function createTimeline({restart,onChange=()=>{}}={}) {
  let active=false,now=0,target=0,length=0,playing=false,measuring=false,seeking=false;
  const notify=()=>onChange(snapshot());
  function snapshot() {
    return {active,now,target,length,playing,measuring,seeking,atEnd:length>0&&now>=length-1};
  }
  function begin() {
    active=true;now=0;target=Infinity;length=0;playing=false;measuring=true;seeking=true;
    restart();notify();
  }
  function end() {
    active=false;now=0;target=0;playing=false;measuring=false;seeking=false;notify();
  }
  // Called by a tween for the time it still needs. Null means the timeline is off.
  function take(need) {
    if(!active)return null;
    const give=Math.max(0,Math.min(need,target-now));
    now+=give;
    if(!measuring&&target-now<=.5&&seeking){seeking=false;notify();}
    return give;
  }
  // The sample reached its last step.
  function finished() {
    if(!active)return;
    if(measuring){
      length=now;measuring=false;seeking=true;target=0;now=0;playing=false;
      restart();
    }else{length=Math.max(length,now);playing=false;target=now;}
    notify();
  }
  function seek(time) {
    if(!active||measuring)return;
    const next=clamp(time,0,length);
    playing=false;
    if(next<now-.5){now=0;target=next;seeking=true;restart();}
    else{target=next;seeking=next-now>.5;}
    notify();
  }
  function step(delta) {seek((playing?target:now)+delta);}
  function play() {
    if(!active||measuring)return;
    if(now>=length-1){seek(0);}
    playing=true;target=Math.max(target,now);notify();
  }
  function pause() {playing=false;target=now;seeking=false;notify();}
  // Real elapsed time, from the page's frame loop, moves the target while playing.
  function tick(dt) {
    if(!active||!playing||measuring)return;
    target=Math.min(length,target+dt);
    if(target>=length)playing=false;
    notify();
  }
  return Object.freeze({begin,end,take,finished,seek,step,play,pause,tick,snapshot,
    get active(){return active;}});
}

export function formatTime(ms) {
  const s=Math.max(0,ms)/1000;
  return s.toFixed(2)+' s';
}
