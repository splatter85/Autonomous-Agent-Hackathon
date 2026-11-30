import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import { setTimeout as wait } from 'node:timers/promises';
import { createAutomaticDj, scheduleHandoff } from './automatic-dj.mjs';
import { createWorkloadEnergy, validateDjConfig, chooseTrack, planHandoff, DJ_AUDIO, DJ_LEVEL,
  measuredTrackGain } from './automatic-dj-core.mjs';

const scope = 'source/run/worker/queue';
const observation = (sequence, pending, state = 'active', overrides = {}) => ({
  version: 1, scope, sequence, pending, state, mode: 'demo', ttlMs: 60000, ...overrides
});
const timing = (bpm, overrides = {}) => ({
  analysis: 'measured-constant-grid-v1', confidence: .96, bpm, downbeat: 0, phraseBeats: 8, ...overrides
});
const item = (id, bpm) => ({ id, src: 'music/' + id + '.wav', label: id, timing: timing(bpm) });
const configured = () => ({
  version: 1, tracks: [item('calm-a', 120), item('ramp-a', 123), item('high-a', 124)],
  groups: { calm: ['calm-a'], ramp: ['ramp-a'], high: ['high-a'] }
});
const fixture = (bpm, periodic = true, duration = 40) => {
  const sampleRate = 6000;
  const samples = Float32Array.from({ length: sampleRate * duration }, (_, i) => {
    const time = i / sampleRate;
    const beatPhase = time % (60 / bpm);
    const pulse = periodic && beatPhase < .07 ? .35 * Math.exp(-beatPhase * 40) : .006;
    return pulse * Math.sin(2 * Math.PI * 94 * time);
  });
  return { sampleRate, duration, numberOfChannels: 1, getChannelData: () => samples };
};
const dbAmplitude = db => 10 ** (db / 20);
const stockId = bytes => 'local-' + createHash('sha256').update(bytes).digest('base64url');
const measuredStock = (bytes, loudness) => ({...item(stockId(bytes), bytes[0]),
  src:'music/' + stockId(bytes) + '.mp3', loudness});

test('pressure requires persistence, freshness and bounded dwell', () => {
  const energy = createWorkloadEnergy();
  const update = time => energy.update(time).target;
  assert.equal(energy.observe(observation(1, 0, 'idle'), 0), true);
  assert.equal(update(0), 'calm');
  energy.observe(observation(2, 0), 200);
  assert.equal(update(200), 'calm');
  assert.equal(energy.observe(observation(2, 9), 6500), false);
  assert.equal(energy.observe(observation(1, 9), 6501), false);
  assert.equal(update(8199), 'calm');
  assert.equal(update(8200), 'ramp');
  energy.observe(observation(3, 4), 9000);
  update(9000);
  assert.equal(update(38199), 'ramp');
  assert.equal(update(38200), 'high');
  energy.observe(observation(4, 3), 40000);
  assert.equal(update(42000), 'high');
  energy.observe(observation(5, 2), 43000);
  update(43000);
  assert.equal(update(68199), 'high');
  assert.equal(update(68200), 'ramp');
  energy.observe(observation(6, 0, 'idle'), 70000);
  update(70000);
  assert.equal(update(98200), 'calm');
});

test('holes cannot accumulate pressure and scope change rebaselines without replay', () => {
  const energy = createWorkloadEnergy();
  assert.equal(energy.observe(observation(1, 7, 'active', { ttlMs: 6500 }), 0), true);
  energy.update(0);
  assert.equal(energy.update(7999).target, 'calm');
  assert.equal(energy.update(7999).reason, 'stale');
  assert.equal(energy.observe(observation(1, 7), 8000), false);
  energy.observe(observation(2, 7), 9000);
  energy.update(9000);
  assert.equal(energy.update(17000).target, 'ramp');
  energy.observe(observation(3, 7, 'paused'), 21000);
  assert.equal(energy.update(21000).reason, 'paused');
  assert.equal(energy.update(28999).target, 'ramp');
  assert.equal(energy.update(29000).target, 'calm');
  energy.observe(observation(1, 20, 'active', { scope: 'other/run/worker/queue' }), 30000);
  assert.equal(energy.update(30001).target, 'calm');
  assert.equal(energy.observe(observation(2, 10001), 31000), false);
  assert.equal(energy.observe(observation(Number.MAX_SAFE_INTEGER + 1, 1), 31000), false);
  assert.equal(energy.observe(observation(2, 10), 32000), false);
  assert.equal(energy.observe(observation(4, 10), 32000), false);
  assert.equal(energy.observe(observation(4, 10), 32000, { allowScopeReturn: true }), true);
});

test('manifest bounds local sources and accepts low analysis confidence as plain audio', () => {
  const parsed = validateDjConfig(configured());
  assert.equal(parsed.groups.calm[0].timing.bpm, 120);
  for (const src of ['https://example.invalid/a.wav', '../music/a.wav', 'music/../private.wav', 'music/a%2ewav', 'music/a.js']) {
    const config = configured();
    config.tracks[1].src = src;
    assert.throws(() => validateDjConfig(config));
  }
  const duplicate = configured();
  duplicate.tracks[1].id = duplicate.tracks[0].id;
  assert.throws(() => validateDjConfig(duplicate));
  const malformed = configured();
  malformed.tracks[0].label = '<img>';
  assert.throws(() => validateDjConfig(malformed));
  const invalidTiming = configured();
  invalidTiming.tracks[0].timing = timing(120, { confidence: .71 });
  assert.equal(validateDjConfig(invalidTiming).groups.calm[0].timing, null);
});

test('measured loudness targets -18 LUFS with conservative true-peak headroom and never boosts', () => {
  assert.equal(measuredTrackGain({integratedLufs:-15, truePeakDbtp:-5}), dbAmplitude(-3));
  assert.equal(measuredTrackGain({integratedLufs:-27, truePeakDbtp:2}), dbAmplitude(-5));
  assert.equal(measuredTrackGain({integratedLufs:-25, truePeakDbtp:-8}), 1);
  assert.equal(measuredTrackGain({integratedLufs:0, truePeakDbtp:6}), dbAmplitude(-18));
  for (const invalid of [null, undefined, {}, {integratedLufs:-14}, {integratedLufs:'-14', truePeakDbtp:0},
    {integratedLufs:-14, truePeakDbtp:Infinity}, {integratedLufs:-14, truePeakDbtp:30},
    {integratedLufs:-80, truePeakDbtp:0}]) assert.equal(measuredTrackGain(invalid), 1);
});

