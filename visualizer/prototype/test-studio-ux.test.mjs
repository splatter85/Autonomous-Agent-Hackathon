import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';
import {ROOM_CHOICES} from './environment.js';
import {classifyStudioEntry, DEFAULT_LIBRARY_VIEW, QUICK_SCENES, studioEntryContext} from './test-studio-ux.mjs';

const entries = new Map(STUDIO_EVENTS.map(entry => [entry.id,entry]));
const classify=(id,scene={},supported=null)=>classifyStudioEntry(entries.get(id),{scene,supported});

test('Studio opens to real animations; its quick starts are playable and uniquely named',()=>{
 const html=readFileSync(new URL('./test-studio.html',import.meta.url),'utf8');
 const main=readFileSync(new URL('./index.html',import.meta.url),'utf8');
 const icon=main.match(/<link rel="icon" href="\/favicon\.ico" type="image\/x-icon">/)[0];
 assert.ok(html.includes(icon));
 assert.doesNotMatch(html,/<header class="masthead">/);
 assert.match(html,/<h1 id="preview-heading" tabindex="-1">Agent's Desk - Studio<\/h1>/);
 assert.match(html,/<title>Agent's Desk - Studio<\/title>/);
 assert.equal(DEFAULT_LIBRARY_VIEW,'play');
 assert.match(html,/<option value="play" selected>Playable animations<\/option>/);
 assert.match(html,/<details class="context-card" id="scene-settings">/);
 assert.match(html,/<section id="studio-music"[^>]+ hidden>/);
 const playable=STUDIO_EVENTS.filter(e=>classifyStudioEntry(e).view==='play');
 assert.ok(playable.length>0&&playable.every(e=>e.action&&!['environment','pose','audio'].includes(e.action)));
 for(const id of Object.keys(QUICK_SCENES)) assert.equal(classify(id).verb,'Play');
});

test('non-dispatching references and context mismatches never advertise any run action',()=>{
 for(const entry of STUDIO_EVENTS.filter(e=>!e.action)){
  const info=classifyStudioEntry(entry);
  assert.equal(info.view,'reference');assert.equal(info.verb,undefined);
 }
 const unsupported=classify('work.dispatch',{},new Set());
 assert.equal(unsupported.view,'reference');assert.equal(unsupported.verb,undefined);
 for(const [id,scene,reason] of [
  ['dance.side-pocket',{reducedMotion:true},'Reduced motion'],
  ['worker.idle-chin',{character:'aureus'},'Choose Pixel'],
  ['pose.tilt',{character:'atlas'},'Atlas does not tilt'],
  ['environment.weather-snow',{room:'observatory'},'compatible room']
 ]){
  assert.ok(entries.has(id),id);
  const info=classify(id,scene);
  assert.equal(info.view,'conditions',id);assert.equal(info.verb,undefined);assert.ok(info.reason.includes(reason),id);
 }
 assert.equal(classify('receiving.email',{reducedMotion:true}).view,'play');
 assert.equal(classify('work.dispatch',{reducedMotion:true}).view,'play');
});

test('poses, weather, effects and neutral receipt checks are explicit tools',()=>{
 assert.equal(classify('pose.preset-rest').verb,'Apply');
 assert.equal(classify('environment.time-day').verb,'Apply');
 assert.equal(classify('receiving.unknown').verb,'Run check');
 assert.match(classify('receiving.unknown').note,/no tube, courier, or sheet movement/);
 const soundOff={sound:false,reducedMotion:false};
 assert.equal(classify('audio.intake',soundOff).verb,'Enable sound & audition');
 assert.equal(classify('audio.intake',{sound:true}).verb,'Audition');
 assert.deepEqual(studioEntryContext(entries.get('audio.intake'),soundOff),{...soundOff,sound:true});
 assert.strictEqual(studioEntryContext(entries.get('work.dispatch'),soundOff),soundOff);
 assert.equal(soundOff.sound,false);
});

test('every catalog dispatcher remains reachable in at least one compatible view',()=>{
 const contexts=ROOM_CHOICES.flatMap(room=>['pixel','nexus','atlas','aureus'].map(character=>({
  character,room:room.id,reducedMotion:false,sound:false
 })));
 for(const entry of STUDIO_EVENTS.filter(e=>e.action)){
  assert.ok(contexts.some(scene=>['play','tools'].includes(classifyStudioEntry(entry,{scene}).view)),entry.id);
 }
});
