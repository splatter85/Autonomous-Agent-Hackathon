import {parseCapture} from './receiving-arrivals.mjs';
// Reducer for a supplied, sanitized export. It has no clock, network, storage or DOM.
const scopeFields = ['source', 'run', 'worker', 'queue'];
const sets = ['received', 'completed', 'reviews', 'dispatched', 'delivered'];
const roles = ['director', 'continuity'];
const v1Fields = [...sets, ...roles, 'activity'];
const fields = [...v1Fields, 'workerQueue', 'assignmentOrigins'];
const labels = {
  assigned: 'Assigned', working: 'Working', reviewing: 'Reviewing', waiting: 'Waiting',
  'waiting.input': 'Waiting for input', 'waiting.approval': 'Waiting for approval',
  'waiting.dependency': 'Waiting on dependency', completed: 'Completed', failed: 'Failed',
  stopped: 'Stopped', 'stopped.owner': 'Stopped by owner', canceled: 'Canceled', idle: 'Idle'
};
const eventFields = {
  received: ['item'], completed: ['item'], dispatched: ['item', 'transfer'],
  delivered: ['item', 'transfer'], 'review.open': ['review'], 'review.closed': ['review'],
  role: ['role', 'active'], activity: ['value']
};
const queueEvents = ['queue.enter', 'queue.leave', 'queue.claim'];
const busyPhases = ['assigned', 'working', 'reviewing', 'waiting', 'waiting.input', 'waiting.approval', 'waiting.dependency'];
export const MAX_OBSERVATION_BYTES = 2_000_000;
export const MAX_OBSERVATION_PACKETS = 2048;
export const MAX_OBSERVATION_IDENTITIES = 2048;
export const MAX_OBSERVATION_WITNESS_MEMBERS = 16_384;

export class ObservationCapacityError extends RangeError {}
export class ObservationReplayError extends RangeError {}

function record(value, allowed, name) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new TypeError('Expected ' + name + ' object');
  for (const key of Object.keys(value)) {
    if (!allowed.includes(key)) throw new TypeError('Unexpected field in ' + name);
  }
}

function identifier(value) {
  if (typeof value !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(value)) {
    throw new TypeError('Expected a sanitized identifier');
  }
  return value;
}

function boolean(value) {
  if (typeof value !== 'boolean') throw new TypeError('Expected a boolean');
  return value;
}

function sequence(value) {
  if (!Number.isSafeInteger(value) || value < 0) throw new TypeError('Expected a nonnegative sequence');
  return value;
}

function activity(value) {
  record(value, ['phase', 'item'], 'activity');
  if (typeof value.phase !== 'string' || !Object.hasOwn(labels, value.phase)) throw new TypeError('Unknown activity');
  if (value.phase === 'idle' && value.item != null) throw new TypeError('Idle has no active item');
  return {phase: value.phase, item: value.item == null ? null : identifier(value.item)};
}

// An authoritative, item-keyed snapshot facet. Metadata alone cannot add a work row.
function assignmentOrigins(value) {
  if (!Array.isArray(value)) throw new TypeError('Expected assignment origins');
  if (value.length > MAX_OBSERVATION_IDENTITIES) throw new ObservationCapacityError('Too many assignment origins');
  const ids = new Set();
  const origins = value.map(raw => {
    record(raw, ['item', 'email', 'sender', 'source'], 'assignment origin');
    const item = identifier(raw.item);
    if (ids.has(item)) throw new TypeError('Duplicate assignment origin');
    ids.add(item);
    const entry = {item};
    for (const key of ['email', 'sender', 'source']) {
      if (!Object.hasOwn(raw, key)) continue;
      const label = raw[key];
      if (typeof label !== 'string' || !label || label !== label.trim() ||
        label.length > (key === 'email' ? 254 : 120) || /[\p{Cc}\p{Cf}<>\u2028\u2029]/u.test(label) ||
        (key === 'email' && !/^[^\s@]+@[^\s@]+$/u.test(label))) {
        throw new TypeError('Expected a sanitized assignment ' + key);
      }
      entry[key] = label;
    }
    if (Object.keys(entry).length === 1) throw new TypeError('Assignment origin has no evidence');
    return entry;
  });
  return origins.sort((a, b) => a.item < b.item ? -1 : a.item > b.item ? 1 : 0);
}