test('only canonical stock entries can carry bundled measurements through config parsing', () => {
  const raw = configured();
  const stock = measuredStock(Uint8Array.of(120), {integratedLufs:-14, truePeakDbtp:-1, gain:12});
  raw.tracks[0] = stock;
  raw.groups.calm = [stock.id];
  assert.equal(validateDjConfig(raw).groups.calm[0].loudness, null);
  assert.deepEqual(validateDjConfig(raw, {stockLoudness:true}).groups.calm[0].loudness,
    {integratedLufs:-14, truePeakDbtp:-1});
  for (const src of [stock.src.replace('.mp3', '.wav'), 'music/custom/' + stock.id + '.mp3', 'music/faux.mp3']) {
    raw.tracks[0].src = src;
    assert.equal(validateDjConfig(raw, {stockLoudness:true}).groups.calm[0].loudness, null);
  }
});

test('v1 music manifests allow 50 distinct tracks while keeping the 20-file folder cap', () => {
  const library = (...counts) => {
    const groups = {calm: [], ramp: [], high: []};
    const tracks = Object.keys(groups).flatMap((group, index) =>
      Array.from({length: counts[index]}, (_, offset) => {
        const track = item(group + '-' + offset, 120);
        groups[group].push(track.id);
        return track;
      }));
    return {version:1, groups, tracks};
  };
  for (const counts of [[20,11,0], [20,20,10]]) {
    const {groups} = validateDjConfig(library(...counts));
    assert.deepEqual(Object.values(groups).map(group => group.length), counts);
  }
  assert.throws(() => validateDjConfig(library(20,20,11)), /Invalid music configuration/);
  assert.throws(() => validateDjConfig(library(21,10,0)), /Invalid music group/);
});

test('track trims can reach the padded six-minute boundary', () => {
  const withTrim = trim => {
    const config = configured();
    config.tracks[0].trim = trim;
    return validateDjConfig(config).groups.calm[0];
  };
  const track = withTrim({in:350.25,out:360.25});
  assert.equal(track.in, 350.25);
  assert.equal(track.out, 360.25);
  assert.throws(() => withTrim({in:350.251,out:360.25}), /Invalid music trim/);
  assert.throws(() => withTrim({in:350,out:360.251}), /Invalid music trim/);
  assert.throws(() => withTrim({in:350,out:353.999}), /Invalid music trim/);
});

test('selection avoids immediate repeat and unqualified musical metadata cannot force an effect', () => {
  const parsed = validateDjConfig(configured());
  const track = parsed.groups.calm[0];
  const next = parsed.groups.ramp[0];
  assert.equal(chooseTrack([track, next], { current: track, recent: [], failed: new Set(), random: () => 0 }), next);
  assert.equal(chooseTrack([track, next], { current: track, recent: [], failed: new Set([next.id]), random: () => 0 }), track);
  const from = { track, group: 'high', startAt: 0, endAt: 40, rateSettledAt: 0,
    positionAt: x => x, buffer: fixture(120) };
  const to = { track: next, group: 'ramp', in: 0, out: 40, buffer: fixture(123) };
  const aligned = planHandoff(from, to, 12.11, true);
  assert.equal(aligned.technique, 'beat-eq');
  assert.equal(aligned.at, 16);
  assert.equal(aligned.offset, 0);
  assert.equal(aligned.duration, 4);
  assert.equal(aligned.rate, 120 / 123);
  assert.equal(planHandoff({ ...from, track: { ...track, timing: { ...track.timing, echoExit: true } } },
    to, 12.11, true).technique, 'beat-eq-echo');
  assert.equal(planHandoff(from, { ...to, buffer: fixture(123, false) }, 12.11, true).technique, 'fade');
  assert.equal(planHandoff(from, { ...to, track: { ...next, timing: { ...next.timing, bpm: 133 } } }, 12.11, true)
    .technique, 'fade');
});

class AudioParameter {
  value = 0;
  events = [];
  setValueAtTime(value, at) { this.events.push({ method: 'set', value, at }); }
  linearRampToValueAtTime(value, at) { this.events.push({ method: 'ramp', value, at }); }
  exponentialRampToValueAtTime(value, at) { this.events.push({ method: 'exp', value, at }); }
  cancelScheduledValues(at) { this.events = this.events.filter(event => event.at < at); }
  cancelAndHoldAtTime(at) { this.events.push({ method: 'hold', at }); }
}
class AudioNode {
  gain = new AudioParameter();
  frequency = new AudioParameter();
  Q = new AudioParameter();
  delayTime = new AudioParameter();
  playbackRate = new AudioParameter();
  threshold = new AudioParameter();
  knee = new AudioParameter();
  ratio = new AudioParameter();
  attack = new AudioParameter();
  release = new AudioParameter();
  connections = new Set();
  connect(node) { this.connections.add(node); return node; }
  disconnect(node) {
    if (node) this.connections.delete(node);
    else { this.connections.clear(); this.disconnected = true; }
  }
  start(at, offset) { this.startedAt = at; this.offset = offset; }
  stop(at) { this.stops ??= []; this.stops.push(at); }
}
class AudioContext extends EventTarget {
  state = 'suspended';
  sampleRate = 44100;
  currentTime = 0;
  resumeAttempts = 0;
  destination = new AudioNode();
  gains = [];
  sources = [];
  filters = [];
  delays = [];
  constructor(allowed = false) { super(); this.allowed = allowed; }
  createGain() { const node = new AudioNode(); this.gains.push(node); return node; }
  createDynamicsCompressor() { return new AudioNode(); }
  createBiquadFilter() { const node = new AudioNode(); this.filters.push(node); return node; }
  createDelay() { const node = new AudioNode(); this.delays.push(node); return node; }
  createBufferSource() { const node = new AudioNode(); this.sources.push(node); return node; }
  decodeAudioData(bytes) { return Promise.resolve(fixture(new Uint8Array(bytes)[0])); }
  resume() {
    this.resumeAttempts++;
    if (!this.allowed) return Promise.reject(new Error('blocked'));
    this.setState('running');
    return Promise.resolve();
  }
  close() { this.setState('closed'); return Promise.resolve(); }
  setState(state) {
    this.state = state;
    this.dispatchEvent(new Event('statechange'));
  }
}
test('late handoffs leave the outgoing natural fade and trim stop intact', () => {
  const context = new AudioContext(true);
  const source = context.createBufferSource();
  const gain = new AudioParameter();
  const endAt = 4;
  source.stop(endAt);
  gain.setValueAtTime(1, 3.78);
  gain.linearRampToValueAtTime(0, endAt);
  const originalEnvelope = [...gain.events];
  const outgoing = { source, gain, nodes: [source], track: { id: 'trimmed' }, startAt: 0, endAt };
  const incoming = { buffer: fixture(122), track: { id: 'next' }, in: 0, out: 4, group: 'ramp' };
  for (const [now, startAt] of [[3.72, 4], [3.965, 4.055]]) {
    const plan = planHandoff(outgoing, incoming, now, true);
    assert.equal(plan.technique, 'sequential');
    assert.equal(plan.at, startAt);
    const handoff = scheduleHandoff(context, { input: context.destination }, outgoing, incoming, plan);
    assert.equal(handoff.to.source.startedAt, startAt);
    assert.deepEqual(source.stops, [endAt]);
    assert.deepEqual(gain.events, originalEnvelope);
  }
});

