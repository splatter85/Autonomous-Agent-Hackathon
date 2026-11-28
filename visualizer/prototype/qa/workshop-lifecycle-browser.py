"""Independent Workshop lifecycle and simulated-hour decoration regression.

Run with Python Playwright and Chromium from the prototype or any directory.
DJ_PROOF_CHROME selects an existing Chromium executable if necessary.
The loopback host serves the checked-out application. It writes no fixtures,
media, configuration, or evidence into the repository.
"""

import hashlib
import json
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

PROTOTYPE = Path(__file__).resolve().parents[1]
VISUALIZER = PROTOTYPE.parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


LIFE_REGRESSION = """async () => {
  const {createLifePolicy, createLivingWorkshop} = await import('./living-workshop.mjs');
  const require = (condition, message) => { if (!condition) throw Error(message); };
  const context = overrides => ({ enabled: true, reduced: false, fresh: true,
    busy: false, handsFree: true, room: 'bright', character: 'pixel', scope: 'fixture', ...overrides });

  const queued = createLifePolicy();
  queued.step(10, context());
  queued.request('coffee', 'queued-preview', { preview: true });
  queued.request('arrival', 'next-intake');
  const firstReaction = queued.step(11, context({ busy: true, handsFree: false, pressure: .25 }));
  require(firstReaction.reaction?.kind === 'arrival' && !firstReaction.background && !firstReaction.foreground,
    'Pending decoration started during an arrival reaction');

  const foreground = createLifePolicy();
  foreground.step(10, context());
  foreground.request('hat', 'active-preview', { preview: true });
  require(foreground.step(11, context()).foreground?.kind === 'hat', 'Missing foreground setup');
  foreground.request('blocked', 'exception');
  const interruption = foreground.step(12, context());
  require(interruption.reaction?.kind === 'blocked' && !interruption.foreground,
    'Foreground decoration survived a blocked-work reaction');

  const ambient = createLifePolicy();
  const first = ambient.step(45000, context()).background;
  const originalEnd = 45000 + ({passer: 7600, coffee: 23000})[first?.kind];
  require(Number.isFinite(originalEnd) && !ambient.step(originalEnd, context()).background,
    'First natural office vignette did not finish');
  require(!ambient.step(originalEnd + 59999, context()).background,
    'Natural expiry overwrote the randomized inter-vignette cooldown');
  const next = ambient.step(originalEnd + 120001, context()).background;
  require(next && next.id !== first.id, 'Office schedule failed to resume after its maximum cooldown');

  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('hidden', '');
  document.body.append(svg);
  const makeLayer = () => svg.appendChild(document.createElementNS(ns, 'g'));
  const scene = { officeLayer: makeLayer(), propsLayer: makeLayer(), bodyLayer: makeLayer() };
  const gripLayer = makeLayer();
  const base = svg.querySelectorAll('*').length;
  let cues = 0;
  const life = createLivingWorkshop({ scene, svg, onCue: () => { cues++; } });
  const started = performance.now();
  const elapsedMs = 60 * 60 * 1000;
  const activeKinds = new Set();
  let maxNodes = 0, maxSeen = 0, gatedSteps = 0, birthdayCount = 0, lastBirthday = null;
  try {
    for (let time = 0; time <= elapsedMs; time += 250) {
      const phase = time % 120000;
      const busy = phase >= 100000 && phase < 110000;
      const hidden = phase >= 116000 && phase < 117000;
      const reduced = phase >= 117000 && phase < 118000;
      const fresh = phase < 118000;
      const pressure = busy ? (phase >= 103000 ? .8 : .25) : 0;
      const handsFree = !busy;
      if (phase === 100000 || phase === 103000) life.observe('arrival', 'arrival-' + time);
      if (phase === 110000) life.observe('completion', 'finish-' + time, { major: time % 600000 < 120000 });
      const result = life.sample(time, context({ busy, handsFree, hidden, reduced, fresh, pressure,
        room: Math.floor(time / 480000) % 2 ? 'bright' : 'study',
        scope: 'hour-' + Math.floor(time / 900000),
        pose: { shiftX: 0, recline: 0, lean: 0 }, crown: { x: 768, y: 275 } }));
      life.updateContacts({ x: 900, y: 460, angle: 0 }, gripLayer);
      const snapshot = life.snapshot();
      maxSeen = Math.max(maxSeen, snapshot.seen);
      maxNodes = Math.max(maxNodes, svg.querySelectorAll('*').length - base);
      require(svg.querySelectorAll('[data-life-layer]').length === 2, 'Decoration retained extra root layers');
      require(svg.querySelectorAll('[data-celebration]').length <= 1, 'Decoration retained duplicate foreground props');
      if (busy) require(!result.foreground, 'Decoration occupied a busy Worker hand');
      if (pressure >= .5) require(!result.background, 'High pressure left background decoration active');
      if (hidden || reduced || !fresh) {
        gatedSteps++;
        require(!result.foreground && !result.background && !result.reaction,
          'Unavailable, hidden, or reduced-motion view showed decoration');
      }
      for (const task of [result.foreground, result.background]) if (task) activeKinds.add(task.kind);
      if (result.background?.kind === 'birthday' && result.background.id !== lastBirthday) {
        birthdayCount++;
        lastBirthday = result.background.id;
      }
    }
    for (let index = 0; index < 2120; index++) life.observe('arrival', 'retention-' + index);
    require(life.snapshot().seen === 2048, 'Reaction identities are unbounded or dropping too early');
    require(activeKinds.size >= 3 && maxNodes > 10 && maxNodes <= 140, 'Vignettes failed to exercise a bounded SVG');
    require(birthdayCount <= 1, 'More than one automatic birthday occurred');
    require(cues > 0 && maxSeen > 0 && gatedSteps > 0, 'Simulated hour did not cover active and gated scenes');
    life.sample(elapsedMs + 1000, context());
    life.preview('hat');
    require(life.sample(elapsedMs + 1001, context()).foreground?.kind === 'hat',
      'Teardown fixture did not start an active foreground prop');
    life.sample(elapsedMs + 4100, context());
    life.updateContacts({ x: 900, y: 460, angle: 0 }, gripLayer);
    life.dispose();
    life.cancel();
    life.updateContacts({ x: 900, y: 460, angle: 0 }, gripLayer);
    life.dispose();
    require(svg.querySelectorAll('*').length === base, 'Late lifecycle calls recreated a disposed decoration layer');
    require(!life.observe('arrival', 'late') && !life.preview('thumbs'), 'Disposed decoration accepted new requests');
  } finally {
    life.dispose();
    svg.remove();
  }
  return { simulatedMinutes: elapsedMs / 60000, steps: elapsedMs / 250 + 1, gatedSteps, maxDecorationNodes: maxNodes,
    automaticBirthdays: birthdayCount, activeKinds: [...activeKinds].sort(), cues, elapsedMs: performance.now() - started };
}"""


