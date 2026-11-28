# C14 — portable source-review reproductions

These are review fixtures, not live ETHOS events or new browser qualification. Run only in a disposable source export. Keep the actual C13 worktree, owner preview and historical evidence untouched.

## Four reproducible sound and qualification findings

Use a fresh, disposable export of `50cc3a8f281e06c958e81cd330944593d553f878` from the visualizer review branch. For example, run `git archive --format=zip -o visualizer-c14-disposable.zip 50cc3a8f281e06c958e81cd330944593d553f878 visualizer` and extract it under a temporary directory. Run the probes from the exported `visualizer/prototype` with Node 22+ and the development fixture’s `@napi-rs/canvas` available. Paths and line numbers below refer to this revision. **The final probe deliberately changes one file in the disposable export.** No browser, running preview, account or runtime producer is needed.

The C13 commit contains the historical C12 case files from `761530fd41851874e441945b90fea1f652d5db53`. To repeat the original cross-revision measurement exactly, also copy the saved `evidence/c13-review-repairs-initial` folder from the review worktree into this export. That first attempt was captured on `995719cfe09b1305749417ad0a1a4572ff836fe9`. The audit probe identifies when it substitutes controlled fixtures for that optional folder.

### P2. Capsule travel and sound duration diverge on a slow foreground frame clock

`app.js:160` credits up to 60 ms per callback. The intake and outlet use that tween at `app.js:299` and `app.js:321`. The source and pan follow AudioContext time at `sound.js:268`. Save the following as `transport-probe.mjs` and run `node transport-probe.mjs`. It reuses the committed DOM/RAF and mock AudioContext fixtures, runs the production Play listener through the first intake, and reads the real synthesized buffer length.