test('deck level applies to both dry and echo paths before complementary overlap envelopes', () => {
  const context = new AudioContext(true);
  const bus = {input:context.destination};
  const a = {buffer:fixture(120), track:{id:'a'}, in:0, out:40, group:'high',
    trackGain:measuredTrackGain({integratedLufs:-18,truePeakDbtp:0})};
  const b = {buffer:fixture(120), track:{id:'b'}, in:0, out:40, group:'ramp',
    trackGain:measuredTrackGain({integratedLufs:-18,truePeakDbtp:3})};
  const outgoing = scheduleHandoff(context, bus, null, a, {technique:'sequential',at:1}).to;
  const incoming = scheduleHandoff(context, bus, outgoing, b,
    {technique:'beat-eq-echo',at:5,duration:4,offset:0,rate:1,beatSeconds:.5});
  assert.deepEqual([...outgoing.source.connections], [outgoing.level], 'raw audio must not bypass the level stage');
  assert.deepEqual([...incoming.to.source.connections], [incoming.to.level]);
  assert.equal(outgoing.level.gain.value, a.trackGain);
  assert.equal(incoming.to.level.gain.value, b.trackGain);
  const delay = context.delays[0];
  assert.ok(outgoing.level.connections.has(delay), 'echo sees the same attenuated signal as dry overlap');
  const wet = [...delay.connections].find(node => node.connections.has(bus.input));
  const feedback = [...delay.connections].find(node => node.connections.has(delay));
  const wetMax = Math.max(...wet.gain.events.map(event => event.value));
  const peakBound = dbAmplitude(DJ_LEVEL.peakCeilingDbtp) *
    (1 + wetMax / (1 - feedback.gain.value)) * DJ_AUDIO.headroom;
  assert.ok(peakBound < 1, 'dry + worst constructive nominal echo keep pre-guard mix below full scale');
  for (const at of [5, 9]) {
    const ending = outgoing.gain.events.find(event => event.at === at);
    const beginning = incoming.to.gain.events.find(event => event.at === at);
    assert.equal(ending.value + beginning.value, 1);
  }
  assert.equal(incoming.cancelBefore(4.99), true);
  assert.equal(outgoing.level.connections.has(delay), false, 'cancel detaches only the echo branch');
  assert.equal(outgoing.level.connections.size, 1, 'dry routing stays intact');
});

function singleLock() {
  let queued = [];
  let active = false;
  function execute() {
    if (active || !queued.length) return;
    const { signal, callback, resolve } = queued.shift();
    if (signal.aborted) {
      resolve();
      execute();
      return;
    }
    active = true;
    Promise.resolve(callback({ name: 'owner' })).finally(() => {
      active = false;
      resolve();
      execute();
    });
  }
  return { request(_name, { signal }, callback) {
    return new Promise(resolve => { queued.push({ signal, callback, resolve }); execute(); });
  } };
}

function fetchFixture(config, missing = new Set()) {
  const frequencies = Object.fromEntries(config.tracks.map(entry => [entry.src, entry.timing.bpm]));
  return async url => {
    const filename = url.pathname.split('/').slice(-2).join('/');
    if (url.pathname.endsWith('.json')) return new Response(JSON.stringify(config));
    if (missing.has(filename)) return new Response('', { status: 404 });
    return new Response(Uint8Array.of(frequencies[filename]));
  };
}

async function until(check) {
  for (let i = 0; i < 100; i++) {
    if (check()) return;
    await wait(5);
  }
  assert.fail('State did not settle');
}

test('level is measurement-bound to exact stock bytes, excludes other catalogs and survives repeat', async () => {
  const bytes = Uint8Array.of(120);
  const raw = configured();
  const stock = measuredStock(bytes, {integratedLufs:-14,truePeakDbtp:-1});
  raw.tracks[0] = stock;
  raw.groups.calm = [stock.id];
  for (const mode of ['stock', 'altered', 'shared', 'local']) {
    const context = new AudioContext(true);
    const dj = createAutomaticDj({
      contextFactory: () => context, locks: singleLock(), storage: {getItem:()=>'.35'},
      inspectDuration: async () => 40, tickInterval:5,
      readLocalManifest: async () => mode === 'local' ? raw : null,
      readLocalBytes: async () => bytes,
      fetchFile: async url => url.pathname.endsWith('.json')
        ? new Response(JSON.stringify(raw), {headers:mode === 'shared' ? {'X-Workshop-Music-Library':'shared-v1'} : {}})
        : new Response(mode === 'altered' ? Uint8Array.of(122) : bytes)
    });
    try {
      dj.start();
      await until(() => context.sources.length === 1);
      const expected = mode === 'stock' ? dbAmplitude(-4) : 1;
      const levelOf = source => [...source.connections][0].gain.value;
      assert.equal(levelOf(context.sources[0]), expected, mode);
      context.currentTime = 35;
      await until(() => context.sources.length === 2);
      assert.equal(levelOf(context.sources[1]), expected, `${mode} buffered repeat`);
    } finally {
      dj.dispose();
    }
  }
});

test('a shared soundtrack takes precedence without reading or replacing saved browser music', async () => {
  for (const shared of [true, false]) {
    const context = new AudioContext();
    context.allowed = true;
    const config = configured();
    const local = configured();
    local.tracks[0] = item('local-calm', 110);
    local.groups.calm = ['local-calm'];
    const served = fetchFixture(config);
    let localReads = 0;
    let localAudioReads = 0;
    const dj = createAutomaticDj({
      contextFactory: () => context, locks: singleLock(), storage: {getItem: () => '.35'},
      inspectDuration: async () => 40, tickInterval: 5,
      readLocalManifest: async () => { localReads++; return local; },
      readLocalBytes: async () => { localAudioReads++; return Uint8Array.of(110); },
      fetchFile: async url => {
        const response = await served(url);
        if (shared && url.pathname.endsWith('.json')) {
          response.headers.set('X-Workshop-Music-Library', 'shared-v1');
        }
        return response;
      }
    });
    try {
      dj.start();
      await until(() => dj.getState().trackId === (shared ? 'calm-a' : 'local-calm'));
      assert.equal(localReads, shared ? 0 : 1);
      assert.equal(localAudioReads, shared ? 0 : 1);
    } finally {
      dj.dispose();
    }
  }
});

