// Content tags annotate the same stored audio across workload and entertainment folders.
export const DJ_GROUPS = Object.freeze(['calm','ramp','high']);
export const PERFORMANCE_GENRES = Object.freeze(['boy-band','k-pop']);
export const MUSIC_TAGS = Object.freeze(['country', ...PERFORMANCE_GENRES]);
export const MUSIC_FOLDERS = Object.freeze({
  calm:'Idle', ramp:'Work ramping up', high:'Working hard', country:'Country',
  'boy-band':'Boy Band', 'k-pop':'K-Pop'
});
export const MUSIC_FOLDER_LIMIT = 20;
export const MUSIC_LIBRARY_LIMIT = 50;
export const ORDINARY_TRACKS_PER_INTERLUDE = 2;

export function readTagSelection(value, knownIds, tag) {
  if (value === undefined) return {tracks:[],during:[...DJ_GROUPS]};
  if (!value || !Array.isArray(value.tracks) || value.tracks.length > MUSIC_FOLDER_LIMIT ||
      new Set(value.tracks).size !== value.tracks.length || value.tracks.some(id=>!knownIds.has(id)) ||
      !Array.isArray(value.during) || new Set(value.during).size !== value.during.length ||
      value.during.some(group=>!DJ_GROUPS.includes(group))) {
    throw new Error('Invalid '+MUSIC_FOLDERS[tag]+' folder');
  }
  return {tracks:[...value.tracks],during:[...value.during]};
}

export function readCountrySelection(value, knownIds) {
  return readTagSelection(value, knownIds, 'country');
}
