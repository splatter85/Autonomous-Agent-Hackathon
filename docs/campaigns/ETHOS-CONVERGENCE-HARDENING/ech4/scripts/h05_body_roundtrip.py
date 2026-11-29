"""ECH-4 H-05: does Hermes's stored body_sha256 (sha256 of the draft string) equal mailpit_body_sha256 after a wire
roundtrip? Builds the message exactly as reply.send does (EmailMessage(policy.SMTP).set_content(body).as_bytes()),
applies SMTP DATA dot-stuffing and its reversal, then runs the real reply.mailpit_body_sha256 on the raw bytes through
a stub GET. Bodies: real draft_body shapes plus edge cases. No SMTP or Mailpit."""
import hashlib, json, re, sys
from email import policy
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / 'runtime' / 'operator' / 'receiving'))
import reply  # noqa: E402

def draftlike(lines, shipments=('SH-1',)):
    out = ['Hello,', '', f'Receiving result for purchase order PO-1, shipment{"s" if len(shipments) > 1 else ""} '
           f'{", ".join(shipments)}.', '', 'Per item: the quantity on the packing slip, the quantity counted at our dock '
           'and the quantity on the purchase order, each in the unit its source gives.', ''] + lines
    return '\n'.join(out + ['', 'Regards,', 'Receiving desk']) + '\n'

CASES = {
    'draft: two lines, one differs': draftlike(['- A1: slip 12 case, counted 12 case, ordered 12 case',
                                                '- B2: slip 5 each, counted 4 each, ordered 5 each (differs)']),
    'draft: units differ note': draftlike(['- A1: slip 12 each, counted 12 case, ordered 12 case (units differ)', '',
                                           'Where units differ, the figures are shown as each source gives them and are not compared.']),
    'draft: 40 shipments (very long line)': draftlike(['- A1: slip 1 each, counted 1 each, ordered 1 each'],
                                                      tuple(f'SHIPMENT-{i:04d}-LONGID' for i in range(40))),
    'draft: 300 item lines': draftlike([f'- ITEM{i}: slip {i} each, counted {i} each, ordered {i} each' for i in range(300)]),
    'edge: line starting with "." and "From "': 'Hello,\n.\n.hidden\nFrom here\n',
    'edge: trailing spaces on a line': 'Hello,   \nRegards\n',
    'edge: non-ASCII': 'Grüße — 12 Stück\n',
    'edge: no final newline': 'Hello,\nRegards',
    'edge: empty body': '',
    'edge: lone CR': 'Hello,\rRegards\n',
    'edge: CRLF already in string': 'Hello,\r\nRegards\r\n',
}

def wire(data: bytes) -> bytes:
    stuffed = re.sub(rb'(?m)^\.', b'..', data)            # smtplib.quotedata on the client
    if not stuffed.endswith(b'\r\n'):
        stuffed += b'\r\n'
    return re.sub(rb'(?m)^\.\.', b'.', stuffed)           # server-side unstuffing (Mailpit stores this)

mismatch = 0
for name, body in CASES.items():
    m = EmailMessage(policy=policy.SMTP)
    m['From'], m['To'], m['Subject'], m['Message-ID'] = 'desk@x.test', 'a@y.test', 'Re: t', '<r@x.test>'
    m.set_content(body)
    raw = wire(m.as_bytes())
    got = reply.mailpit_body_sha256(lambda path: raw, {'ID': 'abc'})
    stored = hashlib.sha256(body.encode('utf-8')).hexdigest()
    composed = hashlib.sha256(m.get_content().replace('\r\n', '\n').encode('utf-8')).hexdigest()
    ok = got == stored; mismatch += not ok
    print(f'{name:44s} cte={m["Content-Transfer-Encoding"]:17s} stored==wire:{str(ok):5s} composed==wire:{got == composed}')
print(f'mismatches: {mismatch}/{len(CASES)}')