function snapshotValue(field, value) {
  if (field === 'assignmentOrigins') return assignmentOrigins(value);
  if (field === 'workerQueue') return workerQueue(value);
  if (field === 'activity') return activity(value);
  if (roles.includes(field)) return boolean(value);
  if ((field === 'received' || field === 'completed') && !Array.isArray(value)) {
    record(value, ['total'], field);
    return sequence(value.total);
  }
  if (!Array.isArray(value)) throw new TypeError('Expected an authoritative identity list for ' + field);
  if (value.length > MAX_OBSERVATION_IDENTITIES) throw new ObservationCapacityError('Too many observation identities');
  const members = new Set(value.map(identifier));
  if (members.size !== value.length) throw new TypeError('Duplicate snapshot identity in ' + field);
  return members;
}

function queueEntry(value) {
  record(value, ['submission', 'item', 'revision'], 'worker queue entry');
  return {submission: identifier(value.submission), item: identifier(value.item), revision: sequence(value.revision)};
}

function workerQueue(value) {
  record(value, ['queueId', 'pending'], 'worker queue');
  const queueId = identifier(value.queueId);
  if (!Array.isArray(value.pending)) throw new TypeError('Expected worker queue pending entries');
  if (value.pending.length > MAX_OBSERVATION_IDENTITIES) throw new ObservationCapacityError('Too many observation identities');
  const pending = new Map();
  for (const raw of value.pending) {
    const entry = queueEntry(raw);
    if (pending.has(entry.submission)) throw new TypeError('Duplicate worker queue submission in snapshot');
    pending.set(entry.submission, entry);
  }
  return {queueId, pending};
}

function sameEntry(first, second) {
  return first?.submission === second?.submission && first?.item === second?.item &&
    first?.revision === second?.revision;
}

function sameQueue(first, second) {
  if (first.queueId !== second.queueId || first.pending.size !== second.pending.size) return false;
  const otherEntries = second.pending.values();
  for (const entry of first.pending.values()) {
    if (!sameEntry(entry, otherEntries.next().value)) return false;
  }
  return true;
}

export function createObservationState(scope, version = 1) {
  if (version !== 1 && version !== 2) throw new TypeError('Expected observation version 1 or 2');
  record(scope, scopeFields, 'scope');
  for (const key of scopeFields) identifier(scope[key]);
  const facts = Object.fromEntries(fields.map(field => [field, null]));
  const quality = Object.fromEntries(fields.map(field => [field, 'unavailable']));
  const observed = Object.fromEntries(['received', 'completed', 'dispatched', 'delivered'].map(key => [key, new Map()]));
  return {scope: {...scope}, version, observed, cursor: null, snapshotCursor: null, floor: 0, synchronized: false, facts, quality,
    asOf: {...facts}, recorded: new Map(), cuts: new Map(), cumulativeCuts: new Map(), identities: new Set(),
    witnessMembers: 0, transferItems: new Map(), archivedTransfers: new Map(), queueArchive: null,
    replayFloor: 0, cue: null, latestEventSeq: null, snapshotBase: new Set()};
}

function retainIdentity(state, namespace, id) {
  if (id == null) return;
  state.identities.add(namespace + ':' + id);
  if (state.identities.size > MAX_OBSERVATION_IDENTITIES) throw new ObservationCapacityError('Too many observation identities');
}

function checkPacketCapacity(state) {
  if (!state.compacting && state.recorded.size + state.cuts.size > MAX_OBSERVATION_PACKETS) {
    throw new ObservationCapacityError('Observation history is full. Reattach using a covering snapshot.');
  }
}

function settleStale(state, floor) {
  state.synchronized = false;
  state.floor = Math.max(state.floor, floor);
  for (const key of fields) {
    if (state.facts[key] !== null) state.quality[key] = 'stale';
  }
}

function total(value) {
  return value instanceof Set ? value.size : value;
}

function equivalent(key, next, last) {
  if (key === 'workerQueue') return sameQueue(next, last);
  if (next instanceof Set && last instanceof Set) {
    if (next.size !== last.size) return false;
    for (const id of next) if (!last.has(id)) return false;
    return true;
  }
  if (key === 'received' || key === 'completed') return total(next) === total(last);
  return JSON.stringify(next) === JSON.stringify(last);
}

function checkCumulativePair(key, older, newer) {
  if (total(older) > total(newer)) throw new TypeError('Cumulative snapshot lost an identity in ' + key);
  if (!(older instanceof Set && newer instanceof Set)) return;
  for (const id of older) {
    if (!newer.has(id)) throw new TypeError('Cumulative snapshot lost an identity in ' + key);
  }
}

