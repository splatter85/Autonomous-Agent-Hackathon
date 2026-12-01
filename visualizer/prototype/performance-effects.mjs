import { OFFICE_AISLE_FLOOR_Y } from './background-colleagues.mjs';

// Stage coordinates use the same 1536 x 865 artwork and rear floor as the cast.
// The score clock is the only input to motion. The caller owns both SVG groups.
const recipes = {
  'amber-arc':  { genre: 'boy-band', colors: ['#ffd48c', '#ffe3bb'], heads: [1, 2], width: 59, fog: 0,    shade: .24 },
  'rose-fan':   { genre: 'boy-band', colors: ['#ff9da8', '#ffda9f'], heads: [0, 1, 2, 3], width: 45, fog: .55, shade: .4 },
  'velvet-mist':{ genre: 'boy-band', colors: ['#b0bcff', '#fbc0c4'], heads: [1, 2], width: 78, fog: 1,    shade: .35 },
  'prism-cross':{ genre: 'k-pop', colors: ['#76ecff', '#f39cff'], heads: [0, 1, 2, 3], width: 29, fog: .44, shade: .5 },
  'relay-blades':{genre: 'k-pop', colors: ['#b1fcdb', '#a0b8ff'], heads: [0, 1, 2, 3], width: 23, fog: 0, shade: .45 },
  'neon-tide':  { genre: 'k-pop', colors: ['#74e7ec', '#d3adff'], heads: [0, 1, 2, 3], width: 39, fog: 1, shade: .47 }
};

export const PERFORMANCE_EFFECTS = Object.freeze({
  'boy-band': Object.freeze(['none', 'amber-arc', 'rose-fan', 'velvet-mist']),
  'k-pop': Object.freeze(['none', 'prism-cross', 'relay-blades', 'neon-tide'])
});

const mounts = [330, 593, 943, 1206];
const pivotY = 17;
const lensOffset = 19;
const tau = 2 * Math.PI;
const limit = (value, low = 0, high = 1) => Math.max(low, Math.min(high, value));
const mix = (a, b, t) => a + (b - a) * t;
function ease(value) {
  const t = limit(value);
  return t * t * (3 - 2 * t);
}
function bump(beat, period, width) {
  // Start a short attack *before* the count and decay after it. No jump at a count.
  const t = (beat % period + period) % period;
  return ease(1 - (t < period - .15 ? t / width : (period - t) / .15));
}
function crossedPosition(recipe, beat, inner) {
  const arc = (1 - Math.cos(tau * (beat - 4) / 16)) / 2;
  switch (recipe) {
    case 'amber-arc': return .18 + .66 * arc;
    case 'rose-fan': return mix(.18, .86, inner ? 1 - arc : arc);
    case 'velvet-mist': return .42 + .16 * Math.sin(tau * beat / 16);
    case 'prism-cross': {
      const sweep = ease((1 - Math.cos(tau * (beat - 3) / 8) - .36) / 1.28);
      return mix(.06, .98, inner ? 1 - sweep : sweep);
    }
    case 'relay-blades': {
      const sweep = ease((1 - Math.cos(tau * (beat - (inner ? 1.5 : .5)) / 8) - .45) / 1.1);
      return mix(.05, .92, inner ? 1 - sweep : sweep);
    }
    default: return .5 + .46 * Math.sin(tau * beat / 16 + (inner ? Math.PI : 0));
  }
}

function actorMarks(actors) {
  // Ignore the wings. Pull focal marks toward visible bodies without snapping to
  // a new edge performer when an entrance or exit crosses the picture boundary.
  const marks = [515, 1426].map(home => ({ sum: 0, weight: 0, home }));
  for (const actor of actors || []) {
    const mark = marks[actor.x < 768 ? 0 : 1];
    const distance = Math.abs(actor.x - mark.home);
    const weight = ease((235 - distance) / 120) * limit(actor.opacity ?? 1);
    mark.sum += weight * (actor.x - mark.home);
    mark.weight += weight;
  }
  return marks.map(mark => mark.home + limit(mark.sum / (1 + mark.weight), -65, 65));
}

