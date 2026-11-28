"""Rendered C16 fixture in installed Google Chrome. Work and decorations use virtual RAF."""
import argparse
import hashlib
import json
import os
import subprocess
import threading
import time
from contextlib import ExitStack
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'
CLOCK = """(() => {
  let pending = new Map(), now = 0, next = 0;
  requestAnimationFrame = fn => { pending.set(++next, fn); return next; };
  cancelAnimationFrame = id => pending.delete(id);
  window.__advance = async ms => {
    for(let i = 0; i < Math.ceil(ms / 32); i++) {
      now += 32;
      const ids = [...pending.keys()];
      for(const id of ids) {
        const frame = pending.get(id);
        pending.delete(id);
        if(frame) frame(now);
      }
      await Promise.resolve();
      await Promise.resolve();
      if(i % 16 === 0) await new Promise(resolve => setTimeout(resolve, 0));
    }
  };
})();"""
CASES = []
ERRORS = []
IGNORED = []


def hashes(root):
    repo = root.parents[1]
    names = subprocess.check_output(['git', 'ls-files', '-z', 'visualizer'], cwd=repo).decode().split('\0')
    files = [repo / name for name in names if name and '/evidence/' not in name]
    return {p.relative_to(repo).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def run(page, url, out):
    page.on('pageerror', lambda error: ERRORS.append(str(error)))
    page.on('console', lambda event: ERRORS.append({**event.location, 'message': event.text})
            if event.type == 'error' and not event.location.get('url', '').endswith('/favicon.ico') else None)
    page.route('**/favicon.ico', lambda route: route.fulfill(status=204))

    def response(event):
        if event.status >= 400:
            target = IGNORED if event.url.endswith('/favicon.ico') else ERRORS
            target.append(f'{event.status} {event.url}')

    def failed(request):
        target = IGNORED if request.failure == 'net::ERR_ABORTED' and request.url.endswith('.png') else ERRORS
        target.append(f'{request.failure} {request.url}')

    page.on('response', response)
    page.on('requestfailed', failed)
    page.add_init_script(CLOCK)
    page.goto(url, wait_until='networkidle')
    page.wait_for_function('!!window.pixelPreview', polling=50)
    snap = page.evaluate
    page.locator('#idle-motion').evaluate("(e) => {e.checked=false;e.dispatchEvent(new Event('change'));}")

    def advance(ms):
        snap('(ms) => window.__advance(ms)', ms)

    def click(selector):
        page.locator(selector).evaluate('(button) => button.click()')

    def value(id, choice):
        snap('([id, value]) => document.getElementById(id).value = value', [id, choice])

    def reset():
        click('#reset-preview')
        advance(64)

    def appearance(character, room):
        click(f'button[data-character="{character}"]')
        page.wait_for_function('(c) => pixelPreview.getMotion().character===c', arg=character, polling=50)
        click(f'button[data-room="{room}"]')
        page.wait_for_function('(r) => pixelPreview.getMotion().room===r', arg=room, polling=50)
        advance(64)

    def shot(name, details):
        filename = f'{name}.jpg'
        page.locator('.stage-column').screenshot(path=out / filename, type='jpeg', quality=88)
        CASES.append({'case': name, 'screenshot': filename, **details})
        print(name, flush=True)

    def preview(kind, ms):
        value('life-kind', kind)
        click('#preview-life')
        advance(ms)

    for character in ('pixel', 'nexus', 'atlas', 'aureus'):
        for room in ('bright', 'study'):
            reset()
            appearance(character, room)
            preview('thumbs', 1300)
            result = snap("""() => ({
                life:pixelPreview.getLife(),
                pose:pixelPreview.getSensory().renderedPose,
                thumbs:!!document.querySelector('[data-grip="thumbs-up"]')
            })""")
            assert result['life']['foreground'] == 'thumbs', result
            if character == 'pixel':
                assert result['pose']['rightGrip'] == 'thumbs-up' and result['thumbs'], result
            else:
                assert not result['thumbs'] and abs(result['pose']['tilt']) > 1, result
            assert (result['pose']['expression'] == 'delighted') == (character != 'aureus'), result
            shot(f'{character}-{room}-thumbs', result)
            advance(2300)
            assert snap("!document.querySelector('[data-grip=thumbs-up]')")
        reset()
        control = page.locator('[data-expression=surprised]')
        if character == 'aureus':
            assert control.is_disabled()
            assert snap("pixelPreview.getSensory().renderedPose.expression==='neutral'")
            shot('aureus-study-stoic', {'pose': snap('pixelPreview.getSensory().renderedPose')})
        else:
            click('[data-expression=surprised]')
            assert snap("pixelPreview.getSensory().renderedPose.expression==='surprised'")
            shot(f'{character}-study-surprised', {'pose': snap('pixelPreview.getSensory().renderedPose')})

    appearance('pixel', 'bright')
    for kind, timestamp in [('hat', 1550), ('popper', 2100), ('blower', 1900), ('fireworks', 2400),
                            ('desk-pop', 2100), ('passer', 3500), ('coffee', 8500), ('birthday', 21000)]:
        reset()
        facts = snap('pixelPreview.getState()')
        preview(kind, timestamp)
        evidence = snap("""(kind) => {
          const item=document.querySelector('[data-celebration="'+kind+'"]');
          const finger=document.querySelector('[data-grip-origin=right]');
          const point={hat:[34,0],popper:[0,18],blower:[0,0]}[kind];
          let distance=null;
          if(item?.dataset.handOwned==='right'&&point&&finger) {
            const p=new DOMPoint(...point).matrixTransform(item.getScreenCTM());
            const f=new DOMPoint(Number(finger.dataset.gripX),Number(finger.dataset.gripY))
              .matrixTransform(finger.getScreenCTM());
            distance=Math.hypot(p.x-f.x,p.y-f.y);
          }
          return {life:pixelPreview.getLife(),prop:!!item,owner:item?.dataset.handOwned,
            distance,extras:document.querySelectorAll('[data-office-extra]').length};
        }""", kind)
        if kind in ('passer', 'coffee', 'birthday'):
            assert evidence['life']['background'] == kind and evidence['extras'] > 0, evidence
        else:
            assert evidence['life']['foreground'] == kind and evidence['prop'], evidence
        if kind in ('hat', 'popper', 'blower'):
            assert evidence['owner'] == 'right', evidence
            assert evidence['distance'] is not None and evidence['distance'] < .35, evidence
        assert snap('pixelPreview.getState()') == facts
        shot(f'pixel-bright-{kind}', evidence)
        page.locator('#reduced-motion').evaluate('(e) => {e.checked=true;e.dispatchEvent(new Event("change"));}')
        advance(64)
        assert snap("""!document.querySelector('[data-celebration],[data-office-extra]') &&
            !pixelPreview.getLife().foreground && !pixelPreview.getLife().background""")
        page.locator('#reduced-motion').evaluate('(e) => {e.checked=false;e.dispatchEvent(new Event("change"));}')

    appearance('atlas', 'bright')
    reset()
    preview('hat', 2900)
    owner = None
    for _ in range(100):
        owner = snap("document.querySelector('[data-celebration=hat]')?.dataset.handOwned")
        if owner == 'head':
            break
        advance(32)
    assert owner == 'head', owner
    shot('atlas-bright-hat-on-crown', {'life': snap('pixelPreview.getLife()'), 'owner': owner})

    appearance('nexus', 'study')
    reset()
    preview('birthday', 21000)
    assert snap("""(() => ['cake','birthday-banner'].every(prop =>
      document.querySelector('[data-office-prop="' + prop + '"]')?.getAttribute('display')==='inline'))()""")
    shot('nexus-study-birthday', {'life': snap('pixelPreview.getLife()')})
    advance(21500)
    assert snap("!document.querySelector('[data-office-extra],[data-office-prop]')")

    reset()
    appearance('pixel', 'bright')
    snap("document.getElementById('long-work').checked=true")
    value('outcome', 'local')
    click('#play-cycle')
    for _ in range(300):
        advance(200)
        if snap("!document.getElementById('demo-intake').disabled"):
            break
    active = snap('pixelPreview.getState().activeItem')
    assert active is not None
    for count in range(1, 6):
        click('#demo-intake')
        for _ in range(200):
            advance(32)
            if snap("!document.getElementById('demo-intake').disabled"):
                break
        state = snap('pixelPreview.getState()')
        assert state['activeItem'] == active and len(state['queued']) == count, state
        assert len(state['received']) == count + 1 and not state['completed'], state
        assert snap("""[...document.querySelector('[data-prop=pending-stack]').children]
            .filter(item => item.getAttribute('display')==='inline').length""") == count
    shot('pixel-five-pending', {'work': state})
    click('#stop-cycle')
    advance(1000)
    state = snap('pixelPreview.getState()')
    assert len(state['queued']) == 5 and not snap("pixelPreview.getMotion().busy")
    assert not snap("document.querySelector('[data-celebration],[data-office-extra]') !== null")
    shot('pixel-stopped-five-pending', {'work': state})
    snap('pixelPreview.dispose()')
    assert page.locator('[data-life-layer]').count() == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', help='Optional server URL. The browser checks served module SHA-256s.')
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    root = args.root.resolve()
    begin = hashes(root)
    served = {}
    url = args.url
    harness = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    started = time.monotonic()
    version = None
    try:
        with ExitStack() as stack:
            if not url:
                class QuietHandler(SimpleHTTPRequestHandler):
                    def log_message(self, *_args):
                        pass
                server = stack.enter_context(ThreadingHTTPServer(
                    ('127.0.0.1', 0), partial(QuietHandler, directory=str(root.parent))))
                threading.Thread(target=server.serve_forever, daemon=True).start()
                stack.callback(server.shutdown)
                url = f'http://127.0.0.1:{server.server_port}/prototype/'
            playwright = stack.enter_context(sync_playwright())
            browser = playwright.chromium.launch(executable_path=str(CHROME), headless=False, args=['--mute-audio'])
            try:
                version = browser.version
                page = browser.new_page(viewport={'width': 1440, 'height': 1050}, device_scale_factor=1)
                for name in ('index.html', 'app.js', 'living-workshop.mjs', 'grips.js', 'observation-feed.mjs'):
                    response = page.request.get(url + name)
                    assert response.ok, (name, response.status)
                    served[name] = hashlib.sha256(response.body()).hexdigest()
                    assert served[name] == begin['visualizer/prototype/' + name], name
                run(page, url, args.out)
            finally:
                browser.close()
    except Exception as error:
        ERRORS.append(repr(error))
        raise
    finally:
        same = hashes(root) == begin
        receipt = {'kind': 'installed Chrome rendered virtual-RAF fixture',
                   'chrome': str(CHROME), 'browserVersion': version, 'url': url, 'harnessSha256': harness, 'servedSha256': served,
                   'headed': True, 'muted': True,
                   'elapsedSeconds': time.monotonic() - started, 'sourceHashes': begin,
                   'sourceUnchanged': same, 'cases': CASES, 'errors': ERRORS, 'ignored': IGNORED}
        (args.out / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    if ERRORS or not same:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
