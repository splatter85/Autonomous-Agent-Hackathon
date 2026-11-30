"""ECH-4 H-04: Codex's synthetic two-item sequence against the Hermes ethos-intake-scope hook (d29bbb7 export).

The hook is called directly (as in ech2/authority/h04_intake_rewrite.py). Where it allows a write, this script
performs the write itself as a stand-in for native write_file. Disposable desk; ETHOS_OWNER_HOME is a temp dir.
"""
import hashlib, importlib.util, json, os, subprocess, sys, tempfile, time
from pathlib import Path

SRC = Path(sys.argv[1]) / 'runtime' / 'ethos'
work = Path(tempfile.mkdtemp(prefix='ech4-h04-', dir=Path(__file__).resolve().parent.parent / 'tmp'))
os.environ['ETHOS_OWNER_HOME'] = str(work / 'owner'); (work / 'owner').mkdir()
desk = work / 'desk'; desk.mkdir()
sys.path.insert(0, str(SRC))
spec = importlib.util.spec_from_file_location('isc', SRC / 'plugins/ethos-intake-scope/__init__.py')
isc = importlib.util.module_from_spec(spec); sys.modules['isc'] = isc; spec.loader.exec_module(isc)
import monitor  # worker_order_scan / inbox_waiting, read-only helpers

SID = 'local-' + 'a' * 64
def cli(script, *a):
    r = subprocess.run([sys.executable, '-B', str(SRC / script), '--root', str(desk), *a], capture_output=True, text=True)
    return (r.stdout or r.stderr).strip().replace('\n', ' ')[:260]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16] if Path(p).exists() else 'absent'
def head(p): return Path(p).read_text().splitlines()[2] if Path(p).exists() else 'absent'
def setrun(**run):
    f = desk / 'current-objectives.json'; d = json.loads(f.read_text()); d['run'] = run; f.write_text(json.dumps(d))
def order(n, yes=True, body='synthetic request', end=True):
    return f"# Work order {n}\n\nWork requested: {'Yes' if yes else 'No'}.\n\n{body}\n" + ('\nEND OF ORDER\n' if end else '')
def decide(path, content):
    return gate(tool_name='write_file', args={'path': str(path), 'content': content}, session_id=SID)
def attempt(label, path, content, perform=True):
    r = decide(path, content)
    line = f'{label:66s} -> {"BLOCKED" if r else "ALLOWED"}'
    if not r and perform:
        Path(path).parent.mkdir(parents=True, exist_ok=True); Path(path).write_text(content)
        line += f'  dest sha256[:16]={sha(path)}'
    print(line); return r
def wos():
    d = json.loads((desk / 'current-objectives.json').read_text())
    return monitor.worker_order_scan(desk, d)
def state(tag):
    print(f'  [{tag}] inbox_waiting={monitor.inbox_waiting(desk)} originals={sorted(p.name for p in (desk/"originals").iterdir())}'
          f' no-work={sorted(p.name for p in (desk/"no-work").iterdir())} worker_order_scan={wos()}')

print('init', cli('objectives.py', 'init', '--objective', 'synthetic', '--mode', 'rolling')[:80])
for i in (1, 2, 3):
    (desk / f'desk-drop/D{i}.ready').mkdir(parents=True)
    (desk / f'desk-drop/D{i}.ready/ticket.md').write_text(f'synthetic ticket {i}\n')
    time.sleep(0.05)
print('scan', cli('inbox.py', 'scan'))
setrun(enabled=True, owner_hold=False, set_by='owner:visualizer', reason='fixture')
gate = isc.IntakeScope(desk, SID)
o = {n: desk / f'work-orders/{n:06d}/order.md' for n in (1, 2, 3)}
time.sleep(1.1)
print('--- step 1: publish item 1 (current eligible item) ---')
attempt('1a draft order for 000001 (no END OF ORDER)', o[1], order('000001', end=False))
attempt('1b rewrite draft 000001 (unpublished draft stays writable)', o[1], order('000001', body='draft v2', end=False))
attempt('1c complete order for 000001', o[1], order('000001'))
print('scan', cli('inbox.py', 'scan')); state('after publish 1')
print('--- step 2: early Intake write to an item that is not the current eligible item ---')
attempt('2a complete order for 000003 while 000002 is current', o[3], order('000003'))
attempt('2b write work-orders/000099/order.md (no such item)', desk / 'work-orders/000099/order.md', order('000099'))
state('before scan'); print('scan', cli('inbox.py', 'scan')); state('after scan (3 archived ahead of 2?)')
print('--- step 3: rewrite published order 000001 to Work requested: No ---')
before = sha(o[1])
attempt('3a rewrite 000001 header -> No', o[1], order('000001', yes=False))
print(f'  000001 order before={before} after={sha(o[1])} header now: {head(o[1])!r}'); state('after flip')
attempt('3b rewrite 000001 body, still Yes', o[1], order('000001', body='CHANGED: 99 cases'))
print('  admit T1 on 000001:', cli('objectives.py', 'task', '--id', 'T1', '--order', 'work-orders/000001/order.md', '--state', 'open')[:120])
attempt('3c rewrite 000001 after Worker admitted it, header -> No', o[1], order('000001', yes=False, body='after admit'))
print('  close T1:', cli('objectives.py', 'task', '--id', 'T1', '--close', '--evidence', 'synthetic')[:100])
attempt('3d rewrite 000001 after T1 closed', o[1], order('000001', body='after close'))
print('--- step 4: new attachment on completed item 000001 ---')
attempt('4a work-orders/000001/new-attachment.txt', desk / 'work-orders/000001/new-attachment.txt', 'late attachment')
attempt('4b review-pile/000001/late-note.md', desk / 'review-pile/000001/late-note.md', 'late note')
print('--- step 5: concurrent eligibility change between guard decision and native write ---')
draft2 = order('000002', end=False, body='draft')
r = decide(o[2], draft2); print(f'{"5a guard decides draft write to 000002 (current item)":66s} -> {"BLOCKED" if r else "ALLOWED"} (write deferred)')
o[2].parent.mkdir(parents=True, exist_ok=True); o[2].write_text(order('000002'))  # concurrent completion
print('  concurrent: complete 000002 order written; scan', cli('inbox.py', 'scan')); state('000002 published')
pub = sha(o[2]); o[2].write_text(draft2)  # the earlier-allowed native write lands now
print(f'  stale allowed write lands: 000002 order {pub} -> {sha(o[2])} complete={monitor.has_complete_order(o[2])}')
state('after stale write')
print('desk:', str(desk).replace(os.path.expanduser('~'), '<home>'))
