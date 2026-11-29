"""Recheck the existing Stage 4 contest desk. Print sanitized evidence to stdout."""
import argparse
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from http.client import HTTPConnection
from ipaddress import ip_address
import json
from pathlib import Path
import subprocess
import sys
from tempfile import gettempdir, TemporaryDirectory
from urllib.parse import urlencode, urlsplit

# IDs and expected case pairings from docs/evidence/STAGE4_LIVE_2026-11-29.md.
CASES = {
    '000024': ('801', 'mailpit', 'new'),
    '000025': ('802', 'desk-drop', 'new'),
    '000026': ('803', 'mailpit', 'new'),
    '000027': ('803', 'desk-drop', 'revision'),
    '000028': ('804', 'mailpit', 'new'),
    '000029': ('804', 'mailpit', 'duplicate'),
}
SENT = {'000024', '000026', '000028'}
REPOSITORY = Path(__file__).resolve().parents[3]
VERIFIER = REPOSITORY / 'runtime/operator/receiving/reconcile.py'


class EvidenceError(Exception):
    pass


def require(condition, label):
    if not condition:
        raise EvidenceError(label)


def digest(data):
    return sha256(data).hexdigest()


def mailpit_receipts(endpoint, replies):
    """Use only the list operation. Message detail can mark a message read."""
    target = urlsplit(endpoint)
    require(target.scheme == 'http' and target.hostname and ip_address(target.hostname).is_loopback
            and target.port and not target.username and not target.password
            and target.path in ('', '/') and not target.query and not target.fragment,
            'contest mail configuration does not identify a numeric loopback HTTP port')
    matches = {order: {'exact': 0, 'conflicting': 0, 'recipient_subject_matches': 0,
                       'received_at': []} for order in replies}
    offset, total, seen = 0, None, set()
    while total is None or offset < total:
        connection = HTTPConnection(target.hostname, target.port, timeout=6)
        try:
            route = '/api/v1/messages?' + urlencode({'start': offset, 'limit': 200})
            connection.request('GET', route)
            response = connection.getresponse()
            require(response.status == 200, 'contest Mailpit list did not return HTTP 200')
            data = response.read(4_000_001)
            require(len(data) <= 4_000_000, 'Mailpit list exceeded the read budget')
            page = json.loads(data)
        finally:
            connection.close()
        if total is None:
            total = page['total']
        require(isinstance(total, int) and 0 <= total <= 10_000 and page['total'] == total,
                'Mailpit list coverage changed or exceeded the bound')
        rows = page['messages']
        require(rows or offset == total, 'incomplete Mailpit list')
        for row in rows:
            require(row['ID'] not in seen, 'Mailpit page overlapped a previous page')
            seen.add(row['ID'])
            recipients = [address['Address'].casefold() for address in row.get('To') or []]
            for order, reply in replies.items():
                match = matches[order]
                same_envelope = (recipients == [reply['to'].casefold()]
                                 and row['Subject'] == reply['subject_sent'])
                if same_envelope:
                    match['recipient_subject_matches'] += 1
                if row['MessageID'].strip('<>') == reply['reply_message_id'].strip('<>'):
                    if same_envelope and not row.get('Cc') and not row.get('Bcc'):
                        match['exact'] += 1
                        match['received_at'].append(row['Created'])
                    else:
                        match['conflicting'] += 1
        offset += len(rows)
    require(len(seen) == total, 'Mailpit list did not cover all advertised rows')
    return matches


