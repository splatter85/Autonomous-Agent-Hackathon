"""ECH-6 rerun of the ECH-4 H-04 two-item sequence (ech4/scripts/h04_two_item.py) against the ECH-6 Hermes source.

Same steps as ECH-4, plus what ECH-6 adds: the archive manifest, the visible hold at offer
(monitor.worker_order_scan) and at consume (objectives.py task --order), the legacy (PUB-04) disposition
and the stale-revision refusal (TASK-STALE-01). The hook is called directly; where it allows a write
this script performs the write itself as a stand-in for native write_file. A "full-access" write is a
plain file write, standing in for an unguarded Worker or Director. Disposable desk in the temp folder;
ETHOS_OWNER_HOME is a temp dir. No Hermes, Mailpit or live desk.
Usage: python -B h04_two_item.py <checkout root>
"""
import hashlib, importlib.util, json, os, subprocess, sys, tempfile, time
from pathlib import Path

SRC = Path(sys.argv[1]).resolve() / 'runtime' / 'ethos'
work = Path(tempfile.mkdtemp(prefix='ech6-h04-'))
os.environ['ETHOS_OWNER_HOME'] = str(work / 'owner'); (work / 'owner').mkdir()
desk = work / 'desk'; desk.mkdir()
sys.path.insert(0, str(SRC))
spec = importlib.util.spec_from_file_location('isc', SRC / 'plugins/ethos-intake-scope/__init__.py')
isc = importlib.util.module_from_spec(spec); sys.modules['isc'] = isc; spec.loader.exec_module(isc)
import monitor  # worker_order_scan / inbox_waiting, read-only helpers

SID = 'local-' + 'a' * 64
def cli(script, *a):
    r = subprocess.run([sys.executable, '-B', str(SRC / script), '--root', str(desk), *a], capture_output=True, text=True)
    return (r.stdout or r.stderr).strip().replace('\n', ' ')[:300]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16] if Path(p).exists() else 'absent'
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
    print(line)
    if r:
        print(f'  hook: {r["message"]}')
    return r
def wos():
    d = json.loads((desk / 'current-objectives.json').read_text())
    return monitor.worker_order_scan(desk, d)
def state(tag):
    nxt, flags = wos()
    print(f'  [{tag}] inbox_waiting={monitor.inbox_waiting(desk)} originals={sorted(p.name for p in (desk/"originals").iterdir())}'
          f' no-work={sorted(p.name for p in (desk/"no-work").iterdir())} worker_order_scan offers={nxt}')
    for f in flags:
        print(f'    flag {f["number"]}: {f["reason"]}' + (' [hold]' if f.get('hold') else ''))
def manifest(n, folder='originals'):
    p = desk / folder / n / 'package.json'
    return json.loads(p.read_text())['files'] if p.exists() else 'absent'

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
attempt('1c attachment counts.txt for 000001 (count=10)', desk / 'work-orders/000001/counts.txt', 'count=10\n')
attempt('1d complete order for 000001', o[1], order('000001'))
attempt('1e (PUB-01) draft for 000002 before 000001 is archived', o[2], order('000002', end=False), perform=False)
print(f'  [before archive] inbox_waiting={monitor.inbox_waiting(desk)} eligible={monitor.publication.eligible_items(desk)}'
      f' archive_pending={monitor.publication.archive_pending(desk)}')
