"""H-03a: lost update. send() holds a stale ledger across a slow (fake) SMTP; a concurrent register is lost."""
from email_desk import *
import threading, time
root = email_desk('h03a')
H2 = 'purchase_order,shipment,sku,shipped_units,uom\n'
s2 = order(root, '000002', H2 + 'PO-U1,SH-U2,WIDGET,3,EA\n')
sink = []; started = threading.Event()
def slow(host, port, sender, rcpts, data):
    started.set(); time.sleep(1.5); sink.append(rcpts)
res = {}
t = threading.Thread(target=lambda: res.update(send=send(root, slow)))
t.start(); started.wait(5)
print('state during send:', ledger.find(ledger.load(root), '000001')[1]['reply']['state'])
r = ledger.register(root, order='000002', slip=s2, po='PO-U1', shipment='SH-U2', route='desk-drop')
print('concurrent register result:', r['status'], '| in ledger now:', '000002' in ledger.load(root)['orders'])
t.join()
L = ledger.load(root)
print('send result:', res['send']['status'], '| SMTP submissions:', len(sink))
print('after send: orders in ledger =', sorted(L['orders']), '| shipments =', sorted(json.loads(k)[1] for k in L['shipments']))
print('REGISTRATION LOST:', '000002' not in L['orders'])
# consequence: re-register same order is not "already-registered" - it is silently new again
r2 = ledger.register(root, order='000002', slip=s2, po='PO-U1', shipment='SH-U2', route='desk-drop')
print('re-register 000002 ->', r2['status'])