test('audio owner resumes only when allowed, schedules EQ/tempo on audio time and honors zero during overlap', async () => {
  const context = new AudioContext();
  const reports = [];
  const values = new Map([['operator-workshop.music-volume.v1', '.34']]);
  const storage = { getItem: key => values.get(key), setItem: (key, value) => values.set(key, value) };
  let now = 0;
  const config=configured();
  config.country={tracks:['ramp-a'],during:['calm']};
  const dj = createAutomaticDj({ now: () => now, storage, locks: singleLock(), contextFactory: () => context,
    onStatus: state => reports.push(state),
    fetchFile: fetchFixture(config), tickInterval: 5, inspectDuration: async () => 40 });
  try {
    dj.start();
    await until(() => dj.getState().status === 'permission');
    assert.equal(dj.getState().ownsPlayback, false);
    assert.equal(dj.getAudibleTrack(), null, 'permission-blocked volume has no playing deck');
    assert.equal(context.resumeAttempts, 1);
    context.allowed = true;
    dj.unlock();
    await until(() => context.sources.length === 1);
    assert.equal(dj.getState().trackId, 'calm-a');
    assert.equal(dj.getAudibleTrack(), null, 'the selected deck waits for its scheduled start');
    context.currentTime = context.sources[0].startedAt;
    assert.equal(dj.getAudibleTrack(), null, 'the start sample has zero gain');
    context.currentTime = 1;
    await until(() => dj.getState().status === 'playing');
    const outgoing = dj.getAudibleTrack();
    assert.deepEqual(outgoing, {trackId:'calm-a',country:false});
    assert.ok(Object.isFrozen(outgoing));
    assert.equal(dj.getAudibleTrack(), outgoing);
    const master = context.gains[1].gain;
    assert.equal(master.events.at(-1).value, .34);
    dj.observe(observation(1, 1));
    context.currentTime = 12.11;
    now = 8001;
    await until(() => dj.getState().planned?.technique === 'beat-eq');
    const plan = dj.getState().planned;
    assert.equal(dj.getState().status, 'playing');
    assert.equal(plan.startsAt, 16.09);
    assert.equal(context.sources[1].startedAt, plan.startsAt);
    assert.equal(context.sources[0].stops.at(-1), plan.endsAt);
    assert.ok(context.filters.some(node => node.frequency.events.some(event => event.method === 'exp')));
    assert.ok(context.filters.some(node => node.gain.events.some(event => event.value === -15)));
    assert.ok(context.sources[1].playbackRate.events.some(event => event.value === 1));
    // Rapid newer pressure coalesces; completing the fade relies on context time.
    dj.observe(observation(2, 10, 'active', { scope: 'new/run/worker/queue' }));
    assert.deepEqual(dj.getState().planned, plan);
    assert.equal(dj.requestNextTrack(), true);
    assert.equal(dj.getState().nextTrackPending, true);
    assert.deepEqual(dj.getState().planned, plan, 'button keeps the handoff already scheduled');
    context.currentTime = plan.startsAt + 1;
    await until(() => !dj.getState().nextTrackPending);
    assert.equal(dj.getState().trackId, 'ramp-a', 'existing handoff presentation contract');
    assert.equal(dj.getAudibleTrack(), outgoing, 'outgoing gain is still dominant');
    context.currentTime = (plan.startsAt + plan.endsAt) / 2;
    assert.deepEqual(dj.getAudibleTrack(), {trackId:'ramp-a',country:true});
    context.currentTime = plan.endsAt + .01;
    assert.deepEqual(dj.getAudibleTrack(), {trackId:'ramp-a',country:true});
    dj.setVolume(0);
    assert.equal(dj.getAudibleTrack(), null, 'mute takes effect before the release heartbeat');
    assert.deepEqual(master.events.at(-1), { method: 'ramp', at: context.currentTime + .035, value: 0 });
    assert.equal(storage.getItem('operator-workshop.music-volume.v1'), '0');
    context.currentTime += .04;
    await until(() => !dj.getState().ownsPlayback);
    assert.ok(context.sources.every(node => node.disconnected));
    assert.equal(dj.getState().planned, null);
    assert.equal(dj.getState().volume, 0);
    dj.setVolume(.34);
    dj.dispose();
    const reportCount = reports.length;
    dj.start();
    dj.unlock();
    assert.equal(dj.observe(observation(3, 12)), false);
    assert.equal(reports.length, reportCount);
  } finally {
    dj.dispose();
  }
});

test('Next track queues one early DJ handoff and unlocks only after the next source starts', async () => {
  const context = new AudioContext(true);
  const config = {version:1, tracks:[item('calm-a',120), item('calm-b',120)],
    groups:{calm:['calm-a','calm-b'],ramp:[],high:[]}};
  const dj = createAutomaticDj({contextFactory:()=>context,locks:singleLock(),storage:null,
    random:()=>0,fetchFile:fetchFixture(config),tickInterval:5,inspectDuration:async()=>40});
  try {
    dj.start();
    await until(() => context.sources.length === 1);
    context.currentTime = 16;
    assert.equal(dj.getState().nextTrackAvailable, true);
    assert.equal(dj.requestNextTrack(), true);
    assert.equal(dj.getState().nextTrackAvailable, false);
    assert.equal(dj.getState().nextTrackPending, true);
    assert.equal(dj.requestNextTrack(), false);
    await until(() => Boolean(dj.getState().planned));
    const plan = dj.getState().planned;
    assert.equal(plan.successorId, 'calm-b');
    assert.ok(['beat-eq', 'fade'].includes(plan.technique));
    assert.ok(plan.startsAt > 16 && plan.endsAt < context.sources[0].stops[0]);
    assert.ok(plan.endsAt > plan.startsAt && context.sources[0].stops.at(-1) === plan.endsAt);
    context.currentTime = plan.startsAt;
    assert.equal(dj.getState().nextTrackPending, true);
    context.currentTime += .05;
    await until(() => dj.getState().nextTrackAvailable);
    assert.equal(dj.getState().nextTrackPending, false);
    assert.deepEqual(dj.getState().planned, plan, 'the current fade is still running');
    assert.equal(context.sources.length, 2);
  } finally {
    dj.dispose();
  }
});

