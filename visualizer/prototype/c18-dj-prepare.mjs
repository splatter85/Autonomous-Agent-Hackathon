import {DJ_AUDIO, isSupportedTrackDuration, verifyBeatGrid} from './automatic-dj-core.mjs';

const extensions = new Set(['wav','mp3','m4a','aac','ogg','opus','flac']);
export function isSupportedMusicFile(file) {
  return typeof file?.name === 'string' && extensions.has(file.name.split('.').at(-1).toLowerCase());
}
const median = values => [...values].sort((a,b)=>a-b)[Math.floor(values.length / 2)];

// Infer only the pulse, never a metrical downbeat or phrase. A variable or weak pulse uses ordinary fades.
export function measurePulseGrid(buffer) {
  if (buffer.duration < 18) return null;
  const samples = buffer.getChannelData(0);
  const rate = buffer.sampleRate;
  const hop = Math.max(1, Math.round(rate * .01));
  const stop = Math.min(samples.length, Math.floor(rate * 16));
  const energy = [];
  const onsets = [];
  for (let start=0; start+hop<=stop; start+=hop) {
    let sum = 0;
    for (let i=start; i<start+hop; i++) sum += samples[i] * samples[i];
    const rms = Math.sqrt(sum / hop);
    const baseline = ((energy.at(-1) ?? 0)+(energy.at(-2) ?? 0)+(energy.at(-3) ?? 0))/3;
    energy.push(rms);
    const time = start/rate;
    if (rms >= .018 && rms > 2.25 * Math.max(.005, baseline) && time - (onsets.at(-1) ?? -1) > .14) onsets.push(time);
  }
  if (onsets.length < 12) return null;
  const gaps = onsets.slice(1).map((time,i)=>time-onsets[i]);
  const period = median(gaps);
  if (period < 60/180-.01 || period > 60/55+.01 ||
      gaps.filter(gap=>Math.abs(gap-period) <= .022).length < .9*gaps.length) return null;

  const first = onsets[0];
  const points = onsets.map(time => ({time, beat:Math.round((time-first)/period)}));
  const meanBeat = points.reduce((sum,p)=>sum+p.beat,0)/points.length;
  const meanTime = points.reduce((sum,p)=>sum+p.time,0)/points.length;
  const variance = points.reduce((sum,p)=>sum+(p.beat-meanBeat)**2,0);
  const interval = points.reduce((sum,p)=>sum+(p.beat-meanBeat)*(p.time-meanTime),0)/variance;
  const bpm = 60 / interval;
  const origin = Math.max(0, meanTime-interval*meanBeat);
  if (!Number.isFinite(bpm) || bpm < 55 || bpm > 180) return null;
  const fitted = points.filter(p=>Math.abs(origin + p.beat*interval - p.time) <= .018);
  if (fitted.length < .95*points.length) return null;
  const timing = {analysis:'measured-pulse-grid-v1',bpm,downbeat:origin,phraseBeats:1,confidence:fitted.length/points.length};
  const last = buffer.duration - 9*interval - .2;
  for (const time of [origin,buffer.duration/2,last]) {
    const beat = Math.max(0,Math.floor((time-origin)/interval));
    if (!verifyBeatGrid(buffer,origin+beat*interval,timing,8)) return null;
  }
  return timing;
}

async function durationOf(blob) {
  const audio = document.createElement('audio');
  const url = URL.createObjectURL(blob);
  try {
    return await new Promise((resolve,reject) => {
      const timer = setTimeout(() => reject(new Error('Track inspection timed out.')), 8000);
      audio.onloadedmetadata = () => { clearTimeout(timer); resolve(audio.duration); };
      audio.onerror = () => { clearTimeout(timer); reject(new Error('The browser could not read a selected track.')); };
      audio.preload = 'metadata';
      audio.src = url;
    });
  } finally {
    audio.onloadedmetadata = audio.onerror = null;
    audio.removeAttribute('src');
    audio.load();
    URL.revokeObjectURL(url);
  }
}

export async function prepareLocalTrack(file, context) {
  const ext = file.name.split('.').at(-1).toLowerCase();
  if (!isSupportedMusicFile(file) || !file.size || file.size > DJ_AUDIO.maxBytes) {
    throw new Error('Choose a supported audio file of up to 20 MiB.');
  }
  const duration = await durationOf(file);
  if (!isSupportedTrackDuration(duration)) {
    throw new Error('Each selected track must run from 4 seconds to 6 minutes, with up to 0.25 seconds of encoder padding.');
  }
  const bytes = await file.arrayBuffer();
  // A sliced File can still read its original disk path after an IndexedDB
  // commit. Snapshot the bytes before decodeAudioData detaches its input so a
  // saved track remains playable if the owner moves or removes the source file.
  const blob = new Blob([bytes],{type:file.type});
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  const hash = btoa(String.fromCharCode(...digest)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
  const buffer = await context.decodeAudioData(bytes);
  if (!isSupportedTrackDuration(buffer.duration) || buffer.numberOfChannels > DJ_AUDIO.maxChannels ||
      Math.abs(buffer.duration-duration)>1) {
    throw new Error('Choose a mono or stereo track with a readable duration.');
  }
  const id = 'local-' + hash;
  const track = {id,src:'music/'+id+'.'+ext,label:'Selected audio'};
  const timing = measurePulseGrid(buffer);
  if (timing) track.timing = timing;
  return {track,blob};
}
