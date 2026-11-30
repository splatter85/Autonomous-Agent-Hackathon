import {weatherChoices} from './atmosphere.mjs';

export const DEFAULT_LIBRARY_VIEW = 'play';

export const QUICK_SCENES = Object.freeze({
  'work.dispatch':'A full job, from intake to the outgoing tube.',
  'receiving.email':'Watch the tube delivery and the front tray.',
  'receiving.bolt-normal':'See a courier hand the sheet to the machine.',
  'work.review':'Watch a flagged sheet go to the review pile.',
  'office.passer-walking':'Meet a colleague passing through the office.',
  'dance.side-pocket':'Rehearse a dance against a synthetic beat.',
});

const DECORATIVE = new Set(['life','wardrobe','desk','idle','outdoor','camera','dance']);
const TOOL = new Set(['environment','pose','audio']);

export function classifyStudioEntry(entry, {supported=null, scene={}}={}) {
  if (!entry?.action) return {view:'reference', reason:'This happens inside another scene or depends on a live source. It has no independent playback.'};
  if (supported && !supported.has(entry.id)) return {view:'reference',reason:'Unavailable in the connected Studio session.'};
  const args=entry.args??{}, action=entry.action;
  let reason='';
  if (scene.reducedMotion && (DECORATIVE.has(action) || action==='awareness'&&args.kind!=='pen-adjust' ||
      action==='environment'&&['time','weather'].includes(args.setting))) {
    reason='Turn off Reduced motion in Scene settings.';
  } else if (scene.character==='aureus' && (action==='idle'&&args.kind==='chin' ||
      action==='life'&&['arrival','blocked'].includes(args.kind) || action==='pose'&&args.kind==='expression')) {
    reason='Choose Pixel, Sonny, or Atlas in Scene settings.';
  } else if (scene.character==='atlas' && action==='pose'&&args.kind==='tilt') {
    reason='Atlas does not tilt. Choose another character or use an Atlas gaze control.';
  } else if (action==='environment'&&args.setting==='weather'&&scene.room&&
      !weatherChoices(scene.room).includes(args.value)) {
    reason='Choose a compatible room in Scene settings. The conditions below list the rooms.';
  }
  if(reason)return {view:'conditions',reason};
  if(entry.id==='receiving.unknown')return {view:'tools',verb:'Run check',note:'Status check only; no tube, courier, or sheet movement is expected.'};
  if(TOOL.has(action)){
    if(action==='audio')return {view:'tools',verb:scene.sound?'Audition':'Enable sound & audition',
      note:'Plays a short effect, not a background track.'};
    if(action==='pose'&&args.kind==='blink')return {view:'tools',verb:'Preview',note:'A short blink, not a work cycle.'};
    if(action==='environment'&&['time','weather'].includes(args.setting))
      return {view:'tools',verb:'Apply',note:'Changes the preview lighting or weather.'};
    return {view:'tools',verb:'Apply',note:'Changes the preview appearance or pose; it does not run a work cycle.'};
  }
  return {view:'play',verb:'Play'};
}

export function studioEntryContext(entry, scene) {
  // Audition is an explicit sound action: don't make the owner discover a
  // hidden prerequisite. It does not start the separate Music playback.
  return entry?.action==='audio'&&!scene.sound?{...scene,sound:true}:scene;
}

const celebrationIds = new Set([
  'office.thumbs','office.hat','office.popper','office.blower','office.fireworks',
  'office.desk-pop','office.birthday','office.country-hat',
]);
const intakeIds = new Set([
  'receiving.email','receiving.unknown','receiving.admission','work.review',
  'work.overlap','work.indicators','audio.intake','audio.scanner','audio.printer',
  'audio.feed-retro','audio.feed-industrial','audio.feed-smart',
]);
const dispatchIds = new Set([
  'work.dispatch','work.extended','work.split','work.travel',
  'audio.outlet','audio.valve-hiss','audio.latch-click','audio.roll',
]);

export const LAUNCH_FAMILIES = Object.freeze({
  work:'Work', intake:'Intake', dispatch:'Dispatch', idle:'Idle', couriers:'Couriers',
  background:'Background', celebrations:'Celebrations', music:'Music',
});

// Quick shelves are intentional cross-sections of the original catalog, not a
// different action registry. Scene conditions and references still come from
// the original entry classifier. The original categories remain available.
export function matchesLaunchFamily(family, entry) {
  switch (family) {
    case 'work': return entry.module === 'work';
    case 'intake': return intakeIds.has(entry.id);
    case 'dispatch': return dispatchIds.has(entry.id);
    case 'idle': return entry.module === 'worker';
    case 'couriers': return entry.module === 'receiving' && (entry.args?.route === 'desk-drop' || entry.id === 'receiving.acknowledgment') ||
      entry.module === 'audio' && entry.id.startsWith('audio.courier-');
    case 'background': return entry.module === 'office' && (!celebrationIds.has(entry.id) || entry.id === 'office.birthday') ||
      ['outdoors','environment'].includes(entry.module);
    case 'celebrations': return celebrationIds.has(entry.id);
    case 'music': return ['dance','audio'].includes(entry.module) || entry.id === 'office.country-hat';
    default: return !family;
  }
}