test('failed alternatives leave the current song playing and disable Next track', async () => {
  const context = new AudioContext(true);
  const config = {version:1, tracks:[item('calm-a',120), item('calm-b',120)],
    groups:{calm:['calm-a','calm-b'],ramp:[],high:[]}};
  const dj = createAutomaticDj({contextFactory:()=>context,locks:singleLock(),storage:null,now:()=>0,
    random:()=>0,fetchFile:fetchFixture(config,new Set(['music/calm-b.wav'])),tickInterval:5,inspectDuration:async()=>40});
  try {
    dj.start();
    await until(() => context.sources.length === 1);
    context.currentTime = 16;
    assert.equal(dj.requestNextTrack(), true);
    await until(() => !dj.getState().nextTrackPending);
    assert.equal(dj.getState().status, 'playing');
    assert.equal(dj.getState().trackId, 'calm-a');
    assert.equal(dj.getState().planned, null);
    assert.equal(dj.getState().nextTrackAvailable, false);
    assert.equal(dj.requestNextTrack(), false);
    assert.equal(context.sources.length, 1);
    assert.equal(context.sources[0].stops.length, 1, 'natural stop remains scheduled');
  } finally {
    dj.dispose();
  }
});

test('two instances serialize ownership and missing assets leave another selected track available', async () => {
  const locks = singleLock();
  const config = configured();
  config.groups.calm.push('ramp-a');
  const fetchFile = fetchFixture(config, new Set(['music/calm-a.wav']));
  const contexts = [new AudioContext(true), new AudioContext(true)];
  const djs = contexts.map(context => createAutomaticDj({ contextFactory: () => context, locks, fetchFile,
    tickInterval: 5, random: () => 0, storage: null, inspectDuration: async () => 40 }));
  try {
    for (const dj of djs) {
      dj.start();
      dj.setVolume(.5);
      dj.unlock();
    }
    await until(() => djs[1].getState().status === 'other' && djs[0].getState().trackId === 'ramp-a');
    assert.equal(contexts[1].sources.length, 0);
    assert.equal(djs[1].getAudibleTrack(), null, 'queued owner cannot report another tab’s deck');
    contexts[0].currentTime = 1;
    djs[0].dispose();
    await until(() => djs[1].getState().trackId === 'ramp-a');
    assert.equal(djs[1].getState().ownsPlayback, true);
    const end = contexts[1].sources[0].stops[0];
    contexts[1].currentTime = end - 2;
    await until(() => djs[1].getState().planned?.technique === 'sequential-repeat');
    assert.equal(contexts[1].sources.length, 2);
    assert.equal(contexts[1].sources[1].startedAt, end);
    assert.equal(contexts[1].sources[0].stops[0], end);
    assert.deepEqual(djs[1].getAudibleTrack(), {trackId:'ramp-a',country:false});
    contexts[1].currentTime = end;
    assert.equal(djs[1].getAudibleTrack(), null, 'sequential handoff boundary has zero gain');
    contexts[1].currentTime = end + .05;
    assert.deepEqual(djs[1].getAudibleTrack(), {trackId:'ramp-a',country:false});
    await until(() => djs[1].getState().planned === null);
    assert.equal(contexts[1].sources.length, 2);
  } finally {
    djs.forEach(dj => dj.dispose());
  }
});

test('Country folder membership stays independent of workload and validates content references',()=>{
  const legacy=validateDjConfig(configured());
  assert.equal(legacy.groups.ramp[0].country,false);
  assert.deepEqual(legacy.countryOnly,[]);
  const config=configured();
  config.tracks.push(item('interlude',90));
  config.country={tracks:['ramp-a','interlude'],during:['calm']};
  const parsed=validateDjConfig(config);
  assert.deepEqual(parsed.countryOnly.map(track=>track.id),['interlude']);
  assert.equal(parsed.groups.ramp[0].country,true,'explicit workload placement retains Country identity');
  for(const country of [{tracks:['missing'],during:[]},{tracks:['interlude','interlude'],during:[]},
    {tracks:[],during:['cold']},{tracks:[],during:['calm','calm']},null]){
    assert.throws(()=>validateDjConfig({...config,country}));
  }
  config.groups={calm:[],ramp:[],high:[]};
  assert.equal(validateDjConfig(config).selected,true,'enabled Country-only library');
  config.country.during=[];
  assert.equal(validateDjConfig(config).selected,false,'no assigned or scheduled music');
});

test('normal songs take the first two turns, Country interludes yield to workload changes',async()=>{
  const context=new AudioContext(true);
  const config=configured();
  config.tracks.push(item('interlude',90));
  config.country={tracks:['interlude','high-a'],during:['calm']};
  let now=0;
  const dj=createAutomaticDj({contextFactory:()=>context,locks:singleLock(),now:()=>now,
    storage:{getItem:()=>'.4'},fetchFile:fetchFixture(config),tickInterval:5,inspectDuration:async()=>40});
  try{
    dj.start();await until(()=>context.sources.length===1);
    const firstEnd=context.sources[0].stops[0];
    context.currentTime=firstEnd-5;
    await until(()=>dj.getState().planned?.technique==='sequential-repeat');
    assert.equal(dj.getState().planned.successorId,'calm-a');
    context.currentTime=firstEnd+.01;
    await until(()=>dj.getState().planned===null);
    context.currentTime=context.sources[1].stops[0]-6;
    await until(()=>dj.getState().planned?.successorId==='interlude');
    const interlude=dj.getState().planned;
    context.currentTime=interlude.startsAt+.05;
    assert.deepEqual(dj.getAudibleTrack(),{trackId:'calm-a',country:false});
    context.currentTime=interlude.endsAt+.01;
    await until(()=>dj.getState().planned===null);
    assert.deepEqual(dj.getAudibleTrack(),{trackId:'interlude',country:true});
    dj.observe(observation(1,1));now=8100;
    await until(()=>dj.getState().target==='ramp'&&dj.getState().planned?.successorId==='ramp-a');
    const ramp=dj.getState().planned;
    context.currentTime=ramp.endsAt+.01;
    assert.deepEqual(dj.getAudibleTrack(),{trackId:'ramp-a',country:false});
  }finally{dj.dispose();}
});