def await_source_pause_and_stop(page):
    page.evaluate("document.querySelector('#demo-director').closest('details').open=true")
    page.locator('#long-work').check()
    page.locator('#preview-demo').click()
    page.wait_for_function("pixelPreview.getMotion().busy && !!pixelPreview.getState().activeItem")
    page.locator('#pause-cycle').click()
    page.wait_for_function("pixelPreview.dj.getState().pressureReason==='paused' && pixelPreview.sound.snapshot().paused")
    page.locator('#pause-cycle').click()
    page.wait_for_function("pixelPreview.dj.getState().pressureReason==='workload' && !pixelPreview.sound.snapshot().paused")
    page.locator('#demo-director').click()
    assert page.evaluate("pixelPreview.getState().director"), 'Demo role failed to become active'
    page.locator('#stop-cycle').click()
    stopped = page.evaluate("""({
      motion:pixelPreview.getMotion(), work:pixelPreview.getState(),
      music:pixelPreview.dj.getState(), time:pixelPreview.getSensory().animationTime
    })""")
    assert not stopped['motion']['busy'] and stopped['music']['pressureReason'] == 'stopped', stopped
    assert not stopped['work']['director'], 'Stop left a canceled simulated role active'
    page.locator('#idle-motion').uncheck()
    page.locator('#idle-motion').check()
    page.wait_for_function(f"pixelPreview.getSensory().animationTime>{stopped['time'] + 6200}", timeout=15000)
    assert page.evaluate("pixelPreview.dj.getState().pressureReason==='stopped' && pixelPreview.dj.getState().target==='calm'")
    assert page.evaluate("pixelPreview.getState().activeItem") == stopped['work']['activeItem']
    return stopped['work']['activeItem']


def import_saved_cut(page):
    page.locator('#preview-demo').click()
    page.wait_for_function("pixelPreview.getMotion().busy && pixelPreview.getState().activeItem==='sample-2'")
    trace = {'version': 2, 'scope': {'source': 'test', 'run': 'test-run', 'worker': 'worker', 'queue': 'desk'},
             'packets': [{'kind': 'snapshot', 'seq': 10, 'facts': {
                 'workerQueue': {'queueId': 'pending', 'pending': [
                     {'submission': f's{i}', 'item': f'i{i}', 'revision': 1} for i in range(4)]},
                 'activity': {'phase': 'working', 'item': 'saved-worker-item'}}}, {'kind':'disconnect'}]}
    page.evaluate("document.querySelector('#load-observations').closest('details').open=true")
    page.locator('#observation-json').fill(json.dumps(trace))
    page.locator('#load-observations').click()
    saved = page.evaluate("""({
      work:pixelPreview.getObservation().workload, life:pixelPreview.getLife(),
      music:pixelPreview.dj.getState(), motion:pixelPreview.getMotion()
    })""")
    assert saved['work'] == {'pending': 4, 'pendingQuality': 'stale', 'active': 1, 'activeQuality': 'stale'}, saved
    assert saved['music']['mode'] is None and saved['music']['target'] == 'calm', saved
    assert not saved['motion']['busy'] and not saved['life']['foreground'] and not saved['life']['background'], saved
    assert 'Saved observations' in page.locator('#source-mode').inner_text()
    page.locator('#preview-demo').click()
    page.wait_for_function("!pixelPreview.getObservation() && pixelPreview.dj.getState().pressureReason==='idle'")
    return saved['work']


