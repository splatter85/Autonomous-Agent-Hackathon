"""Disposable synthetic desk builder. Scripted, disposable fixture.
Imports the receiving scripts from ECH2_RECEIVING_SRC (default: this repository's runtime/operator/receiving).
Desks go under ECH2_DESKS (default: <system temp>/ech2-desks), never into the repository."""
import json, os, shutil, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
SRC = Path(os.environ.get('ECH2_RECEIVING_SRC') or HERE.parents[4] / 'runtime' / 'operator' / 'receiving')
DESKS = Path(os.environ.get('ECH2_DESKS') or Path(tempfile.gettempdir()) / 'ech2-desks')
DESKS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SRC))
import desk, ledger, reconcile, reply  # noqa
SENDER = 'supplier@example.test.invalid'
MBOX = 'receiving-desk@agentware.local'

def make_desk(tag, po_rows, dock_rows, header='purchase_order,shipment,sku,{q},uom'):
    root = Path(tempfile.mkdtemp(prefix=f'{tag}-', dir=DESKS)).resolve()
    for n in ('work-orders', 'output', 'records', 'sender-records'):
        (root / n).mkdir()
    rec = root / 'records' / 'PO-U1'; rec.mkdir()
    (rec / 'purchase-order.csv').write_text('purchase_order,sku,ordered_units,uom\n' + po_rows, encoding='utf-8')
    (rec / 'dock-count.csv').write_text('shipment,sku,counted_units,uom\n' + dock_rows, encoding='utf-8')
    (root / '.inbox-watch.json').write_text(json.dumps({'mailbox': MBOX}))
    return root

def order(root, number, slip_text, email=False, mid='<orig@supplier.test.invalid>'):
    f = root / 'work-orders' / number; f.mkdir()
    (f / 'packing-slip.csv').write_text(slip_text, encoding='utf-8')
    where = (f'- **From:** Sup <{SENDER}>\n- **Message-ID:** {mid}\n- **Subject:** Shipment SH-U1\n\nReply in thread.'
             if email else 'Desk drop.')
    (f / 'order.md').write_text(f'# Work order {number}\n\nWork requested: Yes.\n\n{where}\n\nEND OF ORDER\n', encoding='utf-8')
    if email:
        (root / 'sender-records' / f'{number}.json').write_text(json.dumps({
            'schema': 'ethos.sender-record.v1', 'number': number, 'from': SENDER, 'message_id': mid,
            'subject': 'Shipment SH-U1'}))
    return f'work-orders/{number}/packing-slip.csv'

def reg(root, number, slip, email=False, **kw):
    return ledger.register(root, order=number, slip=slip, po='PO-U1', shipment='SH-U1',
                           route='email' if email else 'desk-drop', **kw)

def rec(root):
    return reconcile.reconcile(root, po='PO-U1', purchase_order='records/PO-U1/purchase-order.csv',
                               dock_count='records/PO-U1/dock-count.csv', from_ledger=True)

def verified_report(root):
    name = 'output/receiving-report-PO-U1.md'
    (root / name).write_text('# Report\n\n' + reconcile.markdown(rec(root)), encoding='utf-8')
    probs = reconcile.verify_report(root, name, po='PO-U1')
    if not probs:
        ledger.record_report(root, 'PO-U1', name)
    return probs
