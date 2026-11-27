// Reducer for a supplied, sanitized export. It has no clock, network, storage or DOM.
const scopeFields = ['source', 'run', 'worker', 'queue'];
const sets = ['received', 'completed', 'reviews', 'dispatched', 'delivered'];
const roles = ['director', 'continuity'];
const fields = [...sets, ...roles, 'activity'];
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

function record(value, allowed, name) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new TypeError('Expected ' + name + ' object');
  for (const key of Object.keys(value)) {
    if (!allowed.includes(key)) throw new TypeError('Unexpected field in ' + name + ': ' + key);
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

function snapshotValue(field, value) {
  if (field === 'activity') return activity(value);
  if (roles.includes(field)) return boolean(value);
  if ((field === 'received' || field === 'completed') && !Array.isArray(value)) {
    record(value, ['total'], field);
    return sequence(value.total);
  }
  if (!Array.isArray(value)) throw new TypeError('Expected an authoritative identity list for ' + field);
  const members = new Set(value.map(identifier));
  if (members.size !== value.length) throw new TypeError('Duplicate snapshot identity in ' + field);
  return members;
}

export function createObservationState(scope) {
  record(scope, scopeFields, 'scope');
  for (const key of scopeFields) identifier(scope[key]);
  const facts = Object.fromEntries(fields.map(field => [field, null]));
  const quality = Object.fromEntries(fields.map(field => [field, 'unavailable']));
  const observed = Object.fromEntries(['received', 'completed', 'dispatched', 'delivered'].map(key => [key, new Map()]));
  return {scope: {...scope}, observed, cursor: null, snapshotCursor: null, floor: 0, synchronized: false, facts, quality,
    asOf: {...facts}, recorded: new Map(), transferItems: new Map(), cue: null};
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
  if (next instanceof Set && last instanceof Set) {
    return next.size === last.size && [...next].every(id => last.has(id));
  }
  if (key === 'received' || key === 'completed') return total(next) === total(last);
  return JSON.stringify(next) === JSON.stringify(last);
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
  else if (field === 'activity') agrees = equivalent(field, fact, event.value);
  else if (roles.includes(field)) agrees = fact === event.active;
  else agrees = fact instanceof Set ? fact.has(event.transfer ?? event.item) : fact > 0;
  if (!agrees) throw new TypeError('Snapshot contradicts the observed event at its watermark');
}

function snapshot(state, packet) {
  record(packet, ['kind', 'seq', 'facts'], 'snapshot');
  record(packet.facts, fields, 'facts');
  const seq = sequence(packet.seq);
  const nextFacts = new Map();
  for (const key of fields) {
    const value = packet.facts[key];
    if (value != null) nextFacts.set(key, snapshotValue(key, value));
  }
  if (seq < state.floor || (state.cursor !== null && seq < state.cursor)) return;
  for (const key of fields) {
    if (!nextFacts.has(key)) {
      state.quality[key] = state.facts[key] === null ? 'unavailable' : 'stale';
    } else {
      const value = nextFacts.get(key);
      checkAtCut(state.recorded.get(seq), key, value);
      const next = Object.hasOwn(state.observed, key) ? reconcileCumulative(state, key, value, seq) : value;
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

function eventPayload(packet) {
  if (typeof packet.type !== 'string' || !Object.hasOwn(eventFields, packet.type)) throw new TypeError('Unknown observation type');
  const keys = eventFields[packet.type];
  record(packet, ['kind', 'seq', 'type', ...keys], 'event');
  if (packet.type === 'activity') return {type: packet.type, value: activity(packet.value)};
  if (packet.type === 'role') {
    if (!roles.includes(packet.role)) throw new TypeError('Unknown role');
    return {type: packet.type, role: packet.role, active: boolean(packet.active)};
  }
  return Object.fromEntries([['type', packet.type], ...keys.map(key => [key, identifier(packet[key])])]);
}

function setFact(state, field, value) {
  state.facts[field] = value;
  state.quality[field] = 'current';
}

function applyEvent(state, event, previouslyObserved) {
  const {facts, quality} = state;
  switch (event.type) {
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
        if (facts[event.type] instanceof Set) facts[event.type].add(event.item);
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
    settleStale(state, state.floor);
    return;
  }
  if (packet?.kind === 'snapshot') return snapshot(state, packet);
  if (packet?.kind !== 'event') throw new TypeError('Expected snapshot, event or disconnect');
  const seq = sequence(packet.seq);
  const payload = eventPayload(packet);
  const earlier = state.recorded.get(seq);
  if (earlier && JSON.stringify(earlier) !== JSON.stringify(payload)) {
    throw new TypeError('Conflicting observations at the same sequence');
  }
  state.recorded.set(seq, payload);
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
  if (state.cursor !== null && seq <= state.cursor) {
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
  const state = structuredClone(previous);
  reducePacket(state, packet);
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
function transferEvidence(state) {
  if (state.cursor === null) return [];
  const bindings = new Map();
  for (const [seq, event] of state.recorded) {
    if (!event.transfer || seq > state.cursor) continue;
    if (!bindings.has(event.transfer)) bindings.set(event.transfer, {item: event.item});
    const binding = bindings.get(event.transfer);
    binding[event.type] = Math.max(binding[event.type] ?? -1, seq);
  }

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
  return {source: scope.source, scope: {...scope}, cursor: state.cursor, availability,
    quality: {...quality}, asOf: {...state.asOf}, received: total(facts.received), completed: total(facts.completed),
    receivedItems:facts.received instanceof Set?[...facts.received]:null,
    completedItems:facts.completed instanceof Set?[...facts.completed]:null,
    itemEvidence:itemEvidence(state), transferEvidence:transferEvidence(state),
    reviewCount: facts.reviews?.size ?? null, reviews: members('reviews'),
    dispatched: members('dispatched'), delivered: members('delivered'),
    director: facts.director, continuity: facts.continuity, activity: facts.activity ? labels[facts.activity.phase] : null,
    activeItem: facts.activity?.item ?? null};
}

/** Import is atomic. No partial view escapes on validation failure and no historical cue is returned. */
export function importObservations(document) {
  record(document, ['version', 'scope', 'packets'], 'export');
  if (document.version !== 1 || !Array.isArray(document.packets)) throw new TypeError('Expected version 1 and a packets array');
  const state = createObservationState(document.scope);
  for (const packet of document.packets) reducePacket(state, packet);
  return observationView(state);
}
