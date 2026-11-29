import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ceilingAim, ceilingHit } from './ceiling-impact.mjs';

test('the upward muzzle ray intersects the registered trim for each room', () => {
  for (const room of ['bright', 'study', 'observatory', 'conservatory']) {
    const edge = ceilingAim(room);
    const muzzle = { x: 977, y: 397 };
    const forward = { x: muzzle.x + (edge.x - muzzle.x) / 8, y: muzzle.y + (edge.y - muzzle.y) / 8 };
    const hit = ceilingHit(muzzle, forward, edge);
    assert.ok(hit, room);
    assert.ok(Math.abs(hit.x - edge.x) < .001, room);
    assert.equal(hit.y, edge.y, room);
  }
});

test('no hit is manufactured for an invalid, downward, or off-trim ray', () => {
  const edge = ceilingAim('bright');
  const muzzle = { x: 923, y: 300 };
  for (const forward of [
    { x: 923, y: 301 },
    { x: 924, y: 300 },
    { x: 1000, y: 100 },
    { x: Number.NaN, y: 10 }
  ]) {
    assert.equal(ceilingHit(muzzle, forward, edge), null);
  }
  assert.equal(ceilingHit({ x: 923, y: 10 }, { x: 923, y: 0 }, edge), null);
});
