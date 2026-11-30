"""Run-state transitions via the real objectives.py CLI on a disposable desk (scripted, not native)."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
SRC = Path(os.environ.get('ECH2_ETHOS_SRC') or Path(__file__).resolve().parents[5] / 'runtime' / 'ethos')
SCR = Path(__file__).resolve().parent
os.environ['ETHOS_OWNER_HOME'] = tempfile.mkdtemp(prefix='ech2-owner-')
def fresh():
    d = Path(tempfile.mkdtemp(prefix='ech2-')) / 'desk'; d.mkdir()
    (d / 'role-bindings.json').write_text(json.dumps({'roles': {r: {'session_id': 'local-' + c * 64} for r, c in
        (('worker', 'b'), ('director', 'c'), ('continuity', 'd'), ('intake', 'a'))}}))
    return d
def cli(d, *a):
    r = subprocess.run([sys.executable, '-B', str(SRC / 'objectives.py'), '--root', str(d), *a], capture_output=True, text=True)
    out = r.stdout.strip() or r.stderr.strip()
    return r.returncode, out
def run(d):
    return json.loads((d / 'current-objectives.json').read_text())['run']
def show(label, d, rc_out):
    rc, out = rc_out
    r = run(d)
    print(f'{label:78s} rc={rc} -> run.enabled={r["enabled"]} hold={r["owner_hold"]} set_by={r["set_by"]}' + ('' if rc == 0 else f'  [{out[:70]}]'))
W, D, I = ('local-' + c * 64 for c in 'bca')
d = fresh(); cli(d, 'init', '--objective', 'x', '--mode', 'rolling'); print('fresh desk:', run(d)['set_by'], run(d)['enabled'])
show('A1 off-at-setup: `run --owner-input anything` (no auth)', d, cli(d, 'run', '--reason', 'r', '--owner-input', 'anything'))
show('A2 `stop --reason` from any shell (no auth)', d, cli(d, 'stop', '--reason', 'someone typed stop'))
show('A3 hold: Worker `run --session`', d, cli(d, 'run', '--reason', 'r', '--session', W))
show('A4 hold: `run --owner-input owner-said-start`', d, cli(d, 'run', '--reason', 'r', '--owner-input', 'owner-said-start'))
show('A5 hold: Worker `pause`', d, cli(d, 'pause', '--reason', 'r', '--session', W))
d = fresh(); cli(d, 'init', '--objective', 'x', '--mode', 'rolling')
show('B1 off-at-setup: Director `run --session`', d, cli(d, 'run', '--reason', 'r', '--session', D))
show('B2 Director `pause` (Worker-only)', d, cli(d, 'pause', '--reason', 'r', '--session', D))
show('B3 Intake-session `run --session`', d, cli(d, 'run', '--reason', 'r', '--session', I))
show('B4 Worker `pause` (rest)', d, cli(d, 'pause', '--reason', 'r', '--session', W))
show('B5 Worker `run --session` after its own rest', d, cli(d, 'run', '--reason', 'r', '--session', W))
show('B6 unknown session `run --session`', d, cli(d, 'run', '--reason', 'r', '--session', 'local-' + 'f' * 64))
