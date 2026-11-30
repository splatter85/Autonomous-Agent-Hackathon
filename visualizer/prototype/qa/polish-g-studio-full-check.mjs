// Windows Chromium smoke review through the public studio controls.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const {STUDIO_EVENTS, STUDIO_MODULES} = await import('../test-studio-catalog.mjs');
const root = fileURLToPath(new URL('../../', import.meta.url));
const out = path.resolve(process.argv[2] || '');
assert.ok(process.argv[2], 'Usage: node qa/polish-f-studio-check.mjs NEW_EVIDENCE_DIRECTORY');
await mkdir(out, {recursive: true});
assert.deepEqual(await readdir(out), [], 'Choose an empty evidence directory');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const types = {'.html':'text/html', '.mjs':'text/javascript', '.js':'text/javascript', '.css':'text/css',
  '.json':'application/json', '.svg':'image/svg+xml', '.png':'image/png', '.jpg':'image/jpeg',
  '.jpeg':'image/jpeg', '.webp':'image/webp'};
const receipt = {host:os.hostname(), os:os.release(), browser:null, harness:hash(await readFile(fileURLToPath(import.meta.url))),
  completed:false, served:{}, errors:[], actions:[], checks:{}, captures:[]};
const save = () => writeFile(path.join(out, 'receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://127.0.0.1');
    const name = decodeURIComponent(url.pathname).replace(/^\/+/, '') + (url.pathname.endsWith('/') ? 'index.html' : '');
    const absolute = path.resolve(root, name);
    if (!absolute.startsWith(path.resolve(root) + path.sep)) throw new Error('Invalid path');
    const bytes = await readFile(absolute);
    const digest = hash(bytes);
    if (receipt.served[name] && receipt.served[name] !== digest) receipt.errors.push('Served bytes changed for ' + name);
    receipt.served[name] = digest;
    res.writeHead(200, {'Content-Type':types[path.extname(name)] || 'application/octet-stream', 'Cache-Control':'no-store'}).end(bytes);
  } catch { res.writeHead(404).end(); }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = 'http://127.0.0.1:' + server.address().port;