~~~js
import {readFileSync,writeFileSync,unlinkSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
const read = p => readFileSync(p,'utf8');
const fixture = read('qa/choreography-check.mjs').split('const record = process.argv.indexOf')[0];
const tests = read('sound.test.mjs');
const mock = tests.slice(tests.indexOf('function mockAudio('),tests.indexOf('\ntest('));
const boot = [
  "import {createWorkshopSound,synthesizeCue} from '../sound.js';", mock,
  'const {ctx}=mockAudio();',
  "Object.defineProperty(ctx,'currentTime',{get:()=>elapsed/1000});",
  'globalThis.AudioContext=class {constructor(){return ctx;}};',
  "Object.defineProperty(globalThis,'performance',{value:{now:()=>elapsed}});",
  "await import('../app.js');"
].join('\n');
async function probe() {
  const {samples,sampleRate}=synthesizeCue('intake');
  const audioMs=1000*samples.length/sampleRate;
  await app.sound.setEnabled(true);
  for(const frameMs of [16.67,100]) {
    start('local',false);
    const epoch=app.sound.snapshot().epoch;
    let observed=false;
    for(let i=0;i<400;i++) {
      await tick(frameMs);
      const c=app.sound.trace().find(c=>c.epoch===epoch&&c.name==='intake'&&c.disposition==='played');
      if(c&&app.getState().received.length) {
        const travelMs=+(elapsed-c.scheduledMs).toFixed(2);
        console.log({frameMs,audioMs,travelMs,gapMs:+(travelMs-audioMs).toFixed(2)});
        observed=true;break;
      }
    }
    assert.ok(observed);click('stop-cycle');
  }
}
const file='qa/c14-temporary-transport-probe.mjs';
const script=fixture.replace("await import('../app.js');",()=>boot)+'\nawait ('+probe.toString()+')();';
writeFileSync(file,script,{flag:'wx'});
try {execFileSync(process.execPath,[file],{stdio:'inherit'});} finally {unlinkSync(file);}
~~~

Measured intake PCM lasted 1,630 ms. Travel lasted 1,700.34 ms at 16.67 ms/frame and 2,900 ms at 100 ms/frame. The ordinary 70.34 ms tail became **1,270 ms**. Both runs kept the document visible. These are synthetic foreground frame and device clocks. Chrome playback, speaker latency and perceived synchronization were outside this probe.

### P2. A recording can pass an 81 ms timing error

The live runner calls per-case checks at `qa/av15-probe.js:129`. The matrix and clip consume those results at `qa/av15-browser.mjs:125` and `qa/av15-browser.mjs:161`. The separate auditor reads only case files at `qa/av15-audit.mjs:8`. The 80 ms boundary lives in `qa/av15-coverage.js:96`.

### P2. Mixed runs, missing timing versions and empty reduced traces can pass

Per-receipt version gating and quiet-case validation are at `qa/av15-coverage.js:56` and `qa/av15-coverage.js:68`. This single probe exercises both audit findings. Save it as `audit-probe.mjs` and run `node audit-probe.mjs`.

~~~js
import {existsSync,readFileSync,readdirSync} from 'node:fs';
import {auditReceipts,cueCoverage,timingCoverage} from './qa/av15-coverage.js';
const read=p=>JSON.parse(readFileSync(p,'utf8').replace(/^\uFEFF/,''));
const archive='evidence/av15/cases/', first='evidence/c13-review-repairs-initial/';
const rows=readdirSync(archive).filter(n=>n.endsWith('.json')).map(name=>({name,receipt:read(archive+name)}));
const take=(name,fallback)=>existsSync(first+name)?read(first+name):fallback();
const swap=(name,receipt)=>auditReceipts(rows.map(r=>r.name===name?{name,receipt}:r));
const brief=r=>({cases:r.unique,pairs:r.synchronization.count,errors:r.failures.length,outliers:r.synchronization.outlierCount});
const name='pixel-bright-review-normal.json';
const row=take('cases/'+name,()=>({...read(archive+name),timingVersion:2}));
console.log('source',existsSync(first+'cases/'+name)?'saved C13 receipt':'controlled v2 fixture');
console.log('63 archival plus one replacement',brief(swap(name,row)));
const late=structuredClone(row), pair=late.sync[0];
pair.frameMs=pair.scheduledMs-81;pair.deltaMs=81;
console.log('live/clip',cueCoverage(late,late.cues),timingCoverage(late,late.cues,late.sync));
console.log('separate matrix audit',brief(swap(name,late)));
const clip=take('recording.json',()=>({run:{...read(archive+'atlas-study-split-normal.json'),timingVersion:2}})).run;
for(const p of clip.sync)if(p.name==='nib')p.visualStrokeId='different-stroke';
const inkErrors=()=>timingCoverage(clip,clip.cues,clip.sync).filter(e=>e.startsWith('Ink marker does not identify')).length;
console.log('wrong identities under v2',inkErrors());delete clip.timingVersion;
console.log('same wrong identities without version',inkErrors());
const quiet='pixel-bright-dispatch-reduced.json';
const reduced=take('cases/'+quiet,()=>read(archive+quiet));
console.log('removed events',reduced.cues.length,brief(swap(quiet,{...reduced,cues:[]})));
~~~

The 81 ms injection returns zero live/clip findings and one outlier in the matrix-only audit. With the saved first-attempt evidence, 63 C12 receipts and one genuine C13 receipt return **64 cases, 408 pairs, zero failures**. Eleven altered ink identities trigger eleven identity errors under v2 and zero when the version is omitted. The clip’s existing missing stroke still fails separately. Without the saved clip, the controlled fixture yields twelve identity errors and then zero. Removing all 42 cues from a genuine reduced-dispatch row also leaves zero audit failures.

### P2. The no-argument auditor rewrites the C12 archive

`qa/av15-audit.mjs:6` defaults to the archive, then `qa/av15-audit.mjs:13` writes into it. Run these three commands **in the disposable export only**.

~~~sh
node --input-type=module -e "import{readFileSync}from'node:fs';import{createHash}from'node:crypto';console.log(createHash('sha256').update(readFileSync('evidence/av15/cue-audit.json')).digest('hex'))"
node qa/av15-audit.mjs
node --input-type=module -e "import{readFileSync}from'node:fs';import{createHash}from'node:crypto';console.log(createHash('sha256').update(readFileSync('evidence/av15/cue-audit.json')).digest('hex'))"
~~~

The archived hash `69b98becd63cef7940d094d25601ff35b1ba7512af5656006f7d117c91e1cd07` becomes `9c744a9e75e853cb2fc876bcd7692db437adfca4f46aded6b7575eb7d564b153` on exit 0. The original C12 Chrome measurements remain historical evidence. Neither these rereads nor the transport fixture qualifies C13 in another browser or settles the human listening and fatigue gate.

## Observation and animation reproductions

These checks reproduce five findings against `Autonomous-Agent-Hackathon` commit `50cc3a8f281e06c958e81cd330944593d553f878` on `work/agent-visualizer-20261127`. Paths below start at `visualizer/prototype/`. Use a disposable copy of that directory. The checks run Node against the actual application modules with synthetic input and a controlled animation clock. They require no server, owner preview, audio permission or runtime connection.

## Saved review conflict and work-row priority

Save this block as `observation-repro.mjs` in the disposable prototype directory and run `node observation-repro.mjs`.

```js
import {importObservations} from './observations.js';
import {projectObservedWork} from './work-list.js';

const scope = {source:'fixture', run:'r', worker:'w', queue:'q'};
const snapshot = (seq, facts) => ({kind:'snapshot', seq, facts});
const read = packets => importObservations({version:1, scope, packets});

const listed = snapshot(10, {reviews:['slip']});
const unrelated = {kind:'event', seq:11, type:'role', role:'director', active:true};
const closed = {kind:'event', seq:10, type:'review.closed', review:'slip'};
for (const [label, packets] of [
  ['adjacent conflict', [listed, closed, unrelated]],
  ['delayed conflict', [listed, unrelated, closed]],
  ['delayed conflicting cut', [listed, unrelated, snapshot(10, {reviews:[]})]],
  ['consistent control', [snapshot(10, {reviews:[]}), unrelated, closed]]
]) {
  try {
    const view = read(packets);
    console.log(label, view.cursor, view.reviewCount, view.quality.reviews,
      projectObservedWork(view).filter(row => row.review).map(row => row.id));
  } catch (error) {
    console.log(label, error.message);
  }
}

const view = read([
  snapshot(10, {received:['job'], completed:['job'], reviews:['job']}),
  snapshot(11, {reviews:['job'], activity:{phase:'waiting.approval', item:'job'}})
]);
console.log(view.activity, view.quality.completed, projectObservedWork(view));
```

**P2 · Conflicting review at an inclusive watermark.** The adjacent conflict rejects. The delayed conflict and conflicting cut both return cursor 11, current review count 1 and a `review:slip` row. Sequence 11 contains only a role event. Nothing reopened the slip. The consistent control returns current count zero. Preserve the supplied claims at their original watermarks so a contradictory historical packet rejects the import in either order. Keep historical packets silent and retain the prior screen on rejection. The issue is visible in `observations.js:138`, `:144–150`, `:239–251` and `:258–262`. The inclusive source contract is in `RUNTIME_INTERFACE.md:23–26`.

**P3 · Optional row-summary clarity.** The valid final example returns current “Waiting for approval,” yet the collapsed `work:job` row says “Completed (last known).” Expansion reveals both facts. The historical completion check and separate `review:job` row are correct. If the summary is intended to describe present work, prefer the current activity while preserving the recorded completion as a badge and detail. Repeat with `working`, `stopped.owner` and an independently stale activity. See `work-list.js:94–111`.

## Reduced-motion role, settled ink and Stop

Use Node 22 or later and make the fixture’s existing `@napi-rs/canvas` dependency available. Create a small driver inside the disposable copy. The following command copies the unmodified bootstrap of `qa/choreography-check.mjs:1–152`; its controls, rig, prop tree and `tick()` call the production listeners. Run from the prototype directory.

```sh
node -e "const fs=require('node:fs');const s=fs.readFileSync('qa/choreography-check.mjs','utf8');fs.writeFileSync('qa/repro-animation.mjs',s.split('const record = process.argv.indexOf')[0],{flag:'wx'})"
```

Append this block to `qa/repro-animation.mjs` and run `node qa/repro-animation.mjs`.

```js
const frame = 1000/60;
async function until(test, interval = frame) {
  for (let i = 0; i < 4000; i++) {
    if (test()) return;
    await tick(interval);
  }
  throw Error('Timeout during ' + app.getMotion().phase);
}

start('local', false);
await until(() => Math.abs(app.getSensory().cosmeticPenAngle) > 5);
const before = app.getMotion().props.pen;
click('stop-cycle');
const after = app.getMotion().props.pen;
console.log('Stop', before.rotation, after.rotation,
  Math.hypot(after.x-before.x, after.y-before.y));

const ink = props.get('active-paper')
  .querySelector('[data-paper-shape="flat"]').children.at(-1);
for (const reduced of [false, true]) {
  start('local', reduced);
  const ids = new Set();
  let last = '';
  await until(() => {
    const path = ink.getAttribute('d') || '';
    if (path && path !== last) {
      const id = ink.getAttribute('data-stroke-id');
      if (id) ids.add(id);
      last = path;
    }
    return !app.getMotion().busy;
  });
  console.log('Ink', reduced, [...ids], last.match(/M[-\d.]+ [-\d.]+/g));
}

const director = scene.find(el => el.textContent === 'DIRECTOR').parentNode;
for (const interval of [1000/60, 1000/120]) {
  start('review', true);
  let on = 0, total = 0;
  await until(() => {
    if (!app.getMotion().busy) return true;
    const visible = director.getAttribute('display') === 'inline';
    assert.equal(visible, app.getState().director);
    if (visible) on++;
    total++;
    return false;
  }, interval);
  console.log('Director', {total, visibleTicks:on, visibleMs:on*interval});
}
```

| Finding | Observed on C13 | Focused regression |
| --- | --- | --- |
| P2 · Reduced Director visibility | Flagged-to-review work completes in 12 ticks. The Director sign is active for one tick, 16.67 ms at 60 Hz or 8.33 ms at 120 Hz. The count and unresolved slip survive. `app.js:155–166`, `:304–305`, `scene.js:299–301`. | Separate semantic display time from physical interpolation. Keep a readable, past-tense role receipt after the role ends, or give an authored demo an intentional dwell. Assert current role state remains accurate, final facts agree and history remains readable at both refresh rates. |
| P3 · First stroke of each reduced row disappears | Normal produces 12 stroke identities with drawn lines. Reduced produces 9 and loses `nib-0-0-0`, `nib-0-1-0` and `nib-0-2-0`. The first row starts at page x−3.11 normally and +3.88 reduced. `app.js:201–212`, `scene.js:277–284`. | Seed each row at the landed nib before processing the first endpoint. Assert 12 identities and comparable nonzero line lengths for both modes and a mid-row preference change. Retain reduced-mode decorative silence. The existing four-cadence test at `qa/choreography-check.mjs:251–278` exercises normal mode. |
| P3 · Stop moves a lifted pen | Rotation changes immediately from 124.6896° to 131° and the nib shifts 2.8621 scene pixels. `app.js:39–40`, `:61–65`, `:154`. | Preserve the composed grip rotation through Stop. Compare the complete transform before the click, immediately after it and after more ticks. Test Pause→Stop, subsequent manual wrist movement and the next Play. |

**Coverage sensitivity.** In a separate disposable negative control, adding `translate(20 0)` to the frozen Pixel paper’s grip layer produced exactly 20 scene pixels of error when composing the actual SVG attributes. The existing model-coordinate and parent-name checks still passed. The untouched sample measured zero. This is a blind spot in `qa/av15-probe.js:43–50` and `qa/choreography-check.mjs:133–143`. An independent browser check can project a prop contact and a visible finger landmark through their rendered transforms and require the perturbed case to fail.


## F02: valid under-cap input with an excessive row count

From the same disposable C13 `visualizer/prototype` directory, save this as `capacity-probe.mjs` and run `node capacity-probe.mjs`. It does not create browser DOM rows. It demonstrates admitted/projection capacity; browser responsiveness still needs a bounded acceptance test.

```js
import {performance} from 'node:perf_hooks';
import {importObservations} from './observations.js';
import {projectObservedWork} from './work-list.js';
const input = {version:1,scope:{source:'review-fixture',run:'r1',worker:'w1',queue:'q1'},
  packets:[{kind:'snapshot',seq:0,facts:{
    received:Array.from({length:100000},(_,i)=>'w'+i),completed:[],reviews:[]}}]};
const data=JSON.stringify(input), start=performance.now();
const rows=projectObservedWork(importObservations(JSON.parse(data)));
console.log({bytes:Buffer.byteLength(data),rows:rows.length,elapsedMs:performance.now()-start});
```

Observed: 889,068 bytes, 100,000 projected rows, approximately 416 ms on the review host. Timing is machine-dependent. File upload allows 2,000,000 bytes and paste has no shared bound. The production renderer synchronously projects all admitted rows. Reject unsupported sizes atomically and bound presentation without silently dropping authoritative facts.