function checkObservedCumulative(state, key, seq, fact) {
  let minimum = 0;
  for (const [id, firstSeen] of state.observed[key]) {
    if (firstSeen > seq) continue;
    if (fact instanceof Set && !fact.has(id)) throw new TypeError('Cumulative snapshot lost an identity in ' + key);
    minimum++;
  }
  if (!(fact instanceof Set) && fact < minimum) throw new TypeError('Cumulative total contradicts observed identities');
}

// Cumulative facts persist across partial coverage. A later complete snapshot
// cannot omit something already observed under this scope.
function reconcileCumulative(state, key, next, seq) {
  const observed = state.observed[key];
  const lastTotal = total(state.facts[key]) ?? 0;
  if (total(next) < Math.max(lastTotal, observed.size)) throw new TypeError('Cumulative snapshot lost an identity in ' + key);
  if (next instanceof Set) {
    for (const id of observed.keys()) {
      if (!next.has(id)) throw new TypeError('Cumulative snapshot lost an identity in ' + key);
    }
    for (const id of next) {
      if (!observed.has(id)) observed.set(id, seq);
    }
  } else if (next === observed.size) {
    return new Set(observed.keys());
  }
  return next;
}

function eventField(event) {
  if (queueEvents.includes(event.type)) return 'workerQueue';
  if (event.type === 'role') return event.role;
  if (event.type.startsWith('review.')) return 'reviews';
  return event.type;
}

// An inclusive cut must include the effect of an event at that exact position,
// even when incomplete prior coverage kept its delta out of the displayed facts.
function checkAtCut(event, field, fact) {
  if (!event || eventField(event) !== field) return;
  let agrees;
  if (field === 'reviews') agrees = fact.has(event.review) === (event.type === 'review.open');
  else if (field === 'workerQueue') {
    const entry = fact.pending.get(event.entry.submission);
    agrees = fact.queueId === event.queueId && (event.type === 'queue.enter' ? sameEntry(entry, event.entry) : !entry);
  }
  else if (field === 'activity') agrees = equivalent(field, fact, event.value);
  else if (roles.includes(field)) agrees = fact === event.active;
  else agrees = fact instanceof Set ? fact.has(event.transfer ?? event.item) : fact > 0;
  if (!agrees) throw new TypeError('Snapshot contradicts the observed event at its watermark');
}

// An explicit claim remains attached to its original source position even
// after unrelated deltas advance the presentation watermark.
function rememberCut(state, seq, facts) {
  let cut = state.cuts.get(seq);
  if (!cut) {
    cut = new Map();
    state.cuts.set(seq, cut);
    checkPacketCapacity(state);
  }
  for (const [key, value] of facts) {
    checkAtCut(state.recorded.get(seq), key, value);
    const existing = cut.get(key);
    if (existing !== undefined && !equivalent(key, value, existing)) {
      throw new TypeError('Conflicting snapshot at the same sequence');
    }
    if (existing instanceof Set || (existing !== undefined && !(value instanceof Set))) continue;
    if (value instanceof Set || key === 'workerQueue' || key === 'assignmentOrigins') {
      const members = key === 'workerQueue' ? value.pending : value;
      state.witnessMembers += key === 'assignmentOrigins' ? members.length : members.size;
      if (!state.compacting && state.witnessMembers > MAX_OBSERVATION_WITNESS_MEMBERS) {
        throw new ObservationCapacityError('Observation snapshot history is full. Reattach using a covering snapshot.');
      }
      if (key === 'assignmentOrigins') {
        for (const entry of value) retainIdentity(state, 'item', entry.item);
      } else if (key === 'workerQueue') {
        for (const entry of value.pending.values()) retainQueueEntry(state, entry);
      } else {
        const namespace = key === 'reviews' ? 'review' : ['dispatched', 'delivered'].includes(key) ? 'transfer' : 'item';
        for (const id of value) retainIdentity(state, namespace, id);
      }
    }
    if (key === 'activity') retainIdentity(state, 'item', value.item);
    if (Object.hasOwn(state.observed, key)) {
      checkObservedCumulative(state, key, seq, value);
      if (!state.cumulativeCuts.has(key)) state.cumulativeCuts.set(key, {latest: seq, facts: new Map()});
      const history = state.cumulativeCuts.get(key);
      for (const [position, prior] of history.facts) {
        if (position < seq) checkCumulativePair(key, prior, value);
        if (position > seq) checkCumulativePair(key, value, prior);
      }
      history.facts.set(seq, value);
      history.latest = Math.max(history.latest, seq);
      if (value instanceof Set) {
        const observed = state.observed[key];
        for (const id of value) observed.set(id, Math.min(observed.get(id) ?? seq, seq));
      }
    }
    cut.set(key, value);
  }
}

