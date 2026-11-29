// Presentation-clock samples. The viewer owns the hand, paper and occurrence.
export const PAPER_RUSTLE_PROGRESS = .18;
export const MAINTENANCE_DURATION_MS = 3200;
export const MAINTENANCE_CUE_PROGRESS = .51;

function smooth(t) {
  const x = Math.max(0, Math.min(1, t));
  return x * x * (3 - 2 * x);
}

const inspections = [
  {variant:'tilt', shoulder:0, elbow:0, wrist:10, rotation:10, bend:-.12},
  {variant:'closer', shoulder:5, elbow:-13, wrist:4, rotation:-4, bend:.16},
  {variant:'flatten', shoulder:0, elbow:0, wrist:-6, rotation:-6, bend:-.53}
];

const casts = {
  pixel:  {offset:0, paperScale:1,   shoulder:-11, elbow:65, wrist:12, turn:16, curl:.62},
  nexus:  {offset:1, paperScale:.9,  shoulder:-6,  elbow:63, wrist:15, turn:11, curl:.48},
  atlas:  {offset:2, paperScale:.77, shoulder:-14, elbow:53, wrist:11, turn:12, curl:.48},
  aureus: {offset:0, paperScale:.65, shoulder:-8,  elbow:33, wrist:6,  turn:6,  curl:0}
};

/** Overlay the pose captured at the reading grip. The bend hinges about the
 * existing sheet pinch. Its world position always follows the visible hand. */
export function samplePaperInspection({character, sequence=0, progress, basePose={}, side='left'}) {
  const cast = casts[character] ?? casts.pixel;
  const index = Number.isSafeInteger(sequence) && sequence >= 0 ? sequence % 3 : 0;
  const beat = inspections[(index + cast.offset) % inspections.length];
  const t = Number.isFinite(progress) ? progress : 0;
  const weight = smooth(t / .4) * smooth((1 - t) / .4) * cast.paperScale;
  const direction=side==='right'?-1:1;
  return {
    variant:beat.variant,
    pose:{
      [side+'Shoulder']:(basePose[side+'Shoulder'] ?? 0) + direction * beat.shoulder * weight,
      [side+'Elbow']:(basePose[side+'Elbow'] ?? 0) + direction * beat.elbow * weight,
      [side+'Wrist']:(basePose[side+'Wrist'] ?? 0) + direction * beat.wrist * weight
    },
    rotation:-12 + beat.rotation * weight,
    bend:.7 + beat.bend * weight
  };
}

/** Raise the free hand in front of the shoulder, turn the wrist and inspect
 * the knuckles, then lower. No target on the face or implement is needed. */
export function sampleMaintenance({character, progress, basePose={}}) {
  if (!Number.isFinite(progress) || progress <= 0 || progress >= 1) {
    return {stage:'rest', pose:{}};
  }
  const cast = casts[character] ?? casts.pixel;
  const lift = smooth(progress / .32) * smooth((1 - progress) / .30);
  // Flex the knuckles and roll the wrist once while the forearm is steady.
  const check = smooth((progress - .32) / .19) * smooth((.7 - progress) / .15);
  const pose = {
    rightShoulder:(basePose.rightShoulder ?? 0) + cast.shoulder * lift,
    rightElbow:(basePose.rightElbow ?? 0) + cast.elbow * lift,
    rightWrist:(basePose.rightWrist ?? 0) + cast.wrist * lift + cast.turn * check
  };
  if (check > 0 && cast.curl) {
    pose.rightGrip = 'sheet';
    pose.rightGripAmount = cast.curl * check;
  }
  // Atlas keeps its housing and optic fixed. Gold gives the hand a small
  // glance and uses its normally open hand throughout the wrist check.
  if (character !== 'atlas') {
    pose.gazeX = (basePose.gazeX ?? 0) + (character === 'aureus' ? .09 : .30) * lift;
    pose.gazeY = (basePose.gazeY ?? 0) + (character === 'aureus' ? .12 : .38) * lift;
  }
  const stage = progress < .32 ? 'raise' : progress < .7 ? 'check' : 'lower';
  return {stage, pose};
}
