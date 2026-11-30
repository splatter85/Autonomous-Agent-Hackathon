import {DJ_GROUPS, MUSIC_FOLDER_LIMIT, MUSIC_LIBRARY_LIMIT, MUSIC_TAGS, PERFORMANCE_GENRES, readTagSelection} from './music-tags.mjs';
export {DJ_GROUPS} from './music-tags.mjs';
export const isSharedDjManifest = response => response?.ok &&
  response.headers.get('X-Workshop-Music-Library') === 'shared-v1';
export const DJ_POLICY = Object.freeze({
  maxPending: 10000, maxTtl: 60000, staleGrace: 8000,
  riseRamp: 8000, riseHigh: 15000, fallHigh: 20000, fallRamp: 20000, dwell: 30000,
  highPending: 4, drainPending: 2, neutral: 'calm'
});

const scopes = new Set(['live', 'demo', 'replay']);
const workStates = new Set(['idle', 'active', 'paused', 'stopped', 'unavailable', 'unknown', 'disconnected']);
const explicitQuiet = new Set(['paused', 'stopped', 'unavailable', 'unknown', 'disconnected']);
const idPattern = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;
const sourcePattern = /^music\/(?:[A-Za-z0-9_-]{1,64}\/){0,3}[A-Za-z0-9_-][A-Za-z0-9_.-]{0,87}\.(?:wav|mp3|m4a|aac|ogg|opus|flac)$/i;
const stockIdPattern = /^local-[A-Za-z0-9_-]{43}$/;
const labelPattern = /[\p{Cc}\p{Cf}<>]/u;
const finiteBetween = (value, min, max) => Number.isFinite(value) && value >= min && value <= max;

export function createWorkloadEnergy(policy = DJ_POLICY) {
  let target = policy.neutral;
  let fact = null;
  const watermarks = new Map();
  let identity = null;
  let expires = -Infinity;
  let uncertaintyAt = null;
  let intent = null;
  let targetSince = -Infinity;

  function observe(value, now, { allowScopeReturn = false } = {}) {
    if (value === null) {
      if (fact) {
        fact = null;
        uncertaintyAt = Math.min(now, expires);
        intent = null;
      }
      return true;
    }
    if (!value || value.version !== 1 || !scopes.has(value.mode) || !workStates.has(value.state) ||
        typeof value.scope !== 'string' || value.scope.length < 1 || value.scope.length > 520 ||
        !Number.isSafeInteger(value.sequence) || value.sequence < 0 ||
        !finiteBetween(value.ttlMs, 1, policy.maxTtl) ||
        !(value.pending === null || (Number.isInteger(value.pending) &&
          finiteBetween(value.pending, 0, policy.maxPending)))) return false;
    const nextIdentity = value.mode + '/' + value.scope;
    const prior = watermarks.get(nextIdentity);
    if (prior !== undefined && (value.sequence <= prior || (identity !== nextIdentity && !allowScopeReturn))) return false;
    if (identity !== nextIdentity) {
      identity = nextIdentity;
      target = policy.neutral;
      targetSince = -Infinity;
      intent = null;
    } else if (!fact || now >= expires) {
      intent = null;
    }
    watermarks.delete(nextIdentity);
    watermarks.set(nextIdentity, value.sequence);
    if (watermarks.size > 32) watermarks.delete(watermarks.keys().next().value);
    fact = { pending: value.pending, state: value.state, mode: value.mode };
    expires = now + value.ttlMs;
    uncertaintyAt = null;
    return true;
  }

  function update(now) {
    if (fact && now >= expires) {
      fact = null;
      uncertaintyAt = expires;
      intent = null;
    }
    let reason = 'unknown';
    let next = target;
    let persistence = 0;
    if (!fact) {
      if (uncertaintyAt === null || now - uncertaintyAt >= policy.staleGrace) next = policy.neutral;
      if (uncertaintyAt !== null) reason = 'stale';
    } else if (explicitQuiet.has(fact.state) || fact.pending === null) {
      reason = explicitQuiet.has(fact.state) ? fact.state : 'unknown';
      next = policy.neutral;
      persistence = policy.staleGrace;
    } else {
      const { pending, state } = fact;
      const working = state === 'active' || pending > 0;
      reason = working ? 'workload' : 'idle';
      if (target === 'calm' && working) {
        next = 'ramp';
        persistence = policy.riseRamp;
      } else if (target === 'ramp' && pending >= policy.highPending) {
        next = 'high';
        persistence = policy.riseHigh;
      } else if (target === 'high' && pending <= policy.drainPending) {
        next = 'ramp';
        persistence = policy.fallHigh;
      } else if (target === 'ramp' && !working) {
        next = 'calm';
        persistence = policy.fallRamp;
      }
    }
    if (next === target) {
      intent = null;
    } else {
      if (intent?.next !== next || intent.reason !== reason) intent = { next, reason, since: now };
      const qualified = reason === 'idle' || reason === 'workload';
      if (now - intent.since >= persistence && (!qualified || now - targetSince >= policy.dwell)) {
        target = next;
        targetSince = now;
        intent = null;
      }
    }
    return { target, reason, mode: fact?.mode ?? null };
  }

  return { observe, update };
}

