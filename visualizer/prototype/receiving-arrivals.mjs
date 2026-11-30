// Receipt evidence and a bounded presentation queue. No work state, clock or I/O.
const identifier = value => typeof value === 'string' && /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(value);
const scopeKeys = ['source', 'run', 'worker', 'queue'];
const routes = ['email', 'desk-drop', 'unknown'];

/** Preserve the original capture timestamp, including its fractional precision. */
export function parseCapture(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value) ||
      Object.keys(value).length !== 2 || !Object.hasOwn(value, 'source') ||
      !Object.hasOwn(value, 'receivedAt') || !['mailpit', 'desk-drop'].includes(value.source)) {
    throw new TypeError('Expected original mailpit or desk-drop capture evidence');
  }
  const stamp = value.receivedAt;
  if (typeof stamp !== 'string' ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|\+00:00)$/.test(stamp)) {
    throw new TypeError('Expected the original UTC receipt timestamp');
  }
  const ms = Date.parse(stamp);
  if (!Number.isFinite(ms) || new Date(ms).toISOString().slice(0,19) !== stamp.slice(0,19)) {
    throw new TypeError('Invalid original receipt timestamp');
  }
  return {source:value.source, receivedAt:stamp};
}

/** Only the feed's transient accepted occurrence can request a presentation.
 * Settled view reads, saved imports and snapshots have no such callback cue. */
export function arrivalFromObservation(view, {status, provenance, cue} = {}) {
  if (status !== 'current' || !['producer', 'fixture'].includes(provenance) ||
      cue?.type !== 'receipt' || !identifier(cue.item) ||
      view?.quality?.received !== 'current' || !Array.isArray(view.receivedItems) ||
      !view.receivedItems.includes(cue.item) ||
      !scopeKeys.every(key => identifier(view.scope?.[key]))) return null;
  const capture = cue.capture == null ? null : parseCapture(cue.capture);
  return {
    id:JSON.stringify([...scopeKeys.map(key => view.scope[key]), cue.item]),
    item:cue.item,
    route:capture?.source === 'mailpit' ? 'email' : capture?.source === 'desk-drop' ? 'desk-drop' : 'unknown',
    receivedAt:capture?.receivedAt ?? null,
    mode:provenance === 'producer' ? 'source' : 'fixture'
  };
}

/** An accepted carrier owns the timing, not the work facts. A courier's handoff
 * ends when the last of the sheet enters Intake, not when the courier exits.
 * The registration object also fences late promises after a reset/rebind. */
export function createReceiptPresentation({onStart, onEnd}) {
  const waiting = new Map();
  function settle(id, registration, completed) {
    if (!registration || waiting.get(id) !== registration) return false;
    waiting.delete(id);
    onEnd(registration.item, registration.token, completed === true);
    return true;
  }
  return {
    start({id,item}) {
      const registration = {item, token:onStart(item)};
      waiting.set(id, registration);
      return registration;
    },
    settle,
    step(frame) {
      return frame?.route === 'desk-drop' && frame.paper?.owner === 'intake' &&
        settle(frame.id, waiting.get(frame.id), true);
    },
    pending(item) { return [...waiting.values()].some(registration => registration.item === item); },
    clear() {
      for (const [id, registration] of waiting) settle(id, registration, false);
    }
  };
}

/** Coalescing discards optional animation, never a source fact. IDs are retained
 * even when saturated or canceled, so a later callback cannot replay them. */
export function createArrivalQueue({limit = 6, maxSeen = 2048} = {}) {
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 32 ||
      !Number.isSafeInteger(maxSeen) || maxSeen < limit || maxSeen > 16384) {
    throw new RangeError('Invalid receipt presentation capacity');
  }
  let active = null, coalesced = 0;
  const pending = [], seen = new Set();
  return {
    offer(receipt) {
      if (!receipt || typeof receipt.id !== 'string' || !receipt.id || receipt.id.length > 1024 ||
          !identifier(receipt.item) || !routes.includes(receipt.route) ||
          !['source', 'fixture', 'demo'].includes(receipt.mode)) {
        return {accepted:false, reason:'invalid'};
      }
      if (seen.has(receipt.id)) return {accepted:false, reason:'duplicate'};
      if (seen.size >= maxSeen) return {accepted:false, reason:'capacity'};
      seen.add(receipt.id);
      if (pending.length + Number(active !== null) >= limit) {
        coalesced++;
        return {accepted:false, reason:'coalesced'};
      }
      pending.push(structuredClone(receipt));
      return {accepted:true, reason:'queued'};
    },
    next() {
      if (!active) active = pending.shift() ?? null;
      return active ? structuredClone(active) : null;
    },
    finish() { const previous = active; active = null; return previous ? structuredClone(previous) : null; },
    clear({forget = false} = {}) {
      const canceled = [...(active ? [active] : []), ...pending].map(value => structuredClone(value));
      active = null; pending.length = 0;
      if (forget) {seen.clear(); coalesced = 0;}
      return canceled;
    },
    get pendingCount() { return pending.length; },
    snapshot() {
      return {active:active ? structuredClone(active) : null,
        pending:pending.map(value => structuredClone(value)), seen:seen.size, coalesced, limit, maxSeen};
    }
  };
}
