import {
  applyObservation, applyObservationBatch, createObservationState, MAX_OBSERVATION_BYTES,
  observationView, recheckpointObservation
} from './observations.js';

const scopeKeys = ['source', 'run', 'worker', 'queue'];
const sourceProfile = 'agent-visualizer.observation-publication.v1';
const maximumLifetimeMs = 300_000;
const futureClockAllowanceMs = 5_000;

function exactFields(value, keys, label) {
  if (!value || typeof value !== 'object' || Array.isArray(value) ||
      Object.keys(value).length !== keys.length || keys.some(key => !Object.hasOwn(value, key))) {
    throw new TypeError('Invalid ' + label);
  }
}

function loopbackOrigin(origin) {
  const url = new URL(origin);
  if (!['http:', 'https:'].includes(url.protocol) || !['127.0.0.1', '[::1]'].includes(url.hostname)) {
    throw new TypeError('Observation publications require numeric loopback');
  }
  return url.origin;
}

function validateSource(source, origin) {
  exactFields(source, ['enabled', 'endpoint', 'provenance', 'producer', 'version', 'scope'], 'source settings');
  if (source.enabled !== true || !['fixture', 'producer'].includes(source.provenance) ||
      typeof source.producer !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(source.producer) ||
      typeof source.endpoint !== 'string' ||
      !/^\/(?:[A-Za-z0-9_-]+\/)*[A-Za-z0-9_.-]+$/.test(source.endpoint) ||
      ['.', '..'].includes(source.endpoint.split('/').at(-1))) {
    throw new TypeError('Invalid pinned observation source');
  }
  createObservationState(source.scope, source.version);
  const url = new URL(source.endpoint, loopbackOrigin(origin));
  return {...source, endpoint: url.pathname, scope: {...source.scope}};
}

function getOptions(signal) {
  return {method: 'GET', mode: 'same-origin', credentials: 'omit', cache: 'no-store',
    referrerPolicy: 'no-referrer', redirect: 'error', signal};
}

async function readBody(response, limit) {
  if (!response.ok || response.redirected) throw new Error('Observation source response unavailable');
  if (!response.headers.get('content-type')?.toLowerCase().startsWith('application/json')) {
    throw new TypeError('Expected JSON observation response');
  }
  if (Number(response.headers.get('content-length')) > limit) throw new RangeError('Observation response exceeds limit');
  const reader = response.body?.getReader();
  if (!reader) throw new Error('Observation response body unavailable');
  const decoder = new TextDecoder('utf-8', {fatal: true});
  let bytes = 0;
  let text = '';
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) return text + decoder.decode();
      bytes += value.byteLength;
      if (bytes > limit) throw new RangeError('Observation response exceeds limit');
      text += decoder.decode(value, {stream: true});
    }
  } catch (error) {
    void reader.cancel().catch(() => {});
    throw error;
  } finally {
    reader.releaseLock();
  }
}

export async function loadObservationSource({fetchImpl = globalThis.fetch,
  origin = globalThis.location?.origin, signal} = {}) {
  if (!origin || !['127.0.0.1', '[::1]'].includes(new URL(origin).hostname)) return null;
  const url = new URL('./observation-source.json', import.meta.url);
  if (url.origin !== loopbackOrigin(origin)) throw new TypeError('Observation setup origin changed');
  const data = JSON.parse(await readBody(await fetchImpl(url.href, getOptions(signal)), 4_096));
  if (data?.enabled === false) {
    exactFields(data, ['enabled'], 'disabled source settings');
    return null;
  }
  return validateSource(data, origin);
}

function utcMillis(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/.test(value)) {
    throw new TypeError('Expected original UTC publication timestamp');
  }
  const time = Date.parse(value);
  const canonical = value.replace(/(\.\d{1,3})?Z$/, (_, fraction = '.') => fraction.padEnd(4, '0') + 'Z');
  if (!Number.isFinite(time) || new Date(time).toISOString() !== canonical) throw new TypeError('Invalid UTC timestamp');
  return time;
}

function workTime(value) {
  if (value === null) return null;
  if (typeof value !== 'string' ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|\+00:00)$/.test(value) ||
      !Number.isFinite(Date.parse(value)) || new Date(value).toISOString().slice(0, 19) !== value.slice(0, 19)) {
    throw new TypeError('Invalid work record UTC timestamp');
  }
  return value;
}