function snapshot(state, packet) {
  record(packet, ['kind', 'seq', 'facts'], 'snapshot');
  record(packet.facts, state.version === 2 ? fields : v1Fields, 'facts');
  const seq = sequence(packet.seq);
  checkReplayFloor(state, seq);
  const nextFacts = new Map();
  for (const key of fields) {
    const value = packet.facts[key];
    if (value != null) nextFacts.set(key, snapshotValue(key, value));
  }
  rememberCut(state, seq, nextFacts);
  if (seq < state.floor || (state.cursor !== null && seq < state.cursor)) return;
  const extendsSameCut = state.synchronized && state.cursor === seq && state.snapshotCursor === seq;
  if (!extendsSameCut) {
    const contiguous = state.synchronized && seq === state.cursor + 1;
    state.snapshotBase = new Set(contiguous ? fields.filter(key => state.quality[key] === 'current') : []);
  }
  // A same-cut occurrence provides independent evidence for its own facet.
  const occurrence = state.latestEventSeq === seq ? state.recorded.get(seq) : null;
  const eventFacet = occurrence ? eventField(occurrence) : null;
  for (const key of fields) {
    if (!nextFacts.has(key)) {
      if (key === eventFacet && isFullEventFacet(key)) {
        applyEvent(state, occurrence);
        state.asOf[key] = seq;
        continue;
      }
      if ((extendsSameCut || key === eventFacet) && state.quality[key] === 'current' && state.asOf[key] === seq) continue;
      state.quality[key] = state.facts[key] === null ? 'unavailable' : 'stale';
    } else {
      const value = nextFacts.get(key);
      checkAtCut(state.recorded.get(seq), key, value);
      let fact = value;
      if (value instanceof Set) fact = new Set(value);
      if (key === 'workerQueue') fact = {queueId: value.queueId, pending: new Map(value.pending)};
      const next = Object.hasOwn(state.observed, key) ? reconcileCumulative(state, key, fact, seq) : fact;
      if (seq === state.asOf[key] && !equivalent(key, next, state.facts[key])) {
        throw new TypeError('Conflicting snapshot at the same sequence');
      }
      state.facts[key] = next;
      state.quality[key] = 'current';
      state.asOf[key] = seq;
    }
  }
  state.cursor = seq;
  state.snapshotCursor = seq;
  state.floor = seq;
  state.synchronized = true;
}

function eventPayload(packet, version) {
  if (version === 2 && queueEvents.includes(packet.type)) {
    record(packet, ['kind', 'seq', 'type', 'queueKind', 'queueId', 'submission', 'item', 'revision'], 'queue event');
    if (packet.queueKind !== 'worker') throw new TypeError('Only the Worker queue is supported');
    return {type: packet.type, queueId: identifier(packet.queueId), entry: queueEntry({
      submission: packet.submission, item: packet.item, revision: packet.revision
    })};
  }
  if (typeof packet.type !== 'string' || !Object.hasOwn(eventFields, packet.type)) throw new TypeError('Unknown observation type');
  const keys = eventFields[packet.type];
  const hasCapture = version === 2 && packet.type === 'received' && Object.hasOwn(packet, 'capture');
  record(packet, ['kind', 'seq', 'type', ...keys, ...(hasCapture ? ['capture'] : [])], 'event');
  if (packet.type === 'activity') return {type: packet.type, value: activity(packet.value)};
  if (packet.type === 'role') {
    if (!roles.includes(packet.role)) throw new TypeError('Unknown role');
    return {type: packet.type, role: packet.role, active: boolean(packet.active)};
  }
  const payload = Object.fromEntries([['type', packet.type], ...keys.map(key => [key, identifier(packet[key])])]);
  if (hasCapture) payload.capture = parseCapture(packet.capture);
  return payload;
}

function retainQueueEntry(state, entry) {
  retainIdentity(state, 'submission', entry.submission);
  retainIdentity(state, 'item', entry.item);
}

function checkReplayFloor(state, seq) {
  if (seq < state.replayFloor) throw new ObservationReplayError('Observation predates retained history. Request a covering snapshot.');
}