function readTiming(value) {
  if (!value || !finiteBetween(value.confidence, .9, 1) ||
      !finiteBetween(value.bpm, 55, 180) || !finiteBetween(value.downbeat, 0, 30)) return null;
  const phrase = value.analysis === 'measured-constant-grid-v1' && [4,8,16,32].includes(value.phraseBeats);
  const pulse = value.analysis === 'measured-pulse-grid-v1' && value.phraseBeats === 1 && !value.echoExit;
  if (!phrase && !pulse) return null;
  return { bpm: value.bpm, downbeat: value.downbeat, phraseBeats: value.phraseBeats,
    echoExit: value.echoExit === true };
}

function readTrim(value) {
  if (value === undefined) return { in: 0, out: null };
  if (!value || !finiteBetween(value.in, 0, maxTrackSeconds - 10) ||
      (value.out !== undefined && !finiteBetween(value.out, value.in + DJ_AUDIO.minSeconds, maxTrackSeconds))) {
    throw new Error('Invalid music trim');
  }
  return { in: value.in, out: value.out ?? null };
}

export const DJ_LEVEL = Object.freeze({targetLufs:-18, peakCeilingDbtp:-3, maxAttenuationDb:18});

function readLoudness(value) {
  if (!value || !finiteBetween(value.integratedLufs, -70, 0) ||
      !finiteBetween(value.truePeakDbtp, -70, 6)) return null;
  return {integratedLufs:value.integratedLufs, truePeakDbtp:value.truePeakDbtp};
}

// Target before the existing mix bus. Never boost a quiet or unmeasured track.
// Leave margin for resampling, overlapping audio, the echo tap and other sounds.
export function measuredTrackGain(value) {
  const measured = readLoudness(value);
  if (!measured) return 1;
  const changeDb = Math.max(-DJ_LEVEL.maxAttenuationDb, Math.min(0,
    DJ_LEVEL.targetLufs - measured.integratedLufs, DJ_LEVEL.peakCeilingDbtp - measured.truePeakDbtp));
  return 10 ** (changeDb / 20);
}