function decodeWorkRecords(records, source) {
  if (source.provenance !== 'producer' || source.version !== 2 || !Array.isArray(records) || records.length > 128) {
    throw new TypeError('Invalid work records');
  }
  const seen = new Set();
  return records.map(record => {
    exactFields(record, ['item', 'receivedAt', 'complete', 'completedAt', 'input', 'output'], 'work record');
    const {item, complete, input, output} = record;
    if (typeof item !== 'string' || !/^[0-9]{1,128}$/.test(item) || seen.has(item) ||
        ![complete, input, output].every(value => typeof value === 'boolean') ||
        (!complete && (record.completedAt !== null || output))) {
      throw new TypeError('Invalid work record identity or artifact availability');
    }
    seen.add(item);
    return {item, receivedAt: workTime(record.receivedAt), complete,
      completedAt: workTime(record.completedAt), input, output};
  });
}

function decodePublication(text, source, now) {
  const publication = JSON.parse(text);
  const fields = ['profile', 'provenance', 'producer', 'generatedAt', 'expiresAt',
    'recheckpoint', 'version', 'scope', 'packets'];
  if (publication && Object.hasOwn(publication, 'workRecords')) fields.push('workRecords');
  if (publication && Object.hasOwn(publication, 'deskTotals')) fields.push('deskTotals');
  if (publication && Object.hasOwn(publication, 'intakeActivity')) fields.push('intakeActivity');
  exactFields(publication, fields, 'observation publication');
  exactFields(publication.scope, scopeKeys, 'publication scope');
  if (publication.profile !== sourceProfile || publication.provenance !== source.provenance ||
      publication.producer !== source.producer || publication.version !== source.version ||
      scopeKeys.some(key => publication.scope[key] !== source.scope[key])) {
    throw new TypeError('Observation source identity changed');
  }
  const generated = utcMillis(publication.generatedAt);
  const expires = utcMillis(publication.expiresAt);
  if (generated > now + futureClockAllowanceMs || expires <= now ||
      expires <= generated || expires - generated > maximumLifetimeMs) {
    throw new RangeError('Observation publication is outside its freshness window');
  }
  if (!Array.isArray(publication.packets) || publication.packets.length === 0 ||
      typeof publication.recheckpoint !== 'boolean' ||
      (publication.recheckpoint && publication.packets[0]?.kind !== 'snapshot')) {
    throw new TypeError('Observation publication requires an evidence batch');
  }
  const workRecords = fields.includes('workRecords') ? decodeWorkRecords(publication.workRecords, source) : null;
  if (fields.includes('deskTotals')) {
    const t=publication.deskTotals, final=publication.packets.at(-1);
    if (source.producer!=='hermes-desk-view'||source.provenance!=='producer'||!publication.recheckpoint||
        final?.kind!=='snapshot'||!t||typeof t!=='object'||Array.isArray(t)||!Object.keys(t).length||
        !Object.entries(t).every(([k,n])=>['received','completed'].includes(k)&&Array.isArray(final.facts?.[k])&&
          Number.isSafeInteger(n)&&n>=final.facts[k].length)) throw new TypeError('Invalid full desk totals');
  }
  let intakeActivity = null;
  if (fields.includes('intakeActivity')) {
    const a = publication.intakeActivity;
    exactFields(a, ['phase','item','observedUntil'], 'Intake activity');
    const deadline = utcMillis(a.observedUntil);
    if (source.producer!=='hermes-desk-view' || source.provenance!=='producer' ||
        !['reading','waiting','checked','flagged'].includes(a.phase) || typeof a.item!=='string' || !/^[0-9]{6,12}$/.test(a.item) ||
        deadline > generated + 22001) throw new TypeError('Invalid Intake activity');
    if(deadline > now) intakeActivity={phase:a.phase,item:a.item,deadline};
  }
  return {...publication, generated, expires, workRecords, intakeActivity};
}

