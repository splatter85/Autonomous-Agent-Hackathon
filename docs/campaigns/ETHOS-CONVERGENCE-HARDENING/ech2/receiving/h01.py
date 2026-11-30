from harness import *
import json
H = 'purchase_order,shipment,sku,shipped_units,uom\n'
print('=== H-01a: unit-only revision (6 PK -> 6 EA) ===')
root = make_desk('h01a', 'PO-U1,WIDGET,6,EA\n', 'SH-U1,WIDGET,6,EA\n')
s1 = order(root, '000001', H + 'PO-U1,SH-U1,WIDGET,6,PK\n')
r1 = reg(root, '000001', s1)
print('order 1 (6 PK):', {k: r1[k] for k in ('status', 'work', 'reply')})
print('report problems:', verified_report(root))
print('table row after order1:', [l for l in reconcile.markdown(rec(root)).splitlines() if l.startswith('| WIDGET')])
s2 = order(root, '000002', H + 'PO-U1,SH-U1,WIDGET,6,EA\n')
r2 = reg(root, '000002', s2)
print('order 2 (same qty, unit changed PK->EA):', {k: r2[k] for k in ('status', 'duplicate_of', 'work', 'reply')})
print('fingerprints equal:', ledger.find(ledger.load(root), '000001')[1]['fingerprint'] == ledger.find(ledger.load(root), '000002')[1]['fingerprint'])
print('current:', ledger.current(root, 'PO-U1')[0]['order'])

print('\n=== H-01b: compare/verify across differing units ===')
# 6 PK slip vs PO 6 EA, dock 6 EA
root = make_desk('h01b', 'PO-U1,WIDGET,6,EA\n', 'SH-U1,WIDGET,6,EA\n')
s = order(root, '000001', H + 'PO-U1,SH-U1,WIDGET,6,PK\n'); reg(root, '000001', s)
res = rec(root)
ln = res['lines'][0]
print('units:', ln['units'], 'slip_vs_po:', ln['slip_vs_po'], 'dock_vs_slip:', ln['dock_vs_slip'], 'flagged:', ln['flagged'])
print('table:', [l for l in reconcile.markdown(res).splitlines() if l.startswith('| WIDGET')])
print('verify problems:', verified_report(root))
# 10 PK vs 1000 EA
root = make_desk('h01b2', 'PO-U1,TIE,1000,EA\n', 'SH-U1,TIE,1000,EA\n')
s = order(root, '000001', H + 'PO-U1,SH-U1,TIE,10,PK\n'); reg(root, '000001', s)
res = rec(root); ln = res['lines'][0]
print('10 PK vs 1000 EA -> slip_vs_po:', ln['slip_vs_po'], '| dock_vs_slip:', ln['dock_vs_slip'])
print('verify problems (verifier accepts numeric shortfall):', verified_report(root))
print('draft body for same desk:')
# reply body from the same data
import reply as R
l = ledger.load(root); record, entry = ledger.find(l, '000001')
print(' '.join(['(drop route: draft needs email) skip']))

print('\n=== H-01c: add_line summing mixed units ===')
root = make_desk('h01c', 'PO-U1,WIDGET,10,EA\n', 'SH-U1,WIDGET,10,EA\n')
s = order(root, '000001', H + 'PO-U1,SH-U1,WIDGET,5,PK\nPO-U1,SH-U1,WIDGET,5,EA\n'); r = reg(root, '000001', s)
e = ledger.find(ledger.load(root), '000001')[1]
print('slip lines stored:', e['lines'], 'issues:', e['issues'])
res = rec(root); ln = res['lines'][0]
print('shipped total:', ln['shipped'], 'units:', ln['units']['slip'] if False else ln['units'], 'slip_vs_po:', ln['slip_vs_po'])