export function validateDjConfig(value, {stockLoudness = false} = {}) {
  if (!value || value.version !== 1 || !Array.isArray(value.tracks) || value.tracks.length > MUSIC_LIBRARY_LIMIT ||
      !value.groups || !DJ_GROUPS.every(group => Array.isArray(value.groups[group])) ||
      Object.keys(value.groups).length !== DJ_GROUPS.length) throw new Error('Invalid music configuration');

  const tracks = new Map();
  const sources = new Set();
  for (const track of value.tracks) {
    if (!track || typeof track.id !== 'string' || !idPattern.test(track.id) || tracks.has(track.id) ||
        typeof track.src !== 'string' || !sourcePattern.test(track.src) ||
        track.src.split('/').some(segment => segment.includes('..')) || sources.has(track.src.toLowerCase()) ||
        typeof track.label !== 'string' || !track.label.trim() || track.label.length > 100 ||
        labelPattern.test(track.label)) throw new Error('Invalid music track entry');
    tracks.set(track.id, { id: track.id, src: track.src, label: track.label.trim(), ...readTrim(track.trim),
      timing: readTiming(track.timing),
      loudness: stockLoudness && stockIdPattern.test(track.id) && track.src === `music/${track.id}.mp3`
        ? readLoudness(track.loudness) : null });
    sources.add(track.src.toLowerCase());
  }

  const tags = Object.fromEntries(MUSIC_TAGS.map(tag => [tag, readTagSelection(value[tag], tracks, tag)]));
  const energyIds = new Set(Object.values(value.groups).flat());
  for (const track of tracks.values()) {
    track.country = tags.country.tracks.includes(track.id);
    track.genres = PERFORMANCE_GENRES.filter(tag => tags[tag].tracks.includes(track.id));
    track.performanceGenre = Object.fromEntries(DJ_GROUPS.map(pace => [pace,
      track.genres.find(tag => energyIds.has(track.id) || tags[tag].during.includes(pace)) ?? null
    ]));
  }
  const groups = {};
  const fallback = {};
  for (const group of DJ_GROUPS) {
    const ids = value.groups[group];
    const alternatives = value.fallback?.[group] ?? [];
    if (ids.length > MUSIC_FOLDER_LIMIT || new Set(ids).size !== ids.length || ids.some(id => !tracks.has(id)) ||
        !Array.isArray(alternatives) || new Set(alternatives).size !== alternatives.length ||
        alternatives.some(other => other === group || !DJ_GROUPS.includes(other))) {
      throw new Error('Invalid music group');
    }
    groups[group] = ids.map(id => tracks.get(id));
    fallback[group] = [...alternatives];
  }
  const tagOnly = Object.fromEntries(MUSIC_TAGS.map(tag => [
    tag, tags[tag].tracks.filter(id => !energyIds.has(id)).map(id => tracks.get(id))
  ]));
  const interludes = {};
  for (const pace of DJ_GROUPS) {
    interludes[pace] = [...new Set(MUSIC_TAGS.filter(tag => tags[tag].during.includes(pace))
      .flatMap(tag => tagOnly[tag]))];
  }
  return {groups, fallback, interludes, countryOnly:tagOnly.country, countryDuring:tags.country.during,
    selected:DJ_GROUPS.some(pace => groups[pace].length > 0 || interludes[pace].length > 0)};
}

export function chooseTrack(tracks, { current, recent, failed, random }) {
  const eligible = tracks.filter(track => !failed.has(track.id));
  const others = eligible.filter(track => track.id !== current?.id);
  const candidates = others.length ? others : eligible;
  return candidates.map(track => {
    const age = recent.indexOf(track.id);
    const compatible = current?.timing && track.timing &&
      Math.abs(current.timing.bpm / track.timing.bpm - 1) <= .04;
    return { track, score: (age === -1 ? 6 : age) + (compatible ? 1 : 0) + random() * .85 };
  }).sort((a, b) => b.score - a.score)[0]?.track ?? null;
}

export function verifyBeatGrid(buffer, position, timing, count) {
  const samples = buffer.getChannelData(0);
  const interval = 60 / timing.bpm;
  const rate = buffer.sampleRate;
  if (position < 0 || count < 4 || (position + interval * (count - 1) + .10) >= buffer.duration) return false;
  function rms(at, duration) {
    const from = Math.max(0, Math.floor(at * rate));
    const to = Math.min(samples.length, Math.floor((at + duration) * rate));
    const step = Math.max(1, Math.floor(rate / 12000));
    let squares = 0;
    let n = 0;
    for (let i = from; i < to; i += step) {
      squares += samples[i] * samples[i];
      n++;
    }
    return n ? Math.sqrt(squares / n) : 0;
  }
  let confirmed = 0;
  for (let beat = 0; beat < count; beat++) {
    const onset = position + beat * interval;
    const on = rms(onset, .052);
    const mid = rms(onset + interval * .43, .08);
    const pre = onset > .045 ? rms(onset - .04, .035) : 0;
    if (on >= .012 && on >= Math.max(mid, pre) * 1.68) confirmed++;
  }
  return confirmed >= Math.ceil(count * .8);
}

