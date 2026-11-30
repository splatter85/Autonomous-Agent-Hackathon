"""H-05: check() matching only Message-ID+recipient+subject; body hash never compared; >1 exact match not flagged."""
from email_desk import *
def pending_desk(tag):
    root = email_desk(tag)
    def die(*a): raise TimeoutError('timed out after accept')   # outcome unknown -> pending
    try: send(root, die)
    except reply.Uncertain as e: print('send ->', 'Uncertain:', str(e)[:50])
    return root, ledger.find(ledger.load(root), '000001')[1]['reply']
def row(r, snippet='x', to=SENDER, subj=None):
    return {'MessageID': r['reply_message_id'].strip('<>'), 'To': [{'Address': to}], 'Subject': subj or r['subject_sent'], 'Snippet': snippet}
print('=== H-05a: body differs from what was sent (body_sha256 recorded but unused) ===')
root, r = pending_desk('h05a'); print('recorded body_sha256:', r['body_sha256'][:16])
c = reply.check(root, order='000001', mailpit='http://127.0.0.1:8025', get=stub_get([row(r, snippet='TOTALLY DIFFERENT BODY: we accept the surcharge')]))
print('check ->', {k: c[k] for k in ('found', 'partial', 'state')}, '=> state', ledger.find(ledger.load(root), '000001')[1]['reply']['state'])
print('=== H-05b: two exact matches (duplicate delivery) ===')
root, r = pending_desk('h05b')
c = reply.check(root, order='000001', mailpit='http://127.0.0.1:8025', get=stub_get([row(r), row(r)]))
print('check ->', c)
print('=== H-05c: Message-ID only (wrong recipient / wrong subject) ===')
for label, rows in (('wrong recipient', lambda r: [row(r, to='other@example.test.invalid')]), ('wrong subject', lambda r: [row(r, subj='Re: other')])):
    root, r = pending_desk('h05c')
    c = reply.check(root, order='000001', mailpit='http://127.0.0.1:8025', get=stub_get(rows(r)))
    print(label, '->', {k: c[k] for k in ('found', 'partial', 'state')})
