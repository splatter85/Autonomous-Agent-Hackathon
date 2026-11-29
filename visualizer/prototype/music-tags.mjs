// The three workload folders control energy. Country membership is an independent
// content-ID list that can also annotate tracks explicitly placed in those folders.
export const DJ_GROUPS = Object.freeze(['calm','ramp','high']);
export const MUSIC_FOLDERS = Object.freeze({
  calm:'Idle', ramp:'Work ramping up', high:'Working hard', country:'Country'
});
export const MUSIC_FOLDER_LIMIT = 20;
export const ORDINARY_TRACKS_PER_INTERLUDE = 2;

export function readCountrySelection(value, knownIds) {
  if (value === undefined) return {tracks:[],during:[...DJ_GROUPS]};
  if (!value || !Array.isArray(value.tracks) || value.tracks.length > MUSIC_FOLDER_LIMIT ||
      new Set(value.tracks).size !== value.tracks.length || value.tracks.some(id=>!knownIds.has(id)) ||
      !Array.isArray(value.during) || new Set(value.during).size !== value.during.length ||
      value.during.some(group=>!DJ_GROUPS.includes(group))) {
    throw new Error('Invalid Country folder');
  }
  return {tracks:[...value.tracks],during:[...value.during]};
}
