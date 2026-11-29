import test from 'node:test';
import assert from 'node:assert/strict';
import {pixelContact, propAtGrip, solveContact} from './motion.js';
import {
  samplePaperInspection, sampleMaintenance, PAPER_RUSTLE_PROGRESS,
  MAINTENANCE_CUE_PROGRESS, MAINTENANCE_DURATION_MS
} from './desk-gestures.mjs';

const characters = ['pixel', 'nexus', 'atlas', 'aureus'];
const pinch = {x:-58, y:-18};
const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const toRadians = angle => angle * Math.PI / 180;

function readingPose(character) {
  const target = character === 'atlas' ? {x:547, y:515, angle:10} : {x:585, y:470, angle:10};
  const {pose, error} = solveContact('left', target, {shiftX:-64, lean:-2}, {preferElbowOut:character === 'pixel'});
  assert.ok(error < 1);
  return Object.freeze({...pose, leftGrip:'sheet', leftGripAmount:1, rightWrist:6});
}

test('each cast cycles through three reading gestures and restores the existing lay-down pose', () => {
  for (const character of characters) {
    const basePose = readingPose(character);
    const variants = new Set();
    for (let sequence = 0; sequence < 3; sequence++) {
      const sample = progress => samplePaperInspection({character, sequence, progress, basePose});
      variants.add(sample(.5).variant);
      for (const frame of [sample(0), sample(1)]) {
        assert.deepEqual({...basePose, ...frame.pose}, basePose);
        assert.equal(frame.rotation, -12);
        assert.equal(frame.bend, .7);
      }
      assert.ok(Math.abs(sample(.5).rotation + 12) >= 2.5);
      assert.notEqual(sample(.5).bend, .7);
      assert.notEqual(sample(PAPER_RUSTLE_PROGRESS).rotation, -12);
      assert.ok(Math.abs(sample(PAPER_RUSTLE_PROGRESS + .01).rotation - sample(PAPER_RUSTLE_PROGRESS).rotation) > .03);
      if (sample(.5).variant === 'closer') {
        const grip = pixelContact({...basePose, ...sample(.5).pose}, 'left');
        const baseGrip = pixelContact(basePose, 'left');
        assert.ok(grip.x > baseGrip.x + 4 && grip.y < baseGrip.y - 2);
      }
    }
    assert.deepEqual(variants, new Set(['tilt', 'closer', 'flatten']));
  }
});

test('page pinch stays registered to the moving hand at every reading angle', () => {
  for (const character of characters) {
    const basePose = readingPose(character);
    const baseGrip = pixelContact(basePose, 'left');
    for (let sequence = 0; sequence < 3; sequence++) {
      let previousGrip = baseGrip;
      for (let frame = 0; frame <= 120; frame++) {
        const {pose, rotation, bend} = samplePaperInspection({character, sequence, progress:frame/120, basePose});
        const grip = pixelContact({...basePose, ...pose}, 'left');
        const sheet = propAtGrip(grip, {point:pinch, rotation});
        const angle = toRadians(rotation);
        const worldPinch = {
          x:sheet.x + pinch.x*Math.cos(angle) - pinch.y*Math.sin(angle),
          y:sheet.y + pinch.x*Math.sin(angle) + pinch.y*Math.cos(angle)
        };
        assert.ok(distance(grip, worldPinch) < 1e-8);
        assert.ok(Math.abs((grip.angle-baseGrip.angle) - (rotation+12)) < 1e-8);
        assert.ok(distance(grip, previousGrip) < 1 && distance(grip, baseGrip) < 18);
        assert.ok(bend >= 0 && bend <= 1);
        assert.deepEqual(Object.keys(pose), ['leftShoulder', 'leftElbow', 'leftWrist']);
        previousGrip = grip;
      }
    }
  }
});

test('maintenance completes one continuous wrist and finger check above the desk for each cast', () => {
  const basePose = Object.freeze({rightShoulder:0, rightElbow:0, rightWrist:0, rightGrip:'open', rightGripAmount:0});
  const rest = pixelContact(basePose, 'right');
  assert.equal(MAINTENANCE_DURATION_MS, 3200);
  for (const character of characters) {
    const sample = progress => sampleMaintenance({character, progress, basePose});
    const stages = new Set();
    let previous = rest;
    for (let frame = 0; frame <= 200; frame++) {
      const {stage, pose} = sample(frame/200);
      stages.add(stage);
      const grip = pixelContact({...basePose, ...pose}, 'right');
      assert.ok(distance(previous, grip) < 3 && grip.y <= rest.y + .01);
      assert.ok(grip.x > 805 && grip.x < 880 && grip.y >= 480);
      assert.ok(Object.keys(pose).every(key => key.startsWith('right') || key.startsWith('gaze')));
      if (character === 'atlas') assert.ok(!Object.hasOwn(pose, 'gazeX') && !Object.hasOwn(pose, 'gazeY'));
      if (character === 'aureus') {
        assert.ok(!Object.hasOwn(pose, 'rightGrip') && Math.abs(pose.rightWrist ?? 0) <= 12);
      }
      previous = grip;
    }
    assert.deepEqual(stages, new Set(['rest', 'raise', 'check', 'lower']));
    assert.deepEqual(sample(0).pose, {});
    assert.deepEqual(sample(1).pose, {});
    const atCheck = sample(MAINTENANCE_CUE_PROGRESS);
    assert.equal(atCheck.stage, 'check');
    assert.ok(atCheck.pose.rightWrist > sample(.32).pose.rightWrist + 4);
    if (character !== 'aureus') assert.ok(atCheck.pose.rightGripAmount >= .45);
    assert.ok(pixelContact({...basePose, ...atCheck.pose}, 'right').y < rest.y - 26);
  }
});