test('empty workload folder admits only an authorized Country pace',async()=>{
  const context=new AudioContext(true);
  const config=configured();
  config.groups={calm:[],ramp:[],high:[]};
  config.country={tracks:['high-a'],during:['ramp']};
  let now=0;
  const dj=createAutomaticDj({contextFactory:()=>context,locks:singleLock(),now:()=>now,
    storage:{getItem:()=>'.4'},fetchFile:fetchFixture(config),tickInterval:5,inspectDuration:async()=>40});
  try{
    dj.start();await until(()=>dj.getState().status==='missing');
    assert.equal(context.sources.length,0);assert.equal(dj.getAudibleTrack(),null);
    dj.observe(observation(1,1));now=8100;
    await until(()=>context.sources.length===1);
    context.currentTime=1;
    assert.deepEqual(dj.getAudibleTrack(),{trackId:'high-a',country:true});
  }finally{dj.dispose();}
});

test('fresh Workshop music starts at full volume and preserves an explicit mute', () => {
  for (const [saved, expected] of [[null, 1], ['unknown', 1], ['0', 0], ['.35', .35]]) {
    const dj = createAutomaticDj({ storage: { getItem: () => saved } });
    try {
      assert.equal(dj.getVolume(), expected);
    } finally {
      dj.dispose();
    }
  }
});

test('a non-settling decode times out and another selected track can play', async()=>{
  const config=configured();
  config.tracks.push(item('calm-b',121));
  config.groups.calm.push('calm-b');
  const context=new AudioContext(true);
  let decodes=0, finishOld;
  context.decodeAudioData=()=>++decodes===1?new Promise(resolve=>{finishOld=resolve;}):Promise.resolve(fixture(121));
  const dj=createAutomaticDj({contextFactory:()=>context,fetchFile:fetchFixture(config),locks:singleLock(),
    random:()=>0,storage:null,inspectDuration:async()=>40,tickInterval:5,trackTimeoutMs:80});
  try{
    dj.start();
    await until(()=>dj.getState().trackId==='calm-b');
    assert.equal(decodes,2);
    finishOld(fixture(120));
    context.currentTime=1;
    await until(()=>dj.getAudibleTrack()?.trackId==='calm-b');
    assert.equal(context.sources.length,1,'retired native decode cannot start a deck later');
  }finally{dj.dispose();}
});

test('a load from a released lease cannot block, clear, or overwrite a subsequent load',async()=>{
  const context=new AudioContext(true),resolvers=[];
  context.decodeAudioData=()=>new Promise(resolve=>resolvers.push(resolve));
  const dj=createAutomaticDj({contextFactory:()=>context,fetchFile:fetchFixture(configured()),locks:singleLock(),
    storage:null,inspectDuration:async()=>40,tickInterval:5});
  try{
    dj.start();
    await until(()=>resolvers.length===1);
    dj.setVolume(0);context.currentTime=1;
    await until(()=>!dj.getState().ownsPlayback);
    dj.setVolume(.4);dj.unlock();
    await until(()=>resolvers.length===2);
    resolvers[0](fixture(120));
    await wait(25);
    assert.equal(context.sources.length,0);
    assert.equal(resolvers.length,2,'old finally did not clear the active loading gate');
    resolvers[1](fixture(120));
    await until(()=>context.sources.length===1);
    context.currentTime=2;
    assert.equal(dj.getAudibleTrack().trackId,'calm-a');
  }finally{dj.dispose();}
});

test('an explicit STOP rolls back a future work mix even while AudioContext is suspended',async()=>{
  const context=new AudioContext(true);
  let now=0;
  const dj=createAutomaticDj({now:()=>now,contextFactory:()=>context,fetchFile:fetchFixture(configured()),
    locks:singleLock(),storage:null,inspectDuration:async()=>40,tickInterval:5});
  try{
    dj.start();
    await until(()=>context.sources.length===1);
    context.currentTime=12.11;dj.observe(observation(1,1));now=8001;
    await until(()=>dj.getState().planned?.successorId==='ramp-a');
    const plan=dj.getState().planned, incoming=context.sources[1], outgoing=context.sources[0];
    const naturalStop=outgoing.stops[0];
    assert.ok(plan.startsAt>context.currentTime);
    assert.equal(outgoing.stops.at(-1),plan.endsAt);
    context.setState('interrupted');
    dj.observe(observation(2,0,'stopped'));
    assert.equal(dj.getState().target,'calm');
    assert.equal(dj.getState().planned,null);
    assert.equal(outgoing.stops.at(-1),naturalStop,'restored outgoing track trim');
    assert.equal(incoming.disconnected,true);
    context.setState('running');
    context.currentTime=(plan.startsAt+plan.endsAt)/2+.1;
    assert.equal(dj.getAudibleTrack().trackId,'calm-a');
  }finally{dj.dispose();}
});

test('STOP does not tear down an already audible mix; the next selection returns to calm',async()=>{
  const context=new AudioContext(true);
  let now=0;
  const dj=createAutomaticDj({now:()=>now,contextFactory:()=>context,fetchFile:fetchFixture(configured()),
    locks:singleLock(),storage:null,inspectDuration:async()=>40,tickInterval:5});
  try{
    dj.start();
    await until(()=>context.sources.length===1);
    context.currentTime=12.11;dj.observe(observation(1,1));now=8001;
    await until(()=>dj.getState().planned?.successorId==='ramp-a');
    const plan=dj.getState().planned;
    context.currentTime=plan.startsAt+.01;
    dj.observe(observation(2,0,'paused'));
    assert.equal(dj.getState().target,'calm');
    assert.deepEqual(dj.getState().planned,plan);
    assert.notEqual(context.sources[1].disconnected,true);
    context.currentTime=plan.endsAt+.2;
    await until(()=>dj.getState().planned?.successorId==='calm-a');
  }finally{dj.dispose();}
});

test('returning AudioContext cannot keep an expired lease just because its timer was delayed',async()=>{
  const locks=singleLock(),contexts=[new AudioContext(true),new AudioContext(true)];
  let now=0;
  const djs=contexts.map(context=>createAutomaticDj({now:()=>now,contextFactory:()=>context,storage:null,
    locks,fetchFile:fetchFixture(configured()),inspectDuration:async()=>40,tickInterval:300000}));
  try{
    djs.forEach(dj=>dj.start());
    await until(()=>djs[0].getState().trackId && djs[1].getState().status==='other');
    contexts[0].setState('interrupted');
    now=12001;
    contexts[0].setState('running');
    await until(()=>djs[1].getState().trackId && djs[1].getState().ownsPlayback);
    assert.ok(contexts[0].sources.every(node=>node.disconnected));
    assert.equal(djs[0].getState().ownsPlayback,false);
  }finally{djs.forEach(dj=>dj.dispose());}
});

