"""Visible Chrome exercise of the real Workshop and bounded native timing."""
import argparse
import hashlib
import json
import os
import statistics
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        if self.path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
        else:
            super().do_GET()


def fingerprint(root):
    runtime = [path for path in root.iterdir() if path.suffix in ('.js', '.mjs', '.css', '.html', '.json')]
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(runtime)}


def collect(client):
    client.send('HeapProfiler.collectGarbage')
    counts = client.send('Memory.getDOMCounters')
    metrics = {row['name']: row['value'] for row in client.send('Performance.getMetrics')['metrics']}
    return {**counts, 'heapBytes': metrics.get('JSHeapUsedSize'), 'taskDuration': metrics.get('TaskDuration')}


def monitor(page, seconds):
    return page.evaluate("""(seconds) => new Promise((resolve,reject) => {
      let previous, first, total=0, gaps=[];
      const timeout=setTimeout(() => reject(Error('Native frame monitor stalled')), (seconds+5)*1000);
      function frame(now) {
        if (first===undefined) first=now;
        if (previous!==undefined) gaps.push(now-previous);
        previous=now;
        total++;
        if(now-first<seconds*1000) requestAnimationFrame(frame);
        else { clearTimeout(timeout); resolve({total,gaps}); }
      }
      requestAnimationFrame(frame);
    })""", seconds)


def exercise(page, cdp, output):
    page.wait_for_function('window.pixelPreview?.dj.getState().status==="unavailable"')
    ua = page.evaluate('navigator.userAgent')
    assert 'HeadlessChrome' not in ua
    page.evaluate("document.title='C16 browser qualification — The Operator’s Workshop'")
    empty = page.evaluate('pixelPreview.dj.getState()')
    assert empty['volume'] == 0 and empty['context'] == 'none' and not empty['ownsPlayback'], empty
    assert page.locator('.music-control input').count() == 1
    assert page.locator('.music-control button').count() == 0
    page.locator('#sound-toggle').click()
    page.wait_for_function("pixelPreview.sound.snapshot().enabled && pixelPreview.sound.snapshot().context==='running'")
    cdp.send('Performance.enable')
    pre = collect(cdp)
    page.evaluate("import('./qa/av15-probe.js').then(module => window.avQA=module)")
    control = page.evaluate('avQA.probeContactControl()')
    assert not control['failures'], control
    # A real long sample crosses a real queue-arrival sound and authored Stop.
    page.evaluate("""() => {
      document.querySelector('#reset-preview').click();
      document.querySelector('#long-work').checked=true;
      document.querySelector('#outcome').value='local';
      document.querySelector('#play-cycle').click();
    }""")
    page.wait_for_function("pixelPreview.getState().phase==='working'", timeout=35000)
    page.wait_for_function("!document.querySelector('#demo-intake').disabled")
    page.evaluate("document.querySelector('#demo-intake').click()")
    page.wait_for_function('pixelPreview.getState().queued.length===1', timeout=10000)
    page.locator('.stage-column').screenshot(path=output / 'native-queue.png')
    native = monitor(page, 15)
    gaps = native.pop('gaps')
    native.update({'medianMs': statistics.median(gaps), 'p95Ms': statistics.quantiles(gaps, n=20)[18],
                   'maxMs': max(gaps), 'gapsOver50Ms': sum(gap > 50 for gap in gaps)})
    assert native['total'] > 150, native
    assert native['p95Ms'] < 60, native
    page.evaluate("document.querySelector('#stop-cycle').click()")
    page.wait_for_function("!pixelPreview.getMotion().busy")
    assert page.evaluate("!pixelPreview.getLife().foreground && !pixelPreview.getLife().background")
    page.evaluate("document.querySelector('#reset-preview').click()")
    page.evaluate("document.querySelector('#reduced-motion').click()")
    page.evaluate("document.querySelector('#outcome').value='local'")
    reduced = page.evaluate("avQA.runCase({robot:'atlas',room:'study',outcome:'local',reduced:true})")
    assert not reduced['failures'], reduced['failures']
    page.locator('.stage-column').screenshot(path=output / 'native-reduced-atlas.png')
    page.evaluate('pixelPreview.dispose()')
    page.wait_for_timeout(250)
    after = collect(cdp)
    quiet = page.evaluate("""() => ({
      life:pixelPreview.getLife(),sound:pixelPreview.sound.snapshot(),dj:pixelPreview.dj.getState(),
      remainingDecorations:document.querySelectorAll('[data-life-layer],[data-celebration],[data-office-extra]').length
    })""")
    assert quiet['remainingDecorations'] == 0, quiet
    assert not quiet['dj']['ownsPlayback'] and not quiet['sound']['active'], quiet
    assert quiet['sound']['context'] == 'unopened', quiet
    assert after['jsEventListeners'] <= pre['jsEventListeners'], (pre, after)
    return {'userAgent': ua, 'nativeFramesWhileWorking': native, 'before': pre, 'afterDispose': after,
            'disposal': quiet, 'contactNegativeControl': control, 'reducedAtlas': reduced}


