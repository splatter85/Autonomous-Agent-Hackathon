import test from 'node:test';
import assert from 'node:assert/strict';
import {pixelContact, propAtGrip, routePoint, smoothstep, solveContact, penGripAtNib, PEN_PINCH, WRITING_PEN_ROTATION, writingPenAngles} from './motion.js';
import {SCENE_ANCHORS} from './scene.js';

const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const angleDifference = (a, b) => Math.abs(((a - b + 540) % 360) - 180);

test('predicted contacts match measured output from the composed Pixel rig', () => {
  // getGripPose measurements in master-scene pixels, taken from both wrists of the actual rig.
  const measurements = [
    [{}, [678.24, 593.16, 0], [864, 593.16, 0]],
    [{shiftX: -146, lean: -8, leftShoulder: 25, leftElbow: 50, leftWrist: 5},
      [415.79837, 574.83809, 72], [723.54563, 579.34626, -8]],
    [{shiftX: 180, lean: 8, rightShoulder: -95.7, rightElbow: 47, rightWrist: 6.5},
      [852.63364, 580.21470, 8], [1120.01778, 486.03238, -34.2]],
    [{recline: 18, lean: -9, shiftX: 124, leftShoulder: 117, leftElbow: -32, leftWrist: -85,
      rightShoulder: -79, rightElbow: 49, rightWrist: 57},
      [745.19013, 470.25101, -9], [1012.10927, 474.01387, 16.33426]]
  ];
  for (const [pose, left, right] of measurements) {
    for (const [side, [x, y, angle]] of [['left', left], ['right', right]]) {
      const actual = pixelContact(pose, side);
      assert.ok(distance(actual, {x, y}) < .001);
      assert.ok(angleDifference(actual.angle, angle) < .001);
    }
  }
});

test('reachable contact and unreachable tray targets report measured error', () => {
  for (const [side, target, initial] of [
    ['left', {x: 419, y: 574}, {shiftX: -170, lean: -5}],
    ['right', {x: 1120, y: 486}, {shiftX: 180, lean: 8}]
  ]) {
    const solved = solveContact(side, target, initial);
    assert.ok(solved.error < .25);
    assert.ok(Math.abs(solved.error - distance(pixelContact(solved.pose, side), target)) < 1e-8);
  }
  const unreachable = solveContact('left', SCENE_ANCHORS.localResult, {});
  assert.ok(unreachable.error > 50);
  assert.equal(unreachable.error, distance(unreachable.contact, SCENE_ANCHORS.localResult));
});

test('the diagonal writing barrel lands at the authored nib without changing its pinch', () => {
  const nib = SCENE_ANCHORS.writing;
  const grip = penGripAtNib(nib);
  assert.equal(180-WRITING_PEN_ROTATION,40);
  assert.ok(Math.abs(distance(grip,nib)-26)<1e-8);
  assert.ok(distance(propAtGrip(grip,{point:PEN_PINCH,rotation:WRITING_PEN_ROTATION}),nib)<1e-8);
});

test("Pixel's writing pen follows the steep right-descending guide while retaining its nib and pinch", () => {
  const {barrel,hand}=writingPenAngles('pixel');
  assert.equal(barrel,75);
  const nib=SCENE_ANCHORS.writing;
  const grip=penGripAtNib(nib,barrel,hand);
  assert.ok(grip.x<nib.x&&grip.y<nib.y);
  assert.ok(Math.abs(distance(grip,nib)-26)<1e-8);
  assert.ok(distance(propAtGrip(grip,{point:PEN_PINCH,rotation:barrel}),nib)<1e-8);
  for (const cast of ['nexus','atlas','aureus']) assert.equal(writingPenAngles(cast).barrel,140);
});

test('paper and pen rotate about their selected pinch, including non-unit scales', () => {
  const grip = {x: 421, y: 574, angle: -68};
  for (const settings of [
    {point: {x: 55, y: -1}, rotation: 12, scale: .85},
    {point: {x: -26, y: 1}, rotation: 33, angleOffset: -7, scale: 1.2, followAngle: true}
  ]) {
    const transform = propAtGrip(grip, settings);
    const radians = Math.PI / 180 * transform.rotation;
    const local = settings.point;
    const at = {
      x: transform.x + transform.scale * (local.x * Math.cos(radians) - local.y * Math.sin(radians)),
      y: transform.y + transform.scale * (local.x * Math.sin(radians) + local.y * Math.cos(radians))
    };
    assert.ok(distance(at, grip) < 1e-8);
  }
});

test('both tube routes travel at distance-based progress and settle on actual endpoints', () => {
  for (const route of [SCENE_ANCHORS.intakeRoute, SCENE_ANCHORS.outboundRoute]) {
    const start = routePoint(route, -1);
    const end = routePoint(route, 2);
    assert.deepEqual([start.x, start.y], route[0]);
    const [x, y] = route.at(-1);
    assert.ok(distance(end, {x, y}) < 1e-8);
  }
  const mid = routePoint([[0, 0], [3, 0], [3, 9]], .5);
  assert.deepEqual(mid, {x: 3, y: 3, rotation: 90});
  assert.deepEqual([smoothstep(0), smoothstep(.5), smoothstep(1)], [0, .5, 1]);
});
