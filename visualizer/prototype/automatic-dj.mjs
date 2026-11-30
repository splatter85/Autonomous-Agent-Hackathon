import { createWorkloadEnergy, validateDjConfig, isSharedDjManifest, chooseTrack, planHandoff, DJ_AUDIO,
  isSupportedTrackDuration, measuredTrackGain } from './automatic-dj-core.mjs';

import {createMusicMeter} from './music-motion.mjs';
import {preparePerformanceGrid} from './performance-beat-grid.mjs';
import {ORDINARY_TRACKS_PER_INTERLUDE} from './music-tags.mjs';
import {readLocalDjManifest, readLocalDjBytes} from './c18-dj-library.mjs';

const configUrl = new URL('./automatic-dj.config.json', import.meta.url);
const volumeKey = 'operator-workshop.music-volume.v1';
const lockName = 'operator-workshop.automatic-dj.v1';
const silenceRamp = .035;
let deckSequence = 0;
const mediaTypes = {
  wav: 'audio/wav', mp3: 'audio/mpeg', m4a: 'audio/mp4', aac: 'audio/aac',
  ogg: 'audio/ogg', opus: 'audio/ogg', flac: 'audio/flac'
};
const decodeAhead = 22;
const naturalPlanAhead = 9;
const retryDelay = 45000;
const interruptedLease = 12000;
const messages = {
  loading: 'Checking music setup.',
  unavailable: 'Music is unavailable until tracks are configured.',
  invalid: 'Music setup could not be read.',
  unsupported: 'Music playback ownership is unavailable in this browser.',
  muted: '',
  permission: 'Music is waiting for browser permission. Adjust volume to start.',
  other: 'Music is active in another Workshop tab.',
  preparing: 'Preparing music.',
  interrupted: 'Music playback is interrupted.',
  degraded: 'The current energy group is unavailable.',
  missing: 'Selected music is unavailable.',
  playing: ''
};

function fetchAsset(fetchFile, url, signal) {
  return fetchFile(url, { signal, mode: 'same-origin', redirect: 'error', cache: 'no-store' });
}

async function readAsset(response, maxBytes) {
  if (!response.ok || Number(response.headers.get('Content-Length')) > maxBytes || !response.body) {
    throw new Error('Music asset is unavailable or too large');
  }
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > maxBytes) {
        await reader.cancel();
        throw new Error('Music asset is too large');
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.length;
  }
  return bytes;
}

async function readResponse(fetchFile, url, maxBytes, signal) {
  return readAsset(await fetchAsset(fetchFile, url, signal), maxBytes);
}

async function parseServedManifest(response, {stockLoudness = false} = {}) {
  const bytes = await readAsset(response, 48 * 1024);
  return validateDjConfig(JSON.parse(new TextDecoder().decode(bytes)), {stockLoudness});
}

async function verifiedStockGain(track, bytes) {
  if (!track.loudness || !globalThis.crypto?.subtle) return 1;
  try {
    // Stock filenames are base64url SHA-256 content addresses. Only apply
    // measurements to the exact compressed bytes that were measured.
    const digest = new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256', bytes));
    const id = 'local-' + btoa(String.fromCharCode(...digest)).replaceAll('+', '-')
      .replaceAll('/', '_').replace(/=+$/, '');
    return id === track.id ? measuredTrackGain(track.loudness) : 1;
  } catch {
    return 1;
  }
}

function withDeadline(signal, ms) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal.aborted) abort();
  signal.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, ms);
  return { signal: controller.signal, clear() {
    clearTimeout(timer);
    signal.removeEventListener('abort', abort);
  } };
}

async function untilAbort(start, signal) {
  signal.throwIfAborted();
  let abort;
  const canceled = new Promise((_, reject) => {
    abort = () => reject(signal.reason ?? new Error('Music preparation canceled'));
    signal.addEventListener('abort', abort, {once:true});
  });
  try {
    // Web Audio decodeAudioData has no AbortSignal. A slow or retired decode
    // must not own the current load slot or publish to a later playback lease.
    return await Promise.race([Promise.resolve().then(() => {
      signal.throwIfAborted();
      return start();
    }), canceled]);
  } finally {
    signal.removeEventListener('abort', abort);
  }
}

