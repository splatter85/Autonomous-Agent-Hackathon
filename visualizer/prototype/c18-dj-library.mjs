import {DJ_AUDIO, DJ_GROUPS, validateDjConfig} from './automatic-dj-core.mjs';
import {MUSIC_FOLDERS, MUSIC_FOLDER_LIMIT, MUSIC_TAGS} from './music-tags.mjs';

const dbName = 'workshop-music-v1:' + new URL('.', import.meta.url).pathname;
const storeName = 'library';
const manifestKey = 'manifest';
export const emptyMusicManifest = () => ({version:1,groups:{calm:[],ramp:[],high:[]},tracks:[]});

function openLibrary(signal) {
  return new Promise((resolve, reject) => {
    signal?.throwIfAborted();
    const request = globalThis.indexedDB.open(dbName, 1);
    let abandoned = false;
    const cancel = () => {
      abandoned = true;
      reject(new Error('Local music storage unavailable'));
    };
    signal?.addEventListener('abort', cancel, {once:true});
    request.onblocked = cancel;
    request.onupgradeneeded = () => request.result.createObjectStore(storeName);
    request.onerror = () => {
      signal?.removeEventListener('abort', cancel);
      reject(request.error);
    };
    request.onsuccess = () => {
      signal?.removeEventListener('abort', cancel);
      if (abandoned) request.result.close();
      else resolve(request.result);
    };
  });
}

async function readLocal(key, signal) {
  const db = await openLibrary(signal);
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(storeName);
      const cancel = () => tx.abort();
      signal?.throwIfAborted();
      signal?.addEventListener('abort', cancel, {once:true});
      const request = tx.objectStore(storeName).get(key);
      tx.oncomplete = () => {
        signal?.removeEventListener('abort', cancel);
        resolve(request.result ?? null);
      };
      tx.onabort = () => {
        signal?.removeEventListener('abort', cancel);
        reject(tx.error ?? new Error('Music lookup interrupted'));
      };
    });
  } finally { db.close(); }
}

export async function readLocalDjManifest(signal) {
  if (!globalThis.indexedDB) return null;
  return readLocal(manifestKey, signal);
}

export async function readLocalDjBytes(track, signal) {
  signal.throwIfAborted();
  const blob = await readLocal(track.id, signal);
  signal.throwIfAborted();
  if (!(blob instanceof Blob) || !blob.size || blob.size > DJ_AUDIO.maxBytes) {
    throw new Error('Selected local music is unavailable');
  }
  const bytes = await blob.arrayBuffer();
  signal.throwIfAborted();
  return new Uint8Array(bytes);
}

// Merge only the selected groups against the manifest inside the write transaction.
// Failed validation, storage quota or an interrupted write rolls back the old groups and blobs together.
export async function saveLocalDjGroups(changes,{countryDuring, tagDuring={}}={}) {
  for (const [group, entries] of Object.entries(changes)) {
    if (!Object.hasOwn(MUSIC_FOLDERS,group) || !Array.isArray(entries) || entries.length > MUSIC_FOLDER_LIMIT ||
        entries.some(({blob}) => !(blob instanceof Blob) || !blob.size || blob.size > DJ_AUDIO.maxBytes)) {
      throw new Error('Invalid local music selection');
    }
  }
  const db = await openLibrary();
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(storeName, 'readwrite');
      const store = tx.objectStore(storeName);
      const read = store.get(manifestKey);
      let result;
      let failure;
      tx.oncomplete = () => resolve(result);
      tx.onabort = () => reject(failure ?? tx.error ?? new Error('Music setup was interrupted'));
      read.onsuccess = () => {
        try {
          const previous = read.result ?? emptyMusicManifest();
          const groups = {...previous.groups};
          const tags = Object.fromEntries(MUSIC_TAGS.map(tag => [tag, {
            tracks:previous[tag]?.tracks ?? [],
            during:tagDuring[tag] ?? (tag==='country' ? countryDuring : undefined) ?? previous[tag]?.during ?? [...DJ_GROUPS]
          }]));
          const tracks = new Map(previous.tracks.map(track => [track.id,track]));
          for (const [group, entries] of Object.entries(changes)) {
            const ids=entries.map(({track})=>track.id);
            if (MUSIC_TAGS.includes(group)) tags[group].tracks=ids;
            else groups[group]=ids;
            for (const {track} of entries) tracks.set(track.id, track);
          }
          const retained = new Set([...Object.values(groups).flat(), ...MUSIC_TAGS.flatMap(tag => tags[tag].tracks)]);
          result = {version:1,groups,...tags,tracks:[...tracks.values()].filter(track=>retained.has(track.id))};
          validateDjConfig(result);
          for (const track of previous.tracks) if (!retained.has(track.id)) store.delete(track.id);
          const replacements = new Map();
          for (const entries of Object.values(changes)) {
            for (const {track,blob} of entries) replacements.set(track.id, blob);
          }
          for (const [id,blob] of replacements) store.put(blob, id);
          // An explicitly empty local setup takes precedence over any static music manifest.
          store.put(result, manifestKey);
        } catch (error) {
          failure = error;
          tx.abort();
        }
      };
    });
  } finally { db.close(); }
}
