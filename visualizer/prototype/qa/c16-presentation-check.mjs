// Controlled foreground, pause and visibility checks on the production app.
import assert from 'node:assert/strict';
import {synthesizeCue} from '../sound.js';
import {bootTestApplication, renderedTransform} from './application-test-fixture.mjs';

const sources = [];
const parameter = () => ({
  value: 1,
  setValueAtTime(value) { this.value = value; },
  linearRampToValueAtTime(value) { this.value = value; },
  setTargetAtTime(value) { this.value = value; },
  cancelScheduledValues() {}
});
const node = () => ({connect() {}, disconnect() {}});
class FixtureAudioContext {
  state = 'running';
  destination = node();
  get currentTime() { return now() / 1000; }
  createWaveShaper() { return node(); }
  createGain() { return {...node(), gain: parameter()}; }
  createStereoPanner() { return {...node(), pan: parameter()}; }
  createDynamicsCompressor() {
    return {...node(), ...Object.fromEntries(['threshold','knee','ratio','attack','release'].map(key => [key, parameter()]))};
  }
  createBuffer(_channels, frames, sampleRate) { return {duration: frames/sampleRate, copyToChannel() {}}; }
  createBufferSource() {
    const source = {...node(),
      start(time) { this.naturalEnd = time + this.buffer.duration; },
      stop(time) { this.stopTime = time; }
    };
    sources.push(source);
    return source;
  }
}

const {app,scene,props,controls,control,click,tick: advance,now} = await bootTestApplication({clock:true,AudioContext:FixtureAudioContext});
assert.equal(await app.sound.setEnabled(true), true);
const frame60 = 1000/60;
async function tick(frameMs = frame60) {
  await advance(frameMs);
  for (const source of sources) {
    if (now()/1000 >= Math.min(source.stopTime ?? Infinity, source.naturalEnd ?? Infinity)) source.onended?.();
  }
}
async function waitFor(condition, frameMs = frame60) {
  for (let i = 0; i < 3000; i++) {
    const result = condition();
    if (result) return result;
    await tick(frameMs);
  }
  assert.fail('Timed out during '+app.getMotion().phase);
}

function start(outcome, reduced = false) {
  click('reset-preview');
  control('idle-motion').checked = false;
  control('working-personality').checked = true;
  control('reduced-motion').checked = reduced;
  control('outcome').value = outcome;
  click('play-cycle');
  return app.sound.snapshot().epoch;
}
function cue(epoch, name) {
  return app.sound.trace().find(row => row.epoch === epoch && row.name === name);
}
function event(epoch, type) {
  return app.trace().find(row => row.epoch === epoch && row.kind === 'event' && row.event.type === type);
}
function visualProperties(name) { return app.getMotion().props[name]; }

function visibility(hidden) {
  document.hidden = hidden;
  document.dispatchEvent(new Event('visibilitychange'));
}

async function transport(frameMs, interrupt) {
  const epoch = start('dispatch');
  const pairs = [['intake','incoming','intake'], ['outlet','capsule','delivery']];
  for (const [name, prop, terminal] of pairs) {
    const row = await waitFor(() => cue(epoch, name), frameMs);
    assert.equal(row.disposition, 'played', name+' did not schedule');
    const {samples,sampleRate} = synthesizeCue(name);
    let pausedFor = 0;
    if (interrupt) {
      await tick(frameMs);
      const before = visualProperties(prop);
      assert.ok(before.visible);
      const stopAt = now();
      const selectedSource = sources.findLast(item => item.naturalEnd === row.audioTime + samples.length/sampleRate);
      assert.ok(selectedSource, 'Could not match the '+name+' audio source');
      if (name === 'intake') click('pause-cycle');
      else visibility(true);
      assert.ok(selectedSource.stopTime <= stopAt/1000 + .014, 'Transport audio stayed active during interruption');
      await tick(900);
      await tick(300);
      assert.deepEqual(visualProperties(prop), before, name+' moved while frozen');
      assert.equal(event(epoch, terminal), undefined);
      if (name === 'intake') click('pause-cycle');
      else visibility(false);
      await tick(frameMs);
      assert.deepEqual(visualProperties(prop),before,name+' credited the interruption on resume');
      pausedFor = now() - stopAt;
    }
    const observed = await waitFor(() => event(epoch, terminal), frameMs);
    const travel = observed.visualMs - row.scheduledMs - pausedFor;
    const audioMs = samples.length*1000/sampleRate;
    assert.ok(travel >= audioMs - .01 && travel - audioMs <= frameMs + .03,
      name+' visual '+travel.toFixed(2)+' ms versus '+audioMs+' ms PCM at '+frameMs.toFixed(2)+' ms/frame');
    assert.equal(app.sound.trace().filter(item => item.epoch === epoch && item.name === name).length,1);
    console.log(name, frameMs.toFixed(2)+' ms/frame', travel.toFixed(2)+' ms active visual', audioMs+' ms PCM',
      interrupt?'paused/hidden correctly':'foreground');
  }
  assert.deepEqual([app.getState().received.length, app.getState().dispatched.length, app.getState().delivered.length],[1,1,1]);
}
await transport(frame60, false);
await transport(100, false);
await transport(100, true);