export function createObservationFeed(settings, {
  onUpdate = () => {}, origin = globalThis.location?.origin, fetchImpl = globalThis.fetch,
  now = Date.now, setTimer = setTimeout, clearTimer = clearTimeout, intervalMs = 2_000, timeoutMs = 4_000
} = {}) {
  let source = validateSource(settings, origin);
  if (![intervalMs, timeoutMs].every(value => Number.isFinite(value) && value > 0)) {
    throw new RangeError('Observation feed requires positive polling and timeout durations');
  }
  const url = new URL(source.endpoint, loopbackOrigin(origin));
  let observation = createObservationState(source.scope, source.version);
  let accepted = null;
  let status = 'unavailable';
  let workRecordsCurrent = false;
  let running = false;
  let generation = 0;
  let pending = null;
  let pollTimer = null;
  let expiryTimer = null;
  let settleNext = false;

  function getState() {
    const view = accepted && observationView(observation);
    if (accepted?.deskTotals) for (const [k,n] of Object.entries(accepted.deskTotals)) {
      if(n>view[k])view.itemEvidence[k].complete=false;
      view[k]=n;
    }
    if (accepted?.workRecords) {
      view.workRecords = accepted.workRecords.map(record => ({...record}));
      view.workRecordsQuality = workRecordsCurrent ? 'current' : 'stale';
    }
    if (view && status==='current' && accepted?.intakeActivity?.deadline > now())
      view.intakeActivity = {...accepted.intakeActivity};
    return {view, provenance: source.provenance, status,
      generatedAt: accepted?.generatedAt ?? null, expiresAt: accepted?.expiresAt ?? null};
  }

  function publish(next, cue = null, cues = [], continuedFrom = null, paperCuts = []) {
    status = next;
    // Occurrences are a one-update notification, never returned by a settled read.
    onUpdate({...getState(), cue, cues, continuedFrom, paperCuts});
  }

  function markStale() {
    observation = applyObservation(observation, {kind: 'disconnect'});
    const next = accepted ? 'stale' : 'unavailable';
    const hadCurrentWorkRecords = workRecordsCurrent;
    workRecordsCurrent = false;
    if (status !== next || hadCurrentWorkRecords) publish(next);
  }

  function scheduleExpiry(id) {
    clearTimer(expiryTimer);
    expiryTimer = setTimer(() => {
      if (!running || generation !== id) return;
      if (accepted.expires > now()) scheduleExpiry(id);
      else markStale();
    }, Math.max(0, accepted.expires - now()));
  }

  async function poll(id) {
    if (!running || generation !== id || pending) return;
    const controller = new AbortController();
    const request = {controller, timeout: null};
    pending = request;
    request.timeout = setTimer(() => {
      controller.abort();
      if (running && generation === id) markStale();
    }, timeoutMs);
    try {
      const response = await fetchImpl(url.href, getOptions(controller.signal));
      if (response.url && response.url !== url.href) throw new TypeError('Observation response location changed');
      const text = await readBody(response, MAX_OBSERVATION_BYTES);
      if (!running || generation !== id || controller.signal.aborted) return;
      let data;
      try {
        data = decodePublication(text, source, now());
      } catch (error) {
        // An explicitly pinned Hermes live desk may rotate its run on a
        // requeue or server restart. Re-read the current same-origin settings:
        // a similar name or a newer timestamp in a publication is not proof.
        const deskKey = run => /^hd-([0-9a-f]{24})-g[0-9a-f]{16}(?:-r[0-9]{1,20})?$/.exec(run)?.[1];
        const candidate = JSON.parse(text);
        const key = deskKey(source.scope.run);
        if (!key || source.producer !== 'hermes-desk-view' || source.provenance !== 'producer' ||
            source.endpoint !== '/observations.json' || candidate.scope?.run === source.scope.run ||
            deskKey(candidate.scope?.run) !== key) throw error;
        const configUrl = new URL('/prototype/observation-source.json', url.origin);
        const response = await fetchImpl(configUrl.href, getOptions(controller.signal));
        if (response.url && response.url !== configUrl.href) throw error;
        const config = validateSource(JSON.parse(await readBody(response, 4096)), origin);
        if (!running || generation !== id || controller.signal.aborted) return;
        if (config.endpoint !== source.endpoint || config.provenance !== source.provenance ||
            config.producer !== source.producer || config.version !== source.version ||
            scopeKeys.some(k => k !== 'run' && source.scope[k] !== config.scope[k])) throw error;
        data = decodePublication(text, config, now());
        if (!data.recheckpoint || data.packets.at(-1)?.kind !== 'snapshot' ||
            (accepted && data.generated <= accepted.generated)) throw error;
        const fresh = createObservationState(config.scope, config.version);
        const verified = applyObservationBatch(fresh, data.packets, {collectCues:false});
        if (!verified.synchronized || verified.cursor !== data.packets.at(-1).seq) throw error;
        clearTimer(expiryTimer);
        source = config; observation = fresh; accepted = null; workRecordsCurrent = false;
        publish('connecting'); // discard old desk props and callbacks before the quiet new checkpoint
      }
      if (accepted && (data.generated < accepted.generated ||
          (data.generated === accepted.generated && text !== accepted.text))) {
        throw new RangeError('Observation publication moved backward or changed a retained heartbeat');
      }
      if (!accepted && data.packets[0]?.kind !== 'snapshot') {
        throw new TypeError('Observation publication requires a baseline snapshot');
      }
      let packets = data.packets;
      // A retained producer tail can begin before our deliberately compacted
      // checkpoint. Skip that prefix only with the same boundary snapshot;
      // the reducer still validates it against the retained facts.
      if (data.recheckpoint && packets[0].seq < observation.replayFloor) {
        const boundary = packets.findIndex(packet =>
          packet.kind === 'snapshot' && packet.seq === observation.replayFloor);
        if (boundary < 0) throw new RangeError('Retained publication omits the reader checkpoint');
        packets = packets.slice(boundary);
      }
      let next = observation;
      // A sleeping tab/process can wake before an already-due expiry timer.
      // Catch up to facts without portraying missed actions as new work.
      let collectCues = !!accepted && accepted.expires > now() && !settleNext &&
        status === 'current' && observation.synchronized;
      if (data.recheckpoint && packets[0].seq > (observation.cursor ?? -1)) {
        next = recheckpointObservation(observation, packets[0]);
        collectCues = false; // A covering jump is catch-up, not a current arrival.
      }
      let paperCuts = [];
      next = applyObservationBatch(next, packets, {collectCues,
        onPaperCuts:source.provenance === 'producer' ? cuts => {paperCuts = cuts;} : undefined});
      // Late capture for an already completed item may establish a count but
      // must not play an arrival after the sheet has already gone out. A first
      // receipt + completion in one publication still animates both in order.
      const priorDone = collectCues ? new Set(observationView(observation).completedItems ?? []) : null;
      const cues = collectCues ? next.cues.filter(cue => !priorDone.has(cue.item)) : [];
      const continuedFrom = next.continuedFrom;
      const lastPacket = packets.at(-1);
      if (data.recheckpoint && lastPacket.kind === 'snapshot' && lastPacket.seq === next.cursor) {
        next = recheckpointObservation(next, lastPacket, {allowCurrent: true});
      }
      const watermark = data.packets.reduce((last, packet) =>
        packet.kind === 'disconnect' ? last : Math.max(last, packet.seq), -1);
      if (next.cursor === null || watermark < observation.floor) {
        throw new RangeError('Observation publication does not cover the retained evidence watermark');
      }
      observation = next;
      accepted = {text, generated: data.generated, expires: data.expires,
        generatedAt: data.generatedAt, expiresAt: data.expiresAt, workRecords: data.workRecords,deskTotals:data.deskTotals,
        intakeActivity: data.intakeActivity};
      settleNext = false;
      workRecordsCurrent = next.synchronized && data.workRecords !== null;
      scheduleExpiry(id);
      const nextStatus = !next.synchronized || Object.values(next.quality).includes('stale') &&
        !Object.values(next.quality).includes('current') ? 'stale' : 'current';
      publish(nextStatus, nextStatus === 'current' ? (cues[0] ?? null) : null,
        nextStatus === 'current' ? cues : [], nextStatus === 'current' ? continuedFrom : null,
        nextStatus === 'current' ? paperCuts : []);
    } catch {
      if (running && generation === id) markStale();
    } finally {
      clearTimer(request.timeout);
      if (pending === request) {
        pending = null;
        // Stop/start can request a fresh poll, but the prior fetch must finish aborting first.
        if (running) pollTimer = setTimer(() => void poll(generation), generation === id ? intervalMs : 0);
      }
    }
  }

  function start() {
    if (running) return;
    running = true;
    generation += 1;
    publish('connecting');
    void poll(generation);
  }

  function stop() {
    if (!running) return;
    running = false;
    generation += 1;
    clearTimer(pollTimer);
    clearTimer(expiryTimer);
    if (pending) {
      clearTimer(pending.timeout);
      pending.controller.abort();
    }
    observation = applyObservation(observation, {kind: 'disconnect'});
    workRecordsCurrent = false;
    status = accepted ? 'stale' : 'unavailable';
  }

  function resumePresentation() {
    if (!running) return;
    settleNext = true;
    if (accepted && accepted.expires <= now()) markStale();
    if (!pending) {
      clearTimer(pollTimer);
      void poll(generation);
    }
  }

  return {start, stop, getState, resumePresentation};
}
