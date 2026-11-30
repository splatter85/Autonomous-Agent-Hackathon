import test from 'node:test';
import assert from 'node:assert/strict';
import {createPresentationCamera} from './presentation-camera.mjs';

const wide = '0 0 1536 865';
const cast = {character:'nexus', room:'bright'};
function cue(id='director-1') {
  return {id, kind:'desk-keepsake', priority:2, rect:{x:190, y:71, width:1088, height:1088*865/1536}};
}
function warm() {
  const camera = createPresentationCamera();
  camera.step(0, cast);
  return camera;
}
function sample(camera, now, shot, overrides) {
  return camera.step(now, {...cast, shot, ...overrides});
}
function coords(frame) {
  return frame.viewBox.split(' ').map(Number);
}

test('full window, locked hold and return follow the existing clock at any sample rate', () => {
  const shot = cue(), camera = warm();
  assert.equal(camera.snapshot().viewBox, wide);
  assert.equal(sample(camera, 19999, null).phase, 'wide');
  assert.deepEqual(sample(camera, 20000, shot), {
    viewBox:wide, phase:'enter', shot:shot.kind, occurrence:shot.id, reason:null
  });
  const half = sample(camera, 20650, shot);
  assert.deepEqual(coords(half).slice(0,3), [95, 35.5, 1312]);
  const hold = sample(camera, 21300, shot);
  assert.equal(hold.phase, 'hold');
  assert.deepEqual(coords(hold).slice(0,3), [190, 71, 1088]);
  shot.rect.x = 10;
  assert.strictEqual(sample(camera, 22500, shot), hold);
  const release = sample(camera, 24450, shot);
  assert.equal(release.viewBox, hold.viewBox);
  assert.equal(release.phase, 'return');
  assert.equal(sample(camera, 25200, shot).viewBox, half.viewBox);
  assert.equal(sample(camera, 25950, shot).viewBox, wide);
  assert.equal(camera.snapshot().phase, 'wide');
});

test('there is no late replay or queue after opening, cooldown or a completed occurrence', () => {
  const camera = warm(), early = cue('early'), first = cue('first');
  assert.equal(sample(camera, 19500, early).phase, 'wide');
  assert.equal(sample(camera, 20100, early).phase, 'wide');
  assert.equal(sample(camera, 21000, first).phase, 'enter');
  assert.equal(sample(camera, 26950, first).phase, 'wide');
  const cooling = cue('cooling');
  assert.equal(sample(camera, 81949, cooling).phase, 'wide');
  assert.equal(sample(camera, 81950, cooling).phase, 'wide');
  assert.equal(sample(camera, 81951, first).phase, 'wide');
  assert.equal(sample(camera, 81952, cue('next')).phase, 'enter');
});

test('loss or replacement during a move eases out of the current rectangle without cutting to the replacement', () => {
  const camera = warm(), first = cue(), next = cue('new-event');
  sample(camera, 20000, first);
  const half = sample(camera, 20650, first);
  const release = sample(camera, 20650, next);
  assert.equal(release.viewBox, half.viewBox);
  assert.equal(release.phase, 'return');
  assert.equal(release.occurrence, first.id);
  const halfwayOut = sample(camera, 21400, null);
  assert.deepEqual(coords(halfwayOut).slice(0,3), [47.5, 17.75, 1424]);
  assert.equal(sample(camera, 22150, next).viewBox, wide);
  assert.equal(sample(camera, 80000, next).phase, 'wide');
});

test('active physical interaction freezes a moving target and survives a long clock gap', () => {
  const camera = warm(), shot = cue();
  sample(camera, 20000, shot);
  const moving = sample(camera, 20300, shot);
  assert.strictEqual(sample(camera, 20400, shot, {interactionActive:true}), moving);
  assert.strictEqual(sample(camera, 80000, shot, {interactionActive:true}), moving);
  assert.equal(sample(camera, 80025, shot).viewBox, moving.viewBox);
  assert.notEqual(sample(camera, 80100, shot).viewBox, moving.viewBox);
  assert.equal(camera.reset(80100, 'desk-activation').viewBox, wide);
  assert.equal(sample(camera, 150000, shot).phase, 'wide');
});

