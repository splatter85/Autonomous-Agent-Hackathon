import sys, time, json
from harness import *
root = Path(sys.argv[1]); go = float(sys.argv[2]); tag = sys.argv[3]
while time.time() < go: pass
errs = {}; ok = 0
for i in range(200):
    try:
        ledger.save(root, {'version': 2, 'shipments': {}, 'orders': {}, 'writer': tag, 'i': i, 'pad': 'x' * 50000}); ok += 1
    except Exception as e:
        errs[type(e).__name__] = errs.get(type(e).__name__, 0) + 1
print(json.dumps({'tag': tag, 'ok': ok, 'errors': errs}))