function inspectBrowserDuration(bytes, track, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new Error('Track inspection canceled'));
      return;
    }
    const media = new Audio();
    const type = mediaTypes[track.src.split('.').at(-1).toLowerCase()];
    const url = URL.createObjectURL(new Blob([bytes], { type }));
    function close() {
      signal.removeEventListener('abort', fail);
      media.onloadedmetadata = null;
      media.onerror = null;
      media.removeAttribute('src');
      media.load();
      URL.revokeObjectURL(url);
    }
    function fail() {
      close();
      reject(new Error('Track metadata is unavailable'));
    }
    signal.addEventListener('abort', fail, { once: true });
    media.preload = 'metadata';
    media.onloadedmetadata = () => {
      const duration = media.duration;
      close();
      resolve(duration);
    };
    media.onerror = fail;
    media.src = url;
  });
}

function readVolume(storage) {
  try {
    const saved = storage?.getItem(volumeKey);
    const value = typeof saved === 'string' && saved.trim() ? Number(saved) : 1;
    return Number.isFinite(value) && value >= 0 && value <= 1 ? value : 1;
  } catch {
    return 1;
  }
}

function defaultContext() {
  const Context = globalThis.AudioContext || globalThis.webkitAudioContext;
  return new Context({ sampleRate: DJ_AUDIO.sampleRate });
}

function makeMusicBus(context) {
  const headroom = context.createGain();
  const guard = context.createDynamicsCompressor();
  const master = context.createGain();
  const duck=context.createGain();duck.gain.value=1;
  headroom.gain.value = DJ_AUDIO.headroom;
  guard.threshold.value = -5;
  guard.knee.value = 3;
  guard.ratio.value = 12;
  guard.attack.value = .003;
  guard.release.value = .14;
  master.gain.value = 0;
  headroom.connect(guard).connect(master).connect(duck).connect(context.destination);
  // Measure the summed music before user gain so quiet listening keeps the same timing.
  const meter = createMusicMeter(context, guard);
  return { input: headroom, master: master.gain, duck:duck.gain, meter, disconnect() {
    meter.disconnect();
    headroom.disconnect();
    guard.disconnect();
    master.disconnect();duck.disconnect();
  } };
}

function makeDeck(context, bus, incoming, { at, offset, rate, initialGain, rateReturnAt = at, rateReturnSpan = 0 }) {
  const source = context.createBufferSource();
  const level = context.createGain();
  const bass = context.createBiquadFilter();
  const filter = context.createBiquadFilter();
  const gain = context.createGain();
  const nodes = [source, level, bass, filter, gain];
  const { buffer, out, track, group, trackGain = 1 } = incoming;
  source.buffer = buffer;
  source.playbackRate.value = rate;
  bass.type = 'lowshelf';
  bass.frequency.value = 175;
  filter.type = 'lowpass';
  filter.frequency.value = Math.min(20000, context.sampleRate * .47);
  filter.Q.value = .1;
  level.gain.value = trackGain;
  gain.gain.value = initialGain;
  source.connect(level).connect(bass).connect(filter).connect(gain).connect(bus.input);
  const rateSettledAt = rateReturnAt + rateReturnSpan;

  function positionAt(time) {
    const held = Math.max(0, Math.min(time, rateReturnAt) - at);
    const rampElapsed = Math.max(0, Math.min(time - rateReturnAt, rateReturnSpan));
    const rampProgress = rateReturnSpan ? rampElapsed / rateReturnSpan : 0;
    const tail = Math.max(0, time - rateSettledAt);
    return offset + held * rate + rampElapsed * (rate + (1 - rate) * rampProgress / 2) + tail;
  }

  function rateAt(time) {
    if (time < rateReturnAt) return rate;
    if (!rateReturnSpan || time >= rateSettledAt) return 1;
    return rate + (1-rate) * (time-rateReturnAt) / rateReturnSpan;
  }

  const remaining = out - positionAt(rateSettledAt);
  const endAt = rateSettledAt + Math.max(0, remaining);
  let disposed = false;
  const deck = { source, level, bass: bass.gain, filter: filter.frequency, gain: gain.gain, nodes, buffer,
    track, group, trackGain, startAt: at, endAt, out, positionAt, rateAt, rateSettledAt, ended: false,
    occurrence:'deck-'+(++deckSequence), performanceGrid:incoming.performanceGrid ?? null,
    audibleTrack: Object.freeze({trackId:track.id,country:track.country===true}),
    close() {
      if (disposed) return;
      disposed = true;
      source.onended = null;
      try { source.stop(); } catch {}
      for (const node of nodes) node.disconnect();
      try { source.buffer = null; } catch {}
    }
  };
  try {
    if (rateReturnSpan) {
      source.playbackRate.setValueAtTime(rate, rateReturnAt);
      source.playbackRate.linearRampToValueAtTime(1, rateSettledAt);
    }
    source.start(at, offset);
    source.stop(endAt);
    return deck;
  } catch (error) {
    deck.close();
    throw error;
  }
}

