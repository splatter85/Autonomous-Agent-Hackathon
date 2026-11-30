import sys, time, os
from email_desk import *
root = Path(sys.argv[1]); go = float(sys.argv[2]); tag = sys.argv[3]; out = Path(sys.argv[4])
def tr(host, port, sender, rcpts, data):
    with open(out, 'a') as f: f.write(f'{tag} submit\n')
    time.sleep(0.3)
while time.time() < go: pass
try:
    r = send(root, tr); print(tag, r['status'])
except Exception as e:
    print(tag, type(e).__name__, str(e)[:200])