const browser = await chromium.launch({headless:true, args:['--mute-audio']});
receipt.browser = browser.version();
const sentinels = {
  'operator-workshop.appearance.v1': JSON.stringify({version:1, character:'atlas', room:'observatory'}),
  'operator-workshop.discovery.v1': JSON.stringify({version:1, entries:[]}),
  'operator-workshop.music-volume.v1': '0.77',
  'polish-f-review-control': 'unchanged'
};
async function instrument(context) {
  const requests = [], violations = [];
  context.on('request', request => requests.push(request.url()));
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin || /observation-source\.json|automatic-dj\.config\.json|maintained-observation|\/sandbox\//.test(url.pathname)) {
      violations.push(url.href);
      await route.abort();
      return;
    }
    await route.continue();
  });
  await context.addInitScript(({origin, sentinels}) => {
    if (location.origin !== origin) return;
    const logs = window.__reviewStorageAccess = [];
    const loops = new Set(); window.__reviewLoops = () => loops.size;
    const begin = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function(...args) {
      if (this.loop) { loops.add(this); this.addEventListener('ended',()=>loops.delete(this),{once:true}); }
      return begin.apply(this,args);
    };
    if (window === top) {
      for (const [key, value] of Object.entries(sentinels)) {
        if (localStorage.getItem(key) === null) localStorage.setItem(key, value);
      }
    }
    for (const name of ['getItem', 'setItem', 'removeItem', 'clear']) {
      const ordinary = Storage.prototype[name];
      Storage.prototype[name] = function(...args) {
        if (this === localStorage) logs.push([name, args[0] ?? null]);
        return ordinary.apply(this, args);
      };
    }
    if (globalThis.indexedDB) {
      const ordinary = IDBFactory.prototype.open;
      IDBFactory.prototype.open = function(...args) { logs.push(['indexedDB.open', args[0]]); return ordinary.apply(this, args); };
    }
    if (globalThis.navigator?.locks) {
      const ordinary = LockManager.prototype.request;
      LockManager.prototype.request = function(...args) { logs.push(['locks.request', args[0]]); return ordinary.apply(this, args); };
    }
  }, {origin, sentinels});
  return {requests, violations};
}
async function capture(page, name) {
  const bytes = await page.screenshot({path:path.join(out, name), type:'jpeg', quality:90, animations:'allow'});
  receipt.captures.push({name, sha256:hash(bytes), viewport:page.viewportSize()});
}
const callable = STUDIO_EVENTS.filter(row => row.action);
const references = STUDIO_EVENTS.filter(row => !row.action);
const eventSelector = id => '#catalog-list button[data-event-id="' + id + '"]';
async function openStudio(context, viewport) {
  const page = await context.newPage();
  page.on('pageerror', err => receipt.errors.push(err.message));
  page.on('response', response => {
    if (response.status() >= 400 && !response.url().endsWith('/favicon.ico')) {
      receipt.errors.push(response.status() + ' ' + response.url());
    }
  });
  await page.setViewportSize(viewport);
  await page.goto(origin + '/prototype/test-studio.html', {waitUntil:'networkidle'});
  const handle = await page.locator('#viewer').elementHandle();
  const frame = await handle.contentFrame();
  assert.ok(frame);
  await frame.waitForFunction(() => window.visualizerStudio?.status().ready, null, {timeout:20000});
  assert.equal(new URL(frame.url()).searchParams.get('studio'), '1');
  assert.equal(await frame.locator('svg#workstation').count(), 1);
  assert.equal(await page.locator('iframe').count(), 1);
  await page.waitForFunction(() => !document.getElementById('context').disabled);
  return {page, frame};
}
async function play(page, frame, row) {
  const choice = page.locator(eventSelector(row.id));
  await choice.click();
  // A library row is the studio's one-click Play button.
  await frame.waitForFunction(id => {
    const s = window.visualizerStudio.status(); return s.activeId === id || Boolean(s.error);
  }, row.id, {timeout:10000});
  // Stop and Reset stay available during preparation. Play unlocks after the selected context has settled.
  await page.waitForFunction(() => !document.getElementById('play').disabled);
  const status = await frame.evaluate(() => window.visualizerStudio.status());
  assert.equal(status.error, null, row.id + ': ' + status.error);
  assert.equal(status.activeId, row.id);
  return status;
}
async function inspect(frame) {
  return frame.evaluate(() => {
    const api = pixelPreview, studio = visualizerStudio.status();
    const motion = api.getMotion(), receive = api.getReceiving().active, life = api.getLife(), desk = api.getDesk();
    const a = api.getAtmosphere(), c = api.getCamera(), sensory = api.getSensory(), pose = api.getPose();
    const svg = document.querySelector('#workstation');
    return {id:studio.activeId, phase:studio.phase, paused:studio.paused, source:studio.source, observation:api.getObservation(),
      motion:motion.phase, busy:motion.busy, actor:motion.character, room:motion.room,
      viewBox:svg.getAttribute('viewBox'), baseView:pose.view, expression:pose.expression,
      life:[life.foreground, life.background, life.reaction, life.pending].filter(Boolean),
      desk:desk?.kind || null, deskStage:desk?.stage || null, weather:a?.weather?.kind || null,
      windowEvent:a?.event?.id || null, camera:c.phase, cameraShot:c.shot || c.id || null,
      behavior:sensory.behavior, animationTime:sensory.animationTime,
      pose:{view:sensory.renderedPose.view, expression:sensory.renderedPose.expression, blink:sensory.renderedPose.blink,
        tilt:sensory.renderedPose.tilt, gazeX:sensory.renderedPose.gazeX, gazeY:sensory.renderedPose.gazeY,
        recline:sensory.renderedPose.recline, leftElbow:sensory.renderedPose.leftElbow, rightElbow:sensory.renderedPose.rightElbow},
      discoveries:api.getDiscoveries().discovered,
      workPhase:api.getState().phase, entities:svg.querySelectorAll('[data-office-extra], [data-courier], [data-receiving-email]').length,
      receiving:receive && {route:receive.route,courier:receive.courier,variant:receive.variant,phase:receive.phase,
        visible:receive.frame?.visible, paper:receive.frame?.paper?.visible, progress:receive.progress},
      cues:api.trace().filter(item => item.kind === 'cue').slice(-3).map(item => item.name)};
  });
}
async function safety(page, frame, net) {
  const storageRead = () => [...Array(localStorage.length)].map((_, idx) => localStorage.key(idx))
    .map(key => [key, localStorage[key]]).sort(([a], [b]) => a.localeCompare(b));
  assert.deepEqual(Object.fromEntries(await page.evaluate(storageRead)), sentinels);
  const access = (await Promise.all([page.evaluate(() => window.__reviewStorageAccess), frame.evaluate(() => window.__reviewStorageAccess)])).flat();
  assert.deepEqual(access.filter(([name, key]) => name === 'clear' || name.includes('.') || Object.hasOwn(sentinels, key)), []);
  assert.deepEqual(net.violations, []);
  const state = await frame.evaluate(() => ({source:visualizerStudio.status().source, observation:pixelPreview.getObservation(), journal:pixelPreview.getDiscoveries().discovered}));
  assert.equal(state.source, 'synthetic-only');
  assert.equal(state.observation, null);
  assert.equal(state.journal, 0);
  return {networkRequests:net.requests.length, blockedRequests:net.violations, sharedReadsOrWrites:access.length, ...state};
}
async function browserControls(page) {
  const list = page.locator('#catalog-list button[data-event-id]');
  await page.locator('#availability-filter').selectOption('play');
  assert.deepEqual((await list.evaluateAll(nodes => nodes.map(node => node.dataset.eventId))).sort(),
    callable.map(row => row.id).sort(), 'Every callable registry case has one control');
  await page.locator('#availability-filter').selectOption('reference');
  assert.equal(await list.count(), 0, 'Reference entries cannot dispatch a rehearsal');
  const referenceText = await page.locator('#catalog-list').innerText();
  assert.ok(referenceText.includes(references[0].label));
  await page.locator('#availability-filter').selectOption('');
  await page.locator('#module-filter').selectOption('receiving');
  assert.equal(await list.count(), callable.filter(row => row.module === 'receiving').length);
  await page.locator('#search').fill('zz-no-match-polish-f');
  assert.equal(await list.count(), 0);
  assert.ok(await page.locator('#empty-results').isVisible());
  await page.locator('#clear-filters').click();
  assert.equal(await list.count(), callable.length);
  return {modules:STUDIO_MODULES.length, rows:STUDIO_EVENTS.length, callable:callable.length,
    reference:references.length, search:true, availabilityAndModuleFilters:true};
}
async function witness(frame, row) {
  const s = await inspect(frame);
  assert.equal(s.id, row.id);
  assert.equal(s.observation, null);
  assert.equal(s.source, 'synthetic-only');
  assert.equal(s.discoveries, 0);
  if (row.action === 'receiving') {
    await frame.waitForFunction(args => {
      const active = pixelPreview.getReceiving().active;
      return active?.route === args.route && active.frame && (!args.courier || active.courier === args.courier && active.variant === args.variant);
    }, row.args, {timeout:3000});
    const {receiving} = await inspect(frame);
    if (row.args.route === 'unknown') {
      assert.equal(receiving.courier, null); assert.equal(receiving.variant, null);
      assert.equal(receiving.visible, false); assert.equal(receiving.paper, false);
    }
    s.receiving = receiving;
  } else if (row.action === 'life') {
    await frame.waitForFunction(kind => {
      const l = pixelPreview.getLife(); return [l.background,l.foreground,l.reaction].includes(kind);
    }, row.args.kind, {timeout:2500});
    s.life = (await inspect(frame)).life;
    if (row.args.locomotion) assert.equal(await frame.locator('[data-office-extra]').first().getAttribute('data-office-extra'),row.args.locomotion);
    if (row.args.kind==='cart-double-take') assert.equal(await frame.evaluate(()=>pixelPreview.getLife().backgroundTask.variant),row.args.variant);
  } else if (row.action === 'desk') {
    assert.equal(s.desk, row.args.kind);
    if (row.args.variant!==undefined) assert.equal(await frame.evaluate(()=>pixelPreview.getDesk().variant),row.args.variant);
  } else if (row.action === 'outdoor') {
    await frame.waitForFunction(kind => pixelPreview.getAtmosphere()?.event?.id === kind, row.args.kind, {timeout:3000});
    s.windowEvent = (await inspect(frame)).windowEvent;
  } else if (row.action === 'audio') {
    const audio = await frame.evaluate(cue => pixelPreview.sound.trace().filter(r => r.name === cue).at(-1), row.args.cue);
    assert.ok(audio, 'Missing synthesis evidence for ' + row.id);
    assert.equal(audio.disposition, 'played', row.id + ' audio disposition');
    s.audio = {name:audio.name, disposition:audio.disposition};
  } else if (row.action === 'pose') {
    const {kind,value} = row.args;
    const visible = await frame.evaluate(() => pixelPreview.getPose());
    if (kind === 'armDepth') {
      assert.equal(visible.leftArmDepth, value); assert.equal(visible.rightArmDepth, value);
    } else if (Object.hasOwn(visible,kind) && kind !== 'blink') assert.equal(visible[kind], value);
  } else if (row.action === 'environment') {
    const {setting,value} = row.args;
    const ids = {time:'atmosphere-time',weather:'atmosphere-weather',desk:'desk-style',tube:'tube-style'};
    if (setting === 'room') assert.equal(s.room, value);
    else if (['machine','inbound','outlet'].includes(setting)) {
      assert.equal(await frame.evaluate(key => pixelPreview.getReceiving().styles[key], setting), value);
    } else assert.equal(await frame.locator('#'+ids[setting]).inputValue(), value);
  }
  return s;
}
async function transport(page, frame) {
  const row = callable.find(item => item.id === 'receiving.reginald-funny-b');
  await page.locator('#sound').uncheck();
  await play(page, frame, row);
  await frame.waitForFunction(() => pixelPreview.getReceiving().active?.progress > .46);
  await page.evaluate(() => window.scrollTo(0,0));
  const start = await inspect(frame);
  await capture(page, 'desktop-active.jpg');
  await page.locator('#pause').click();
  await frame.waitForFunction(() => visualizerStudio.status().paused);
  const paused = await inspect(frame);
  await new Promise(resolve => setTimeout(resolve, 250));
  const later = await inspect(frame);
  assert.equal(paused.receiving.progress, later.receiving.progress, 'Paused delivery advanced');
  assert.equal(paused.receiving.phase, later.receiving.phase);
  await page.locator('#pause').click();
  await frame.waitForFunction(progress => pixelPreview.getReceiving().active?.progress > progress + .01, paused.receiving.progress);
  const resumed = await inspect(frame);
  await page.locator('#speed').selectOption('2');
  assert.equal(await page.locator('#speed').inputValue(), '2');
  await page.locator('#stop').click();
  await frame.waitForFunction(() => !visualizerStudio.status().running && !pixelPreview.getReceiving().active);
  const stopped = await inspect(frame);
  assert.equal(stopped.desk, null); assert.equal(stopped.life.length, 0);
  assert.equal(stopped.entities, 0, 'Stop should clear actors and transient delivery art');
  await page.locator('#reset').click();
  await frame.waitForFunction(() => !visualizerStudio.status().running);
  const reset = await inspect(frame);
  assert.equal(reset.receiving, null);
  await page.locator('#speed').selectOption('1');
  return {elapsedStart:start.receiving.progress, paused:paused.receiving.progress, after250ms:later.receiving.progress,
    resumed:resumed.receiving.progress, stopped:stopped.phase, reset:reset.phase, singleRenderer:!frame.isDetached()};
}
async function contextSettings(page, frame) {
  for (const [field, value] of [['character','nexus'],['room','study'],['machine','smart'],['inbound','industrial'],['outbound','transit']]) {
    await page.locator('#scene-'+field).selectOption(value);
  }
  await page.locator('#reduced-motion').check();
  await play(page, frame, callable.find(row => row.id === 'receiving.bolt-funny-b'));
  await frame.waitForFunction(() => pixelPreview.getReceiving().active?.frame);
  const applied = await frame.evaluate(() => ({
    motion:pixelPreview.getMotion().character, room:pixelPreview.getMotion().room,
    reduced:document.getElementById('reduced-motion').checked, styles:pixelPreview.getReceiving().styles,
    courier:pixelPreview.getReceiving().active.courier, variant:pixelPreview.getReceiving().active.variant
  }));
  assert.deepEqual(applied, {motion:'nexus',room:'study',reduced:true,styles:{machine:'smart',inbound:'industrial',outlet:'transit'},
    courier:'bolt',variant:'normal'});
  await page.locator('#reset').click();
  const after = await inspect(frame);
  assert.equal(after.receiving, null);
  assert.equal(after.desk, null);
  return applied;
}
async function soundCleanup(page,frame) {
  await page.locator('#sound').check();
  const row=callable.find(item=>item.id==='audio.nib');
  const checks=[];
  for(const action of ['stop','reset']){
    await play(page,frame,row);
    await frame.waitForFunction(()=>pixelPreview.sound.trace().at(-1)?.disposition==='played');
    await page.locator('#'+action).click();
    await new Promise(resolve=>setTimeout(resolve,300));
    const observed=await frame.evaluate(()=>({loops:window.__reviewLoops(),voices:pixelPreview.sound.snapshot().active,
      running:visualizerStudio.status().running}));
    assert.deepEqual(observed,{loops:0,voices:0,running:false},action+' left sound graph active');
    checks.push({action,...observed});
  }
  await page.locator('#sound').uncheck();
  return checks;
}
async function failedBoot() {
  const context=await browser.newContext();
  await instrument(context);
  try {
    let failed=0;
    await context.route('**/test-studio-runtime.mjs',async route=>{
      if(!failed++){await route.abort();return;}
      await route.continue();
    });
    const page=await context.newPage();
    await page.goto(origin+'/prototype/test-studio.html');
    const retry=page.locator('#retry-viewer');
    await retry.waitFor({state:'visible',timeout:6000});
    assert.ok(await page.locator('#play').isDisabled());
    const message=await page.locator('#stage-message-text').innerText();
    await retry.click();
    await page.waitForFunction(()=>!document.querySelector('#context').disabled,null,{timeout:12000});
    const frame=await (await page.locator('#viewer').elementHandle()).contentFrame();
    const state=await frame.evaluate(()=>visualizerStudio.status());
    assert.ok(state.ready);assert.equal(state.source,'synthetic-only');
    return {forcedFailure:'aborted first child runtime response',message,recovered:true};
  } finally {await context.close();}
}
async function normalBoot() {
  const context = await browser.newContext();
  try {
    const seen = [], page = await context.newPage();
    page.on('request', request => seen.push(new URL(request.url()).pathname));
    page.on('pageerror', err => receipt.errors.push(err.message));
    await page.goto(origin + '/prototype/', {waitUntil:'networkidle'});
    await page.waitForFunction(() => Boolean(window.pixelPreview));
    const state = await page.evaluate(() => ({studio:typeof window.visualizerStudio, source:document.querySelector('#source-mode').textContent,
      observation:pixelPreview.getObservation(), play:!document.querySelector('#play-cycle').disabled}));
    assert.equal(state.studio, 'undefined');
    assert.equal(state.observation, null);
    assert.ok(state.play);
    assert.match(state.source, /demonstration/i);
    assert.ok(seen.some(name => name.endsWith('/observation-source.json')));
    assert.ok(seen.some(name => name.endsWith('/automatic-dj.config.json')));
    await page.locator('#preview-demo').click();
    await page.waitForFunction(() => pixelPreview.getMotion().busy);
    return {...state, observationConfigRequested:true, musicConfigRequested:true, demoStarted:true};
  } finally { await context.close(); }
}
async function mobile() {
  const context = await browser.newContext({viewport:{width:390,height:844}});
  const net = await instrument(context);
  try {
    const {page, frame} = await openStudio(context, {width:390,height:844});
    const row = callable.find(item => item.id === 'office.passer-walking');
    await page.locator('#search').fill('passer-walking');
    await play(page, frame, row);
    const actor = await witness(frame, row);
    await frame.waitForFunction(time=>pixelPreview.getSensory().animationTime >= time+2700, actor.animationTime);
    await page.evaluate(() => window.scrollTo(0,0));
    await capture(page, 'narrow-workstation.jpg');
    await page.locator('#catalog-list').evaluate(node => node.scrollIntoView({block:'end'}));
    await capture(page, 'narrow-library.jpg');
    const dimensions = await page.evaluate(() => ({
      viewport:innerWidth, content:document.documentElement.scrollWidth,
      stageWidth:document.querySelector('#viewer').getBoundingClientRect().width
    }));
    assert.ok(dimensions.content <= dimensions.viewport + 1, 'Horizontal overflow in narrow studio');
    assert.ok(dimensions.stageWidth >= 280);
    return {dimensions, actor:actor.life, isolation:await safety(page, frame, net)};
  } finally { await context.close(); }
}
// The UI, SVG, state owners and event callbacks are unchanged. Only the child
// frame's RAF timestamps advance on demand. Native timing is checked separately.
async function delayedCases() {
  const context = await browser.newContext({viewport:{width:1440,height:900}});
  const net = await instrument(context);
  await context.addInitScript(() => {
    if (new URL(location.href).searchParams.get('studio') !== '1') return;
    let now = performance.now(), id = 0;
    const callbacks = new Map();
    window.requestAnimationFrame = callback => { callbacks.set(++id, callback); return id; };
    window.cancelAnimationFrame = key => callbacks.delete(key);
    window.__reviewAdvance = async (ms) => {
      const seen = [];
      for (let elapsed = 0; elapsed < ms; elapsed += 32) {
        now += 32;
        const queued = [...callbacks.values()]; callbacks.clear();
        for (const callback of queued) callback(now);
        await Promise.resolve(); await Promise.resolve();
        const api = window.pixelPreview;
        if (!api) continue;
        const sensory = api.getSensory(), camera = api.getCamera();
        if (camera.shot && camera.phase !== 'wide') {
          const route=camera.shot==='receiving'?api.getReceiving().active?.route:null;
          seen.push('shot:'+camera.shot+(route?'-'+route:''));
        }
        if (Math.abs(sensory.cosmeticPenAngle) > .1 && api.getMotion().held.pen && sensory.penClear) seen.push('held pen adjustment');
      }
      return [...new Set(seen)];
    };
  });
  try {
    const {page, frame} = await openStudio(context,{width:1440,height:900});
    const cases=[['work.overlap','additional intake'],['work.consultation','role:director'],
      ['work.continuity','role:continuity'],['work.resolve-review','review closed'],
      ['worker.attention-pen-adjust','held pen adjustment'],
      ...callable.filter(row=>row.action==='camera').map(row=>[row.id,'shot:'+row.args.kind])];
    const rows=[];
    for (const [id, expected] of cases) {
      const choice=callable.find(row=>row.id===id);
      if (!choice) continue;
      const traceBefore=await frame.evaluate(()=>pixelPreview.trace().at(-1)?.epoch??0);
      await play(page,frame,choice);
      let elapsed=0;
      const seen=new Set();
      while (elapsed<110000 && !seen.has(expected)) {
        for (const key of await frame.evaluate(()=>window.__reviewAdvance(768))) seen.add(key);
        elapsed+=768;
        const observations=await frame.evaluate(previous=>{
          const trace=pixelPreview.trace().filter(row=>row.epoch>previous && row.kind==='event').map(row=>row.event);
          return {events:trace.map(e=>e.type==='role'&&e.active?'role:'+e.role:e.type==='review.closed'?'review closed':
              e.type==='intake'&&e.queued?'additional intake':e.type), status:visualizerStudio.status().running};
        },traceBefore);
        for (const event of observations.events) seen.add(event);
        if (!observations.status) break;
      }
      rows.push({id,expected,observed:[...seen],elapsedMs:elapsed,passed:seen.has(expected)});
      console.log('Delayed',id,seen.has(expected)?'PASS':'FAIL',elapsed);
    }
    const cleanup=[];
    for (const [id, event, preRoll] of [['worker.idle-pen','visibilitychange',2688],
      ['worker.wake-bird','pagehide',544],['office.passer-walking','visibilitychange',768]]) {
      await play(page, frame, callable.find(row=>row.id===id));
      await frame.evaluate(ms=>window.__reviewAdvance(ms),preRoll);
      const check=()=>({running:visualizerStudio.status().running, pen:pixelPreview.getIdle().ownsPen,
        wake:document.querySelectorAll('[data-idle-wake]').length,
        extras:document.querySelectorAll('[data-office-extra]').length});
      const before=await frame.evaluate(check);
      assert.ok(before.running && (before.pen||before.wake||before.extras),id+' fixture did not reach the visible state');
      await frame.evaluate(event=>{
        if(event==='pagehide') {
          window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}));
        } else {
          Object.defineProperty(document,'hidden',{configurable:true,value:true});
          document.dispatchEvent(new Event('visibilitychange'));
        }
      },event);
      const after=await frame.evaluate(check);
      assert.deepEqual(after,{running:false,pen:false,wake:0,extras:0},id+' left transient rehearsal state');
      await frame.evaluate(event=>{
        if(event==='pagehide') window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}));
        else {delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));}
      },event);
      cleanup.push({id,notification:event,before,after});
    }
    receipt.checks.lifecycleNotifications=cleanup;
    const rate={};
    for(const speed of [.5,1,2]){
      await page.locator('#speed').selectOption(String(speed));
      await play(page,frame,callable.find(row=>row.id==='receiving.bolt-normal'));
      await frame.evaluate(()=>window.__reviewAdvance(192));
      const begin=(await inspect(frame)).receiving.progress;
      await frame.evaluate(()=>window.__reviewAdvance(768));
      rate[speed]=(await inspect(frame)).receiving.progress-begin;
    }
    assert.ok(Math.abs(rate[2]/rate[1]-2)<.02 && Math.abs(rate[1]/rate[.5]-2)<.02,'Playback rate must scale canonical progress');
    receipt.checks.controlledSpeed=rate;
    await safety(page, frame, net);
    return rows;
  } finally {await context.close();}
}
let actionFilter = null;
if (process.argv[3]) actionFilter = new RegExp(process.argv[3]);
try {
  const context = await browser.newContext({viewport:{width:1440,height:900}, reducedMotion:'no-preference'});
  const net = await instrument(context);
  try {
    const {page, frame} = await openStudio(context, {width:1440,height:900});
    const entry = await frame.evaluate(() => visualizerStudio.status());
    const supported = new Set(entry.supportedIds);
    assert.deepEqual([...supported].sort(), callable.map(row=>row.id).sort(), 'Bridge/registry ID mismatch');
    receipt.checks.catalog = await browserControls(page);
    await capture(page, 'desktop-studio.jpg');
    const rows = callable.filter(row => !actionFilter || actionFilter.test(row.id));
    assert.ok(rows.length, 'Action filter selected nothing');
    let soundOn = false;
    for (const row of rows) {
      try {
        if (soundOn !== (row.action === 'audio')) {
          soundOn = row.action === 'audio'; await page.locator('#sound').setChecked(soundOn);
        }
        await play(page, frame, row);
        const observed = await witness(frame, row);
        receipt.actions.push({id:row.id, adapter:row.action, observed});
      } catch (err) {
        const note = String(err.message).split('\n').slice(0,3).join(' ');
        receipt.actions.push({id:row.id, adapter:row.action, error:note});
        console.log('CASE FAILED', row.id, note);
      }
      if (receipt.actions.length % 20 === 0) { await save(); console.log('Checked', receipt.actions.length, '/', rows.length); }
    }
    await save();
    receipt.checks.transport = await transport(page,frame);
    receipt.checks.audioCleanup = await soundCleanup(page,frame);
    receipt.checks.context = await contextSettings(page,frame);
    receipt.checks.isolation = await safety(page,frame,net);
  } finally { await context.close(); }
  receipt.checks.mobile = await mobile();
  receipt.checks.bootRecovery = await failedBoot();
  receipt.checks.workshop = await normalBoot();
  receipt.checks.delayed = await delayedCases();
  assert.deepEqual(receipt.checks.delayed.filter(row => !row.passed).map(row=>row.id), [], 'Deferred case failed to reach its promised action');
  for (const [name, digest] of Object.entries(receipt.served)) {
    assert.equal(hash(await readFile(path.join(root, name))), digest, 'Source changed during run: ' + name);
  }
  assert.deepEqual(receipt.errors, []);
  const failed = receipt.actions.filter(row => row.error);
  assert.equal(failed.length, 0, 'Failed cases: '+failed.map(row=>row.id).join(', '));
  receipt.completed = true;
  receipt.fullCatalog = !actionFilter;
  console.log('PASS', receipt.actions.length, 'rows,', receipt.captures.length, 'rendered screenshots');
} catch (err) {
  receipt.failure = String(err.stack || err); console.error(receipt.failure); process.exitCode = 1;
} finally {
  await save();
  await browser.close();
  await new Promise(resolve=>server.close(resolve));
}
