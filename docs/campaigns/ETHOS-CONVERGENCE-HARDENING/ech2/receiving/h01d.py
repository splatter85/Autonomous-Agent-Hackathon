from email_desk import *
print('=== H-01d: report says matches while reply says units differ (6 PK slip vs 6 EA PO/dock) ===')
root = email_desk('h01d')
print('table:', [l for l in reconcile.markdown(rec(root)).splitlines() if l.startswith('| WIDGET')])
l = ledger.load(root); record, entry = ledger.find(l, '000001')
body = reply.draft_body(root, record, entry)
print('reply body line:', [x for x in body.splitlines() if x.startswith('- ')])