def check_appearance_and_visibility_cleanup(page):
    page.evaluate("document.querySelector('#preview-life').closest('details').open=true")
    page.locator('#idle-motion').uncheck()
    page.locator('#life-kind').select_option('thumbs')

    def start_preview():
        page.locator('#preview-life').click()
        page.wait_for_function("""pixelPreview.getLife().foreground==='thumbs' &&
          pixelPreview.getSensory().renderedPose.expression==='delighted'""")

    def assert_reset(where):
        pose = page.evaluate("""({
          rendered:pixelPreview.getSensory().renderedPose.expression,
          base:pixelPreview.getPose().expression
        })""")
        assert pose['rendered'] == pose['base'] == 'neutral', (where, pose)

    start_preview()
    page.locator('[data-room=study]').click()
    page.wait_for_function("pixelPreview.getMotion().room==='study' && !pixelPreview.getLife().foreground")
    assert_reset('room')

    start_preview()
    page.locator('#character-toggle').click()
    page.locator('[data-character=nexus]').click()
    page.wait_for_function("pixelPreview.getMotion().character==='nexus' && !pixelPreview.getLife().foreground")
    assert_reset('character')

    start_preview()
    page.evaluate("""() => {
      Object.defineProperty(document,'hidden',{configurable:true,value:true});
      document.dispatchEvent(new Event('visibilitychange'));
    }""")
    page.wait_for_function("pixelPreview.sound.snapshot().hidden && !pixelPreview.getLife().foreground")
    assert_reset('hidden')
    hidden_time = page.evaluate("pixelPreview.getSensory().animationTime")
    page.wait_for_timeout(240)
    assert page.evaluate("pixelPreview.getSensory().animationTime") == hidden_time
    page.evaluate("""() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }""")
    page.wait_for_function("!pixelPreview.sound.snapshot().hidden")


def check_disposed_late_import(page):
    held = []
    page.route('**/fixtures/observations-example.json', lambda route: held.append(route))
    page.locator('#load-example').click()
    for _ in range(80):
        if held:
            break
        page.wait_for_timeout(25)
    assert held, 'The saved-example request did not reach the local test interceptor'
    page.evaluate("pixelPreview.dispose()")
    sample = PROTOTYPE / 'fixtures' / 'observations-example.json'
    held[0].fulfill(status=200, content_type='application/json', body=sample.read_text(encoding='utf8'))
    page.wait_for_load_state('networkidle')
    disposed = page.evaluate("""({
      audio:pixelPreview.dj.getState(), effects:pixelPreview.sound.snapshot(),
      imported:pixelPreview.getObservation(), life:pixelPreview.getLife()
    })""")
    assert disposed['imported'] is None and disposed['audio']['context'] == 'none', disposed
    assert not disposed['audio']['ownsPlayback'] and disposed['effects']['context'] == 'unopened', disposed
    assert not disposed['life']['foreground'] and not disposed['life']['background'], disposed
    assert page.locator('[data-life-layer]').count() == 0, disposed


def source_hashes():
    names = ('app.js', 'living-workshop.mjs', 'observations.js', 'sound.js')
    return {name: hashlib.sha256((PROTOTYPE / name).read_bytes()).hexdigest() for name in names}


def main():
    hashes = source_hashes()
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(VISUALIZER))) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.environ.get('DJ_PROOF_CHROME'), headless=True)
                try:
                    page = browser.new_page()
                    page.set_default_timeout(14000)
                    errors = []
                    page.on('pageerror', lambda event: errors.append(str(event)))
                    page.goto(f'http://127.0.0.1:{server.server_port}/prototype/')
                    page.wait_for_function("window.pixelPreview?.dj.getState().status==='unavailable'")
                    assert page.locator('.music-control input').count() == 1
                    assert page.locator('.music-control button').count() == 0
                    page.locator('#sound-toggle').click()
                    page.wait_for_function("pixelPreview.sound.snapshot().enabled && pixelPreview.sound.snapshot().context==='running'")
                    page.evaluate("document.querySelector('#animation-lab').open=true")
                    stopped_item = await_source_pause_and_stop(page)
                    saved = import_saved_cut(page)
                    check_appearance_and_visibility_cleanup(page)
                    check_disposed_late_import(page)
                    stress = page.evaluate(LIFE_REGRESSION)
                    assert not errors, errors
                    assert source_hashes() == hashes, 'Candidate sources changed during the browser check'
                    print(json.dumps({'browser': browser.version, 'immediateStop': 'stopped',
                                      'stoppedItemPreserved': stopped_item, 'savedWorkload': saved,
                                      'visibilityTest': 'controlled DOM visibility event with real app handler',
                                      'longSimulation': stress, 'pageErrors': errors, 'sha256': hashes}, indent=2))
                finally:
                    browser.close()
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