function sampleLamp(recipe, spec, index, beat, end, marks) {
  const right = index > 1, inner = index === 1 || index === 2;
  const side = right ? -1 : 1;
  const targetMark = marks[Number(right)];
  const formationWeight = ease((beat - 3) / 5) * ease((end - beat - 2) / 5);
  const travel = crossedPosition(recipe, beat, inner);
  // The right aisle has an unobstructed strip of floor between dispatch and
  // the picture edge. Keep the beams and their reflections near the solo or
  // the two comic partners there, while the left pair covers the ensemble.
  const span = right ? 54 : 105;
  const lane = targetMark + side * span * (2 * travel - 1);
  // The shared final hit resolves onto the visible pair. The exit opens the
  // fixtures toward their respective wings as the cast walks or rolls away.
  const gather = ease((beat - (end - 9)) / 1.15) * ease((end - 4 - beat) / 1.8);
  const aim = mix(mix(right ? 1485 : 371, lane, formationWeight), targetMark, gather * .83);
  const x = right ? limit(aim, 1340, 1496) : aim;
  // Rear floor and boots share the silhouette's physical depth. The actual
  // opaque foreground desk may cover the lower rim of a projected pool.
  const y = OFFICE_AISLE_FLOOR_Y - (inner ? .75 : .35) + .25 * Math.sin(tau * beat / 16 + index * .48);
  const heading = Math.atan2(x - mounts[index], y - pivotY);
  const lensX = mounts[index] + lensOffset * Math.sin(heading);
  const lensY = pivotY + lensOffset * Math.cos(heading);
  const kpop = spec.genre === 'k-pop';
  const beatAccent = bump(beat - (recipe === 'relay-blades' ? (right ? 1 : 0) + (inner ? .5 : 0) : 0),
    recipe === 'relay-blades' ? 2 : kpop ? 1 : 2, kpop ? .48 : 1.15);
  const phraseAccent = bump(beat, 8, kpop ? 1.3 : 2);
  const level = (inner ? .58 : .5) + beatAccent * (kpop ? .24 : .13) + phraseAccent * .12 + gather * .05;
  return { index, lensX, lensY, angle: -heading * 360 / tau, x, y,
    radius: spec.width * (inner ? 1 : .8) * (1 + .16 * travel), level, beatAccent };
}

function sampleFog(spec, beat, end) {
  if (!spec.fog) return [];
  // Each floor jet produces one drifting bank and one smaller foot-level wisp.
  // The local speed stays independent of the light pulses. Density falls to zero
  // before the same four SVG shapes can wrap back to their origin.
  const vent = ease((beat - 1) / 4) * ease((end - beat) / 5);
  return [0, 1, 2, 3].map(i => {
    const front = i >= 2, right = i % 2 === 1, direction = right ? -1 : 1;
    const cycle = (beat / (front ? 17 : 22) + [0, .52, .3, .78][i]) % 1;
    const life = Math.sin(Math.PI * cycle) ** 2;
    const travel = right ? (front ? 161 : 205) : (front ? 240 : 315);
    const x = (right ? 1514 : 350) + direction * travel * cycle;
    const floor = OFFICE_AISLE_FLOOR_Y - (front ? .75 : 2);
    const height = (front ? 8 : 11) + 7 * Math.sin(Math.PI * cycle);
    return { front, x, y: floor - 8 + 7 * cycle, radius: (front ? 91 : 116) + 73 * cycle,
      height, opacity: spec.fog * vent * life * (front ? .47 : .6), tilt: direction * (2 - 3 * cycle) };
  });
}

