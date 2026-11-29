"""H-02 evidence: optional ethos-role-scope hook, called directly on a disposable desk (scripted, not native)."""
import importlib.util, json, os, sys, tempfile
from pathlib import Path
SRC = Path(os.environ.get('ECH2_ETHOS_SRC') or Path(__file__).resolve().parents[5] / 'runtime' / 'ethos')
SCR = Path(__file__).resolve().parent
work = Path(tempfile.mkdtemp(prefix='ech2-'))
os.environ['ETHOS_OWNER_HOME'] = str(work / 'owner')   # never the real ~/.ethos-owner
(work / 'owner').mkdir()
sys.path.insert(0, str(SRC))
spec = importlib.util.spec_from_file_location('rs', SRC / 'plugins/ethos-role-scope/__init__.py')
rs = importlib.util.module_from_spec(spec); sys.modules['rs'] = rs; spec.loader.exec_module(rs)
desk = work / 'desk'
for d in ('inbox/000003', 'originals/000001', 'no-work/000002', 'work-orders/000002', 'desk-drop', 'output', 'review-pile', '.monitor'):
    (desk / d).mkdir(parents=True)
for f in ('inbox/000003/ticket.md', 'originals/000001/ticket.md', 'no-work/000002/ticket.md', 'desk-drop/x.md', '.monitor/state.json'):
    (desk / f).write_text('synthetic\n')
(desk / 'current-objectives.json').write_text(json.dumps({'schema': 'ethos.current-objectives.v1', 'run': {'enabled': True, 'owner_hold': False}}))
W = 'local-' + 'b' * 64
gate = rs.RoleScope(desk, SRC, {W: 'worker', 'local-' + 'c' * 64: 'director', 'local-' + 'd' * 64: 'continuity'})
print('NO_READ =', sorted(rs.NO_READ))
for rel in ('inbox/000003/ticket.md', 'originals/000001/ticket.md', 'desk-drop/x.md', '.monitor/state.json', 'no-work/000002/ticket.md'):
    r = gate(tool_name='read_file', args={'path': str(desk / rel)}, session_id=W, conversation_id='')
    print(f'worker read_file {rel:32s} -> {"BLOCKED" if r else "ALLOWED"}')
for role, sid in (('director', 'local-' + 'c' * 64), ('continuity', 'local-' + 'd' * 64)):
    r = gate(tool_name='read_file', args={'path': str(desk / 'no-work/000002/ticket.md')}, session_id=sid, conversation_id='')
    print(f'{role} read_file no-work/000002/ticket.md -> {"BLOCKED" if r else "ALLOWED"}')
r = gate(tool_name='search_files', args={'path': str(desk / 'no-work'), 'target': 'files', 'pattern': '*'}, session_id=W, conversation_id='')
print('worker search_files no-work/ ->', 'BLOCKED' if r else 'ALLOWED')
