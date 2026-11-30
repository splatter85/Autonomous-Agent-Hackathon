// Short native Chrome verification of the final isolated Package H release.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';

const [release, out, pin] = process.argv.slice(2);
assert.ok(release && out && /^[a-f0-9]{40}$/.test(pin ?? ''));
await mkdir(out);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const manifestBytes = await readFile(path.join(release, 'viewer-release.json'));
const manifest = JSON.parse(manifestBytes);
assert.equal(manifest.sourceCommit, pin);
const viewport = {width: 1536, height: 1100};
const report = {
  pin, release, viewport, host: os.hostname(), manifestSha256: sha(manifestBytes),
  started: new Date().toISOString(), runs: [], served: {}, errors: []
};
const mime = {'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css',
  '.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'};
const server = createServer(async (req, res) => {
  try {
    const name = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname.slice(1));
    if (name === 'favicon.ico') { res.writeHead(204).end(); return; }
    assert.ok(Object.hasOwn(manifest.files, name), name);
    const bytes = await readFile(path.join(release, name));
    const digest = sha(bytes);
    assert.equal(digest, manifest.files[name].sha256, name);
    assert.equal(bytes.length, manifest.files[name].bytes, name);
    report.served[name] = digest;
    res.writeHead(200, {'Content-Type': mime[path.extname(name)] ?? 'application/octet-stream'}).end(bytes);
  } catch (error) {
    report.errors.push(error.message);
    res.writeHead(404).end();
  }
});
const metrics = async session => Object.fromEntries(
  (await session.send('Performance.getMetrics')).metrics.map(row => [row.name, row.value])
);
async function counts(session) {
  await session.send('HeapProfiler.collectGarbage');
  return session.send('Memory.getDOMCounters');
}
function summarize(gaps) {
  const order = gaps.toSorted((a, b) => a - b);
  const percentile = p => order[Math.max(0, Math.ceil(order.length * p) - 1)];
  return {intervals: order.length, p50: percentile(.5), p95: percentile(.95),
    p99: percentile(.99), max: order.at(-1), over25: order.filter(ms => ms > 25).length};
}
let browser;
async function run(scenario, origin) {
  const context = await browser.newContext({viewport, serviceWorkers: 'block'});
  try {
    await context.route('**/*', route => {
      const address = new URL(route.request().url());
      if (address.origin === origin || ['blob:', 'data:'].includes(address.protocol)) return route.continue();
      report.errors.push('Non-local browser request: ' + address.origin);
      return route.abort();
    });
    const page = await context.newPage();
    page.on('pageerror', error => report.errors.push(error.message));
    await page.goto(origin + '/prototype/index.html', {waitUntil: 'networkidle'});
    await page.waitForFunction(() => !!window.pixelPreview?.getSensory());
    await page.evaluate(work => {
      function field(id, value) {
        const element = document.getElementById(id);
        if (element.type === 'checkbox') element.checked = value;
        else element.value = value;
        element.dispatchEvent(new Event('change', {bubbles:true}));
      }
      for (const id of ['auto-rotate','idle-motion','reduced-motion','office-life','atmosphere-enabled']) field(id, false);
      const camera = document.getElementById('auto-cinematics');
      if (camera.getAttribute('aria-pressed') === 'true') camera.click();
      if (work) {
        field('outcome', 'local');
        field('long-work', true);
        field('sample-arrival', 'email');
      }
    }, scenario.work);
    await page.waitForTimeout(480);
    const session = await context.newCDPSession(page);
    await session.send('Performance.enable');
    const restingCounts = await counts(session);
    if (scenario.work) {
      await page.evaluate(() => document.getElementById('play-cycle').click());
      await page.waitForFunction(() => pixelPreview.getMotion().phase.startsWith('Considering')
        && pixelPreview.getSensory().renderedPose.viewWeights?.thinking > .85
        && !document.getElementById('demo-intake').disabled, null, {timeout:45000});
    }
    const beforeCounts = await counts(session);
    const before = await metrics(session);
    const data = await page.evaluate(({duration, work}) => new Promise((resolve, reject) => {
      const click = id => document.getElementById(id).click();
      function read(elapsed) {
        const sensory = pixelPreview.getSensory();
        const motion = pixelPreview.getMotion();
        const pose = pixelPreview.getPose();
        return {elapsed, behavior:sensory.behavior, weights:sensory.renderedPose.viewWeights ?? null,
          baseWeights:pose.viewWeights ?? null, view:pose.view, phase:motion.phase, busy:motion.busy,
          pending:pixelPreview.getState().queued.length, hands:Object.keys(motion.held)};
      }
      let start, previous, intake, stopped, replay;
      const gaps = [];
      function tick(t) {
        try {
          if (start === undefined) {
            start = t;
            if (work) click('demo-intake');
          }
          if (previous !== undefined) gaps.push(Math.round((t - previous) * 1000) / 1000);
          previous = t;
          const elapsed = t - start;
          if (work && !intake) {
            const state = read(elapsed);
            if (state.behavior === 'intake' && state.busy && state.pending > 0
              && Object.values(state.weights ?? {}).filter(weight => weight > .2).length > 1) {
              intake = state;
              click('stop-cycle');
              stopped = read(elapsed);
            }
          } else if (work && !replay && elapsed - intake.elapsed >= 144) {
            click('play-cycle');
            replay = read(elapsed);
          }
          if (elapsed < duration) requestAnimationFrame(tick);
          else resolve({gaps, intake, stopped, replay, final: read(elapsed)});
        } catch (error) { reject(error); }
      }
      requestAnimationFrame(tick);
    }), scenario);
    const after = await metrics(session);
    const measuredCounts = await counts(session);
    const perFrameMs = Object.fromEntries(['TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration']
      .map(key => [key, (after[key] - before[key]) * 1000 / data.gaps.length]));
    const summary = summarize(data.gaps);
    const row = {scenario: scenario.id, ...data, summary, perFrameMs, restingCounts, beforeCounts, measuredCounts};
    report.runs.push(row);
    assert.ok(summary.intervals > scenario.duration / 40);
    if (scenario.work) {
      assert.ok(data.intake && data.stopped && data.replay, 'Required native control witness missing');
      assert.deepEqual(data.stopped.weights, data.intake.weights);
      assert.equal(data.stopped.pending, data.intake.pending);
      assert.equal(data.stopped.busy, false);
      assert.equal(data.replay.busy, true);
      assert.ok(data.final.elapsed - data.replay.elapsed >= 1000, 'Native replay needs at least one second of observation');
      assert.equal(data.final.busy, true);
      assert.ok(!data.final.baseWeights || Object.values(data.final.baseWeights).filter(weight => weight > .2).length < 2);
    }
    await page.evaluate(() => document.getElementById('reset-preview').click());
    await page.waitForTimeout(1600);
    row.afterResetCounts = await counts(session);
    row.afterReset = await page.evaluate(() => {
      const motion = pixelPreview.getMotion(), rendered = pixelPreview.getSensory().renderedPose, pose = pixelPreview.getPose();
      const visibleVisors = [...document.querySelectorAll('[data-part="pixel-head"] g[mask*="-shared-visor"]')]
        .filter(element => getComputedStyle(element).display !== 'none').length;
      return {busy:motion.busy, held:Object.keys(motion.held), queued:pixelPreview.getState().queued.length,
        receiving:pixelPreview.getReceiving().active, renderedView:rendered.view, baseWeights:pose.viewWeights ?? null, visibleVisors,
        foreground:pixelPreview.getLife().foreground};
    });
    assert.deepEqual(row.afterReset, {busy:false, held:[], queued:0, receiving:null,
      renderedView:'front', baseWeights:null, visibleVisors:0, foreground:null});
    assert.equal(row.afterResetCounts.jsEventListeners, row.restingCounts.jsEventListeners);
  } finally { await context.close(); }
}

try {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const {chromium} = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
  browser = await chromium.launch({headless:true,args:['--mute-audio']});
  report.browser = browser.version();
  const origin = 'http://127.0.0.1:' + server.address().port;
  await run({id:'idle', duration:4200, work:false}, origin);
  await run({id:'queued-intake-stop-replay', duration:6800, work:true}, origin);
  assert.deepEqual(report.errors, []);
  report.passed = true;
} catch (error) {
  report.passed = false;
  report.failure = error.stack;
  throw error;
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
  report.driverSha256 = sha(await readFile(new URL(import.meta.url)));
  report.finished = new Date().toISOString();
  await writeFile(path.join(out, 'receipt.json'), JSON.stringify(report, null, 2) + '\n');
}
console.log(JSON.stringify(report.runs.map(({scenario, summary, perFrameMs, afterResetCounts}) =>
  ({scenario, summary, perFrameMs, afterResetCounts}))));