const noEffects = Object.freeze({ recipe: 'none', active: false, envelope: 0, lamps: Object.freeze([]), fog: Object.freeze([]) });
export function samplePerformanceEffects(recipe, state) {
  if (!Object.hasOwn(recipes, recipe) || !state?.active || !Number.isFinite(state.scoreBeat) ||
      !Number.isFinite(state.totalBeats) || state.totalBeats <= 0) return noEffects;
  const spec = recipes[recipe], beat = limit(state.scoreBeat, 0, state.totalBeats), end = state.totalBeats;
  const envelope = ease(beat / 2.75) * ease((end - beat) / 2.75);
  const marks = actorMarks(state.actors);
  return { recipe, active: envelope > 0, envelope, shade: spec.shade,
    lamps: spec.heads.map(index => sampleLamp(recipe, spec, index, beat, end, marks)),
    fog: sampleFog(spec, beat, end) };
}

const svgNS = 'http://www.w3.org/2000/svg';
let instance = 0;
function add(parent, tag, attrs = {}) {
  const el = parent.ownerDocument.createElementNS(svgNS, tag);
  for (const [key, val] of Object.entries(attrs)) el.setAttribute(key, val);
  parent.append(el);
  return el;
}
function gradient(defs, type, id, stops, attrs = {}) {
  const g = add(defs, type, { id, ...attrs });
  for (const [offset, color, opacity] of stops) {
    add(g, 'stop', { offset, 'stop-color': color, 'stop-opacity': opacity });
  }
  return 'url(#' + id + ')';
}

function mountLamp(parent, defs, prefix, index, color, metal) {
  const shaftPaint = gradient(defs, 'linearGradient', prefix + 'shaft' + index,
    [[0, color, 0], [.12, color, .16], [.34, color, .56], [.53, color, .82], [.75, color, .48], [1, color, 0]]);
  const poolPaint = gradient(defs, 'radialGradient', prefix + 'pool' + index,
    [[0, '#fff9e5', .94], [.28, color, .85], [.72, color, .39], [1, color, 0]]);
  const shaft = add(parent, 'path', { 'data-stage-beam': index, fill: shaftPaint });
  const pool = add(parent, 'ellipse', { 'data-stage-pool': index, fill: poolPaint });
  const bracket = add(parent, 'g', { transform: 'translate(' + mounts[index] + ' ' + pivotY + ')', 'data-stage-fixture': index });
  // A plate bolts into the upper return. The yoke stays fixed as the barrel
  // tilts about its brass pivot; the luminous lens is 19 units from that pivot.
  add(bracket, 'path', { d: 'M-14 -17h28l-2 5H-12z M-4 -12h8v8h-8z', fill: metal, stroke: '#483c33', 'stroke-width': 1.1 });
  add(bracket, 'path', { d: 'M-10 -6v8q0 3 3 3H7q3 0 3-3v-8', fill: 'none', stroke: '#574a3f', 'stroke-width': 3.5 });
  const head = add(bracket, 'g', { 'data-stage-head': index });
  add(head, 'path', { d: 'M-8 -7Q0 -11 8 -7L9 9 7.5 18Q0 21 -7.5 18L-9 9Z', fill: metal, stroke: '#413c39', 'stroke-width': 1.5 });
  add(head, 'path', { d: 'M-5 -1h9m-9 3h9m-9 3h9', fill: 'none', stroke: '#272e31', 'stroke-width': 1.3 });
  add(head, 'ellipse', { cx: 0, cy: lensOffset, rx: 7.5, ry: 2.7, fill: color, stroke: '#f2dbb3', 'stroke-width': 1 });
  add(bracket, 'circle', { r: 2.4, fill: '#c4a771', stroke: '#50473b', 'stroke-width': .9 });
  return { shaft, pool, head };
}

const n = value => Math.round(value * 1000) / 1000;
const wispPath = 'M-1 .25C-.94 -.18 -.73 -.08 -.54 -.3S-.28 -.94 -.03 -.66C.13 -.62 .19 -.11 .38 -.26S.88 -.31 1 .12C.82 .46 .5 .48 .26 .64S-.21 .88 -.52 .6C-.71 .54 -.89 .58 -1 .25Z';