test('empty selections keep the slider at zero and avoid constructing a context', async () => {
  let contexts = 0;
  const dj = createAutomaticDj({ storage: null, locks: singleLock(), fetchFile: fetchFixture({
    version: 1, tracks: [], groups: { calm: [], ramp: [], high: [] }
  }), contextFactory: () => { contexts++; }, tickInterval: 5 });
  try {
    dj.start();
    await until(() => dj.getState().status === 'unavailable');
    assert.equal(dj.setVolume(.5), 0);
    dj.unlock();
    assert.equal(contexts, 0);
  } finally {
    dj.dispose();
  }
});

test('playback checks six-minute metadata and decoded duration independently', async t => {
  for (const [metadata, decoded, expectedDecodes, plays] of [
    [360, 360, 1, true],
    [360.045708, 360, 1, true], // CBR MP3 without a Xing tag.
    [360.25, 360.25, 1, true],
    [360.251, 360, 0, false],
    [360, 360.251, 1, false],
    [7200, 360, 0, false]
  ]) {
    await t.test(`metadata ${metadata}, decoded ${decoded}`, async () => {
      const context = new AudioContext(true);
      let inspected = 0;
      let decodes = 0;
      context.decodeAudioData = async () => {
        decodes++;
        return {duration:decoded,numberOfChannels:2};
      };
      const dj = createAutomaticDj({ storage: null, locks: singleLock(), fetchFile: fetchFixture(configured()),
        contextFactory: () => context, tickInterval: 5, inspectDuration: async () => { inspected++; return metadata; } });
      try {
        dj.start();
        dj.setVolume(.5);
        dj.unlock();
        await until(() => inspected === 1 && (plays ? context.sources.length > 0 : dj.getState().status === 'missing'));
        assert.equal(decodes, expectedDecodes);
        assert.equal(context.sources.length, plays ? 1 : 0);
        assert.equal(dj.getState().volume, .5);
        if (!plays) assert.equal(dj.getAudibleTrack(), null);
      } finally {
        dj.dispose();
      }
    });
  }
});

test('extended context interruption relinquishes ownership before the old page can resume', async () => {
  const locks = singleLock();
  const contexts = [new AudioContext(true), new AudioContext(true)];
  let now = 0;
  const djs = contexts.map(context => createAutomaticDj({
    now: () => now, contextFactory: () => context, storage: null, locks,
    fetchFile: fetchFixture(configured()), tickInterval: 5, inspectDuration: async () => 40
  }));
  try {
    for (const dj of djs) {
      dj.start();
      dj.setVolume(.55);
      dj.unlock();
    }
    await until(() => djs[0].getState().trackId && djs[1].getState().status === 'other');
    contexts[0].setState('interrupted');
    assert.equal(djs[0].getState().status, 'interrupted');
    now = 11999;
    await wait(12);
    assert.equal(djs[0].getState().ownsPlayback, true);
    assert.equal(contexts[1].sources.length, 0);
    now = 12001;
    await until(() => djs[1].getState().trackId);
    assert.ok(contexts[0].sources.every(node => node.disconnected));
    contexts[0].setState('running');
    await until(() => djs[0].getState().status === 'other');
    assert.equal(djs[0].getState().volume, .55);
    assert.equal(djs[1].getState().ownsPlayback, true);
    assert.equal(djs[0].getState().ownsPlayback, false);
  } finally {
    djs.forEach(dj => dj.dispose());
  }
});

test('only an eligible running music owner reads the bass analyser, releasing it on disposal',async()=>{
  const context = new AudioContext(true), doc = new EventTarget();
  doc.defaultView = new EventTarget();
  let creates=0,reads=0,closed=false;
  context.createAnalyser=()=>{
    creates++;
    return {frequencyBinCount:1024,getFloatFrequencyData(bins){reads++;bins.fill(-Infinity);},
      disconnect(){closed=true;}};
  };
  const dj=createAutomaticDj({browserDocument:doc,contextFactory:()=>context,locks:singleLock(),
    storage:{getItem:()=>'.35'},fetchFile:fetchFixture(configured()),tickInterval:5,inspectDuration:async()=>40});
  try {
    assert.equal(dj.sampleMusicPulse(true),0);
    dj.start();await until(()=>context.sources.length>0);
    assert.equal(dj.sampleMusicPulse(true),0);
    assert.equal(creates,0,'scheduled deck is silent before its start time');
    context.currentTime=.5;
    assert.equal(dj.sampleMusicPulse(false),0);assert.equal(creates,0);
    assert.equal(dj.sampleMusicPulse(true),0);assert.deepEqual([creates,reads],[1,1]);
    doc.hidden=true;assert.equal(dj.sampleMusicPulse(true),0);assert.equal(reads,1);
    assert.equal(dj.getAudibleTrack(),null);
    doc.hidden=false;context.setState('suspended');assert.equal(dj.sampleMusicPulse(true),0);assert.equal(reads,1);
    assert.equal(dj.getAudibleTrack(),null);
    context.setState('running');context.currentTime=.6;dj.sampleMusicPulse(true);assert.equal(reads,2);
    assert.equal(dj.getAudibleTrack().trackId,'calm-a');
    context.currentTime=100;
    assert.equal(dj.getAudibleTrack(),null,'expired before delayed heartbeat or onended delivery');
    const hide = new Event('pagehide');
    Object.defineProperty(hide,'persisted',{value:true});
    doc.defaultView.dispatchEvent(hide);
    assert.equal(dj.getAudibleTrack(),null);
    dj.setVolume(0);assert.equal(dj.sampleMusicPulse(true),0);assert.equal(reads,2);
  }finally{dj.dispose();}
  assert.equal(dj.sampleMusicPulse(true),0);assert.ok(closed);assert.equal(reads,2);
  assert.equal(dj.getAudibleTrack(),null,'disposed instance');
});