// Validate the Worker queue in source order over the bounded witness window.
// Missing positions drop membership coverage, while stable bindings and
// observed queue exits remain binding across a gap.
function checkQueueHistory(state) {
  if (state.version !== 2) return null;
  const history = new Map();
  for (const [seq, event] of state.recorded) {
    if (queueEvents.includes(event.type)) history.set(seq, {event});
  }
  for (const [seq, cut] of state.cuts) {
    if (cut.has('workerQueue')) history.set(seq, {...history.get(seq), cut: cut.get('workerQueue')});
  }
  let queueId = state.queueArchive?.queueId ?? null;
  const entries = new Map(state.queueArchive?.entries);
  let pending = null;
  let priorSeq = null;
  const admit = (entry, exited, disposition) => {
    const previous = entries.get(entry.submission);
    if (previous && (entry.item !== previous.item || entry.revision < previous.revision ||
      (!exited && previous.exited) || (previous.exited && entry.revision !== previous.revision) ||
      (previous.disposition && disposition && previous.disposition !== disposition))) {
      throw new TypeError('Conflicting Worker queue binding, revision or terminal regression');
    }
    entries.set(entry.submission, {...entry, exited, disposition: disposition ?? previous?.disposition});
  };
  for (const seq of [...history.keys()].sort((a, b) => a - b)) {
    const {event, cut} = history.get(seq);
    const nextQueueId = (event ?? cut).queueId;
    if (queueId !== null && nextQueueId !== queueId) throw new TypeError('Worker queue identity changed within the scope');
    queueId = nextQueueId;
    if (pending && state.recorded.size < seq - priorSeq - 1) pending = null;
    if (pending) {
      for (let i = priorSeq + 1; i < seq; i++) {
        if (!state.recorded.has(i)) {
          pending = null;
          break;
        }
      }
    }
    if (event) {
      const {entry} = event;
      const exited = event.type !== 'queue.enter';
      if (exited && pending && !sameEntry(pending.get(entry.submission), entry) && !entries.get(entry.submission)?.exited) {
        throw new TypeError('Worker queue exit does not match a pending entry');
      }
      admit(entry, exited, exited ? event.type : null);
      if (pending && exited) pending.delete(entry.submission);
      if (pending && !exited) pending.set(entry.submission, entry);
    }
    if (cut) {
      if (pending && state.recorded.has(seq) && !sameQueue(cut, {queueId, pending})) {
        throw new TypeError('Worker queue snapshot contradicts contiguous queue evidence');
      }
      for (const entry of cut.pending.values()) admit(entry, false);
      for (const [id, entry] of entries) {
        if (!entry.exited && !cut.pending.has(id)) entries.set(id, {...entry, exited: true});
      }
      pending = new Map(cut.pending);
    }
    priorSeq = seq;
  }
  return {queueId, entries};
}

function setFact(state, field, value) {
  state.facts[field] = value;
  state.quality[field] = 'current';
}

function isFullEventFacet(field) {
  return field === 'activity' || roles.includes(field);
}

function applyEvent(state, event, previouslyObserved) {
  const {facts, quality} = state;
  switch (event.type) {
    case 'queue.enter':
      if (quality.workerQueue === 'current') {
        const {entry} = event;
        if (!facts.workerQueue.pending.has(entry.submission)) {
          state.cue = {type: 'intake', item: entry.item, submission: entry.submission};
        }
        facts.workerQueue.pending.set(entry.submission, entry);
      }
      break;
    case 'queue.leave':
    case 'queue.claim':
      if (quality.workerQueue === 'current') facts.workerQueue.pending.delete(event.entry.submission);
      break;
    case 'role':
      setFact(state, event.role, event.active);
      break;
    case 'activity':
      setFact(state, 'activity', event.value);
      break;
    case 'received':
    case 'completed':
      if (previouslyObserved) break;
      if (quality[event.type] === 'current') {
        if (facts[event.type] instanceof Set) {
          if (event.type === 'received' && !facts.received.has(event.item)) {
            state.cue = {type:'receipt', item:event.item, capture:event.capture ?? null};
          }
          facts[event.type].add(event.item);
        }
        else quality[event.type] = 'stale'; // An absolute total cannot identify a redelivered item.
      }
      break;
    case 'review.open':
    case 'review.closed':
      if (quality.reviews === 'current') {
        if (event.type === 'review.open') facts.reviews.add(event.review);
        else facts.reviews.delete(event.review);
      }
      break;
    case 'dispatched':
    case 'delivered': {
      const fullHistory = quality.dispatched === 'current' && quality.delivered === 'current';
      const selected = quality.activity === 'current' && facts.activity.item === event.item;
      if (fullHistory && selected && !facts.dispatched.has(event.transfer) && !facts.delivered.has(event.transfer)) {
        state.cue = {type: 'outbound', item: event.item, transfer: event.transfer};
      }
      if (quality[event.type] === 'current') facts[event.type].add(event.transfer);
      break;
    }
  }
}

