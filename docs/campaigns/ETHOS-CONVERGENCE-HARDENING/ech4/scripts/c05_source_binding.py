"""ECH-4 units and source binding: Hermes receiving reconcile.checked_report / reply.draft_body on a disposable desk.

Cases: changed sources, unit-only revision, wrong report row, self-consistent wrong-source report (a second PO-1 file
with contradictory counts, both outside and inside the order folder). Synthetic files only; no mail is sent.
"""
import json, os, sys, tempfile
from pathlib import Path

REC = Path(sys.argv[1]) / 'runtime' / 'operator' / 'receiving'
sys.path.insert(0, str(REC))
import ledger, reconcile, reply  # noqa: E402

base = Path(__file__).resolve().parent.parent / 'tmp'
def desk():
    root = Path(tempfile.mkdtemp(prefix='ech4-c05-', dir=base)).resolve()
    for d in ('records/PO-1', 'output', 'work-orders/000001', 'work-orders/000002'):
        (root / d).mkdir(parents=True)
    w = lambda p, t: (root / p).write_text(t)
    w('records/PO-1/purchase-order.csv', 'po,sku,ordered,uom\nPO-1,A1,12,case\nPO-1,B2,5,each\n')
    w('records/PO-1/dock-count.csv', 'po,shipment,sku,counted,uom\nPO-1,SH-1,A1,12,case\nPO-1,SH-1,B2,4,each\n')
    w('work-orders/000001/packing-slip.csv', 'po,shipment,sku,shipped,uom\nPO-1,SH-1,A1,12,case\nPO-1,SH-1,B2,5,each\n')
    w('work-orders/000001/order.md', '# Work order 000001\n\nWork requested: Yes.\n\nReconcile PO-1 / SH-1.\n\nEND OF ORDER\n')
    ledger.register(root, order='000001', slip='work-orders/000001/packing-slip.csv', po='PO-1', shipment='SH-1',
                    route='desk-drop')
    return root
def report(root, po_file='records/PO-1/purchase-order.csv', dock='records/PO-1/dock-count.csv', out='output/report.md'):
    r = reconcile.reconcile(root, po='PO-1', purchase_order=po_file, dock_count=dock, from_ledger=True)
    (root / out).write_text('# Receiving report\n\nOrder 000001.\n\n' + reconcile.markdown(r))
    return out
def verify(root, rep, **kw):
    return reconcile.verify_report(root, rep, po='PO-1', **kw)
def drafted(root, rep):
    ledger.record_report(root, 'PO-1', rep)
    led = ledger.load(root); rec, ent = ledger.find(led, ledger.current(root, 'PO-1')[0]['order'])
    try:
        body = reply.draft_body(root, rec, ent)
        return 'DRAFTED: ' + ' | '.join(l for l in body.splitlines() if l.startswith('- '))
    except Exception as e:
        return f'REFUSED: {e}'[:200]
def show(label, problems, extra=''):
    print(f'{label:58s} -> {"PASS" if not problems else "FAIL"} {problems[:2] if problems else ""} {extra}')

r = desk(); rep = report(r)
show('A  baseline report from owner records', verify(r, rep), drafted(r, rep))

r = desk(); rep = report(r)
(r / 'records/PO-1/dock-count.csv').write_text('po,shipment,sku,counted,uom\nPO-1,SH-1,A1,11,case\nPO-1,SH-1,B2,4,each\n')
show('B  dock count changed after the report', verify(r, rep))

r = desk(); rep = report(r)
(r / 'records/PO-1/purchase-order.csv').write_text('po,sku,ordered,uom\nPO-1,A1,12,each\nPO-1,B2,5,each\n')
show('C1 unit-only change to the PO file (case -> each)', verify(r, rep))
r = desk(); rep = report(r)
(r / 'work-orders/000002/order.md').write_text('# Work order 000002\n\nWork requested: Yes.\n\nRevised slip.\n\nEND OF ORDER\n')
(r / 'work-orders/000002/packing-slip.csv').write_text('po,shipment,sku,shipped,uom\nPO-1,SH-1,A1,12,each\nPO-1,SH-1,B2,5,each\n')
res = ledger.register(r, order='000002', slip='work-orders/000002/packing-slip.csv', po='PO-1', shipment='SH-1', route='desk-drop')
print(f'   unit-only slip revision registers as: {res["status"]} (supersedes {res.get("supersedes")})')
show('C2 old report after unit-only slip revision', verify(r, rep))
rep2 = report(r, out='output/report2.md')
show('C3 fresh report after unit-only revision', verify(r, rep2), drafted(r, rep2))

r = desk(); rep = report(r)
t = (r / rep).read_text().replace('| B2 | 5 | 5 | 4 |', '| B2 | 5 | 5 | 5 |'); (r / rep).write_text(t)
show('D  wrong report row (B2 counted 4 -> 5)', verify(r, rep))

for label, alt in (('E1 self-consistent report on records/PO-1/purchase-order-old.csv', 'records/PO-1/purchase-order-old.csv'),
                   ('E2 ... on sender-supplied work-orders/000001/purchase-order.csv', 'work-orders/000001/purchase-order.csv'),
                   ('E3 ... on output/po.csv (Worker-writable)', 'output/po.csv')):
    r = desk()
    (r / alt).write_text('po,sku,ordered,uom\nPO-1,A1,40,case\nPO-1,B2,1,each\n')  # same ID, contradictory counts
    rep = report(r, po_file=alt)
    show(label, verify(r, rep), drafted(r, rep))
    show('   same report, --purchase-order records/PO-1/purchase-order.csv', verify(r, rep, purchase_order='records/PO-1/purchase-order.csv'))
r = desk(); alt = 'output/dock.csv'
(r / alt).write_text('po,shipment,sku,counted,uom\nPO-1,SH-1,A1,12,case\nPO-1,SH-1,B2,5,each\n')
rep = report(r, dock=alt)
show('E4 self-consistent report on output/dock.csv (hides B2 short)', verify(r, rep), drafted(r, rep))
print('tmp desks under', str(base).replace(os.path.expanduser('~'), '<home>'))
