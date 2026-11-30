// Independent measurements and review crops use rendered geometry and decoded browser video.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';

const [source, output] = process.argv.slice(2);
if (!source || !output) throw Error('Usage: node qa/polish-i-motion-review.mjs MOTION_JSON EMPTY_REVIEW_DIR');
const dir = path.dirname(path.resolve(source));
const outputDir = path.resolve(output);
await mkdir(outputDir, {recursive: true});
assert.deepEqual(await readdir(outputDir), []);
const load = async file => JSON.parse(await readFile(file, 'utf8'));
const meta = await load(source);
const {frames} = await load(path.join(dir, meta.paintedFrames.file));
const film = path.join(dir, meta.video);
const active = frames.filter(f => f.active && f.actors.length);
assert.ok(active.length);
const sub = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const median = a => a.length ? a.slice().sort((x, y) => x - y)[Math.floor(a.length / 2)] : null;
const max = a => a.length ? Math.max(...a) : null;
const min = a => a.length ? Math.min(...a) : null;
const round = x => x == null ? null : Math.round(x * 1000) / 1000;
const instances = new Map(), phases = new Map();
const grips = [], floors = [], headOverlap = [], shoulderDifferences = [];
let depthViolations = 0;
for (const [i, f] of active.entries()) {
  const phase = phases.get(f.phase) ?? {first: f.at, last: f.at, count: 0};
  phase.last = f.at; phase.count++; phases.set(f.phase, phase);
  for (const h of f.held) if (Number.isFinite(h.error)) grips.push(h.error);
  if (f.worker.leftShoulder && f.worker.rightShoulder) {
    shoulderDifferences.push(f.worker.leftShoulder.y - f.worker.rightShoulder.y);
  }
  if (f.actors.some((a, j) => j && a.floor.y + .1 < f.actors[j - 1].floor.y)) depthViolations++;
  for (const a of f.actors) {
    const data = instances.get(a.instance) ?? {slot: a.slot, design: a.design, kind: a.kind, fast: 0, support: [], roll: 0, unchangedHubs: 0};
    instances.set(a.instance, data);
    const prev = active[i - 1]?.actors.find(other => other.instance === a.instance);
    if (!prev || !a.floor || a.opacity < .8 || a.floor.x < 0 || a.floor.x > f.bounds.width) continue;
    if (a.kind === 'rolling') {
      for (const foot of a.feet) if (foot.contact) floors.push(Math.abs(foot.contact.y - a.floor.y));
    }
    if (sub(prev.floor, a.floor) < .7) continue;
    if (a.kind === 'walking') {
      const deltas = a.feet.map((foot, k) => foot.contact && prev.feet[k]?.contact ? sub(foot.contact, prev.feet[k].contact) : null);
      if (deltas.every(Number.isFinite)) {data.fast++; data.support.push(Math.min(...deltas));}
    } else {
      data.roll++;
      if (a.feet.every((foot, k) => foot.hub === prev.feet[k]?.hub)) data.unchangedHubs++;
    }
  }
  for (let a = 0; a < f.actors.length; a++) {
    for (let b = a + 1; b < f.actors.length; b++) {
      const x = f.actors[a], y = f.actors[b];
      if (x.opacity < .8 || y.opacity < .8) continue;
      const p = x.head, q = y.head;
      const w = Math.min(p.x + p.width, q.x + q.width) - Math.max(p.x, q.x);
      const h = Math.min(p.y + p.height, q.y + q.height) - Math.max(p.y, q.y);
      if (w > 0 && h > 0) headOverlap.push({scoreBeat: f.scoreBeat, phase: f.phase, slots: [x.slot, y.slot],
        fraction: w * h / Math.min(p.width * p.height, q.width * q.height)});
    }
  }
}
const actors = [...instances.values()].map(({support, ...item}) => ({...item,
  medianSupportShoeTravel: round(median(support)), maxSupportShoeTravel: round(max(support)),
  movingFramesWithSupportWithinHalfPixel: support.filter(value => value <= .5).length}));