function reducePacket(state, packet) {
  state.cue = null;
  if (packet?.kind === 'disconnect') {
    record(packet, ['kind'], 'disconnect');
    state.latestEventSeq = null;
    state.snapshotBase.clear();
    settleStale(state, state.floor);
    return;
  }
  if (packet?.kind === 'snapshot') return snapshot(state, packet);
  if (packet?.kind !== 'event') throw new TypeError('Expected snapshot, event or disconnect');
  const seq = sequence(packet.seq);
  checkReplayFloor(state, seq);
  const payload = eventPayload(packet, state.version);
  const earlier = state.recorded.get(seq);
  if (earlier && JSON.stringify(earlier) !== JSON.stringify(payload)) {
    throw new TypeError('Conflicting observations at the same sequence');
  }
  if (earlier) return;
  state.recorded.set(seq, payload);
  state.latestEventSeq = Math.max(state.latestEventSeq ?? seq, seq);
  checkPacketCapacity(state);
  retainIdentity(state, 'item', payload.item ?? payload.value?.item);
  retainIdentity(state, 'review', payload.review);
  retainIdentity(state, 'transfer', payload.transfer);
  if (payload.entry) retainQueueEntry(state, payload.entry);
  if (payload.transfer) {
    const boundItem = state.transferItems.get(payload.transfer);
    if (boundItem !== undefined && boundItem !== payload.item) throw new TypeError('Transfer belongs to a different item');
    state.transferItems.set(payload.transfer, payload.item);
  }
  const field = eventField(payload);
  const observed = state.observed[field];
  const id = payload.transfer ?? payload.item;
  const previouslyObserved = observed?.has(id);
  if (observed) observed.set(id, Math.min(observed.get(id) ?? seq, seq));
  const explicitCut = state.cuts.get(seq)?.get(field);
  if (explicitCut !== undefined) checkAtCut(payload, field, explicitCut);
  const cumulative = state.cumulativeCuts.get(field);
  if (cumulative && seq <= cumulative.latest) {
    for (const [position, fact] of cumulative.facts) {
      if (position < seq) continue;
      checkAtCut(payload, field, fact);
      if (typeof fact === 'number') checkObservedCumulative(state, field, position, fact);
    }
  }
  if (state.cursor !== null && seq <= state.cursor) {
    // An occurrence delivered after its covering partial snapshot can fill
    // its own omitted facet. Set deltas still need a contiguous base.
    const sameCut = state.synchronized && seq === state.cursor && seq === state.snapshotCursor;
    if (sameCut && explicitCut === undefined && (isFullEventFacet(field) || state.snapshotBase.has(field))) {
      state.quality[field] = 'current';
      applyEvent(state, payload, previouslyObserved);
      if (state.quality[field] === 'current') state.asOf[field] = seq;
      state.cue = null;
      return;
    }
    const asOf = state.asOf[field];
    // Cumulative membership is also binding after the occurrence position.
    if (asOf === seq || (observed && asOf !== null && asOf >= seq)) {
      checkAtCut(payload, field, state.facts[field]);
      if (observed && typeof state.facts[field] === 'number') {
        let minimum = 0;
        for (const firstSeen of observed.values()) if (firstSeen <= asOf) minimum++;
        if (state.facts[field] < minimum) throw new TypeError('Cumulative total contradicts observed identities');
      }
    }
    return;
  }
  if (!state.synchronized || seq !== state.cursor + 1) {
    settleStale(state, seq);
    return;
  }
  state.cursor = seq;
  state.floor = seq;
  applyEvent(state, payload, previouslyObserved);
  for (const key of fields) {
    if (state.quality[key] === 'current') state.asOf[key] = seq;
  }
}

/** Each packet belongs to the stream bound at creation. Its source position is its event identity. */
export function applyObservation(previous, packet) {
  return applyObservationBatch(previous, [packet]);
}

/** A bounded batch settles atomically. Only an already-current live feed opts
 * into collecting new, contiguous occurrences; imports and catch-up stay quiet. */