def repeat_lifecycle(page, cdp):
    page.wait_for_function('window.pixelPreview?.dj.getState().status==="unavailable"')
    page.evaluate("document.title='C16 repeated lifecycle checks — The Operator’s Workshop'")
    page.locator('#sound-toggle').click()
    page.wait_for_function("pixelPreview.sound.snapshot().context==='running'")
    cdp.send('Performance.enable')
    start = time.monotonic()
    checkpoints = []

    def click(selector):
        page.locator(selector).evaluate('(button) => button.click()')

    def checkpoint(label):
        snapshot = page.evaluate("""() => ({
          audioContexts:window.__capturedContexts.map(ref=>ref.deref()?.state ?? 'released'),
          effect:pixelPreview.sound.snapshot(),
          dj:pixelPreview.dj.getState(),
          decorationRoots:document.querySelectorAll('[data-life-layer]').length,
          decorationChildren:document.querySelectorAll('[data-celebration],[data-office-extra]').length,
          composedDomNodes:document.querySelectorAll('*').length
        })""")
        return {'label': label, 'seconds': time.monotonic() - start, **collect(cdp), **snapshot}

    def round_trip():
        for character in ('nexus', 'atlas', 'aureus', 'pixel'):
            click(f'[data-character="{character}"]')
            page.wait_for_function('(character) => pixelPreview.getMotion().character===character', arg=character)
            for room in ('study', 'bright'):
                click(f'[data-room="{room}"]')
                page.wait_for_function('(room) => pixelPreview.getMotion().room===room', arg=room)
                click('#reset-preview')
                page.locator('#life-kind').evaluate("(e) => e.value='hat'")
                click('#preview-life')
                page.wait_for_function("pixelPreview.getLife().foreground==='hat'")
                page.wait_for_timeout(225)
                click('#reset-preview')
                assert page.locator('[data-celebration],[data-office-extra]').count() == 0

    round_trip()
    checkpoints.append(checkpoint('after warm-up, 8 casts / rooms'))
    for i in range(3):
        round_trip()
        page.wait_for_timeout(5000)
        checkpoints.append(checkpoint(f'round {i + 1}, steady application'))
    warm = checkpoints[0]
    assert all(row['decorationRoots'] == 2 and row['decorationChildren'] == 0 for row in checkpoints), checkpoints
    assert all(row['composedDomNodes'] == warm['composedDomNodes'] for row in checkpoints), checkpoints
    assert all(row['jsEventListeners'] == warm['jsEventListeners'] for row in checkpoints), checkpoints
    assert all(row['audioContexts'] == ['running'] for row in checkpoints), checkpoints

    page.evaluate('pixelPreview.dispose()')
    page.wait_for_function("window.__capturedContexts.every(ref => !ref.deref() || ref.deref().state==='closed')")
    time_after_dispose = page.evaluate('pixelPreview.getSensory().animationTime')
    page.wait_for_timeout(750)
    assert page.evaluate('pixelPreview.getSensory().animationTime') == time_after_dispose
    disposed = checkpoint('after disposal')
    assert disposed['decorationRoots'] == disposed['decorationChildren'] == 0, disposed
    assert disposed['jsEventListeners'] < warm['jsEventListeners'], disposed
    assert not disposed['dj']['ownsPlayback'] and not disposed['effect']['active'], disposed
    return {'fixtureCycles': 32, 'checkpoints': checkpoints, 'afterDisposal': disposed,
            'animationClockStopped': True, 'mode': 'native warm repeated lifecycle'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--repeat-lifecycle', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.out.resolve()
    output.mkdir(parents=True)
    initial = fingerprint(root)
    started = time.monotonic()
    errors = []
    receipt = {'headed': True, 'muted': True, 'chromeExecutable': str(CHROME), 'sourceHashes': initial, 'errors': errors}
    try:
        with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(root.parent))) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=str(CHROME), headless=False, args=['--mute-audio'])
                    try:
                        receipt['version'] = browser.version
                        page = browser.new_page(viewport={'width': 1100, 'height': 850})
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.on('console', lambda event: errors.append(event.text) if event.type == 'error' else None)
                        page.on('response', lambda response: errors.append(f'{response.status} {response.url}') if response.status >= 400 else None)
                        if args.repeat_lifecycle:
                            page.add_init_script("""(() => {
                                const NativeContext = window.AudioContext;
                                window.__capturedContexts = [];
                                window.AudioContext = class extends NativeContext {
                                    constructor(...args) {
                                        super(...args);
                                        window.__capturedContexts.push(new WeakRef(this));
                                    }
                                };
                            })();""")
                        page.goto(f'http://127.0.0.1:{server.server_port}/prototype/', wait_until='networkidle')
                        cdp = page.context.new_cdp_session(page)
                        if args.repeat_lifecycle:
                            receipt.update(repeat_lifecycle(page, cdp))
                        else:
                            receipt.update(exercise(page, cdp, output))
                    finally:
                        browser.close()
            finally:
                server.shutdown()
    except Exception as error:
        errors.append(repr(error))
        raise
    finally:
        receipt.update({'sourceUnchanged': initial == fingerprint(root), 'elapsedSeconds': time.monotonic() - started})
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    print(json.dumps(receipt, indent=2))
    if errors or not receipt['sourceUnchanged']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
