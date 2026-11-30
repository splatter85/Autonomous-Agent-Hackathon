// Samples the existing presentation clock. The caller owns the SVG and decides
// whether a witnessed action is eligible for one of the authored compositions.
const WIDTH = 1536;
const HEIGHT = 865;
const FIRST_WIDE = 20000;
const COOLDOWN = 55000;
const DESK_TIMING = {enter:1300, hold:3150, release:1500};
// Approach during the demo's reach. Let the writing cue end the hold, with
// room for each stroke to start on its own animation frame.
const WRITING_TIMING = {enter:1050, hold:2600, release:1500};
// A courier takes longer to reach the feeder than an email sheet. The live
// visual cue ends the hold earlier for shorter movements or preemption.
const RECEIVING_TIMING = {enter:1300, hold:4700, release:1500};
const timingByKind = new Map([['pen-work', WRITING_TIMING], ['receiving', RECEIVING_TIMING]]);
const HISTORY_LIMIT = 64;
const WIDE = '0 0 1536 865';

function wideFrame(reason) {
  return Object.freeze({viewBox:WIDE, phase:'wide', shot:null, occurrence:null, reason});
}

function validShot(shot) {
  if (typeof shot?.id !== 'string' || !shot.id || typeof shot.kind !== 'string' || !shot.kind) return false;
  const {x, y, width, height} = shot.rect ?? {};
  return [x, y, width, height].every(Number.isFinite) &&
    x >= 0 && y >= 0 && width > 0 && width < WIDTH && height > 0 &&
    x + width <= WIDTH + 1e-7 && y + height <= HEIGHT + 1e-7 &&
    Math.abs(width * HEIGHT / WIDTH - height) < 1e-6;
}

// Zero velocity and acceleration at the ends of a move. A hold reuses the
// exact same viewBox so the desk, face and physical interaction targets settle.
function ease(t) {
  const p = Math.max(0, Math.min(1, t));
  return p * p * p * (10 + p * (-15 + 6 * p));
}

function boxAt(rect, amount) {
  if (amount <= 0) return WIDE;
  // Round edges together so a target along the edge stays inside the artwork.
  const left = Math.round(rect.x * amount * 1000);
  const top = Math.round(rect.y * amount * 1000);
  const right = Math.round((WIDTH + (rect.x + rect.width - WIDTH) * amount) * 1000);
  const bottom = Math.round((HEIGHT + (rect.y + rect.height - HEIGHT) * amount) * 1000);
  return [left, top, right-left, bottom-top].map(n => n/1000).join(' ');
}

export function createPresentationCamera() {
  let frame = wideFrame('initial');
  let clock = null, earliestStart = 0;
  let context = null, disabled = false, interactionHeld = false;
  let active = null;
  const seen = new Set();

  function advance(now) {
    const time = Number.isFinite(now) ? Math.max(0, now, clock ?? 0) : (clock ?? 0);
    const elapsed = time - (clock ?? time);
    if (clock === null) earliestStart = time + FIRST_WIDE;
    clock = time;
    return elapsed;
  }

  function goWide(reason) {
    // An interrupted shot also earns the full wide interval. Repeated direct
    // inputs may extend the opening interval but never shorten a cooldown.
    earliestStart = Math.max(earliestStart, clock + (active ? COOLDOWN : FIRST_WIDE));
    active = null;
    interactionHeld = false;
    if (frame.phase !== 'wide' || frame.reason !== reason) frame = wideFrame(reason);
    return frame;
  }

  function reset(now, reason='interrupted') {
    advance(now);
    return goWide(reason);
  }

  function remember(shot) {
    if (!shot || seen.has(shot.id) || !validShot(shot)) return false;
    // The producer supplies occurrence IDs, including the source generation.
    // Keep a small recent history even across resets and context changes.
    seen.add(shot.id);
    if (seen.size > HISTORY_LIMIT) seen.delete(seen.values().next().value);
    return true;
  }

  function expose(phase, amount) {
    if (phase === 'hold' && frame.phase === 'hold') return frame;
    const viewBox = boxAt(active.rect, amount);
    if (frame.phase !== phase || frame.viewBox !== viewBox) {
      frame = Object.freeze({viewBox, phase, shot:active.kind, occurrence:active.id, reason:null});
    }
    return frame;
  }

  function step(now, {shot=null, character, room, enabled=true, interactionActive=false}={}) {
    const elapsed = advance(now);
    const changed = context && (context.character !== character || context.room !== room);
    if (!context || changed) context = {character, room};
    // Mark even an ineligible or preempting occurrence as seen. A shot never
    // queues up to replay after a gate, an interaction, or an earlier shot.
    const fresh = remember(shot);
    if (changed || !enabled) {
      if (changed || !disabled) goWide(changed ? 'context' : 'disabled');
      disabled = !enabled;
      return frame;
    }
    disabled = false;

    // Take the displayed frame literally. In particular, do not move a real
    // button out from under a pressed pointer or a user's keyboard focus.
    if (active && (interactionActive || interactionHeld)) {
      active.start += elapsed;
      if (active.releaseAt !== null) active.releaseAt += elapsed;
    }
    interactionHeld = interactionActive;
    if (interactionActive) return frame;

    if (!active) {
      if (!fresh || clock < earliestStart) return frame;
      active = {id:shot.id, kind:shot.kind, rect:{...shot.rect}, start:clock,
        timing:timingByKind.get(shot.kind) ?? DESK_TIMING, releaseAt:null, releaseFrom:1};
    }

    const age = clock - active.start;
    const {enter, hold, release:releaseDuration} = active.timing;
    if (active.releaseAt === null) {
      if (age >= enter + hold) {
        active.releaseAt = active.start + enter + hold;
      } else if (shot?.id !== active.id || shot.kind !== active.kind) {
        active.releaseAt = clock;
        active.releaseFrom = ease(age / enter);
      }
    }
    if (active.releaseAt !== null) {
      const release = (clock - active.releaseAt) / releaseDuration;
      if (release >= 1 || active.releaseFrom === 0) return goWide('finished');
      return expose('return', active.releaseFrom * (1 - ease(release)));
    }
    return age < enter ? expose('enter', ease(age / enter)) : expose('hold', 1);
  }

  return {step, reset, snapshot:() => frame};
}