export function applyObservationBatch(previous, packets, {collectCues = false, onPaperCuts} = {}) {
  if (!Array.isArray(packets)) throw new TypeError('Expected a packets array');
  if (packets.length > MAX_OBSERVATION_PACKETS) throw new ObservationCapacityError('Too many observation packets');
  const state = structuredClone(previous);
  const cues = [];
  // Keep the proved intermediate worker states when one poll covers multiple
  // changes. Publish them only after the complete batch passes validation.
  const paperCuts = [];
  let contiguous = previous.synchronized;
  for (const packet of packets) {
    const cursor = state.cursor;
    if (packet?.kind === 'disconnect' || (state.cursor !== null && packet?.seq > state.cursor + 1)) {
      contiguous = false;
    }
    reducePacket(state, packet);
    if (collectCues && contiguous && state.cue) cues.push(state.cue);
    if (onPaperCuts && collectCues && contiguous &&
        (state.cursor > cursor || packet.seq === state.cursor && paperCuts.at(-1)?.cursor === state.cursor)) {
      // A snapshot and occurrence can share one inclusive watermark. Replace
      // its partial view after the second packet has supplied its facets.
      if (paperCuts.at(-1)?.cursor === state.cursor) paperCuts.pop();
      const {facts, quality} = state;
      paperCuts.push({cursor:state.cursor, phase:facts.activity?.phase ?? null,
        activeItem:facts.activity?.item ?? null,
        pending:facts.workerQueue ? [...facts.workerQueue.pending.values()] : null,
        completedItems:facts.completed instanceof Set ? [...facts.completed] : null,
        reviewCount:facts.reviews?.size??null, director:facts.director, continuity:facts.continuity,
        quality:{activity:quality.activity, workerQueue:quality.workerQueue, completed:quality.completed,
          reviews:quality.reviews, director:quality.director, continuity:quality.continuity}});
    }
  }
  checkQueueHistory(state);
  if (packets.length !== 1) state.cue = null;
  state.cues = contiguous ? cues : [];
  state.continuedFrom = collectCues && contiguous ? previous.cursor : null;
  if (onPaperCuts) onPaperCuts(contiguous ? paperCuts : []);
  return state;
}

/**
 * Resume at an explicitly selected, covering checkpoint. Older packets now
 * require resynchronization. Durable item and transfer evidence stays scoped.
 */
export function recheckpointObservation(previous, packet, {allowCurrent = false} = {}) {
  const currentCut = allowCurrent && previous.synchronized &&
    packet?.seq === previous.cursor && packet?.seq === previous.snapshotCursor;
  if (packet?.kind !== 'snapshot' || !Number.isSafeInteger(packet.seq) ||
    (!currentCut && packet.seq <= (previous.cursor ?? -1)) || packet.seq < previous.floor) {
    throw new ObservationReplayError('Expected a covering observation snapshot with a newer cursor');
  }
  const state = structuredClone(previous);
  state.compacting = true;
  reducePacket(state, packet);
  delete state.compacting;
  state.archivedTransfers = transferBindings(state);
  state.queueArchive = checkQueueHistory(state);
  state.replayFloor = packet.seq;
  const cut = state.cuts.get(packet.seq);
  const event = state.recorded.get(packet.seq);
  state.cuts = new Map([[packet.seq, cut]]);
  state.recorded = new Map(event ? [[packet.seq, event]] : []);
  state.cumulativeCuts = new Map();
  state.witnessMembers = 0;
  for (const [field, fact] of cut) {
    if (Object.hasOwn(state.observed, field)) {
      state.cumulativeCuts.set(field, {latest: packet.seq, facts: new Map([[packet.seq, fact]])});
    }
    if (fact instanceof Set) state.witnessMembers += fact.size;
    if (field === 'workerQueue') state.witnessMembers += fact.pending.size;
    if (field === 'assignmentOrigins') state.witnessMembers += fact.length;
  }
  return state;
}

// A numeric total can leave anonymous work even when the export explicitly
// identifies some jobs. Only evidence in the accepted prefix can name a row.
function itemEvidence(state) {
  const recent = {received:new Set(), completed:new Set()};
  if (state.synchronized) {
    for (const [seq, event] of state.recorded) {
      if (seq >= state.snapshotCursor && seq <= state.cursor && Object.hasOwn(recent, event.type)) {
        recent[event.type].add(event.item);
      }
    }
  }
  const evidence = {};
  for (const field of ['received', 'completed']) {
    const items = [];
    let withinTotalCut = true;
    for (const [id, firstSeen] of state.observed[field]) {
      if (state.cursor === null || firstSeen > state.cursor) continue;
      const current = state.synchronized && (state.quality[field] === 'current' || recent[field].has(id));
      items.push({id, quality:current ? 'current' : 'stale'});
      if (state.asOf[field] === null || firstSeen > state.asOf[field]) withinTotalCut = false;
    }
    const complete = withinTotalCut && items.length === total(state.facts[field]);
    evidence[field] = {items, complete};
  }
  return evidence;
}