function fadeEnd(deck) {
  deck.gain.setValueAtTime(1, deck.endAt - DJ_AUDIO.endFade);
  deck.gain.linearRampToValueAtTime(0, deck.endAt);
}

function addEcho(context, bus, deck, plan) {
  const delay = context.createDelay(1);
  const wet = context.createGain();
  const feedback = context.createGain();
  deck.nodes.push(delay, wet, feedback);
  delay.delayTime.value = plan.beatSeconds * .75;
  feedback.gain.value = .16;
  const end = plan.at + plan.duration;
  wet.gain.value = 0;
  wet.gain.setValueAtTime(0, end - plan.beatSeconds);
  wet.gain.linearRampToValueAtTime(.14, end - plan.beatSeconds * .4);
  wet.gain.linearRampToValueAtTime(0, end + plan.beatSeconds * 2);
  deck.level.connect(delay);
  delay.connect(wet).connect(bus.input);
  delay.connect(feedback).connect(delay);
  return end + plan.beatSeconds * 2;
}

export function scheduleHandoff(context, bus, from, incoming, plan) {
  const { at, duration, offset, rate, technique } = plan;
  if (technique === 'sequential') return scheduleSequential(context, bus, incoming, at, technique);
  const beatmix = technique !== 'fade';
  const end = at + duration;
  const to = makeDeck(context, bus, incoming, { at, offset, rate, initialGain: 0,
    rateReturnAt: end, rateReturnSpan: rate === 1 ? 0 : plan.beatSeconds * 4 });
  let tail = end;
  const retainedNodes = from.nodes.length;
  try {
    if (technique === 'beat-eq-echo') tail = addEcho(context, bus, from, plan);
    if (beatmix) {
      const middle = at + duration * .5;
      to.bass.value = -15;
      to.bass.setValueAtTime(-15, at);
      to.bass.linearRampToValueAtTime(0, at + duration * .73);
      from.bass.setValueAtTime(0, at + duration * .15);
      from.bass.linearRampToValueAtTime(-15, middle);
      from.filter.setValueAtTime(from.filter.value, middle);
      from.filter.exponentialRampToValueAtTime(1150, end);
    }
    // Complementary linear envelopes bound a fully correlated pair before EQ/echo.
    from.gain.cancelScheduledValues(at);
    from.gain.setValueAtTime(1, at);
    from.gain.linearRampToValueAtTime(0, end);
    to.gain.setValueAtTime(0, at);
    to.gain.linearRampToValueAtTime(1, end);
    fadeEnd(to);
    from.source.stop(end);
    return { to, at, end, tail, technique, offset, rate,
      cancelBefore(now) {
        if (!(now < at)) return false;
        // Before the first mixed sample, the outgoing source can keep its
        // original trim stop. Don't replace an already audible transition.
        from.source.stop(from.endAt);
        from.gain.cancelScheduledValues(at);
        from.bass.cancelScheduledValues(at);
        from.filter.cancelScheduledValues(at);
        fadeEnd(from);
        const extras = from.nodes.splice(retainedNodes);
        if (extras.length) {
          try { from.level.disconnect(extras[0]); } catch {}
          for (const node of extras) node.disconnect();
        }
        to.close();
        return true;
      } };
  } catch (error) {
    to.close();
    for (const parameter of [from.gain, from.bass, from.filter]) {
      try { parameter.cancelScheduledValues(at); } catch {}
    }
    if (from.endAt > at + DJ_AUDIO.endFade) {
      try { fadeEnd(from); } catch {}
    }
    const extras = from.nodes.splice(retainedNodes);
    if (extras.length) {
      try { from.level.disconnect(extras[0]); } catch {}
      for (const node of extras) node.disconnect();
    }
    throw error;
  }
}

function scheduleSequential(context, bus, incoming, at, technique) {
  const to = makeDeck(context, bus, incoming, { at, offset: incoming.in, rate: 1, initialGain: 0 });
  try {
    to.gain.setValueAtTime(0, at);
    to.gain.linearRampToValueAtTime(1, at + .8);
    fadeEnd(to);
    return { to, at, end: at, tail: at, technique, rate: 1,
      cancelBefore(now) {
        if (!(now < at)) return false;
        to.close();
        return true;
      } };
  } catch (error) {
    to.close();
    throw error;
  }
}