test('entertainment eligibility is explicit, deterministic across tag overlap and deduplicated by content',()=>{
  const config=configured();
  config.tracks.push(item('both',110),item('land',115));
  config['boy-band']={tracks:['both','land','calm-a'],during:['high']};
  config['k-pop']={tracks:['both','calm-a'],during:['ramp','high']};
  config.country={tracks:['both','land','calm-a'],during:['high']};
  const parsed=validateDjConfig(config);
  assert.deepEqual(parsed.interludes.calm,[]);
  assert.deepEqual(parsed.interludes.ramp.map(t=>t.id),['both']);
  assert.deepEqual(parsed.interludes.high.map(t=>t.id),['both','land']);
  assert.equal(parsed.interludes.ramp[0].performanceGenre.ramp,'k-pop');
  assert.equal(parsed.interludes.high[0].performanceGenre.high,'boy-band');
  assert.equal(parsed.groups.calm[0].performanceGenre.calm,'boy-band');
  assert.equal(parsed.groups.calm[0].country,true);
  for(const bad of [null,{tracks:['missing'],during:[]},{tracks:['both','both'],during:['calm']},
    {tracks:['both'],during:['calm','calm']}]) {
    assert.throws(()=>validateDjConfig({...config,'k-pop':bad}));
  }
});

test('performance clock follows dominance, pitched media position and rate return on the actual deck',async()=>{
  const context=new AudioContext(true),doc=new EventTarget(),config=configured();
  doc.defaultView=new EventTarget();
  config['boy-band']={tracks:['calm-a'],during:[]};
  config['k-pop']={tracks:['ramp-a'],during:[]};
  config.country={tracks:['ramp-a'],during:[]};
  let now=0;
  const dj=createAutomaticDj({contextFactory:()=>context,locks:singleLock(),browserDocument:doc,now:()=>now,
    storage:{getItem:()=>'.3'},fetchFile:fetchFixture(config),inspectDuration:async()=>40,tickInterval:5});
  try {
    assert.equal(dj.getPerformancePlayback(),null);
    dj.start();await until(()=>context.sources.length===1);
    assert.equal(dj.getPerformancePlayback(),null,'scheduled, still silent');
    context.currentTime=2.09;await until(()=>dj.getPerformancePlayback());
    const first=dj.getPerformancePlayback();
    assert.equal(first.trackId,'calm-a');assert.equal(first.genre,'boy-band');
    assert.ok(Math.abs(first.position-2)<.001);assert.ok(Math.abs(first.beat-Math.round(first.beat))<.04);
    assert.ok(first.playing && first.confidence>=.72);
    assert.ok(Number.isFinite(first.beatsRemaining) && first.beatsRemaining>0);
    dj.observe(observation(1,1));context.currentTime=12.11;now=8001;
    await until(()=>dj.getState().planned?.technique==='beat-eq');
    const plan=dj.getState().planned;
    context.currentTime=plan.startsAt+1;
    assert.equal(dj.getPerformancePlayback().deckId,first.deckId);
    context.currentTime=(plan.startsAt+plan.endsAt)/2;
    await until(()=>dj.getPerformancePlayback()?.genre==='k-pop');
    const mid=dj.getPerformancePlayback();
    assert.equal(mid.trackId,'ramp-a');assert.notEqual(mid.deckId,first.deckId);
    assert.equal(dj.getAudibleTrack().country,true);
    assert.ok(Math.abs(mid.position-(context.currentTime-plan.startsAt)*plan.rate)<.001);
    assert.ok(Math.abs(mid.bpm-120)<.3);
    const span=4*60/120;
    context.currentTime=plan.endsAt+span/2;
    const ramp=dj.getPerformancePlayback();
    assert.equal(ramp.deckId,mid.deckId);
    assert.ok(Math.abs(ramp.bpm-121.5)<.3);
    const elapsed=context.currentTime-plan.endsAt;
    const media=(plan.endsAt-plan.startsAt)*plan.rate + elapsed*(plan.rate+(1-plan.rate)*.25);
    assert.ok(Math.abs(ramp.position-media)<.001);
    assert.ok(Math.abs((ramp.beat-mid.beat)-(ramp.position-mid.position)*123/60)<.04);
    doc.hidden=true;assert.equal(dj.getPerformancePlayback(),null);doc.hidden=false;
    context.setState('suspended');assert.equal(dj.getPerformancePlayback(),null);
    context.setState('running');assert.equal(dj.getPerformancePlayback().deckId,mid.deckId);
    dj.setVolume(0);assert.equal(dj.getPerformancePlayback(),null);
  } finally {dj.dispose();}
  assert.equal(dj.getPerformancePlayback(),null);
});

test('a repeating tagged recording receives a new occurrence while forged timing over quiet audio yields no clock',async()=>{
  for(const periodic of [true,false]) {
    const config=configured(), context=new AudioContext(true);
    config['k-pop']={tracks:['calm-a'],during:['calm']};
    context.decodeAudioData=async()=>fixture(120,periodic);
    const dj=createAutomaticDj({contextFactory:()=>context,locks:singleLock(),storage:{getItem:()=>'.4'},
      fetchFile:fetchFixture(config),inspectDuration:async()=>40,tickInterval:5});
    try{
      dj.start();await until(()=>context.sources.length===1);
      context.currentTime=2;
      if (!periodic) {
        assert.ok(dj.getBeatPhase(),'legacy manifest phase still available for its existing consumers');
        await wait(40);
        assert.equal(dj.getPerformancePlayback(),null);
        continue;
      }
      await until(()=>dj.getPerformancePlayback());
      const first=dj.getPerformancePlayback().deckId;
      context.currentTime=35;
      await until(()=>dj.getState().planned?.technique==='sequential-repeat');
      const start=dj.getState().planned.startsAt;
      context.currentTime=start;
      assert.equal(dj.getPerformancePlayback(),null,'new source starts at zero gain');
      context.currentTime=start+1;
      assert.notEqual(dj.getPerformancePlayback().deckId,first);
      assert.ok(Math.abs(dj.getPerformancePlayback().position-1)<.001);
    }finally{dj.dispose();}
  }
});

test('the seated Worker can follow an audible regular track without admitting an ensemble',async()=>{
  const context=new AudioContext(true);
  const dj=createAutomaticDj({contextFactory:()=>context,locks:singleLock(),storage:{getItem:()=>'.4'},
    fetchFile:fetchFixture(configured()),inspectDuration:async()=>40,tickInterval:5});
  const worker=()=>dj.getPerformancePlayback({includeUntagged:true});
  try{
    dj.start();await until(()=>context.sources.length===1);
    assert.equal(worker(),null,'scheduled deck is silent');
    context.currentTime=2.09;await until(worker);
    const before=worker();
    assert.deepEqual([before.playing,before.trackId,before.genre],[true,'calm-a',null]);
    assert.ok(before.confidence>=.72);
    assert.equal(dj.getPerformancePlayback(),null);
    context.currentTime+=.25;
    assert.ok(worker().beat>before.beat);
    dj.setVolume(0);assert.equal(worker(),null);
  }finally{dj.dispose();}
});
