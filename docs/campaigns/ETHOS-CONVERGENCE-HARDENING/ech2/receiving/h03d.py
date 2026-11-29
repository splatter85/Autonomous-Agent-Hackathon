"""H-03d: process death around the send; held state; owner release. Fake SMTP = file sink; fake Mailpit = get() stub."""
from email_desk import *
import subprocess, sys, json
def st(root): return ledger.find(ledger.load(root), '000001')[1]['reply']['state']
def mailpit_rows(root, delivered):
    if not delivered: return stub_get([])
    r = ledger.find(ledger.load(root), '000001')[1]['reply']
    return stub_get([{'MessageID': r['reply_message_id'].strip('<>'), 'To': [{'Address': SENDER}], 'Subject': r['subject_sent'], 'Snippet': 'x'}])
for mode in ('die-before-smtp', 'die-after-accept'):
    print(f'\n--- {mode} ---')
    root = email_desk('h03d-' + mode)
    p = subprocess.run([sys.executable, '-B', 'h03d_child.py', str(root), mode], cwd=HERE); print('child exit code:', p.returncode)
    delivered = (root / 'smtp-delivered.eml').exists()
    print('state after restart:', st(root), '| message actually accepted by fake SMTP:', delivered)
    try: send(root, sink := (lambda *a: (_ for _ in ()).throw(AssertionError('SMTP must not be called'))))
    except Exception as e: print('send again ->', type(e).__name__, str(e)[:70])
    c = reply.check(root, order='000001', mailpit='http://127.0.0.1:8025', get=mailpit_rows(root, delivered))
    print('check ->', {k: c[k] for k in ('found', 'state')}, '|', c.get('note', '')[:60])
    if st(root) == 'pending':
        try: reply.settle_not_sent(root, order='000001')
        except Exception as e: print('settle w/o owner flag ->', type(e).__name__, str(e)[:60])
        print('settle owner ->', reply.settle_not_sent(root, order='000001', owner_confirmed=True, reference='owner msg ref')['state'])
        out = []; r = send(root, sent_to(out)); print('resend after owner release ->', r['status'], '| submissions:', len(out))
