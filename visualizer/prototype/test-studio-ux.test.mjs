import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';
import {ROOM_CHOICES, DESK_CHOICES, TUBE_CHOICES} from './environment.js';
import {MACHINE_CHOICES, PIPE_CHOICES, RECEIVING_STYLE_PRESETS} from './receiving-equipment.mjs';
import {describeSceneChoice} from './scene-menu.mjs';
import {classifyStudioEntry, DEFAULT_LIBRARY_VIEW, LAUNCH_FAMILIES, matchesLaunchFamily, QUICK_SCENES, studioEntryContext} from './test-studio-ux.mjs';

const entries = new Map(STUDIO_EVENTS.map(entry => [entry.id,entry]));
const classify=(id,scene={},supported=null)=>classifyStudioEntry(entries.get(id),{scene,supported});

test('Studio uses the exact title and its complete library keeps playable quick starts',()=>{
 const html=readFileSync(new URL('./test-studio.html',import.meta.url),'utf8');
 const main=readFileSync(new URL('./index.html',import.meta.url),'utf8');
 const icon=main.match(/<link rel="icon" href="\/favicon\.ico" type="image\/x-icon">/)[0];
 assert.ok(html.includes(icon));
 assert.doesNotMatch(html,/<header class="masthead">/);
 assert.match(html,/<h1 id="preview-heading" tabindex="-1">Agent Desk - Studio<\/h1>/);
 assert.match(html,/<title>Agent Desk - Studio<\/title>/);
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

test('Launch Grid maps to real catalog actions while preserving the complete library',()=>{
 const html=readFileSync(new URL('./test-studio.html',import.meta.url),'utf8');
 const tiles=[...html.matchAll(/class="launch-tile" data-launch-family="([^"]+)"/g)].map(match=>match[1]);
 assert.deepEqual(tiles,Object.keys(LAUNCH_FAMILIES));
 assert.match(html,/class="launch-tile" data-launch-pane="capture" aria-controls="launch-capture-panel"/);
 assert.equal((html.match(/id="search"/g)||[]).length,1);
 const examples={
  work:'work.local', intake:'receiving.email', dispatch:'work.dispatch',
  idle:'worker.idle-pen', couriers:'receiving.bolt-normal',
  background:'office.passer-walking', celebrations:'office.hat', music:'dance.side-pocket',
 };
 for (const [family,id] of Object.entries(examples)) {
  assert.ok(matchesLaunchFamily(family,entries.get(id)),id);
  assert.equal(classify(id).view,'play');
 }
 assert.equal(matchesLaunchFamily('couriers',entries.get('receiving.email')),false);
 assert.equal(matchesLaunchFamily('dispatch',entries.get('work.local')),false);
 assert.equal(matchesLaunchFamily('dispatch',entries.get('work.review')),false);
 assert.equal(matchesLaunchFamily('intake',entries.get('receiving.admission')),true);
 assert.equal(classify('receiving.admission').view,'reference');
 assert.equal(STUDIO_EVENTS.every(entry=>matchesLaunchFamily('',entry)),true);
 assert.equal(STUDIO_EVENTS.some(entry=>matchesLaunchFamily('typo',entry)),false);
});

test('Scene choices preview actual allowlisted room, material and equipment art',()=>{
 const assets = new Set(readFileSync(new URL('../release-files.txt',import.meta.url),'utf8').trim().split(/\r?\n/));
 const eyes = Object.entries({
  room:ROOM_CHOICES, desk:DESK_CHOICES, tube:TUBE_CHOICES, machine:MACHINE_CHOICES,
  inbound:PIPE_CHOICES, outlet:PIPE_CHOICES, preset:RECEIVING_STYLE_PRESETS,
  character:['pixel','nexus','atlas','aureus'].map(id=>({id}))
 });
 for (const [kind,choices] of eyes) {
  for (const {id} of choices) {
   const preview = describeSceneChoice(kind,id);
   assert.ok(preview,kind+'.'+id);
   const paths=preview.photo?[preview.photo]:preview.layers.map(layer=>layer.path);
   for(const path of paths){
    assert.ok(assets.has('assets/'+path),path+' is missing from the Viewer allowlist');
    assert.ok(readFileSync(new URL('../assets/'+path,import.meta.url)).length>30,path);
   }
  }
  assert.strictEqual(describeSceneChoice(kind,'unknown'),null);
 }
 assert.equal(describeSceneChoice('preset','custom'),null,'Custom is state, not an extra preset');
});

test('Studio keeps Back before its shelf title and Cinema beside preview status',()=>{
 const html=readFileSync(new URL('./test-studio.html',import.meta.url),'utf8');
 const controller=readFileSync(new URL('./test-studio.mjs',import.meta.url),'utf8');
 assert.match(html,/<div class="launch-heading">\s*<button type="button" id="launch-back" hidden>[\s\S]*?<\/button>\s*<h2 id="catalog-heading"/);
 assert.match(html,/<div class="preview-actions">\s*<button type="button" id="studio-cinema"[^>]*>Cinema mode<\/button>\s*<span id="transport-state"/);
 assert.doesNotMatch(controller,/requestFullscreen|exitFullscreen/);
});
