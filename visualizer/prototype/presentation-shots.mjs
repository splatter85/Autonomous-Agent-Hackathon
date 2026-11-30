import {ROOM_EVENTS} from './atmosphere.mjs';

// Fixed frames in the registered 1536 × 865 plate. The camera never follows
// a joint, pen nib, or bird across the room.
function frame(x, y, width) {
  return Object.freeze({x, y, width, height:width * 865 / 1536});
}

const castFrames = {
  pixel:  {work:frame(220, 139, 1024), character:frame(248, 145, 1000)},
  nexus:  {work:frame(190,  71, 1088), character:frame(226,  76, 1064)},
  atlas:  {work:frame(202, 208, 1008), character:frame(244, 218,  992)},
  aureus: {work:frame(215, 113, 1024), character:frame(238, 117, 1016)}
};

// The opening and surrounding architecture stay together. The bright-room
// aperture already meets the top of the registered plate.
const windowFrames = {
  bright:frame(147, 0, 1242), study:frame(141, 0, 1254),
  observatory:frame(143, 0, 1250), conservatory:frame(145, 0, 1246)
};

const receivingFrame = frame(0, 70, 1210);
const duckBeats = ['prepare', 'squeeze', 'listen', 'check-room', 'reconsider', 'compose'];
const hasOccurrence = task => typeof task?.id === 'string' && task.id.trim().length > 0;

function characterMoment(desk) {
  if (!hasOccurrence(desk) || desk.interrupted || !desk.visible) return false;
  if (desk.kind === 'wrist-check') {
    return desk.owner === 'robot' && (desk.stage === 'raise' || desk.stage === 'check');
  }
  if (desk.owner !== 'hand' || desk.depth !== 'front') return false;
  // The front-facing lift already puts the prop in frame before inspection.
  if (desk.kind === 'desk-keepsake') return desk.stage === 'present' || desk.stage === 'inspect';
  return desk.kind === 'duck-squeak' && (desk.stage === 'present' || duckBeats.includes(desk.stage));
}

/** Select from the action owners' actual presentation samples. An occupied
 * work, desk or receiving item masks the window even between eligible beats. */
export function selectPresentationShot({character, room, work, desk, receiving, windowEvent} = {}) {
  if (!Object.hasOwn(castFrames, character) || !Object.hasOwn(windowFrames, room)) return null;
  const frames = castFrames[character];
  if (work) {
    if (!hasOccurrence(work) || work.kind !== 'pen-work') return null;
    return {id:`work/${work.kind}/${work.id}`, kind:work.kind, priority:3, rect:frames.work};
  }
  if (desk) {
    if (!characterMoment(desk)) return null;
    return {id:`desk/${desk.kind}/${desk.id}`, kind:desk.kind, priority:2, rect:frames.character};
  }
  if (receiving) {
    const {id, route, progress, visible, allowCamera} = receiving;
    if (!hasOccurrence(receiving) || !['desk-drop', 'email'].includes(route) ||
        visible !== true || allowCamera !== true || !Number.isFinite(progress) ||
        progress < .12 || progress > .90) return null;
    return {id:`receiving/${route}/${id}`, kind:'receiving', priority:1.5, rect:receivingFrame};
  }
  if (!windowEvent) return null;
  const {id, serial, progress} = windowEvent;
  if (!Number.isSafeInteger(serial) || serial < 1 || !Number.isFinite(progress) ||
      progress < .12 || progress > .75 || !ROOM_EVENTS[room].some(event => event.id === id)) return null;
  return {id:`window/${room}/${id}/${serial}`, kind:'window-event', priority:1, rect:windowFrames[room]};
}
