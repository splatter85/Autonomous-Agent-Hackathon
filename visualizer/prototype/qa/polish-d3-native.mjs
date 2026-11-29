// Combined Package D native recordings and paired, unrecorded Chromium measurements.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdir, readFile, readdir, rename, writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from './polish-a-review-browser.mjs';
import {baseline as bc, begin, click, configure, sha, wide} from './polish-d1-browser.mjs';

const d1 = 'e949f395d94d4e6e2480f21168985d2266be42d3';
const repo = fileURLToPath(new URL('../../../', import.meta.url));
const viewport = {width:1440, height:900};
const pageOptions = {controlled:false, seed:.69, viewport};
const [mode, output, requestedPin] = process.argv.slice(2);
assert.ok(['--video', '--perf'].includes(mode) && output && /^[a-f0-9]{40}$/.test(requestedPin ?? ''),
  'Usage: node qa/polish-d3-native.mjs --video|--perf NEW_OUTPUT QUALIFIED_SOURCE_COMMIT');
const out = path.resolve(output);
await mkdir(out, {recursive:true});
assert.deepEqual(await readdir(out), [], 'Use a fresh output directory for each run');
const git = (...args) => execFileSync('git', args, {cwd:repo, maxBuffer:32*1024*1024});
const sourcePin = git('rev-parse', '--verify', requestedPin + '^{commit}').toString().trim();
assert.equal(sourcePin, requestedPin);