const middle = active.filter(f => ['phrase', 'transition', 'finale'].includes(f.phase));
assert.ok(middle.length, 'No full ensemble phrase was rendered.');
const mid = middle[Math.floor(middle.length / 2)];
const videoInfo = JSON.parse(execFileSync(process.env.FFPROBE_PATH || 'ffprobe',
  ['-v', 'error', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', film], {encoding: 'utf8'}));
const {width, height} = videoInfo.streams[0];
const offset = mid.bounds;
const crop = (l, t, r, b) => {
  const left = Math.max(0, Math.floor(l + offset.left)), top = Math.max(0, Math.floor(t + offset.top));
  const right = Math.min(width, Math.ceil(r + offset.left)), bottom = Math.min(height, Math.ceil(b + offset.top));
  assert.ok(right > left && bottom > top);
  return [right - left, bottom - top, left, top];
};
const actorsInFrame = middle.flatMap(f => f.actors);
const area = crop(min(actorsInFrame.map(a => a.head.x)) - 48,
  min(actorsInFrame.map(a => a.head.y)) - 13,
  max(actorsInFrame.map(a => a.head.x + a.head.width)) + 48,
  max(actorsInFrame.map(a => a.floor.y)) + 13);
const arms = middle.flatMap(f => Object.values(f.worker));
const shoulder = crop(min(arms.map(p => p.x)) - 36, min(arms.map(p => p.y)) - 40,
  max(arms.map(p => p.x)) + 36, max(arms.map(p => p.y)) + 22);
const sheets = [];
function decode(name, region, fps, columns, rows, tileWidth) {
  const filter = ['fps=' + fps, 'crop=' + region.join(':'), 'scale=' + tileWidth + ':-2',
    "drawtext=fontfile='C\\:/Windows/Fonts/arial.ttf':text='%{n}':fontsize=15:fontcolor=white:box=1:boxcolor=black@0.75:x=3:y=3",
    'tile=' + columns + 'x' + rows + ':padding=2:color=black'].join(',');
  execFileSync(process.env.FFMPEG_PATH || 'ffmpeg', ['-v', 'error', '-i', film, '-vf', filter,
    '-fps_mode', 'passthrough', '-q:v', '3', path.join(outputDir, name + '-%02d.jpg')]);
  sheets.push({name, region, fps, columns, rows, tileWidth,
    label: 'Zero-based decoded frame index. Divide by fps for elapsed encoded-video seconds including browser preparation.'});
}
decode('ensemble', area, 6, 2, 8, Math.min(576, area[0]));
decode('timeline', area, 1, 3, 8, Math.min(476, area[0]));
decode('shoulders', shoulder, 6, 4, 5, Math.min(256, shoulder[0]));
const summary = {routine: meta.id, room: meta.room, cast: meta.character, video: film,
  nativeFrames: frames.length, activeFrames: active.length, phases: Object.fromEntries(phases),
  activeSeconds: round((active.at(-1).at - active[0].at) / 1000),
  displayedFormations: [...new Set(active.map(f => f.displayedFormation).filter(Boolean))],
  renderedDepthViolations: depthViolations, actors, peakHeadOverlap: headOverlap.sort((a, b) => b.fraction - a.fraction)[0] ?? null,
  maxTireFloorYPixels: round(max(floors)), measuredHeldGripSamples: grips.length, maxHeldGripError: round(max(grips)),
  shoulderDifferenceRangePx: [round(min(shoulderDifferences)), round(max(shoulderDifferences))],
  naturalCompletion: !frames.at(-1).active && frames.at(-1).stageCount === 0,
  videoDuration: +videoInfo.format.duration, sheets, reviewStatus: 'AWAITING INDEPENDENT PIXEL REVIEW'};
await writeFile(path.join(outputDir, 'metrics.json'), JSON.stringify(summary, null, 2) + '\n');
console.log(JSON.stringify({...summary, phases: Object.keys(summary.phases), sheets: sheets.map(s => s.name)}));