const ink = props.get('active-paper').querySelector('[data-paper-shape="flat"]').children.at(-1);
const strokeIds = Array.from({length:12},(_,i)=>'nib-0-'+Math.floor(i/4)+'-'+i%4);
async function inkRun(mode) {
  const epoch = start('local', mode === 'reduced');
  let path = '', lastPoint, toggled = false;
  const lengths = new Map(), endpoints = new Map();
  let frames = 0;
  while (app.getMotion().busy && frames++ < 3000) {
    await tick();
    const next = ink.getAttribute('d') || '';
    if (path === next) continue;
    const id = ink.getAttribute('data-stroke-id');
    for (const [_, command, x, y] of next.slice(path.length).matchAll(/([ML])([-\d.]+) ([-\d.]+)/g)) {
      const point = [Number(x),Number(y)];
      if (command === 'L') {
        assert.ok(id && lastPoint);
        lengths.set(id, (lengths.get(id) ?? 0) + Math.hypot(point[0]-lastPoint[0],point[1]-lastPoint[1]));
        endpoints.set(id, point);
      }
      lastPoint = point;
    }
    path = next;
    if (mode === 'hot' && !toggled && id === 'nib-0-0-1' && lengths.get(id) > 1 && lengths.get(id) < 5) {
      toggled = true;
      control('reduced-motion').checked = true;
      control('reduced-motion').dispatchEvent(new Event('change'));
    }
  }
  assert.ok(frames < 3000, 'Writing sample did not settle');
  assert.deepEqual([...lengths.keys()],strokeIds);
  for (const id of strokeIds) assert.ok(lengths.get(id)>5,id+' did not paint its visible line');
  if (mode === 'hot') assert.ok(toggled,'Did not exercise mid-stroke preference change');
  if (mode === 'reduced') assert.ok(!app.sound.trace().some(row => row.epoch === epoch && row.name === 'nib' &&
    row.disposition === 'played'));
  console.log(mode, '12 ink strokes', 'minimum '+Math.min(...lengths.values()).toFixed(2)+' px');
  return {lengths,endpoints};
}
const normalInk = await inkRun('normal');
for (const mode of ['reduced','hot']) {
  const variant = await inkRun(mode);
  for (const id of strokeIds) {
    const normal = normalInk.lengths.get(id), settled = variant.lengths.get(id);
    assert.ok(Math.abs(normal - settled) < 1, id+' changed path length from '+normal+' to '+settled+' px');
    const [x,y] = variant.endpoints.get(id), [baseX,baseY] = normalInk.endpoints.get(id);
    // The renderer coalesces adjacent points less than .4 px apart.
    const endpointDrift = Math.hypot(x-baseX,y-baseY);
    assert.ok(endpointDrift <= .42, id+' moved the final ink endpoint '+endpointDrift+' px');
  }
}