// A cumulative snapshot names transfer stages, but only an accepted event
// identifies their work item. Recorded future events also serve validation and
// must not leak an item binding before the accepted cursor reaches them.
function transferBindings(state) {
  const bindings = new Map([...state.archivedTransfers].map(([id, binding]) => [id, {...binding}]));
  for (const [seq, event] of state.recorded) {
    if (!event.transfer || seq > state.cursor) continue;
    if (!bindings.has(event.transfer)) bindings.set(event.transfer, {item: event.item});
    const binding = bindings.get(event.transfer);
    binding[event.type] = Math.max(binding[event.type] ?? -1, seq);
  }
  return bindings;
}

function transferEvidence(state) {
  if (state.cursor === null) return [];
  const bindings = transferBindings(state);
  const entries = [];
  for (const stage of ['dispatched', 'delivered']) {
    for (const [transfer, firstSeen] of state.observed[stage]) {
      const binding = bindings.get(transfer);
      if (!binding || firstSeen > state.cursor) continue;
      const latestEvent = binding[stage] ?? -1;
      const current = state.synchronized &&
        (state.quality[stage] === 'current' || latestEvent >= state.snapshotCursor);
      entries.push({item: binding.item, transfer, stage, firstSeen, quality: current ? 'current' : 'stale'});
    }
  }
  return entries.sort((a, b) => a.firstSeen - b.firstSeen);
}

/** Settled presentation. A view read can never emit a transition. */
export function observationView(state) {
  const {facts, quality, scope} = state;
  const members = key => facts[key] === null ? null : [...facts[key]];
  const known = Object.values(quality);
  const availability = known.includes('current') ? 'current' : known.includes('stale') ? 'stale' : 'unavailable';
  const pending = facts.workerQueue ? [...facts.workerQueue.pending.values()].map(entry => ({...entry})) : null;
  const phase = facts.activity?.phase ?? null;
  const active = phase === null || (busyPhases.includes(phase) && facts.activity.item === null)
    ? null : Number(busyPhases.includes(phase));
  const workload = {pending: pending?.length ?? null, pendingQuality: quality.workerQueue,
    active, activeQuality: active === null ? 'unavailable' : quality.activity};
  return {source: scope.source, scope: {...scope}, cursor: state.cursor, availability,
    quality: {...quality}, asOf: {...state.asOf}, received: total(facts.received), completed: total(facts.completed),
    receivedItems:facts.received instanceof Set?[...facts.received]:null,
    completedItems:facts.completed instanceof Set?[...facts.completed]:null,
    itemEvidence:itemEvidence(state), transferEvidence:transferEvidence(state),
    reviewCount: facts.reviews?.size ?? null, reviews: members('reviews'),
    dispatched: members('dispatched'), delivered: members('delivered'),
    director: facts.director, continuity: facts.continuity, activity: facts.activity ? labels[facts.activity.phase] : null,
    activeItem: facts.activity?.item ?? null, phase, pending, workload,
    assignmentOrigins: facts.assignmentOrigins?.map(entry => ({...entry})) ?? null};
}

/** Import is atomic. No partial view escapes on validation failure and no historical cue is returned. */
export function importObservations(document) {
  record(document, ['version', 'scope', 'packets'], 'export');
  if (document.version !== 1 && document.version !== 2) throw new TypeError('Expected observation version 1 or 2');
  if (!Array.isArray(document.packets)) throw new TypeError('Expected a packets array');
  if (document.packets.length > MAX_OBSERVATION_PACKETS) throw new ObservationCapacityError('Too many observation packets');
  const state = createObservationState(document.scope, document.version);
  for (const packet of document.packets) reducePacket(state, packet);
  checkQueueHistory(state);
  return observationView(state);
}

export function importObservationText(text) {
  if (typeof text !== 'string') throw new TypeError('Expected observation JSON text');
  if (text.length > MAX_OBSERVATION_BYTES || new TextEncoder().encode(text).length > MAX_OBSERVATION_BYTES) {
    throw new ObservationCapacityError('Observation JSON exceeds 2 MB');
  }
  let document;
  try {
    document = JSON.parse(text.replace(/^\uFEFF/, ''));
  } catch {
    throw new SyntaxError('Invalid observation JSON');
  }
  return importObservations(document);
}
