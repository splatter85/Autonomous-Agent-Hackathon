"""Run the existing DJ and Workshop probes in visible, muted installed Chrome.

Native Web Audio runs on its real clock. The prior module probe intentionally
injects a controllable pressure-policy clock and generates its own test audio.
Chrome output is muted at the browser boundary, after the measured audio graph.
"""
import argparse
import hashlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'


def replace(source, before, after):
    if source.count(before) != 1:
        raise ValueError('Probe source changed at: ' + before)
    return source.replace(before, after)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('probe', choices=('dj', 'lifecycle'))
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    if not CHROME.is_file():
        raise RuntimeError(f'Installed Google Chrome missing at {CHROME}')
    name = 'automatic-dj-browser.py' if args.probe == 'dj' else 'workshop-lifecycle-browser.py'
    path = root / 'qa' / name
    source = path.read_text(encoding='utf8')
    original = hashlib.sha256(path.read_bytes()).hexdigest()
    source = replace(source, 'headless=True', "headless=False, args=['--mute-audio']")
    os.environ['DJ_PROOF_CHROME'] = str(CHROME)
    os.environ['DJ_PROOF_ROOT'] = str(root)
    if args.probe == 'dj':
        source = replace(source, "    before_zero = a.evaluate('musicContext.currentTime')",
            """    print('First handoff began: ' + str(a.evaluate("dj.getState()")), flush=True)
    a.wait_for_function("dj.getState().trackId==='ramp' && !dj.getState().planned", timeout=18000,polling=100)
    completed_handoff = a.evaluate("dj.getState()")
    print('Completed ramp handoff: ' + str(completed_handoff), flush=True)
    assert completed_handoff['status'] == 'playing' and completed_handoff['ownsPlayback'], completed_handoff
    assert a.evaluate("rms()") > .01
    a.evaluate("cut(2,5); mono=46000")
    a.wait_for_function("dj.getState().target==='high'", timeout=3000,polling=100)
    print('High pressure committed: ' + str(a.evaluate("dj.getState()")), flush=True)
    a.wait_for_function("dj.getState().planned?.successorId==='high'", timeout=18000,polling=100)
    pending_high = a.evaluate("dj.getState().planned")
    print('Planned high handoff: ' + str(pending_high), flush=True)
    a.wait_for_function("musicContext.currentTime>dj.getState().planned.startsAt+.2", timeout=18000,polling=100)
    before_zero = a.evaluate('musicContext.currentTime')""")
        source = replace(source, '    assert not errors\n    print(json.dumps',
            """    a.evaluate("dj.dispose()")
    b.evaluate("dj.dispose()")
    assert a.evaluate("!dj.getState().ownsPlayback && !dj.getState().planned")
    assert b.evaluate("!dj.getState().ownsPlayback && !dj.getState().planned")
    assert not errors
    print(json.dumps""")
        source = replace(source, '"liveHandoff":planned,"offline":dry',
            '"liveHandoff":planned,"completedHandoff":completed_handoff,"highOverlap":pending_high,"disposedBoth":True,"offline":dry')
        # The original fixture did not advertise a favicon.
        source = replace(source, "        if self.path in audio:",
            "        if self.path == '/favicon.ico':\n            self.send_response(204)\n            self.end_headers()\n            return\n        if self.path in audio:")
    print(f'Probe {name} SHA-256 {original}; headed=True; mute-audio=True; Chrome={CHROME}', flush=True)
    exec(compile(source, str(path), 'exec'), {'__name__': '__main__', '__file__': str(path)})
    if hashlib.sha256(path.read_bytes()).hexdigest() != original:
        raise RuntimeError(f'Probe source changed during execution: {path}')


if __name__ == '__main__':
    main()