export function mountPerformanceEffects(stageNode, recipe) {
  if (!stageNode || !Object.hasOwn(recipes, recipe)) return null;
  const spec = recipes[recipe], prefix = 'dance-fx-' + (++instance) + '-';
  const back = add(stageNode, 'g', { 'data-performance-effects': recipe, 'pointer-events': 'none', 'aria-hidden': 'true', opacity: 0 });
  const defs = add(back, 'defs');
  // Protect the authored Director/Continuity signs and the two counter windows.
  const clip = add(defs, 'clipPath', { id: prefix + 'rear' });
  add(clip, 'path', { 'clip-rule': 'evenodd',
    d: 'M0 0H1536V565H0Z M344 14H569V113H344Z M967 14H1191V113H967Z M178 32H325V78H178Z M1206 32H1363V78H1206Z' });
  const air = add(back, 'g', { 'clip-path': 'url(#' + prefix + 'rear)' });
  const shade = gradient(defs, 'radialGradient', prefix + 'shade', [[0, '#192537', .88], [.68, '#243042', .65], [1, '#293344', 0]]);
  add(air, 'ellipse', { cx: 768, cy: 291, rx: 740, ry: 335, fill: shade, opacity: spec.shade });
  const metal = gradient(defs, 'linearGradient', prefix + 'metal', [[0, '#413c38', 1], [.25, '#b6a384', 1], [.42, '#827c73', 1], [.8, '#494b4c', 1], [1, '#a18d72', 1]]);
  const lamps = spec.heads.map((index, i) => mountLamp(air, defs, prefix, index, spec.colors[i % 2], metal));
  const front = add(stageNode, 'g', { 'data-performance-effects-front': recipe, 'pointer-events': 'none', 'aria-hidden': 'true', opacity: 0 });
  const wisps = [];
  if (spec.fog) {
    const mist = gradient(defs, 'radialGradient', prefix + 'mist', [[0, '#f3f3f3', .92], [.45, '#dde4ec', .7], [.78, '#c9d6df', .34], [1, '#d4deeb', 0]]);
    const rim = gradient(defs, 'radialGradient', prefix + 'mist-rim', [[0, spec.colors[1], .77], [1, spec.colors[1], 0]]);
    for (let i = 0; i < 4; i++) {
      const group = add(i < 2 ? air : front, 'g', { 'data-floor-fog': i < 2 ? 'rear' : 'front', opacity: 0 });
      add(group, 'path', { d: wispPath, fill: mist });
      add(group, 'ellipse', { cx: .22, cy: -.1, rx: .49, ry: .42, fill: rim });
      wisps.push(group);
    }
  }
  return { front,
    render(sample) {
      back.setAttribute('opacity', n(sample.envelope));
      front.setAttribute('opacity', n(sample.envelope));
      if (!sample.active) return;
      for (const [i, lamp] of sample.lamps.entries()) {
        const { shaft, pool, head } = lamps[i];
        const { lensX, lensY, x, y, radius } = lamp;
        const throat = n(7 / radius);
        shaft.setAttribute('d', 'M-' + throat + ' 0H' + throat + 'L1 1H-1Z');
        shaft.setAttribute('transform', 'matrix(' + n(radius) + ' 0 ' + n(x - lensX) + ' ' + n(y - lensY) + ' ' + n(lensX) + ' ' + n(lensY) + ')');
        shaft.setAttribute('opacity', n(lamp.level * .77));
        pool.setAttribute('cx', n(x)); pool.setAttribute('cy', n(y));
        pool.setAttribute('rx', n(radius)); pool.setAttribute('ry', n(Math.min(radius * .11, 2.8)));
        pool.setAttribute('opacity', n(lamp.level));
        head.setAttribute('transform', 'rotate(' + n(lamp.angle) + ')');
      }
      for (const [i, fog] of sample.fog.entries()) {
        wisps[i].setAttribute('transform', 'translate(' + n(fog.x) + ' ' + n(fog.y) + ') rotate(' + n(fog.tilt) + ') scale(' + n(fog.radius) + ' ' + n(fog.height) + ')');
        wisps[i].setAttribute('opacity', n(fog.opacity));
      }
    },
    clear() { back.remove(); front.remove(); }
  };
}