function transformOf(element) {
  const matrix = renderedTransform(element);
  return [matrix.a,matrix.b,matrix.c,matrix.d,matrix.e,matrix.f];
}
const pen = props.get('pen');
for (const pauseFirst of [false,true]) {
  start('local');
  await waitFor(() => Math.abs(app.getSensory().cosmeticPenAngle) > 5);
  const before = transformOf(pen);
  assert.equal(pen.parentNode.dataset.gripLayer, 'right');
  if (pauseFirst) {
    click('pause-cycle');
    await tick(250);
    assert.deepEqual(transformOf(pen),before);
  }
  click('stop-cycle');
  assert.deepEqual(transformOf(pen),before,'Stop changed the composed pen transform');
  for (let i=0;i<5;i++) await tick();
  assert.deepEqual(transformOf(pen),before,'Stopped pen moved on later callbacks');
  const wrist = controls.find(el=>el.dataset.pose==='rightWrist');
  wrist.value = String(Number(wrist.value)+11);
  wrist.dispatchEvent(new Event('input'));
  assert.notDeepEqual(transformOf(pen),before,'Pen no longer followed the manual wrist');
  assert.equal(pen.parentNode.dataset.gripLayer,'right');
  click('play-cycle');
  assert.ok(!app.getMotion().held.pen,'New sample retained old pen ownership');
  await waitFor(() => app.getState().history.some(row=>row.type==='intake' && row.item===app.getState().activeItem));
  click('stop-cycle');
  console.log(pauseFirst?'Pause then Stop':'Stop', 'composed pen remained frozen until manual wrist');
}

const director = scene.find(el => el.textContent === 'DIRECTOR').parentNode;
const receipt = control('role-receipt');
for (const frameMs of [frame60,1000/120]) {
  start('review',true);
  let seenActive = 0, frames = 0;
  while (app.getMotion().busy && frames++ < 3000) {
    await tick(frameMs);
    const active = app.getState().director;
    assert.equal(director.getAttribute('display') === 'inline',active);
    if (active) seenActive += frameMs;
  }
  assert.ok(frames<3000,'Review sample did not settle');
  assert.ok(seenActive >= 900, 'Director light had less than 900 ms of actual visibility');
  assert.equal(app.getState().reviews.length,1);
  assert.equal(receipt.hidden,false);
  assert.match(receipt.textContent,/Director activity ended/);
  assert.equal(app.getState().director,false);
  console.log('Director at '+Math.round(1000/frameMs)+' Hz','active for '+seenActive.toFixed(2)+' ms, then persistent receipt');
}

const scope = {source:'authored-c16-check',run:'run',worker:'worker',queue:'review'};
const observations = document.querySelector('#observation-json');
const valid = {version:1,scope,packets:[{kind:'snapshot',seq:10,facts:{
  received:Array.from({length:101},(_,i)=>'job-'+i),completed:[],reviews:['slip']
}}]};
observations.value = JSON.stringify(valid);
click('load-observations');
const accepted = app.getObservation();
assert.equal(accepted.reviewCount,1);
assert.equal(control('work-list').children.length,50);
click('work-next');
assert.equal(control('work-list').children.length,50);
click('work-next');
assert.equal(control('work-list').children.length,2);
assert.match(control('work-page').textContent,/3 \/ 3 · 102 entries/);

observations.value = JSON.stringify({...valid,packets:[...valid.packets,
  {kind:'event',seq:11,type:'role',role:'director',active:true},
  {kind:'event',seq:10,type:'review.closed',review:'slip'}
]});
click('load-observations');
assert.match(control('source-status').textContent,/contradicts/);
assert.deepEqual(app.getObservation(),accepted);
assert.equal(control('work-list').children.length,2,'Rejected input moved the displayed work page');
observations.value = ' '.repeat(2_000_001);
click('load-observations');
assert.match(control('source-status').textContent,/2 MB/);
assert.deepEqual(app.getObservation(),accepted);

const file = control('observation-file');
let read = false;
file.files = [{size:2_000_001, async text() { read = true; return ''; }}];
file.dispatchEvent(new Event('change'));
assert.equal(read,false,'Oversized file was read');
assert.match(control('source-status').textContent,/2 MB/);
assert.deepEqual(app.getObservation(),accepted);
console.log('Paste/file limits, unchanged last accepted cut, and 50-row work pages passed.');

app.dispose?.();