def qualify(root):
    root = root.resolve(strict=True)
    files = {}

    def read(name):
        if name not in files:
            path = (root / name).resolve(strict=True)
            require(path.is_relative_to(root) and path.is_file(), 'selected input escaped desk')
            files[name] = path.read_bytes()
        return files[name]

    def record(name):
        return json.loads(read(name))

    ledger_name = 'output/receiving-ledger.json'
    ledger = record(ledger_name)
    objectives = record('current-objectives.json')
    endpoint = record('mail.json')['mailpit_http']
    require(ledger['version'] == 2, 'unsupported actual receiving-ledger schema')
    expected_files = {ledger_name}
    replies, observations, reports = {}, [], {}
    for order, (case, route, disposition) in CASES.items():
        po = 'PO-OP4-' + case
        shipment = ledger['shipments'][ledger['orders'][order]]
        require(shipment['po'] == po and shipment['shipment'] == 'SH-OP4-' + case,
                'ledger case binding mismatch for ' + order)
        entry, = [row for row in shipment['submissions'] if row['order'] == order]
        meta = record(f'originals/{order}/source.json')
        require(meta['number'] == order and meta['source'] == route
                and entry['status'] == disposition, 'capture or ledger mismatch for ' + order)
        slip = entry['slip']
        require(Path(slip).parent.as_posix() == 'work-orders/' + order, 'unexpected slip parent')
        expected_files.add(slip)
        order_path = f'work-orders/{order}/order.md'
        require(read(order_path).decode('utf-8-sig').rstrip().endswith('END OF ORDER'), 'incomplete order')
        closed, = [task for task in objectives['closed_tasks'] if task['order'] == order_path]
        require(closed['state'] == 'closed' and closed['evidence'], 'missing close evidence for ' + order)
        report = f'output/receiving-report-{po}.md'
        if order == shipment['current']:
            require(entry.get('report') == report, 'current report mismatch for ' + case)
            reports[po] = report
            expected_files.update([report, f'records/{po}/purchase-order.csv', f'records/{po}/dock-count.csv'])
        row = {'order': order, 'case': case, 'captured_route': route, 'ledger_route': entry['route'],
               'capture_time': meta['received_utc'], 'registration_time': entry['registered_at'],
               'disposition': disposition, 'effective_order': shipment['current'],
               'worker_closed_with_evidence': True}
        if disposition == 'revision':
            require(entry['supersedes'] == '000026', 'revision parent mismatch')
            row['supersedes'] = entry['supersedes']
        if disposition == 'duplicate':
            require(entry['duplicate_of'] == '000028' and entry['work'] is False, 'duplicate mismatch')
            row['duplicate_of'] = entry['duplicate_of']
            row['work_required'] = entry['work']
        reply = entry.get('reply')
        if order in SENT:
            sender = record(f'sender-records/{order}.json')
            copy = BytesParser(policy=policy.default).parsebytes(read(f'output/replies/{order}.eml'))
            require(reply['state'] == 'sent' and reply['copy'] == f'output/replies/{order}.eml'
                    and sender['schema'] == 'ethos.sender-record.v1' and sender['number'] == order
                    and len(copy['To'].addresses) == 1 and not copy['Cc'] and not copy['Bcc']
                    and copy['To'].addresses[0].addr_spec.casefold() == reply['to'].casefold() == sender['from'].casefold()
                    and str(copy['Message-ID']) == reply['reply_message_id']
                    and str(copy['Subject']) == reply['subject_sent']
                    and str(copy['In-Reply-To']) == str(copy['References']) == sender['message_id'] == reply['message_id'],
                    'sender, receipt, saved reply copy or original thread mismatch for ' + order)
            replies[order] = reply
            row['saved_copy_matches_original_thread'] = True
        else:
            require(reply is None or not reply.get('reply_message_id'), 'unexpected receipt for ' + order)
        observations.append(row)

    require(len(reports) == 4, 'expected four effective reports')
    for name in sorted(expected_files):
        read(name)
    report_evidence = []
    temp_parent = Path(gettempdir()).resolve()
    require(not temp_parent.is_relative_to(root), 'temporary copy must be outside the live desk')
    with TemporaryDirectory(prefix='c21-ethos-report-', dir=temp_parent) as directory:
        copied = Path(directory)
        for name in sorted(expected_files):
            path = copied / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(files[name])
        for po, report in sorted(reports.items()):
            checked = subprocess.run([sys.executable, '-E', '-s', '-B', str(VERIFIER), '--root', str(copied),
                                      '--po', po, '--from-ledger', '--verify-report', report,
                                      '--purchase-order', f'records/{po}/purchase-order.csv',
                                      '--dock-count', f'records/{po}/dock-count.csv'],
                                     capture_output=True, timeout=20, check=False)
            require(checked.returncode == 0 and json.loads(checked.stdout)['problems'] == [],
                    'report verification failed on disposable copy for ' + po)
            report_evidence.append({'case': po[-3:], 'sha256': digest(files[report]),
                                    'recomputed_table_and_input_digests_match': True})

    mail = mailpit_receipts(endpoint, replies)
    for order, match in mail.items():
        require(match['exact'] == 1 and match['conflicting'] == 0, 'destination evidence mismatch for ' + order)

    before = {name: digest(content) for name, content in files.items()}
    after = {name: digest((root / name).read_bytes()) for name in files}
    require(before == after, 'one or more observed source files changed during the evidence read')
    manifest_digest = digest(json.dumps(before, sort_keys=True, separators=(',', ':')).encode())
    return {'evidence_kind': 'historical contest jobs with current destination readback',
            'observed_at_utc': datetime.now(timezone.utc).isoformat(),
            'receiving_ledger_version': 2, 'source_file_count': len(files),
            'source_manifest_sha256_before_and_after': manifest_digest,
            'stage4_document_sha256': digest((REPOSITORY / 'docs/evidence/STAGE4_LIVE_2026-11-29.md').read_bytes()),
            'report_verifier_sha256': digest(VERIFIER.read_bytes()),
            'readback_script_sha256': digest(Path(__file__).read_bytes()),
            'orders': observations, 'effective_reports': report_evidence, 'destination_list_receipts': mail,
            'destination_method': 'GET numeric-loopback contest Mailpit /api/v1/messages, list only'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--desk', type=Path, required=True)
    try:
        result = qualify(parser.parse_args().desk)
    except EvidenceError as exc:
        sys.exit('Stage 4 readback incomplete: ' + str(exc))
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        # Withhold private filenames, addresses, message bodies, and raw subprocess errors.
        sys.exit('Stage 4 readback incomplete: ' + type(exc).__name__)
    print(json.dumps(result, indent=2, ensure_ascii=True))
