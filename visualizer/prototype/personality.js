/**
 * A clock-free cosmetic sample for an explicitly idle, unoccupied robot.
 * The caller owns eligibility, the elapsed time since idle began, and the base
 * pose to restore when this returns null. No samples need to be replayed.
 */
const profiles = {
  pixel:  {cycle:112, relax:19, doze:74, asleep:8,  blink:4.9, glance:9.5, gaze:.67, tilt:2.1, recline:7},
  nexus:  {cycle:130, relax:26, doze:88, asleep:9,  blink:6.1, glance:12, gaze:.52, tilt:1.5, recline:9},
  atlas:  {cycle:108, relax:23, doze:67, asleep:15, blink:8.3, glance:6.8, gaze:1},
  aureus: {cycle:146, relax:22, doze:99, asleep:7,  blink:9.7, glance:14.7, tilt:1.1, recline:11}
};

function ease(value) {
  const x = Math.max(0, Math.min(1, value));
  return x*x*(3-2*x);
}

// Ease into a pose, hold it, then return smoothly to the base posture.
function envelope(time, start, rise, hold, fall) {
  return Math.min(ease((time-start)/rise), 1-ease((time-start-rise-hold)/fall));
}

export function idlePose({character, elapsedSeconds, eligible, reducedMotion, plantedHead=false} = {}) {
  if (eligible !== true || reducedMotion !== false || !Number.isFinite(elapsedSeconds) ||
      elapsedSeconds < 0 || !Object.hasOwn(profiles, character)) return null;
  const p = profiles[character];
  const pass = Math.floor(elapsedSeconds/p.cycle);
  const t = elapsedSeconds%p.cycle;
  // Give a newly eligible rig time to settle, and finish a cycle on its base.
  if (t < 2 || t >= p.cycle-2) return null;

  const close = p.doze+3;
  const open = close+p.asleep;
  const waking = t >= open && t < open+2.4;
  const fallingAsleep = t >= p.doze && t < close;
  const asleep = t >= close && t < open;
  const drowsy = envelope(t,p.doze,3,p.asleep,2.4);
  const relax = envelope(t,p.relax,2.2,4.4,2.6);
  const awake = 1-drowsy;
  const still = envelope(t,2,2,p.cycle-10,2);
  const glanceNumber = Math.floor(t/p.glance);
  const direction = (pass+glanceNumber)%2 === 0 ? -1 : 1;
  const glance = direction*envelope(t%p.glance,3,1.0,1.0,1.3)*awake*still;
  const blinkPhase = (t+p.blink*.32)%p.blink;
  const blink = asleep || (still === 1 && !fallingAsleep && !waking && blinkPhase < .15);
  const label = waking ? 'Waking' : asleep || fallingAsleep ? 'Dozing' :
    relax > 0 ? 'Relaxing' : 'Patient sitting';

  if (character === 'atlas') {
    // The shell stays planted. The optic travels within the machined opening.
    const local=t%p.glance,scan=envelope(local,1.3,.75,1.7,.85)*awake*still;
    const targetY=[-.78,-.26,.48,-.72][(pass+glanceNumber)%4];
    return {label, pose:{gazeX:direction*scan, gazeY:(targetY*scan+.21*relax)*awake+.72*drowsy, blink}};
  }

  const posture = Math.max(relax,.78*drowsy);
  const pose = {
    blink, recline:p.recline*posture,
    lean:(character === 'aureus' ? -1.6 : 1.4)*posture,
    tilt:p.tilt*(glance*.55+(pass%2 ? -1 : 1)*.16*relax)+1.8*drowsy
  };
  if (character !== 'aureus') {
    pose.gazeX = p.gaze*glance;
    pose.gazeY = .1*relax+.46*drowsy;
    pose.expression = asleep || fallingAsleep ? 'sleepy' : waking ? 'wake' : 'neutral';
  }
  if (character === 'pixel' && !plantedHead) {
    // Two brief, softened saccades between the larger authored glances.
    // Their direction varies with the existing deterministic glance cycle.
    const local=t%p.glance, active=awake*still;
    const first=envelope(local,.55,.12,.40,.25)*active;
    const second=envelope(local,1.55,.12,.42,.25)*active;
    const vertical=[-.18,.14,.19,-.13][(pass+glanceNumber)%4];
    pose.gazeX+=direction*(.22*first-.16*second);
    pose.gazeY+=vertical*first-vertical*.7*second;
    pose.tilt+=direction*(.65*first-.45*second);
    // At the end of some eye shifts the head follows a few scene pixels.
    const nod=envelope(local,1.7,.17,.37,.30)*active;
    if(nod&&glanceNumber%3!==0)pose.idleHeadY=-vertical*20*nod;
  }
  return {label,pose};
}
