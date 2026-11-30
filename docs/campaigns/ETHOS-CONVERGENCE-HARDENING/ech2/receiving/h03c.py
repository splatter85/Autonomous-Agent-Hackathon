"""H-03c: fixed '<name>.tmp' sibling shared by all writers: concurrent ledger.save collisions."""
from harness import *
import subprocess, time, sys
root = make_desk('h03c', 'PO-U1,W,1,EA\n', 'SH-U1,W,1,EA\n')
print('tmp name used by write_text:', desk.write_text.__code__.co_consts and 'path.name + ".tmp" (fixed, per target)')
go = time.time() + 1.5
ps = [subprocess.Popen([sys.executable, '-B', 'h03c_child.py', str(root), str(go), t], cwd=HERE, stdout=subprocess.PIPE, text=True) for t in 'ABCD']
for p in ps: print(p.communicate()[0].strip())
data = (root / 'output' / 'receiving-ledger.json').read_text()
try: json.loads(data); print('final ledger parses; last writer =', json.loads(data)['writer'])
except Exception as e: print('final ledger CORRUPT', e)
print('leftover tmp:', [p.name for p in (root / 'output').glob('*.tmp')])