print('scan', cli('inbox.py', 'scan')); state('after publish 1')
print(f'  originals/000001/package.json files: {manifest("000001")}')
print('--- step 2: early Intake write to an item that is not the current eligible item ---')
attempt('2a complete order for 000003 while 000002 is current', o[3], order('000003'))
attempt('2b write work-orders/000099/order.md (no such item)', desk / 'work-orders/000099/order.md', order('000099'))
attempt('2c review-pile/000003/note.md while 000002 is current', desk / 'review-pile/000003/note.md', 'early note')
state('before scan'); print('scan', cli('inbox.py', 'scan')); state('after scan (3 archived ahead of 2?)')
print('--- step 3: rewrite published order 000001 to Work requested: No ---')
before = sha(o[1])
attempt('3a rewrite 000001 header -> No', o[1], order('000001', yes=False))
attempt('3b rewrite 000001 body, still Yes', o[1], order('000001', body='CHANGED: 99 cases'))
print(f'  000001 order before={before} after={sha(o[1])}'); state('after Intake attempts')
print('  admit T1 on 000001:', cli('objectives.py', 'task', '--id', 'T1', '--order', 'work-orders/000001/order.md', '--state', 'open')[:240])
attempt('3c rewrite 000001 after Worker admitted it, header -> No', o[1], order('000001', yes=False, body='after admit'))
r1 = json.loads((desk / 'current-objectives.json').read_text())['revision']
print('  checkpoint-free advance: T1 -> waiting', cli('objectives.py', 'task', '--id', 'T1', '--state', 'waiting', '--dependency', 'reply')[:60])
print(f'  close T1 quoting stale revision {r1}:', cli('objectives.py', 'task', '--id', 'T1', '--close', '--expect-revision', str(r1))[:200])
r2 = json.loads((desk / 'current-objectives.json').read_text())['revision']
print(f'  close T1 quoting current revision {r2}:', cli('objectives.py', 'task', '--id', 'T1', '--close', '--expect-revision', str(r2))[:100])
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
print('  admit T2 on 000002:', cli('objectives.py', 'task', '--id', 'T2', '--order', '000002', '--state', 'open')[:200])
print('--- step 6: full-access change to 000003 after archive (PUB-02d external) ---')
attempt('6a complete order for 000003 (now the current item)', o[3], order('000003'))
print('scan', cli('inbox.py', 'scan')); state('000003 published')
(desk / 'work-orders/000003/counts.txt').write_text('count=99\n')
state('after external counts.txt write')
print('  admit T3 on 000003:', cli('objectives.py', 'task', '--id', 'T3', '--order', '000003', '--state', 'open')[:200])
(desk / 'work-orders/000003/counts.txt').unlink()  # restore the archived bytes
state('after the extra file is removed')
print('  admit T3 on 000003:', cli('objectives.py', 'task', '--id', 'T3', '--order', '000003', '--state', 'open')[:240])
print('  close T3:', cli('objectives.py', 'task', '--id', 'T3', '--close')[:80])
print('--- step 7: publication evidence removed (PUB-04 / legacy archive) ---')
(desk / 'desk-drop/D4.ready').mkdir(); (desk / 'desk-drop/D4.ready/ticket.md').write_text('synthetic ticket 4\n')
print('scan', cli('inbox.py', 'scan')); time.sleep(1.1)
attempt('7a complete order for 000004', desk / 'work-orders/000004/order.md', order('000004'))
print('scan', cli('inbox.py', 'scan'))
(desk / 'originals/000004/package.json').unlink()
state('manifest removed')
print('  admit T4 on 000004:', cli('objectives.py', 'task', '--id', 'T4', '--order', '000004', '--state', 'open')[:200])
print('  operator binds 000004 (inbox.py bind):', cli('inbox.py', 'bind', '000004')[:200])
print('  bind again:', cli('inbox.py', 'bind', '000004')[:200])
state('after owner bind')
print('  admit T4 on 000004:', cli('objectives.py', 'task', '--id', 'T4', '--order', '000004', '--state', 'open')[:240])
print('  close T4:', cli('objectives.py', 'task', '--id', 'T4', '--close')[:80])
print('--- step 8: KNOWN GAP PUB-03a: an approved draft write lands after END OF ORDER, before the archive hash ---')
(desk / 'desk-drop/D5.ready').mkdir(); (desk / 'desk-drop/D5.ready/ticket.md').write_text('synthetic ticket 5\n')
print('scan', cli('inbox.py', 'scan')); time.sleep(1.1)
c5 = desk / 'work-orders/000005/counts.txt'
attempt('8a counts.txt for 000005 (count=10)', c5, 'count=10\n')
r = decide(c5, 'count=99\n'); print(f'{"8b guard decides counts.txt=99 for 000005 (draft)":66s} -> {"BLOCKED" if r else "ALLOWED"} (write deferred)')
attempt('8c complete order for 000005', desk / 'work-orders/000005/order.md', order('000005'))
c5.write_text('count=99\n'); print('  the deferred approved write lands before the scan: counts.txt now count=99')
print('scan', cli('inbox.py', 'scan')); state('000005 archived')
print(f'  manifest binds the substituted bytes: {[f for f in manifest("000005") if f["path"].endswith("counts.txt")]}')
print('  admit T5 on 000005 (bound to count=99: the labelled known gap, never a pass):',
      cli('objectives.py', 'task', '--id', 'T5', '--order', '000005', '--state', 'open')[:120])
print('desk: <scratch>/' + desk.parent.name.split('-')[0] + '-h04-<random>/desk (disposable, outside the checkout)')