function nextBoundary(start, period, after) {
  return start + Math.max(0, Math.ceil((after - start - 1e-7) / period)) * period;
}

export const DJ_AUDIO = Object.freeze({ headroom: .56, lead: .09, fade: 4, endFade: .22, maxBoundaryWait: 9, minPlay: 12,
  maxTempoDifference: .04, minSeconds: 4, maxSeconds: 360, encoderPaddingSeconds: .25,
  maxChannels: 2, sampleRate: 44100, maxBytes: 20 * 1024 * 1024 });
const maxTrackSeconds = DJ_AUDIO.maxSeconds + DJ_AUDIO.encoderPaddingSeconds;

export function isSupportedTrackDuration(seconds) {
  return finiteBetween(seconds, DJ_AUDIO.minSeconds, maxTrackSeconds);
}

export function planHandoff(current, incoming, now, changing) {
  const earliest = now + DJ_AUDIO.lead;
  const natural = Math.max(current.startAt + 1.25, current.endAt - DJ_AUDIO.fade);
  const at = changing ? Math.max(earliest, Math.min(natural, current.startAt + DJ_AUDIO.minPlay))
    : Math.max(earliest, natural);
  // Once the natural fade is due, leave its envelope and trim stop intact.
  if (at >= current.endAt - DJ_AUDIO.endFade) {
    return { technique: 'sequential', at: Math.max(earliest, current.endAt), duration: 0, offset: incoming.in, rate: 1 };
  }
  const duration = Math.min(DJ_AUDIO.fade, current.endAt - at, incoming.out - incoming.in - .5);
  const plain = { technique: 'fade', at, duration: Math.max(.04, duration), offset: incoming.in, rate: 1 };
  if (duration < 2.5 || current.track.id === incoming.track.id || !current.track.timing || !incoming.track.timing) return plain;

  const from = current.track.timing;
  const to = incoming.track.timing;
  const ratio = from.bpm / to.bpm;
  if (Math.abs(ratio - 1) > DJ_AUDIO.maxTempoDifference) return plain;
  const beatSeconds = 60 / from.bpm;
  const beats = Math.max(4, Math.min(12, Math.floor(DJ_AUDIO.fade / beatSeconds)));
  const span = beats * beatSeconds;
  const tempoReturnMedia = ratio === 1 ? 0 : 4 * beatSeconds * (ratio + 1) / 2;
  const gridSearchFrom = Math.max(earliest, current.rateSettledAt, changing ? at : natural - 5);
  const outOffset = nextBoundary(from.downbeat, beatSeconds * from.phraseBeats, current.positionAt(gridSearchFrom));
  const inOffset = nextBoundary(to.downbeat, (60 / to.bpm) * to.phraseBeats, incoming.in);
  const alignedAt = gridSearchFrom + outOffset - current.positionAt(gridSearchFrom);
  if (alignedAt > now + DJ_AUDIO.maxBoundaryWait || alignedAt + span + .03 >= current.endAt ||
      inOffset + span * ratio + tempoReturnMedia + .4 >= incoming.out ||
      !verifyBeatGrid(current.buffer, outOffset, from, beats) ||
      !verifyBeatGrid(incoming.buffer, inOffset, to, beats)) return plain;

  return { technique: from.echoExit && DJ_GROUPS.indexOf(current.group) > DJ_GROUPS.indexOf(incoming.group)
    ? 'beat-eq-echo' : 'beat-eq', at: alignedAt, duration: span, offset: inOffset, rate: ratio, beatSeconds };
}