async function verifyResources(sources, reference) {
  const paths = Object.keys(sources.current);
  assert.ok(paths.length > 0);
  git('diff', '--quiet', sourcePin, '--', ...paths);
  for (const rel of paths) {
    git('cat-file', '-e', sourcePin + ':' + rel);
    assert.equal(sha(await readFile(path.join(repo, rel))), sources.current[rel], rel);
  }
  for (const [rel, hash] of Object.entries(sources.base)) {
    assert.equal(sha(git('show', reference + ':' + rel)), hash, rel);
  }
}
async function waitUntilArmed(page) {
  const t = await page.evaluate(() => pixelPreview.getSensory().animationTime + 20500);
  await page.waitForFunction(t => pixelPreview.getSensory().animationTime >= t, t, {timeout:60000,polling:125});
}
async function record(h, cast, action) {
  const {page, context} = await h.pageFor('current', {...pageOptions, recordVideo:{dir:out,size:viewport}});
  const recording = page.video();
  let trace;
  try {
    await configure(page, cast);
    await waitUntilArmed(page);
    await page.evaluate(() => {
      window.__nativeD3 = [];
      let previous;
      function frame(time) {
        const state = pixelPreview.getCamera();
        const root = document.querySelector('#workstation');
        const view = root.getAttribute('viewBox');
        const key = [state.phase, view, state.occurrence].join('|');
        if (key !== previous) {
          window.__nativeD3.push({time, animationTime:pixelPreview.getSensory().animationTime,
            ...state, renderedView:view, motion:pixelPreview.getMotion().phase});
          previous = key;
        }
        if (!window.__nativeD3Done) requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
    });
    // Confirm the native observer has actually sampled the opening wide frame before a fast-admitting wrist visit.
    await page.waitForFunction(()=>window.__nativeD3[0]?.phase==='wide',null,{timeout:5000,polling:'raf'});
    await begin(page, action);
    await page.waitForFunction(() => window.__nativeD3.some(f => f.phase === 'hold'), null, {timeout:70000,polling:80});
    await page.waitForFunction(() => window.__nativeD3.at(-1)?.phase === 'wide', null, {timeout:15000,polling:80});
    // Leave a settled tail in encoded video; browser-clock timestamps may have a different origin.
    await page.waitForTimeout(500);
    trace = await page.evaluate(() => {window.__nativeD3Done = true; return window.__nativeD3;});
    assert.deepEqual(trace.filter((f,i) => !i || f.phase !== trace[i-1].phase).map(f=>f.phase),
      ['wide','enter','hold','return','wide']);
    for (const p of ['enter','return']) assert.ok(trace.filter(f=>f.phase === p).length >= 8);
    assert.ok(trace.every(f=>f.viewBox === f.renderedView));
    assert.equal(trace[0].renderedView, wide);
    assert.equal(trace.at(-1).renderedView, wide);
  } finally { await context.close(); }
  const stem = cast + '-' + action;
  const video = stem + '.webm', traceFile = stem + '-native.json';
  await rename(await recording.path(), path.join(out,video));
  const videoBytes = await readFile(path.join(out,video)), traceBytes = JSON.stringify(trace,null,2) + '\n';
  assert.ok(videoBytes.length > 10240);
  await writeFile(path.join(out,traceFile), traceBytes);
  console.log('recorded',cast,action,trace.length);
  return {cast,action,shot:trace.find(f=>f.phase==='hold').shot,traceFrames:trace.length,
    video:{file:video,bytes:videoBytes.length,sha256:sha(videoBytes)},trace:{file:traceFile,sha256:sha(traceBytes)}};
}

async function metrics(cdp) {
  const {metrics} = await cdp.send('Performance.getMetrics');
  return Object.fromEntries(metrics.map(({name,value})=>[name,value]));
}
async function measure(h, version, scenario, pair) {
  const {page, context} = await h.pageFor(version, pageOptions);
  try {
    await configure(page, 'pixel');
    if (scenario === 'duck-camera') await waitUntilArmed(page);
    if (scenario === 'saved-ledger') {
      await click(page,'load-example');
      await page.waitForFunction(() => pixelPreview.getObservation()?.scope?.source === 'authored-example'
        && document.querySelector('#work-list .work-item summary'), null, {polling:50});
    }
    const cdp = await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const before = await metrics(cdp);
    if (scenario === 'duck-camera') await begin(page,'duck-squeak');
    if (scenario === 'work') await begin(page,'work');
    const duration = scenario === 'duck-camera' ? 9000 : 6000;
    const data = await page.evaluate(({scenario,duration,wide}) => new Promise(resolve => {
      const times=[], camera=new Set(), phases=new Set(), desk=new Set(), changedRows=[];
      const root=document.querySelector('#workstation'), app=pixelPreview;
      const summary=document.querySelector('#work-list .work-item summary');
      let cropped=0, toggles=0;
      function frame(time) {
        const elapsed=time-(times[0]??time);
        times.push(time);
        phases.add(app.getMotion().phase);
        const state=app.getCamera?.();
        if (state) camera.add(state.phase);
        const step=app.getDesk()?.stage;
        if (step) desk.add(step);
        if (root.getAttribute('viewBox') !== wide) cropped++;
        // Identical interactions with the existing summary on both revisions.
        if (scenario === 'saved-ledger' && toggles < 8 && elapsed >= 500*(toggles+1)) {
          summary.click(); toggles++; changedRows.push(summary.parentElement.open);
        }
        if (elapsed < duration) requestAnimationFrame(frame);
        else resolve({times,cropped,phases:[...phases],camera:[...camera],desk:[...desk],changedRows});
      }
      requestAnimationFrame(frame);
    }), {scenario,duration,wide});
    const after = await metrics(cdp);
    const {times, ...activity} = data;
    const gaps = times.slice(1).map((v,i)=>v-times[i]);
    const sorted = [...gaps].sort((a,b)=>a-b);
    const frames = gaps.length, elapsedMs=times.at(-1)-times[0];
    assert.ok(frames>30);
    if (scenario === 'duck-camera') {
      assert.ok(data.desk.length>=3);
      if (version === 'base' && pair === 'bc') assert.equal(data.cropped,0);
      else assert.ok(data.camera.includes('hold') && data.cropped>0);
    } else if (scenario === 'work') {
      assert.ok(data.phases.length>=2);
    } else {
      assert.equal(data.changedRows.length,8);
      assert.ok(data.changedRows.every((open,i,a)=>!i || a[i-1]!==open));
    }
    const pct = p=>sorted[Math.min(frames-1,Math.ceil(p*frames)-1)];
    const sample={pair,version,scenario,frames,elapsedMs,fps:1000*frames/elapsedMs,p50Ms:pct(.5),
      p95Ms:pct(.95),p99Ms:pct(.99),maxMs:sorted.at(-1),over25Ms:gaps.filter(v=>v>25).length,
      taskMsPerFrame:1000*(after.TaskDuration-before.TaskDuration)/frames,
      scriptMsPerFrame:1000*(after.ScriptDuration-before.ScriptDuration)/frames,...activity,gapsMs:gaps};
    console.log('measured',pair,version,scenario,frames,sample.p95Ms,sample.maxMs);
    return sample;
  } finally { await context.close(); }
}

async function physicalNavigation(h) {
  const {page,context}=await h.pageFor('current',pageOptions);
  try {
    await configure(page,'pixel'); await click(page,'load-example');
    await page.waitForFunction(()=>pixelPreview.getObservation()?.scope?.source==='authored-example',null,{polling:50});
    const before=await page.evaluate(()=>pixelPreview.getObservation());
    const target=page.locator('[data-status-target="completed"]');
    const back=page.locator('#work-return');
    await page.evaluate(()=>{
      window.__d3Presses=[];
      document.addEventListener('click',event=>{
        const el=event.target.closest('[data-status-target="completed"],#work-return');
        if (!el || !event.isTrusted) return;
        const t=performance.now(),which=el.id==='work-return'?'return':'completed';
        requestAnimationFrame(()=>window.__d3Presses.push({which,elapsedMs:performance.now()-t,
          view:document.querySelector('#work-view').value,focus:document.activeElement.id}));
      },true);
    });
    for(let i=0;i<8;i++){
      await target.click();
      assert.equal(await page.locator('#work-view').inputValue(),'completed');
      await page.waitForFunction(n=>window.__d3Presses.length===n,2*i+1,{polling:'raf'});
      await back.click();
      await page.waitForFunction(n=>window.__d3Presses.length===n,2*i+2,{polling:'raf'});
      assert.ok(await target.evaluate(el=>el===document.activeElement));
    }
    const activations=await page.evaluate(()=>window.__d3Presses);
    assert.deepEqual(before,await page.evaluate(()=>pixelPreview.getObservation()));
    return {method:'Eight trusted completed-indicator opens and returns on current only. Latency starts in the click capture listener and ends in the next rAF callback; it is not a display presentation timestamp.',activations};
  } finally {await context.close();}
}

function summarize(rows){
  const groups=[];
  for(const pair of ['bc','d1']){
    for(const scenario of ['saved-ledger','work','duck-camera']){
      const versions={};
      for(const version of ['base','current']){
        const runs=rows.filter(r=>r.pair===pair && r.scenario===scenario && r.version===version);
        assert.equal(runs.length,2);
        const gaps=runs.flatMap(r=>r.gapsMs).sort((a,b)=>a-b);
        const frames=gaps.length;
        const weighted=key=>runs.reduce((sum,r)=>sum+r[key]*r.frames,0)/frames;
        versions[version]={frames,fps:1000*frames/runs.reduce((sum,r)=>sum+r.elapsedMs,0),
          p95Ms:gaps[Math.ceil(frames*.95)-1],p99Ms:gaps[Math.ceil(frames*.99)-1],maxMs:gaps.at(-1),
          over25Ms:gaps.filter(g=>g>25).length,taskMsPerFrame:weighted('taskMsPerFrame'),
          scriptMsPerFrame:weighted('scriptMsPerFrame'),cropped:runs.reduce((sum,r)=>sum+r.cropped,0)};
      }
      groups.push({pair,scenario,...versions,taskDeltaMsPerFrame:versions.current.taskMsPerFrame-versions.base.taskMsPerFrame,
        scriptDeltaMsPerFrame:versions.current.scriptMsPerFrame-versions.base.scriptMsPerFrame});
    }
  }
  return groups;
}

const results={completed:false,sourcePin,host:os.hostname(),os:os.release(),viewport,
  harnessSha256:sha(await readFile(fileURLToPath(import.meta.url))),
  baselinePins:{bc,d1},mode,rows:[],runs:[]};
const reportFile=path.join(out,mode==='--video'?'native.json':'perf.json');
async function save() {await writeFile(reportFile,JSON.stringify(results,null,2)+'\n');}
try {
  for (const [pair,reference] of (mode==='--video' ? [['capture',bc]] : [['bc',bc],['d1',d1]])) {
    const h=await setup({baseline:reference});
    try {
      results.browser=h.browser.version();
      if(mode==='--video') {
        for(const [cast,action] of [['pixel','work'],['nexus','duck-squeak'],['atlas','wrist-check'],['aureus','window']]) {
          results.rows.push(await record(h,cast,action)); await save();
        }
      } else {
        for(const scenario of ['saved-ledger','work','duck-camera']) {
          for(const version of ['base','current','current','base']) {
            results.rows.push(await measure(h,version,scenario,pair)); await save();
          }
        }
      }
      if (mode==='--perf' && pair==='d1') results.physicalNavigation=await physicalNavigation(h);
      assert.deepEqual(h.errors,[]);
      await verifyResources(h.sources,reference);
    } finally {
      results.runs.push({pair,browser:h.browser.version(),sources:h.sources,errors:h.errors});
      await h.close();
    }
  }
  if(mode==='--perf')results.pairedSummary=summarize(results.rows);
  results.completed=true;
} catch(error) {results.failure=error.stack;throw error;}
finally {await save();}
