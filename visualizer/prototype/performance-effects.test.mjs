import test from 'node:test';
import assert from 'node:assert/strict';
import { PERFORMANCE_EFFECTS, samplePerformanceEffects, mountPerformanceEffects } from './performance-effects.mjs';

const frame = (scoreBeat, extra = {}) => ({
  active: true, scoreBeat, totalBeats: 40, actors: [{ x: 478, opacity: 1 }, { x: 978, opacity: 1 }], ...extra
});
const looks = Object.values(PERFORMANCE_EFFECTS).flat().filter(look => look !== 'none');
class SvgElement {
  constructor(tag, doc) { this.tag = tag; this.ownerDocument = doc; this.attrs = {}; this.children = []; }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  append(el) { el.remove(); this.children.push(el); el.parent = this; }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(el => el !== this); this.parent = null; }
  tree() { return [this, ...this.children.flatMap(el => el.tree())]; }
}
function stage() {
  const doc = { createElementNS: (_, tag) => new SvgElement(tag, doc) };
  return new SvgElement('g', doc);
}
test('each genre offers a bare stage and three unique combinations', () => {
  assert.equal(new Set(looks).size, 6);
  for (const ids of Object.values(PERFORMANCE_EFFECTS)) assert.equal(ids[0], 'none');
  for (const id of ['none', null, 'unknown', '__proto__']) {
    const root = stage();
    assert.equal(mountPerformanceEffects(root, id), null);
    assert.deepEqual(root.children, []);
    assert.equal(samplePerformanceEffects(id, frame(6)).active, false);
  }
  for (const state of [null, frame(NaN), frame(5, {active:false}), frame(4, {totalBeats:Infinity})]) {
    assert.equal(samplePerformanceEffects('rose-fan', state).active, false);
  }
});
test('held or replayed score beats produce identical heads, focus, density and elevation', () => {
  for (const id of looks) {
    const sample = beat => samplePerformanceEffects(id, frame(beat));
    assert.deepEqual(sample(12.375), sample(12.375));
    assert.ok(!sample(-.5).active && !sample(0).active && !sample(40).active);
    assert.ok(sample(.5).envelope < sample(1.5).envelope);
    assert.ok(sample(38).envelope > sample(39.5).envelope);
    for (let b = 0; b <= 40; b += .125) {
      const state = sample(b);
      for (const lamp of state.lamps) {
        const mount = [330,593,943,1206][lamp.index];
        const a = lamp.angle * Math.PI / 180;
        assert.ok(Math.abs(lamp.lensX - (mount - 19 * Math.sin(a))) < 1e-8);
        assert.ok(Math.abs(lamp.lensY - (17 + 19 * Math.cos(a))) < 1e-8);
        assert.ok(Math.abs((lamp.x - lamp.lensX) / (lamp.y - lamp.lensY) + Math.tan(a)) < 1e-8);
        assert.ok(lamp.x > 250 && lamp.x <= 1496 && lamp.y >= 526.5 && lamp.y < 540);
        assert.ok(lamp.level > 0 && lamp.level <= 1 && lamp.radius < 96);
      }
      for (const fog of state.fog) {
        assert.ok(fog.opacity >= 0 && fog.opacity <= .61 && fog.y >= (fog.front ? 520.2 : 519) && fog.y < (fog.front ? 540.1 : 538.85));
        assert.ok(fog.height <= 19 && fog.radius < 190);
      }
    }
  }
});
test('the exposed aisle has both a converging focus and low fog across the comic partners', () => {
  const actors = [{x:1380,opacity:1}, {x:1463,opacity:1}];
  for (const recipe of looks) for (let b = 0; b < 40; b += .25) {
    const sample = samplePerformanceEffects(recipe, frame(b,{actors}));
    for (const lamp of sample.lamps.filter(l => l.index >= 2)) {
      assert.ok(lamp.x >= 1340 && lamp.x <= 1496);
      const edge = lamp.x <= 1455 ? 533 - 2 * (lamp.x - 1301) / 154 : 531 + 11 * (lamp.x - 1455) / 81;
      assert.ok(lamp.y + .649 <= edge, 'hotspot stays exposed above opaque foreground lip');
      if (b === 32) assert.ok(Math.abs(lamp.x - 1426) < 21);
    }
    for (const fog of sample.fog.filter(w => w.x > 768)) {
      assert.ok(fog.x > 1305 && fog.x <= 1514);
    }
  }
  const aim = actors => samplePerformanceEffects('amber-arc', frame(32,{actors})).lamps[1].x;
  assert.ok(aim([{x:1463,opacity:1}]) - aim([{x:1380,opacity:1}]) > 30);
});
test('crossing cues change from an open pair to an actual intersection in each side lane', () => {
  for (const recipe of ['prism-cross', 'rose-fan', 'relay-blades', 'neon-tide']) {
    const crossed = new Set();
    for (let b = 8; b < 26; b += .125) {
      const {lamps} = samplePerformanceEffects(recipe, frame(b));
      crossed.add(lamps[0].x > lamps[1].x && lamps[2].x > lamps[3].x);
    }
    assert.equal(crossed.size, 2, recipe);
  }
  const peak = samplePerformanceEffects('prism-cross', frame(16)).lamps[1];
  const released = samplePerformanceEffects('prism-cross', frame(16.65)).lamps[1];
  assert.ok(peak.level - released.level > .23);
});
test('low fog advects, broadens and settles during one breath, then fades out for reuse', () => {
  const mist = beat => samplePerformanceEffects('velvet-mist', frame(beat)).fog[0];
  const early = mist(6), late = mist(16);
  assert.ok(late.x > early.x && late.radius > early.radius && late.y > early.y);
  assert.ok(mist(21.99).opacity < .0001 && mist(22.01).opacity < .0001);
  assert.deepEqual(samplePerformanceEffects('amber-arc', frame(15)).fog, []);
});
test('one bounded SVG rig draws all beats from its lens to its floor pool and clears both depths', () => {
  for (const recipe of looks) {
    const root = stage(), fx = mountPerformanceEffects(root, recipe);
    const cast = root.ownerDocument.createElementNS(null,'g');
    root.append(cast); root.append(fx.front);
    const initial = root.tree();
    assert.ok(initial.length < 152 && initial.every(el => el.tag !== 'filter'));
    const painted = (key,index) => initial.find(el => el.attrs[key] === String(index));
    for (const beat of [0,4,8.01,12.71,23.5,39.85,40]) {
      const sample = samplePerformanceEffects(recipe, frame(beat));
      fx.render(sample);
      assert.equal(root.tree().length, initial.length);
      assert.equal(root.children.at(-1), fx.front);
      assert.equal(Number(fx.front.attrs.opacity), Math.round(sample.envelope * 1000) / 1000);
      if (sample.active) for (const lamp of sample.lamps) {
        const beam = painted('data-stage-beam',lamp.index), pool = painted('data-stage-pool',lamp.index);
        const args = beam.attrs.transform.slice(7,-1).split(' ').map(Number);
        assert.ok(Math.abs(args[4] - lamp.lensX) <= .001 && Math.abs(args[5] - lamp.lensY) <= .001);
        assert.ok(Math.abs(args[2] + args[4] - Number(pool.attrs.cx)) <= .002);
        assert.ok(Math.abs(args[3] + args[5] - Number(pool.attrs.cy)) <= .002);
        assert.equal(args[0], Number(pool.attrs.rx));
        assert.ok(Number(pool.attrs.ry) > 1 && Number(pool.attrs.ry) <= 2.8, 'shallow ellipse at the rear floor tangent');
      }
    }
    fx.clear(); fx.clear();
    assert.deepEqual(root.children,[cast]);
  }
});
