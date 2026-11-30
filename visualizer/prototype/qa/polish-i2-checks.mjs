import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

export const repo = fileURLToPath(new URL('../../../', import.meta.url));
export const owned = '[data-music-performance],[data-dance-slot],[data-dance-bell],[data-performance-effects],[data-performance-effects-front],[data-stage-fixture],[data-stage-beam],[data-stage-pool],[data-floor-fog]';
export const sha = value => createHash('sha256').update(value).digest('hex');

export async function destination(arg, pin) {
  assert.match(pin ?? '', /^[a-f0-9]{40}$/, 'Pass a full immutable candidate commit.');
  const out = path.resolve(arg);
  await mkdir(out, {recursive:true});
  assert.deepEqual(await readdir(out), [], 'Choose a new evidence directory.');
  return out;
}

export function checkSources(sources, pin) {
  for (const [file, digest] of Object.entries(sources)) {
    const bytes = execFileSync('git', ['show',pin+':'+file], {cwd:repo,maxBuffer:32*1024*1024});
    assert.equal(sha(bytes),digest,'Served runtime differs from release candidate: '+file);
  }
  assert.ok(Object.keys(sources).length >= 60);
  return {commit:pin,verified:Object.keys(sources).length,sha256:sources};
}

export async function save(out, name, value) {
  await writeFile(path.join(out,name),JSON.stringify(value,null,2)+'\n');
}

export function describeIntervals(gaps) {
  const ordered = [...gaps].sort((a,b)=>a-b);
  const p = value => ordered[Math.max(0,Math.ceil(ordered.length*value)-1)] ?? null;
  return {intervals:gaps.length,median:p(.5),p95:p(.95),p99:p(.99),max:p(1),
    over25:gaps.filter(v=>v>25).length,over50:gaps.filter(v=>v>50).length};
}

export async function resourceSample(page, cdp, collect=false) {
  if (collect) await cdp.send('HeapProfiler.collectGarbage');
  const perf = Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(v=>[v.name,v.value]));
  const counts = await cdp.send('Memory.getDOMCounters');
  const live = await page.evaluate(selector => ({elements:document.querySelectorAll('*').length,
    owned:document.querySelectorAll(selector).length}),owned);
  let detached = null;
  if (collect) {
    const roots = (await cdp.send('DOM.getDetachedDomNodes')).detachedNodes;
    let ownedDetached = 0;
    function inspect(node) {
      if ((node.attributes ?? []).some((v,i)=>i%2===0 && /^data-(music-performance|dance-slot|dance-bell|performance-effects|stage-beam|floor-fog)/.test(v))) ownedDetached++;
      for (const child of [...(node.children ?? []),...(node.shadowRoots ?? [])]) inspect(child);
    }
    for (const entry of roots) inspect(entry.treeNode);
    detached = {roots:roots.length,owned:ownedDetached};
  }
  return {at:new Date().toISOString(),...counts,...live,heap:perf.JSHeapUsedSize,task:perf.TaskDuration,script:perf.ScriptDuration,
    style:perf.RecalcStyleDuration,layout:perf.LayoutDuration,postGC:collect,detached};
}
