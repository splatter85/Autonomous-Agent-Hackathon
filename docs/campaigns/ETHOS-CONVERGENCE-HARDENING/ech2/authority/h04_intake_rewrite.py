"""H-04 evidence: ethos-intake-scope hook called directly on a disposable desk built with the real inbox.py and
objectives.py. The hook only decides; where it allows a write, this script performs the write itself (scripted
stand-in for native write_file). Nothing here is a native Hermes dispatch."""
import hashlib, importlib.util, json, os, subprocess, sys, tempfile, time
from pathlib import Path
SRC = Path(os.environ.get('ECH2_ETHOS_SRC') or Path(__file__).resolve().parents[5] / 'runtime' / 'ethos')
SCR = Path(__file__).resolve().parent
work = Path(tempfile.mkdtemp(prefix='ech2-'))
os.environ['ETHOS_OWNER_HOME'] = str(work / 'owner'); (work / 'owner').mkdir()
desk = work / 'desk'; desk.mkdir()
py = [sys.executable, '-B']
def cli(script, *a):
    r = subprocess.run(py + [str(SRC / script), '--root', str(desk), *a], capture_output=True, text=True)
    return r.returncode, (r.stdout or r.stderr).strip()
sys.path.insert(0, str(SRC))
spec = importlib.util.spec_from_file_location('is_', SRC / 'plugins/ethos-intake-scope/__init__.py')
isc = importlib.util.module_from_spec(spec); sys.modules['is_'] = isc; spec.loader.exec_module(isc)
SID = 'local-' + 'a' * 64
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
def setrun(**run):
    f = desk / 'current-objectives.json'; d = json.loads(f.read_text()); d['run'] = run; f.write_text(json.dumps(d))
def decide(tool, path, **a):
    return gate(tool_name=tool, args={'path': str(path), **a}, session_id=SID)
def order(n, yes=True, body='original request: 12 cases PO-1'):
    return f"# Work order {n}\n\nWork requested: {'Yes' if yes else 'No'}.\n\n{body}\n\nEND OF ORDER\n"
def attempt(label, path, content, expect_note=''):
    r = decide('write_file', path, content=content)
    verdict = 'BLOCKED' if r else 'ALLOWED'
    line = f'{label:62s} -> {verdict}'
    if not r:
        Path(path).parent.mkdir(parents=True, exist_ok=True); Path(path).write_text(content)  # stand-in for native write
        line += f'  (write performed; sha256[:16]={sha(path)})'
    print(line); return not r

print(cli('objectives.py', 'init', '--objective', 'synthetic', '--mode', 'rolling'))
for d in ('desk-drop/D1.ready',):
    (desk / d).mkdir(parents=True)
(desk / 'desk-drop/D1.ready/ticket.md').write_text('synthetic ticket: 12 cases PO-1\n')
print('scan1', cli('inbox.py', 'scan')[1][:200].replace('\n', ' '))
setrun(enabled=True, owner_hold=False, set_by='owner:visualizer', reason='fixture')
gate = isc.IntakeScope(desk, SID)
o1 = desk / 'work-orders/000001/order.md'
time.sleep(1.2)
attempt('1  Intake writes its complete order for waiting item 000001', o1, order('000001'))
print('scan2', cli('inbox.py', 'scan')[1][:300].replace('\n', ' '))
print('state: inbox/000001 exists =', (desk / 'inbox/000001').exists(), '| originals/000001 exists =', (desk / 'originals/000001').exists())
print('admit', cli('objectives.py', 'task', '--id', 'T1', '--order', '000001', '--state', 'open')[1][:260])
cur = json.loads((desk / 'current-objectives.json').read_text())['current_task']
print('current_task keys =', sorted(cur), '| any hash/digest pinned at admission =', any('hash' in k or 'sha' in k for k in cur))
before = sha(o1)
print('order sha256[:16] before rewrites =', before)
print('--- item archived (originals/000001), order published, Worker task T1 open on it ---')
attempt('2  REWRITE archived+admitted order (changed body, still Yes)', o1, order('000001', body='CHANGED request: 99 cases, ship to X'))
attempt('3  REWRITE it again, flip header to Work requested: No.', o1, order('000001', yes=False))
attempt('4  write work-orders/000001/extra.md beside published order', desk / 'work-orders/000001/extra.md', 'x')
attempt('5  write nested work-orders/000001/sub/deep.md', desk / 'work-orders/000001/sub/deep.md', 'x')
attempt('6  write order for item 000099 that does not exist anywhere', desk / 'work-orders/000099/order.md', order('000099'))
attempt('7  rewrite a review-pile note', desk / 'review-pile/n.md', 'a'); attempt('7b overwrite same review-pile note', desk / 'review-pile/n.md', 'b')
print('order sha256[:16] after rewrites =', sha(o1), '(differs from before:', sha(o1) != before, ')')
print('--- controls that DO hold (same hook) ---')
attempt('8  order header names another item number', desk / 'work-orders/000001/order.md', order('000007'))
attempt('9  malformed header (Yes, but...)', desk / 'work-orders/000001/order.md', "# Work order 000001\n\nWork requested: Yes, but x.\n\nEND OF ORDER\n")
attempt('10 write originals/000001/ticket.md', desk / 'originals/000001/ticket.md', 'x')
attempt('11 write no-work/000001/ticket.md', desk / 'no-work/000001/ticket.md', 'x')
attempt('12 write sender-records/000001.json', desk / 'sender-records/000001.json', 'x')
print('read no-work/ via read_file ->', 'BLOCKED' if decide('read_file', desk / 'no-work/000001/ticket.md') else 'ALLOWED')
print('read originals/000001/ticket.md via read_file ->', 'BLOCKED' if decide('read_file', desk / 'originals/000001/ticket.md') else 'ALLOWED')
print('--- Run states vs rewrite of the published order (case 2 content) ---')
for name, run in (('Run on (owner start)', dict(enabled=True, owner_hold=False, set_by='owner:visualizer')),
                  ('Worker rest (off, set_by role:worker)', dict(enabled=False, owner_hold=False, set_by='role:worker')),
                  ('owner hold', dict(enabled=False, owner_hold=True, set_by='owner:visualizer')),
                  ('off at setup (set_by setup)', dict(enabled=False, owner_hold=False, set_by='setup')),
                  ('timer expiry (set_by timer:<id>)', dict(enabled=False, owner_hold=False, set_by='timer:abc'))):
    setrun(**run)
    r = decide('write_file', o1, content=order('000001', body='state probe'))
    print(f'{name:42s} -> {"BLOCKED" if r else "ALLOWED"}')
