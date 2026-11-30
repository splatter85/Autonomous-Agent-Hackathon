import assert from 'node:assert/strict';
import { test } from 'node:test';
import {CEILING_FALLOUT_MS, ceilingAim, ceilingHit, mountCeilingImpact} from './ceiling-impact.mjs';

test('the visual witness validates the registered trim but projects the falling pieces above the frame', () => {
  for (const room of ['bright', 'study', 'observatory', 'conservatory']) {
    const edge = ceilingAim(room);
    const muzzle = { x: 977, y: 397 };
    const forward = { x: muzzle.x + (edge.x - muzzle.x) / 8, y: muzzle.y + (edge.y - muzzle.y) / 8 };
    const hit = ceilingHit(muzzle, forward, edge);
    assert.ok(hit, room);
    const ratio = (hit.y - muzzle.y) / (forward.y - muzzle.y);
    assert.ok(Math.abs(hit.x - muzzle.x - (forward.x - muzzle.x) * ratio) < .001, room);
    assert.ok(hit.y < 0, room);
  }
});

function makeParent() {
  const make = tag => ({
    tag, ownerDocument: {createElementNS: (_, name) => make(name)}, attrs: {}, children: [],
    append(node){this.children.push(node);node.parentNode=this;},
    setAttribute(key,value){this.attrs[key]=String(value);},
    remove(){this.parentNode.children=this.parentNode.children.filter(node=>node!==this);this.parentNode=null;}
  });
  return make('svg');
}
const current = (group, key) => group.children.filter(node => Object.hasOwn(node.attrs, key) && Number(node.attrs.opacity) > 0);
const y = (node, origin) => origin.y + Number(node.attrs.transform.match(/^translate\(\S+ ([^)]*)\)/)[1]);

test('larger fragments descend through the upper frame first, with no contact art or simultaneous dust',()=>{
  const parent=makeParent(), origin={x:915,y:-34};
  const fallout=mountCeilingImpact(parent,origin), group=parent.children[0];
  assert.ok(group.children.every(n=>Object.hasOwn(n.attrs,'data-ceiling-chip')||Object.hasOwn(n.attrs,'data-ceiling-dust')));
  const chips='data-ceiling-chip', dust='data-ceiling-dust';
  fallout.sample(0);
  assert.equal(current(group,chips).length+current(group,dust).length,0);
  fallout.sample(95);
  assert.ok(current(group,chips).length>0 && current(group,chips).length<16);
  const first=current(group,chips)[0], firstY=y(first,origin);
  fallout.sample(425);
  assert.ok(current(group,chips).length>=12);
  assert.ok(y(first,origin)>firstY+100);
  assert.equal(current(group,dust).length,0);
  fallout.sample(875);
  assert.ok(current(group,dust).length>=10);
  const speck=current(group,dust)[0], speckY=y(speck,origin), alpha=Number(speck.attrs.opacity);
  fallout.sample(1175);
  assert.ok(y(speck,origin)-speckY>10 && y(speck,origin)-speckY<65,'dust falls slowly');
  assert.ok(Number(speck.attrs.opacity)<alpha,'dust fades while falling');
  assert.equal(current(group,chips).length,0,'large fragments have left');
  assert.ok(current(group,dust).every(node=>Number(node.attrs.rx)<2));
  fallout.sample(CEILING_FALLOUT_MS);
  assert.equal(parent.children.length,0);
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
