// Measure the generated signals on the frozen production source. No output device is used.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { SOUND_CUES, SOUND_GAINS, synthesizeCue } from '../sound.js';

const root = fileURLToPath(new URL('../', import.meta.url));
const output = process.argv[2];
assert.ok(output, 'Supply a new output directory');
mkdirSync(output, {recursive: true});
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const head = execFileSync('git', ['rev-parse', 'HEAD'], {cwd:root, encoding:'utf8'}).trim();
const required = ['intake','outlet','impact','scanner','printer','paper','roll','nib','pen','servo','thought','hum','affirmation','surprise','pen-tap','wake-soft','wake-alarm','wake-bird','hat','fireworks','desk-pop','popper','blower','director','continuity'];
assert.deepEqual([...SOUND_CUES].sort(),required.sort());
const records = [];
for (const name of SOUND_CUES) {
  for (let variant = 0; variant < 4; variant++) {
    const {samples,sampleRate} = synthesizeCue(name,{variant});
    let peak=0, squares=0;
    for (const x of samples) {
      assert.ok(Number.isFinite(x));
      peak=Math.max(peak,Math.abs(x));
      squares+=x*x;
    }
    const rms=Math.sqrt(squares/samples.length);
    assert.ok(peak < 1 && rms > .0001);
    records.push({name,variant,sampleRate,frames:samples.length,peak,rms,sha256:sha256(new Uint8Array(samples.buffer,samples.byteOffset,samples.byteLength))});
  }
}
const roleDeltaDb=records.filter(r=>r.name==='continuity').map((r,i)=>20*Math.log10(r.rms/records.filter(row=>row.name==='director')[i].rms));
assert.ok(roleDeltaDb.every(db=>db < -8));
const manifest=JSON.parse(readFileSync(path.join(root,'automatic-dj.config.json'),'utf8'));
assert.ok(manifest.tracks.length===0 && Object.values(manifest.groups).every(group=>!group.length));
const files=['sound.js','automatic-dj.config.json','qa/c20-audio-signals.mjs'];
const hashes=Object.fromEntries(files.map(file=>[file,sha256(readFileSync(path.join(root,file)))]));
const receipt={head,harness:'qa/c20-audio-signals.mjs',node:process.version,utc:new Date().toISOString(),hashes,roleDeltaDb,defaults:SOUND_GAINS,shippedTrackCount:manifest.tracks.length,records,measurement:'Native 24 kHz synthetic single-cue PCM before destination buses, default role balance uses the same bus.'};
writeFileSync(path.join(output,'signals.json'),JSON.stringify(receipt,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({head,trials:records.length,cues:SOUND_CUES.length,roleDeltaDb}));
