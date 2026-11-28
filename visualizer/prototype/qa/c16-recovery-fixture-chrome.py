"""Browser verification of a synthetic, loopback maintained-source fixture."""
import argparse
import hashlib
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'
ROOT = Path(__file__).resolve().parents[1]
SCOPE = {'source': 'fixture-origin', 'run': 'fixture-run', 'worker': 'fixture-worker', 'queue': 'fixture-queue'}
ENDPOINT = '/c16-maintained-fixture.json'


def iso(timestamp):
    return timestamp.isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def publication(seq, phase='working', valid=True, ttl=9):
    now = datetime.now(timezone.utc)
    return {'profile': 'agent-visualizer.observation-publication.v1', 'provenance': 'fixture',
            'producer': 'c16-browser-fixture' if valid else 'unapproved-other-fixture',
            'generatedAt': iso(now), 'expiresAt': iso(now + timedelta(seconds=ttl)),
            'recheckpoint': True, 'version': 2, 'scope': SCOPE,
            'packets': [{'kind': 'snapshot', 'seq': seq, 'facts': {
                'received': ['active'], 'activity': {'phase': phase, 'item': 'active'},
                'workerQueue': {'queueId': 'pending', 'pending': [
                    {'submission': f's{i}', 'item': f'i{i}', 'revision': 1} for i in range(5)]},
            }}]}


class Fixture:
    def __init__(self):
        self.enabled = False
        self.cut = publication(10)
        self.requests = []
        self.publish = threading.Event()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, fixture, **kwargs):
        self.fixture = fixture
        super().__init__(*args, **kwargs)

    def log_message(self, *_args):
        pass

    def send_json(self, payload):
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        if self.path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
        elif self.path == '/prototype/observation-source.json' and self.fixture.enabled:
            self.send_json({'enabled': True, 'endpoint': ENDPOINT, 'provenance': 'fixture',
                            'producer': 'c16-browser-fixture', 'version': 2, 'scope': SCOPE})
        elif self.path == ENDPOINT:
            self.fixture.requests.append({'method': self.command, 'cookie': self.headers.get('Cookie'),
                                          'referer': self.headers.get('Referer'), 'at': time.monotonic()})
            self.fixture.publish.wait(timeout=3.7)
            self.send_json(self.fixture.cut)
        else:
            super().do_GET()


def test(page, fixture, url, out):
    page.goto(url)
    page.wait_for_function("window.pixelPreview?.dj.getState().status==='unavailable'")
    assert 'Demonstration' in page.locator('#source-mode').inner_text()
    assert not fixture.requests
    fixture.enabled = True
    page.reload(wait_until='domcontentloaded')
    page.wait_for_function("""window.pixelPreview && document.querySelector('#source-mode').textContent.includes('Connecting')""")
    assert not fixture.publish.is_set()
    assert page.evaluate("pixelPreview.getObservation().workload.pending") is None
    for id in ('preview-demo', 'play-cycle', 'reset-preview', 'load-observations',
               'load-example', 'observation-file'):
        assert page.locator('#' + id).is_disabled(), id
    page.evaluate("document.cookie='fixture-credentials=blocked; path=/'")
    fixture.cut = publication(10)
    fixture.publish.set()
    page.wait_for_function("""document.querySelector('#source-mode').textContent.includes('Current')""", timeout=7000)
    scene = page.evaluate("""() => ({
      facts:pixelPreview.getObservation(), pose:pixelPreview.getPose(), motion:pixelPreview.getMotion(),
      music:pixelPreview.dj.getState(), life:pixelPreview.getLife(),
      source:document.querySelector('#source-mode').textContent
    })""")
    assert 'Observation fixture' in scene['source'] and 'live' not in scene['source'].lower(), scene
    assert scene['facts']['workload']['pending'] == 5 and scene['facts']['activeItem'] == 'active', scene
    assert scene['pose']['view'] == 'working' and not scene['motion']['busy'], scene
    assert not scene['life']['foreground'] and not scene['life']['background'], scene
    assert scene['music']['target'] == 'calm', scene
    page.locator('.stage-column').screenshot(path=out / 'fixture-current.png')
    fixture.cut = publication(11, valid=False)
    page.wait_for_function("""document.querySelector('#source-mode').textContent.includes('Last known')""", timeout=7500)
    stale = page.evaluate("""() => ({
      work:pixelPreview.getObservation().workload, pose:pixelPreview.getPose().view,
      source:document.querySelector('#source-mode').textContent
    })""")
    assert stale['work']['pending'] == 5 and stale['work']['pendingQuality'] == 'stale' and stale['pose'] == 'front', stale
    page.locator('.stage-column').screenshot(path=out / 'fixture-last-known.png')
    fixture.cut = publication(12)
    page.wait_for_function("""document.querySelector('#source-mode').textContent.includes('Current')""", timeout=7500)
    assert page.evaluate("pixelPreview.getPose().view === 'working'")
    requests = len(fixture.requests)
    page.evaluate("pixelPreview.dispose()")
    page.wait_for_timeout(2300)
    assert len(fixture.requests) == requests, fixture.requests
    assert requests >= 3 and all(r['method'] == 'GET' and not r['cookie'] and not r['referer']
                                  for r in fixture.requests), fixture.requests
    return {'defaultDisabled': True, 'currentFixture': scene, 'invalidProducerRetainsStale': stale,
            'validHigherWatermarkRecovered': True, 'pollingStopped': True, 'requests': fixture.requests}


def hashes(root):
    keys = ('app.js', 'index.html', 'observations.js', 'observation-feed.mjs', 'observation-source.json')
    return {key: hashlib.sha256((root / key).read_bytes()).hexdigest() for key in keys}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    root = args.root.resolve()
    fixture = Fixture()
    source = hashes(root)
    errors = []
    receipt = {'fixture': True, 'headed': True, 'muted': True, 'chrome': str(CHROME), 'errors': errors,
               'sourceHashes': source}
    try:
        with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(root.parent), fixture=fixture)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=str(CHROME), headless=False, args=['--mute-audio'])
                    try:
                        receipt['browserVersion'] = browser.version
                        page = browser.new_page(viewport={'width': 1300, 'height': 950})
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.on('console', lambda event: errors.append(event.text) if event.type == 'error' else None)
                        page.on('response', lambda response: errors.append(f'{response.status} {response.url}') if response.status >= 400 else None)
                        receipt.update(test(page, fixture, f'http://127.0.0.1:{server.server_port}/prototype/', out))
                    finally:
                        browser.close()
            finally:
                fixture.publish.set()
                server.shutdown()
    except Exception as error:
        errors.append(repr(error))
        raise
    finally:
        receipt['sourceUnchanged'] = source == hashes(root)
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    if errors or not receipt['sourceUnchanged']:
        raise SystemExit(1)
    print(json.dumps({'browser': receipt['browserVersion'], 'sourceUnchanged': True,
                      'fixtureRequests': len(receipt['requests']), 'errors': errors}))


if __name__ == '__main__':
    main()
