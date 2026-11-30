"""H-03b: two concurrent sends of one order (separate OS processes released at the same instant)."""
from email_desk import *
import subprocess, time, sys, collections
N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
dist = collections.Counter(); dup = 0
for i in range(N):
    root = email_desk(f'h03b{i}'); out = root / 'smtp-sink.txt'
    go = time.time() + 1.5
    ps = [subprocess.Popen([sys.executable, '-B', 'h03b_child.py', str(root), str(go), t, str(out)],
                           cwd=HERE, stdout=subprocess.PIPE, text=True) for t in ('A', 'B')]
    outs = [p.communicate()[0].strip().split()[:2] for p in ps]
    subs = out.read_text().splitlines() if out.exists() else []
    final = ledger.find(ledger.load(root), '000001')[1]['reply']['state']
    dup += len(subs) > 1
    dist[(len(subs), final, tuple(sorted(' '.join(o[1:2]) for o in outs)))] += 1
print(f'trials={N}  trials with >1 SMTP submission={dup}')
for k, v in sorted(dist.items()): print(f'  submissions={k[0]} final_state={k[1]} child_results={k[2]} x{v}')