export function createAutomaticDj({
  onStatus = () => {}, contextFactory = defaultContext, fetchFile = globalThis.fetch?.bind(globalThis),
  locks = globalThis.navigator?.locks, browserDocument = globalThis.document, now = () => performance.now(),
  random = Math.random, storage, tickInterval = 250, inspectDuration = inspectBrowserDuration,
  readLocalManifest = readLocalDjManifest, readLocalBytes = readLocalDjBytes, trackTimeoutMs = 10000
} = {}) {
  if (storage === undefined) {
    try { storage = globalThis.localStorage; } catch {}
  }
  const lifetime = new AbortController();
  const energy = createWorkloadEnergy();
  const failed = new Map();
  const recent = [];
  let volume = readVolume(storage);
  let pressure = energy.update(now());
  let config;
  let localLibrary = false;
  let configError = false;
  let configRequest;
  let context;
  let bus;
  let lockRequest;
  let releaseLock;
  let lockError = false;
  let resumeAttempt = -Infinity;
  let gestureAttempt = -Infinity;
  let cachedGroup;
  let ordinaryTracks = 0;
  let pageCached = false;
  let graphError = false;
  let blocked = false;
  let everRunning = false;
  let disposed = false;
  let startRequested = false;
  let loading;
  let explicitQuiet = false;
  let interruptedAt = null;
  let standby;
  let analysisLifetime = new AbortController();
  let current;
  let handoff;
  let nextTrackFrom = null;
  let masterFadeEnd = 0;
  let lastReport = '';
  let duckUntil=-Infinity,duckAmount=1;

  function status() {
    if (disposed) return 'muted';
    if (!config) return configError ? 'invalid' : 'loading';
    if (!config.selected) return 'unavailable';
    if (!volume) return 'muted';
    if (lockError || !locks || graphError) return 'unsupported';
    if (lockRequest && !releaseLock) return 'other';
    if (context?.state !== 'running') return everRunning ? 'interrupted' : blocked ? 'permission' : 'preparing';
    if (!current) return loading || standby ? 'preparing' : 'missing';
    const at = context.currentTime;
    const active = handoff?.at <= at ? handoff.to : current;
    if (at < active.startAt || active.ended || at >= active.endAt) return 'preparing';
    const requestedAvailable = config.groups[pressure.target].some(track => !failed.has(track.id));
    return active.group === pressure.target || requestedAvailable ? 'playing' : 'degraded';
  }

  function getState() {
    const code = status();
    const presented = handoff?.at <= (context?.currentTime ?? -1) ? handoff.to : current;
    const nextTrackPending = Boolean(nextTrackFrom);
    return { status: code, message: nextTrackPending ? 'Next track queued.' : messages[code],
      volume: config?.selected === false ? 0 : volume,
      target: pressure.target, pressureReason: pressure.reason, mode: pressure.mode,
      context: context?.state ?? 'none', ownsPlayback: Boolean(releaseLock), trackId: presented?.track.id ?? null,
      nextTrackAvailable: !nextTrackPending && canRequestNext(presented, code), nextTrackPending,
      planned: handoff ? { technique: handoff.technique, successorId: handoff.to.track.id,
        startsAt: handoff.at, endsAt: handoff.end, rate: handoff.rate } : null };
  }

  function publish() {
    const state = getState();
    const report = JSON.stringify(state);
    if (report === lastReport) return;
    lastReport = report;
    onStatus(state);
  }

  function setMaster() {
    if (!bus || !context) return;
    const at = context.currentTime;
    const parameter = bus.master;
    if (typeof parameter.cancelAndHoldAtTime === 'function') parameter.cancelAndHoldAtTime(at);
    else {
      const fraction = masterFadeEnd > at ? 1 - (masterFadeEnd - at) / silenceRamp : 1;
      parameter.cancelScheduledValues(at);
      parameter.setValueAtTime(masterFrom + (masterTo - masterFrom) * Math.max(0, fraction), at);
    }
    masterFrom += (masterTo - masterFrom) * Math.min(1, Math.max(0, 1 - (masterFadeEnd - at) / silenceRamp));
    masterTo = volume;
    parameter.linearRampToValueAtTime(volume, at + silenceRamp);
    masterFadeEnd = at + silenceRamp;
  }
  let masterFrom = 0;
  let masterTo = 0;

  function onContextState(event) {
    if (disposed || event?.target && event.target !== context) return;
    if (context?.state === 'closed') {
      discardDecks();
      releaseOwnership();
      context = null;
      bus?.disconnect();
      bus = null;
      graphError = false;
      blocked = true;
    } else if (context?.state === 'running') {
      const expiredLease = interruptedAt !== null && now() - interruptedAt >= interruptedLease;
      if (expiredLease && releaseLock) {
        discardDecks();
        releaseOwnership();
      }
      everRunning = true;
      blocked = false;
      interruptedAt = null;
      acquireOwnership();
    } else if (everRunning && interruptedAt === null) {
      interruptedAt = now();
    }
    tick();
  }

  function attemptResume(gesture) {
    if (disposed || !volume || !locks || configError || config?.selected === false) return;
    if (context?.state === 'running' || (gesture && now() - gestureAttempt < 120)) return;
    if (!gesture && resumeAttempt !== -Infinity) return;
    if (!context) {
      let candidate;
      try {
        candidate = contextFactory();
        const candidateBus = makeMusicBus(candidate);
        context = candidate;
        bus = candidateBus;
        context.addEventListener('statechange', onContextState);
        setMaster();
      } catch {
        void candidate?.close().catch(() => {});
        graphError = true;
        publish();
        return;
      }
    }
    graphError = false;
    resumeAttempt = now();
    if (gesture) gestureAttempt = resumeAttempt;
    // Call resume within the original slider event. Some browsers keep the promise
    // pending until allowed, so statechange also drives recovery.
    blocked = context.state !== 'running';
    try {
      const resuming = context;
      const settled = () => { if (resuming === context) onContextState(); };
      void Promise.resolve(resuming.resume()).then(settled, settled);
    } catch {
      publish();
    }
  }

  function prepareConfig() {
    if (configRequest || disposed) return;
    const deadline = withDeadline(lifetime.signal, 8000);
    configRequest = Promise.resolve().then(async () => {
      const response = await fetchAsset(fetchFile, configUrl, deadline.signal).catch(() => null);
      if (isSharedDjManifest(response)) {
        return parseServedManifest(response);
      }
      let local = null;
      try {
        local = await readLocalManifest(deadline.signal);
      } catch (error) {
        // Browsers with site storage disabled can still use the owner's served manifest.
        if (!['SecurityError', 'InvalidStateError', 'NotAllowedError'].includes(error?.name)) throw error;
      }
      deadline.signal.throwIfAborted();
      if (local !== null) {
        void response?.body?.cancel().catch(() => {});
        const parsed = validateDjConfig(local);
        localLibrary = true;
        return parsed;
      }
      if (!response) throw new Error('Music manifest is unavailable');
      return parseServedManifest(response, {stockLoudness:true});
    })
      .then(parsed => {
        if (disposed) return;
        config = parsed;
        if (config.selected && startRequested && volume) {
          acquireOwnership();
          attemptResume(false);
        } else if (!config.selected) {
          context?.removeEventListener('statechange', onContextState);
          void context?.close().catch(() => {});
          bus?.disconnect();
          context = null;
          bus = null;
        }
        tick();
      }).catch(() => {
        if (!disposed) {
          configError = true;
          context?.removeEventListener('statechange', onContextState);
          void context?.close().catch(() => {});
          bus?.disconnect();
          context = null;
          bus = null;
          publish();
        }
      }).finally(deadline.clear);
  }

  function discardDecks() {
    analysisLifetime.abort();
    analysisLifetime = new AbortController();
    bus?.meter.reset();
    ordinaryTracks = 0;
    loading?.controller.abort();
    loading = null;
    standby = null;
    nextTrackFrom = null;
    handoff?.to.close();
    handoff = null;
    current?.close();
    current = null;
  }

  function releaseOwnership() {
    lockRequest?.abort();
    lockRequest = null;
    releaseLock?.();
    releaseLock = null;
  }

  function acquireOwnership() {
    if (releaseLock || lockRequest || disposed || pageCached || !volume || !config?.selected || !locks ||
        lockError || context?.state !== 'running') return;
    const controller = new AbortController();
    lockRequest = controller;
    let request;
    try {
      request = locks.request(lockName, { signal: controller.signal }, async lock => {
        if (!lock || controller.signal.aborted || disposed || !volume) return;
        await new Promise(resolve => {
          releaseLock = resolve;
          tick();
        });
      });
    } catch {
      lockRequest = null;
      lockError = true;
      return;
    }
    void Promise.resolve(request).catch(() => {
      if (!controller.signal.aborted) lockError = true;
    }).finally(() => {
      if (lockRequest === controller) lockRequest = null;
      if (!disposed) publish();
    });
  }

  function select(from = current, distinct = false, pickRandom = random) {
    let retainedGroup = from?.group ?? cachedGroup;
    if (retainedGroup && config.fallback[pressure.target].includes(retainedGroup)) retainedGroup = null;
    const groups = new Set([pressure.target, ...(!explicitQuiet ? config.fallback[pressure.target] : [])]);
    if (retainedGroup && !explicitQuiet) groups.add(retainedGroup);
    const options = {current:from?.track,recent,failed,random:pickRandom};
    const pick = tracks => chooseTrack(distinct ? tracks.filter(track => track.id !== from.track.id) : tracks, options);
    for (const group of groups) {
      const interludes = group===pressure.target ? config.interludes[group] : [];
      const due = from?.group===group && ordinaryTracks>=ORDINARY_TRACKS_PER_INTERLUDE;
      const track = (due && pick(interludes)) || pick(config.groups[group]) || pick(interludes);
      if (track) return {track,group};
    }
    return null;
  }

  function canRequestNext(from, code) {
    if (!from || (code !== 'playing' && code !== 'degraded') || browserDocument?.hidden ||
        pageCached || !releaseLock) return false;
    if (handoff && handoff.to !== from && !handoff.to.ended && handoff.to.track.id !== from.track.id) return true;
    return Boolean(select(from, true, () => 0));
  }

  function requestNextTrack() {
    const from = handoff?.at <= (context?.currentTime ?? -1) ? handoff.to : current;
    if (nextTrackFrom || !canRequestNext(from, status())) return false;
    nextTrackFrom = from;
    tick();
    return true;
  }

  async function load(request) {
    const {selection, controller, owner, lease} = request;
    const deadline = withDeadline(controller.signal, trackTimeoutMs);
    const belongs = () => loading === request && owner === context && lease === releaseLock &&
      !controller.signal.aborted && !disposed;
    try {
      const bytes = await untilAbort(() => localLibrary ? readLocalBytes(selection.track, deadline.signal)
        : readResponse(fetchFile, new URL(selection.track.src, configUrl), DJ_AUDIO.maxBytes, deadline.signal), deadline.signal);
      if (!belongs()) return;
      const duration = await untilAbort(() => inspectDuration(bytes, selection.track, deadline.signal), deadline.signal);
      if (!belongs()) return;
      if (!isSupportedTrackDuration(duration)) {
        throw new Error('Unsupported track duration');
      }
      const trackGain = selection.track.loudness
        ? await untilAbort(() => verifiedStockGain(selection.track, bytes), deadline.signal) : 1;
      if (!belongs()) return;
      const buffer = await untilAbort(() => owner.decodeAudioData(bytes.buffer), deadline.signal);
      if (!belongs()) return;
      if (deadline.signal.aborted) throw new Error('Track preparation exceeded its time limit');
      const out = selection.track.out ?? buffer.duration;
      if (!isSupportedTrackDuration(buffer.duration) || buffer.numberOfChannels > DJ_AUDIO.maxChannels ||
          Math.abs(buffer.duration - duration) > 1 || out > buffer.duration + .005 ||
          out - selection.track.in < DJ_AUDIO.minSeconds) throw new Error('Unsupported decoded track bounds');
      const performanceGrid = {grid:null};
      void preparePerformanceGrid(buffer, analysisLifetime.signal)
        .then(grid => { performanceGrid.grid=grid; }).catch(() => {});
      standby = { ...selection, in: selection.track.in, out: Math.min(out, buffer.duration), buffer, performanceGrid,
        trackGain };
    } catch {
      if (belongs()) failed.set(selection.track.id, now() + retryDelay);
    } finally {
      deadline.clear();
      if (loading === request) {
        loading = null;
        if (!disposed) tick();
      }
    }
  }

  function remember(deck) {
    cachedGroup = deck.group;
    ordinaryTracks = deck.track.country || deck.track.genres.length ? 0 :
      Math.min(ORDINARY_TRACKS_PER_INTERLUDE,ordinaryTracks+1);
    const id = deck.track.id;
    const previous = recent.indexOf(id);
    if (previous >= 0) recent.splice(previous, 1);
    recent.unshift(id);
    recent.splice(5);
  }

  function startDeck(incoming, at) {
    const deck = makeDeck(context, bus, incoming, { at, offset: incoming.in, rate: 1, initialGain: 0 });
    try {
      deck.gain.setValueAtTime(0, at);
      deck.gain.linearRampToValueAtTime(1, at + Math.min(1.25, (deck.endAt - at) / 3));
      fadeEnd(deck);
    } catch (error) {
      deck.close();
      throw error;
    }
    current = deck;
    remember(deck);
    attachEnded(deck);
  }

  function attachEnded(deck) {
    deck.source.onended = () => {
      deck.ended = true;
      tick();
    };
  }

  function tickAudio() {
    if (!releaseLock || !volume || context?.state !== 'running') return;
    const at = context.currentTime;
    const presented = handoff?.at <= at ? handoff.to : current;
    if (nextTrackFrom && presented && !presented.ended && at > presented.startAt &&
        at < presented.endAt && presented.track.id !== nextTrackFrom.track.id) nextTrackFrom = null;
    if (handoff) {
      if (at < handoff.tail) return;
      current.close();
      current = handoff.to;
      handoff = null;
      remember(current);
    }
    if (current && (current.ended || at >= current.endAt)) {
      current.close();
      current = null;
    }
    for (const [id, expires] of failed) {
      if (now() >= expires) failed.delete(id);
    }
    let selection = nextTrackFrom ? select(nextTrackFrom, true) : null;
    if (nextTrackFrom && !selection) nextTrackFrom = null;
    selection ??= select();
    if (nextTrackFrom && standby?.track.id === nextTrackFrom.track.id) standby = null;
    if (standby && standby.target !== pressure.target) {
      if (!selection || standby.track.id !== selection.track.id) standby = null;
      else standby = { ...standby, group: selection.group, target: pressure.target };
    }

    if (standby && !current) {
      const incoming = standby;
      standby = null;
      try { startDeck(incoming, at + DJ_AUDIO.lead); }
      catch { failed.set(incoming.track.id, now() + retryDelay); }
      return;
    }
    const changing = selection && selection.group !== current?.group;
    if (standby && current && standby.track.id === current.track.id) {
      const remaining = current.endAt - at;
      if (remaining <= naturalPlanAhead && remaining >= DJ_AUDIO.lead) {
        const incoming = standby;
        standby = null;
        try {
          handoff = scheduleSequential(context, bus, incoming, current.endAt, 'sequential-repeat');
          attachEnded(handoff.to);
        } catch {
          failed.set(incoming.track.id, now() + retryDelay);
        }
      }
      return;
    }
    const earlyHandoff = changing || Boolean(nextTrackFrom);
    if (standby && current && (earlyHandoff || current.endAt - at <= naturalPlanAhead)) {
      const plan = planHandoff(current, standby, at, earlyHandoff);
      if (plan.at - at <= DJ_AUDIO.maxBoundaryWait) {
        const incoming = standby;
        standby = null;
        try {
          handoff = scheduleHandoff(context, bus, current, incoming, plan);
          attachEnded(handoff.to);
        } catch {
          failed.set(incoming.track.id, now() + retryDelay);
        }
      }
      return;
    }
    if (loading || standby || !selection) return;
    if (!current || earlyHandoff || current.endAt - at <= decodeAhead) {
      if (current?.track.id === selection.track.id) {
        standby = { ...selection, in: selection.track.in, out: selection.track.out ?? current.buffer.duration,
          buffer: current.buffer, performanceGrid: current.performanceGrid, trackGain:current.trackGain, target: pressure.target };
      } else {
        const controller = new AbortController();
        const request = {controller, owner:context, lease:releaseLock,
          selection:{...selection, target:pressure.target}};
        loading = request;
        void load(request);
      }
    }
  }

  function setDuck(value){
    if(duckAmount===value)return;
    duckAmount=value;
    if(bus&&context){
      const parameter=bus.duck;
      if(parameter.setTargetAtTime)parameter.setTargetAtTime(value,context.currentTime,value<1?.045:.24);
      else parameter.value=value;
    }
  }
  function duckFor(ms){
    if(disposed||!Number.isFinite(ms)||ms<=0||!volume||!releaseLock)return;
    duckUntil=Math.max(duckUntil,now()+Math.min(ms,4000));setDuck(.58);
  }
  function clearDuck(){duckUntil=-Infinity;setDuck(1);}
  // A standby selection has no voice. During a crossfade both decks play,
  // and their complementary gain ramps cross at the midpoint on the audio clock.
  function audibleDeck() {
    if (disposed || pageCached || browserDocument?.hidden || !volume || !releaseLock ||
        context?.state !== 'running' || !current) return null;
    const at = context.currentTime;
    const outgoing = !current.ended && at > current.startAt && at < current.endAt &&
      (!handoff || at < handoff.end);
    const incoming = handoff?.to;
    if (incoming && !incoming.ended && at > incoming.startAt && at < incoming.endAt &&
        (!outgoing || at >= handoff.at + (handoff.end - handoff.at) / 2)) return incoming;
    return outgoing ? current : null;
  }
  function getAudibleTrack() { return audibleDeck()?.audibleTrack ?? null; }
  function getPerformancePlayback({includeUntagged=false}={}) {
    const deck=audibleDeck();
    const grid=deck?.performanceGrid?.grid, genre=deck?.track.performanceGenre[deck.group]??null;
    if (!grid || (!genre&&!includeUntagged)) return null;
    const time=context.currentTime, position=deck.positionAt(time);
    const evidence=grid.ranges.find(range=>position>=range.start && position<range.end);
    if (!evidence) return null;
    return {trackId:deck.track.id,deckId:deck.occurrence,genre,position,
      beat:(position-grid.origin)*grid.bpm/60,bpm:grid.bpm*deck.rateAt(time),
      beatsRemaining:Math.max(0,(Math.min(evidence.end,deck.out)-position)*grid.bpm/60),
      confidence:evidence.confidence,playing:true};
  }
  function sampleMusicPulse(eligible) {
    if (!bus) return 0;
    return eligible && audibleDeck() ? bus.meter.sample() : bus.meter.reset();
  }
  function getBeatPhase(){
    if(!volume||!releaseLock||context?.state!=='running'||handoff||!current||!current.track.timing)return null;
    const at=context.currentTime;
    if(at<current.startAt||at>=current.endAt||current.ended)return null;
    const {bpm,downbeat}=current.track.timing;
    const beats=(current.positionAt(at)-downbeat)*bpm/60;
    return {phase:((beats%1)+1)%1,bpm,trackId:current.track.id};
  }
  function cancelPendingPressure() {
    if (disposed) return;
    if (loading && loading.selection.group !== 'calm') {
      const obsolete = loading;
      loading = null;
      obsolete.controller.abort();
    }
    if (standby && standby.group !== 'calm') standby = null;
    if (handoff && handoff.to.group !== 'calm') {
      try {
        if (handoff.cancelBefore(context?.currentTime)) handoff = null;
      } catch {
        // If the browser can no longer amend the outgoing stop, let the
        // already committed transition finish rather than stop both decks.
      }
    }
  }
  function tick() {
    if (disposed) return;
    if(now()>=duckUntil)clearDuck();
    pressure = energy.update(now());
    if (explicitQuiet) {
      pressure = {...pressure, target:'calm'};
      cancelPendingPressure();
    }
    acquireOwnership();
    const interruptedTooLong = interruptedAt !== null && now() - interruptedAt >= interruptedLease;
    if (releaseLock && (interruptedTooLong ||
        (volume === 0 && (context?.state !== 'running' || context.currentTime >= masterFadeEnd)))) {
      discardDecks();
      releaseOwnership();
    }
    tickAudio();
    publish();
  }

  function setVolume(value) {
    if (!Number.isFinite(value) || disposed || config?.selected === false) return getState().volume;
    const next = Math.min(1, Math.max(0, value));
    if (next !== volume) {
      volume = next;
      if (!volume) {
        nextTrackFrom = null;
        bus?.meter.reset();
      }
      try { storage?.setItem(volumeKey, String(volume)); } catch {}
      setMaster();
    }
    if (volume) {
      prepareConfig();
      acquireOwnership();
    } else if (!releaseLock) releaseOwnership();
    tick();
    return volume;
  }

  function unlock() {
    if (disposed || !volume) return;
    startRequested = true;
    prepareConfig();
    acquireOwnership();
    attemptResume(true);
    publish();
  }

  function start() {
    if (disposed) return;
    startRequested = true;
    prepareConfig();
    if (config) {
      acquireOwnership();
      attemptResume(false);
    }
    tick();
  }

  function pageHide(event) {
    if (!event.persisted) return;
    pageCached = true;
    discardDecks();
    releaseOwnership();
  }
  function pageShow() {
    if (!pageCached) return;
    pageCached = false;
    tick();
  }

  const heartbeat = setInterval(tick, tickInterval);
  heartbeat.unref?.();
  browserDocument?.addEventListener('visibilitychange', tick);
  browserDocument?.defaultView?.addEventListener('pagehide', pageHide);
  browserDocument?.defaultView?.addEventListener('pageshow', pageShow);
  return {
    start, observe(value, options) {
      if (disposed) return false;
      const accepted = energy.observe(value, now(), options);
      if (accepted) {
        if (value !== null) explicitQuiet = ['paused', 'stopped'].includes(value.state);
        tick();
      }
      return accepted;
    },
    unlock, setVolume, requestNextTrack, getState, getVolume: () => getState().volume,duckFor,clearDuck,
    getBeatPhase,getAudibleTrack,getPerformancePlayback,sampleMusicPulse,cancelPendingPressure,
    dispose() {
      if (disposed) return;
      disposed = true;
      clearInterval(heartbeat);
      browserDocument?.removeEventListener('visibilitychange', tick);
      browserDocument?.defaultView?.removeEventListener('pagehide', pageHide);
      browserDocument?.defaultView?.removeEventListener('pageshow', pageShow);
      lifetime.abort();
      discardDecks();
      context?.removeEventListener('statechange', onContextState);
      bus?.disconnect();
      void context?.close().catch(() => {});
      releaseOwnership();
      context = null;
      bus = null;
    }
  };
}
