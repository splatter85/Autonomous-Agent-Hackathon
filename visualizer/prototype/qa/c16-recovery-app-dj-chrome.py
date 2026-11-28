"""Exercise natural Workshop DJ pressure with a generated configured soundtrack in Chrome."""
import argparse
import hashlib
import json
import os
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'
ROOT = Path(__file__).resolve().parents[1]


def load_generated_music(root):
    fixture = root / 'qa' / 'automatic-dj-browser.py'
    content = fixture.read_text(encoding='utf8')
    marker = 'html = b"""'
    if content.count(marker) != 1:
        raise RuntimeError('Original generated soundtrack fixture format changed')
    env = {'__file__': str(fixture)}
    exec(compile(content.split(marker, 1)[0], str(fixture), 'exec'), env)
    return env['config'], env['audio']


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, config, audio, requests, **kwargs):
        self.music_config = config
        self.audio = audio
        self.requests = requests
        super().__init__(*args, **kwargs)

    def log_message(self, *_args):
        pass

    def do_GET(self):
        if self.path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        if self.path == '/prototype/automatic-dj.config.json':
            body = json.dumps(self.music_config).encode()
            content_type = 'application/json'
        elif self.path.startswith('/prototype/music/'):
            resource = self.path.removeprefix('/prototype')
            body = self.audio.get(resource)
            if body is None:
                self.send_error(404)
                return
            content_type = 'audio/wav'
            self.requests.append(self.path)
        else:
            super().do_GET()
            return
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


def exercise(page, url):
    page.add_init_script("""if(location.protocol==='http:') {
        localStorage.setItem('operator-workshop.music-volume.v1', '.45');
    }""")
    page.goto(url)
    dj = 'pixelPreview.dj.getState()'
    page.wait_for_function(f"window.pixelPreview && {dj}.status==='permission'")
    denied = page.evaluate(dj)
    slider = page.locator('#music-volume')
    slider.press('ArrowRight')
    page.wait_for_function(f"{dj}.status==='playing' && {dj}.trackId==='calm'")
    assert page.evaluate(dj)['volume'] == .46
    track = page.evaluate(dj)
    page.evaluate("""() => {
        document.querySelector('#long-work').checked=true;
        document.querySelector('#outcome').value='local';
        document.querySelector('#play-cycle').click();
    }""")
    page.wait_for_function(f"{dj}.pressureReason==='workload'")
    work_started = time.monotonic()
    page.wait_for_function(f"{dj}.target==='ramp'", timeout=18000)
    rise_seconds = time.monotonic() - work_started
    assert 7.25 <= rise_seconds <= 12, rise_seconds
    page.wait_for_function(f"{dj}.trackId==='ramp'", timeout=24000)
    ramp = page.evaluate(dj)
    page.evaluate("document.querySelector('#stop-cycle').click()")
    page.wait_for_function(f"{dj}.pressureReason==='stopped'")
    stop_started = time.monotonic()
    page.wait_for_function(f"{dj}.target==='calm'", timeout=18000)
    quiet_seconds = time.monotonic() - stop_started
    assert 7.25 <= quiet_seconds <= 12, quiet_seconds
    slider.press('Home')
    page.wait_for_function(f"!{dj}.ownsPlayback")
    assert page.evaluate(dj)['volume'] == 0
    page.evaluate('pixelPreview.dispose()')
    page.wait_for_function(f"!{dj}.ownsPlayback && !{dj}.planned && {dj}.context !== 'running'")
    return {'autoplayBeforeGesture': denied, 'calm': track, 'ramp': ramp, 'riseSeconds': rise_seconds,
            'stoppedCalmSeconds': quiet_seconds, 'disposed': page.evaluate(dj)}


def hashes(root):
    names = ('app.js', 'automatic-dj.mjs', 'automatic-dj-core.mjs', 'automatic-dj.config.json')
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    root = args.root.resolve()
    source = hashes(root)
    config, audio = load_generated_music(root)
    errors, requests = [], []
    receipt = {'headed': True, 'muted': True, 'chrome': str(CHROME), 'errors': errors,
               'sourceHashes': source, 'fetchedFixtureTracks': requests,
               'harnessSha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    try:
        with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(root.parent),
                config=config, audio=audio, requests=requests)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=str(CHROME), headless=False, args=['--mute-audio'])
                    try:
                        receipt['browserVersion'] = browser.version
                        page = browser.new_page()
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.on('console', lambda event: errors.append(event.text) if event.type == 'error' else None)
                        receipt.update(exercise(page, f'http://127.0.0.1:{server.server_port}/prototype/'))
                    finally:
                        browser.close()
            finally:
                server.shutdown()
    except Exception as error:
        errors.append(repr(error))
        raise
    finally:
        receipt['sourceUnchanged'] = source == hashes(root)
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    if errors or not receipt['sourceUnchanged']:
        raise SystemExit(1)
    print(json.dumps({'browser': receipt['browserVersion'], 'riseSeconds': receipt['riseSeconds'],
                      'stoppedCalmSeconds': receipt['stoppedCalmSeconds'], 'errors': errors}))


if __name__ == '__main__':
    main()