test('disable, context change and direct reset restore exact wide synchronously', () => {
  const camera = warm(), shot = cue();
  sample(camera, 20000, shot);
  sample(camera, 20500, shot);
  const disabled = sample(camera, 20500, shot, {enabled:false, interactionActive:true});
  assert.equal(disabled.viewBox, wide);
  assert.equal(disabled.reason, 'disabled');
  for (let now=21000; now<=80000; now+=1000) {
    assert.strictEqual(sample(camera, now, null, {enabled:false}), disabled);
  }
  const second = cue('next');
  assert.equal(sample(camera, 80001, second).phase, 'enter');
  sample(camera, 81000, second);
  assert.equal(sample(camera, 81000, second, {character:'atlas'}).reason, 'context');
  assert.equal(camera.snapshot().viewBox, wide);
  const third = cue('third');
  assert.equal(sample(camera, 145000, third, {character:'atlas'}).phase, 'enter');
  assert.equal(sample(camera, 146000, third, {character:'atlas', room:'study'}).viewBox, wide);
  assert.equal(camera.reset(150000, 'stop').reason, 'stop');
  assert.equal(camera.snapshot().phase, 'wide');
});

test('invalid and offscreen rectangles cannot move the view and the clock cannot run backward', () => {
  const camera = warm();
  const badRects = [
    {x:0, y:0, width:-10, height:10}, {x:0, y:0, width:100, height:100},
    {x:-1, y:0, width:1000, height:1000*865/1536},
    {x:800, y:0, width:1000, height:1000*865/1536},
    {x:12, y:400, width:1000, height:1000*865/1536}, {x:NaN, y:2}
  ];
  for (const [i, rect] of badRects.entries()) {
    assert.equal(sample(camera, 21000, {...cue('bad'+i), rect}).viewBox, wide);
  }
  const good = cue();
  sample(camera, 21000, good);
  const moving = sample(camera, 21300, good);
  assert.strictEqual(sample(camera, 21009, good), moving);
  assert.strictEqual(sample(camera, NaN, good), moving);
});

test('every transition frame preserves aspect and source bounds; repeated offers keep the room wide over 90 percent of the time', () => {
  const camera = warm();
  let wideFrames = 0, total = 0, lastStart = -Infinity, activeId = null, starts = 0;
  for (let now=0; now<360000; now+=25) {
    const offered = cue('offer-' + Math.floor(now/5000));
    const frame = sample(camera, now, offered);
    const [x,y,w,h] = coords(frame);
    assert.ok(x>=0 && y>=0 && x+w<=1536.001 && y+h<=865.001);
    assert.ok(Math.abs(w*865/1536-h)<.002);
    if (frame.phase === 'wide') wideFrames++;
    else if (frame.occurrence !== activeId) {
      assert.ok(now-lastStart>=55000+5950);
      lastStart = now; activeId = frame.occurrence; starts++;
    }
    total++;
  }
  assert.ok(starts>=5);
  assert.ok(wideFrames/total>.9);
});

test('a pen shot approaches before contact, holds through the demo writing pass and then eases out', () => {
  const camera = warm(), shot = {...cue('demo-1/pen'), kind:'pen-work', priority:3};
  assert.equal(sample(camera, 20000, shot).phase, 'enter');
  const middle = sample(camera, 20525, shot);
  assert.deepEqual(coords(middle).slice(0,3), [95, 35.5, 1312]);
  const hold = sample(camera, 21050, shot);
  assert.equal(hold.phase, 'hold');
  assert.strictEqual(sample(camera, 22549, shot), hold);
  assert.equal(sample(camera, 22550, null).phase, 'return');
  assert.equal(sample(camera, 23300, null).viewBox, middle.viewBox);
  assert.equal(sample(camera, 24050, null).viewBox, wide);
  assert.equal(sample(camera, 79049, cue('cooling')).phase, 'wide');
  assert.equal(sample(camera, 79050, shot).phase, 'wide');
  assert.equal(sample(camera, 79051, cue('new')).phase, 'enter');
});
