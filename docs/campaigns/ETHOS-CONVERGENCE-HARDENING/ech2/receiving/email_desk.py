from harness import *
H = 'purchase_order,shipment,sku,shipped_units,uom\n'
def email_desk(tag, slip_unit='PK'):
    root = make_desk(tag, 'PO-U1,WIDGET,6,EA\n', 'SH-U1,WIDGET,6,EA\n')
    s = order(root, '000001', H + f'PO-U1,SH-U1,WIDGET,6,{slip_unit}\n', email=True)
    reg(root, '000001', s, email=True)
    assert verified_report(root) == []
    return root
def sent_to(sink):
    def transport(host, port, sender, recipients, data):
        sink.append((sender, list(recipients), data))
    return transport
def send(root, transport, **kw):
    return reply.send(root, order='000001', to=SENDER, from_address=MBOX, smtp_host='127.0.0.1', smtp_port=1025,
                      transport=transport, **kw)
def stub_get(rows):
    import json
    def get(path):
        return json.dumps({'total': len(rows), 'messages': rows}).encode()
    return get
