"""tools/desk_view.py and tools/make_viewer_bundle.py on scratch desks: no model, no live desk.

Runs in the operator suite. The reader-acceptance tests run the viewer's own observation-feed.mjs
under node when node is installed, and are skipped otherwise.
"""
import hashlib
import http.client
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'tools'))
import desk_view  # noqa: E402
import make_viewer_bundle  # noqa: E402

NODE = shutil.which('node')
MARK = 'ZQX'  # every hostile fixture string carries this
CANARY = 'AGW-CANARY-0042'


def put(path: Path, text: str = '') -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def order_text(number, work='Yes', complete=True):
    tail = 'END OF ORDER\n' if complete else 'still writing\n'
    return f'# Work order {number}\n\nWork requested: {work}.\nPO-HOSTILE-{MARK} {CANARY} buyer-{MARK}@evil.test\n{tail}'


def junction(link: Path, target: Path) -> bool:
    """A directory junction (no admin needed on Windows) or, elsewhere, a symlink. False if unsupported."""
    link.parent.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    if os.name == 'nt':
        done = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(target)], capture_output=True)
        return done.returncode == 0 and link.exists()
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        return False


class Server:
    """A small loopback server whose handler is a function of (handler) -> None."""

    def __init__(self, respond):
        self.hits = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                outer.hits.append(self.path)
                respond(self)

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def init_desk(desk: Path) -> None:
    desk.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, '-B', str(REPO / 'runtime' / 'ethos' / 'objectives.py'), '--root', str(desk),
                    'init', '--objective', 'Receive and answer supplier mail', '--mode', 'rolling'],
                   check=True, capture_output=True)


def edit_objectives(desk: Path, change) -> None:
    path = desk / 'current-objectives.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    change(data)
    path.write_text(json.dumps(data), encoding='utf-8')


class FakeMailpit:
    """Loopback stand-in for Mailpit's message list, full of content that must never be published."""

    def __init__(self, message_ids):
        messages = [{'ID': f'id-{MARK}-{n}', 'MessageID': mid, 'Read': False, 'Subject': f'Subject {MARK} {CANARY}',
                     'From': {'Name': f'Sender {MARK}', 'Address': f'from-{MARK}@evil.test'},
                     'To': [{'Name': '', 'Address': f'to-{MARK}@evil.test'}], 'Snippet': f'body {MARK}'}
                    for n, mid in enumerate(message_ids)]
        body = json.dumps({'total': len(messages), 'unread': len(messages), 'count': len(messages),
                           'messages_count': len(messages), 'start': 0, 'tags': [], 'messages': messages}).encode()
        self.paths = []

        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                outer.paths.append((self.command, self.path))
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class DeskViewBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=os.environ.get('TMPDIR')))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.desk = self.tmp / 'desk'
        self.outside = self.tmp / 'elsewhere'

    def hostile_desk(self, verified: bool = True, state: str = 'sent'):
        """A desk whose every content-bearing file is hostile: none of it may reach the output."""
        d = self.desk
        init_desk(d)
        for n in ('000001', '000002', '000003', '000004'):
            put(d / 'originals' / n / 'source.json', json.dumps({
                'number': n, 'source': f'mailpit-{MARK}', 'source_id': f'src-{MARK}',
                'received_utc': '2026-11-29T01:00:00Z', 'subject': f'Subject {MARK} {CANARY}'}))
            put(d / 'originals' / n / 'message.eml', f'From: a-{MARK}@evil.test\n\nbody {MARK} {CANARY}\n')
            put(d / 'sender-records' / f'{n}.json', json.dumps({'sender_kind': 'unknown',
                                                                'email': f'sender-{MARK}@evil.test'}))
        put(d / 'no-work' / '000005' / 'source.json', json.dumps({'subject': f'spam {MARK}'}))
        put(d / 'inbox' / '000006' / 'message.eml', f'Subject: {MARK}\n')
        put(d / 'work-orders' / '000001' / 'order.md', order_text('000001'))
        put(d / 'work-orders' / '000002' / 'order.md', order_text('000002'))
        put(d / 'work-orders' / '000003' / 'order.md', order_text('000003'))
        put(d / 'work-orders' / '000004' / 'order.md', order_text('000004', complete=False))
        put(d / 'review-pile' / f'000002-price-increase-{MARK}.md', f'note {MARK} {CANARY}')
        put(d / 'review-pile' / f'000002-short-{MARK}.md', f'note {MARK}')
        put(d / 'review-pile' / f'monitor-parked-intake-{MARK}-1.md', f'note {MARK}')
        put(d / 'output' / 'replies' / '000001.eml', f'To: x-{MARK}@evil.test\n\nreply {MARK}\n')
        key = json.dumps([f'PO-{MARK}-1', f'SH-{MARK}-1'])
        sent = {'state': state, 'reply_message_id': f'<reply-1-{MARK}@desk.test>'}
        if verified:   # ECH-6: a current unique destination record, as reply.py check writes it
            copy = d / 'output' / 'replies' / '000001-destination.eml'
            put(copy, f'To: x-{MARK}@evil.test\n\nreply {MARK}\n')
            sent['destination'] = {'unique': True, 'count': 1, 'copy': 'output/replies/000001-destination.eml',
                                   'sha256': hashlib.sha256(copy.read_bytes()).hexdigest()}
        put(d / 'output' / 'receiving-ledger.json', json.dumps({'version': 1, 'orders': {'000001': key, '000002': key},
            'shipments': {key: {'current': f'cur-{MARK}', 'po': f'PO-{MARK}-1', 'shipment': f'SH-{MARK}-1',
                                'submissions': [
                                    {'order': '000001', 'report': f'output/report-{MARK}.md',
                                     'reply': sent},
                                    {'order': '000002', 'reply': {'state': 'pending'}}]}}}))
        put(d / '.monitor' / 'monitor.json', json.dumps({
            'state': 'running', 'guarded': True, 'pid': 1, 'watched': ['worker', 'intake'], 'at': time.time(),
            'records': {'worker': {'role': 'worker', 'identity': f'worker:{MARK}', 'execution': f'exec-{MARK}',
                                   'action': 'wait', 'reason': f'reason {MARK} {CANARY}',
                                   'attention': [{'note': f'{MARK}'}]},
                        'intake': {'role': 'intake', 'execution': 'idle', 'action': 'wait',
                                   'reason': f'r {MARK}'}}}))
        put(d / '.monitor' / 'state.json', json.dumps({'receipts': {
            f'intake:{MARK}': {'parked': {'note': f'{MARK}'}}, 'worker:order:000003': {'attempts': 1}}}))
        put(d / '.monitor' / 'supervisor.json', json.dumps({'state': 'running', 'role': f'{MARK}'}))

        def objectives(data):
            data['run'] = {'enabled': True, 'owner_hold': False, 'set_by': f'role:worker:{MARK}',
                           'reason': f'reason {MARK} {CANARY}'}
            data['closed_tasks'] = [{'id': f'task-{MARK}-1', 'order': 'work-orders/000001/order.md', 'state': 'closed',
                                     'evidence': [f'output/{MARK}.md']}]
            data['current_task'] = {'id': f'task-{MARK}-2', 'order': 'work-orders\\000002\\order.md', 'state': 'open',
                                    'next_step': f'{MARK} {CANARY}'}
        edit_objectives(d, objectives)


class DeskFacts(DeskViewBase):
    def test_intake_indicator_requires_fresh_monitor_and_matching_capture(self):
        d = self.desk
        init_desk(d)
        number = '000005'
        put(d / 'inbox' / number / 'source.json', json.dumps({
            'number': number, 'source': 'mailpit', 'received_utc': '2026-11-29T01:00:00Z',
            'subject': MARK}))
        edit_objectives(d, lambda doc: doc.update(run={'enabled': True, 'owner_hold': False, 'set_by': 'setup'}))

        def activity(phase, execution, *, age=1, heartbeat_age=0, seen_after_heartbeat=False, guarded=True):
            now = time.time()
            put(d / '.monitor' / 'monitor.json', json.dumps({
                'state': 'running', 'guarded': guarded, 'at': now - heartbeat_age,
                'records': {'intake': {'execution': execution,
                    'intake_activity': {'item': number, 'phase': phase,
                                        'at': now + 0.1 if seen_after_heartbeat else now - age}}}}))
            return desk_view.read_desk(d)[1].get('intakeActivity')

        live = activity('reading', 'active')
        self.assertEqual(live['phase'], 'reading')
        self.assertEqual(live['item'], number)
        self.assertNotIn(MARK, json.dumps(live))
        self.assertEqual(activity('waiting', 'idle')['phase'], 'waiting')
        self.assertIsNone(activity('reading', 'idle'))
        self.assertIsNone(activity('reading', 'active', heartbeat_age=24))
        self.assertIsNone(activity('reading', 'active', age=24))
        self.assertIsNone(activity('reading', 'active', seen_after_heartbeat=True))
        self.assertIsNone(activity('reading', 'active', guarded=False))

        put(d / 'review-pile' / f'{number}-inspection.md', MARK)
        self.assertEqual(activity('checked', 'idle')['phase'], 'flagged')
        edit_objectives(d, lambda doc: doc.update(run={'enabled': False, 'owner_hold': False, 'set_by': 'setup'}))
        self.assertIsNone(activity('reading', 'active'))
        edit_objectives(d, lambda doc: doc.update(run={'enabled': False, 'owner_hold': True, 'set_by': 'owner'}))
        self.assertIsNone(activity('checked', 'idle'))

    def test_hostile_desk_maps_to_vocabulary_and_leaks_nothing(self):
        self.hostile_desk()
        mail = FakeMailpit([f'reply-1-{MARK}@desk.test', f'inbound-{MARK}@evil.test'])
        self.addCleanup(mail.close)
        facts, summary = desk_view.read_desk(self.desk, mail.url)
        self.assertEqual(facts['received'], ['000001', '000002', '000003', '000004', '000005', '000006'])
        self.assertEqual(facts['completed'], ['000001'])
        self.assertEqual(facts['activity'], {'phase': 'working', 'item': '000002'})
        self.assertEqual(facts['workerQueue'], {'queueId': 'receiving',
                                                'pending': [{'submission': '000003', 'item': '000003', 'revision': 1}]})
        self.assertEqual(facts['reviews'], ['r-000002-1', 'r-000002-2', 'r-desk-1'])
        self.assertEqual(facts['dispatched'], ['t-000001'])
        self.assertEqual(facts['delivered'], ['t-000001'])
        self.assertNotIn('director', facts)
        self.assertNotIn('continuity', facts)
        self.assertEqual(summary['roles']['worker'], {'execution': 'other', 'lastAction': 'wait'})
        self.assertEqual(summary['roles']['director'], 'unknown')
        self.assertEqual(summary['monitor']['attention'], 1)
        self.assertEqual(summary['monitor']['parked'], 1)
        self.assertEqual(summary['mailpit'], {'checked': True, 'reachable': True, 'total': 2, 'unread': 2,
                                              'repliesFound': 1})
        self.assertEqual(summary['counts']['senderRecords'], 4)
        self.assertEqual(summary['run'], {'state': 'on', 'setBy': 'role'})
        self.assertIn('cannot send them', summary['controls'])
        self.assertTrue(all(method == 'GET' and path.startswith('/api/v1/messages?') for method, path in mail.paths))

        out, summary_out = self.outside / 'obs.json', self.outside / 'summary.json'
        with redirect_stdout(StringIO()):
            code = desk_view.main(['--root', str(self.desk), '--mailpit', mail.url, '--out', str(out),
                                   '--summary-out', str(summary_out)])
        self.assertEqual(code, 0)
        for path in (out, summary_out):
            text = path.read_text(encoding='utf-8')
            for needle in (MARK, '@', 'AGW-CANARY', 'PO-', 'SH-', 'evil', 'price', 'reason', 'task-'):
                self.assertNotIn(needle, text, f'{needle!r} leaked into {path.name}')

    def test_a_reply_without_current_unique_destination_proof_is_not_delivered(self):
        """ECH-6: a legacy "sent" (SMTP acceptance and a Message-ID only), or one whose copy no longer matches,
        is neither dispatched nor delivered, even when Mailpit lists its Message-ID; it counts as uncertain."""
        cases = {'legacy sent': dict(verified=False), 'changed copy': dict(verified=True),
                 'accepted': dict(verified=False, state='accepted'), 'duplicate': dict(verified=False, state='duplicate'),
                 'sent with a non-unique record': dict(verified=False),
                 'contested release': dict(verified=False, state='not-sent')}
        edits = {'sent with a non-unique record': {'destination': {'unique': False, 'count': None}},
                 'contested release': {'settled_from': 'accepted', 'settled_by_owner': 'owner chat',
                                       'release_contested': {'current_proof': 'unknown', 'proven': 0}}}
        for label, shape in cases.items():
            with self.subTest(label):
                if self.desk.exists():
                    shutil.rmtree(self.desk)
                self.hostile_desk(**shape)
                if label in edits:
                    path = self.desk / 'output' / 'receiving-ledger.json'
                    data = json.loads(path.read_text(encoding='utf-8'))
                    (shipment,) = data['shipments'].values()
                    shipment['submissions'][0]['reply'].update(edits[label])
                    path.write_text(json.dumps(data), encoding='utf-8')
                if label == 'changed copy':
                    put(self.desk / 'output' / 'replies' / '000001-destination.eml', 'changed\n')
                mail = FakeMailpit([f'reply-1-{MARK}@desk.test'])
                self.addCleanup(mail.close)
                facts, summary = desk_view.read_desk(self.desk, mail.url)
                self.assertEqual((facts['dispatched'], facts['delivered']), ([], []))
                self.assertEqual((summary['counts']['repliesSent'], summary['counts']['repliesUncertain']), (0, 1))

    def test_owner_stop_and_off_and_waiting(self):
        init_desk(self.desk)
        edit_objectives(self.desk, lambda d: d.update(run={'enabled': False, 'owner_hold': True,
                                                           'set_by': 'owner:signed', 'reason': 'x'}))
        facts, summary = desk_view.read_desk(self.desk)
        self.assertEqual(facts['activity'], {'phase': 'stopped.owner', 'item': None})
        self.assertEqual(summary['run']['state'], 'owner-stop')
        edit_objectives(self.desk, lambda d: d.update(run={'enabled': False, 'owner_hold': False, 'set_by': 'setup'}))
        self.assertEqual(desk_view.read_desk(self.desk)[0]['activity'], {'phase': 'stopped', 'item': None})
        edit_objectives(self.desk, lambda d: d.update(
            run={'enabled': True, 'owner_hold': False, 'set_by': 'monitor:new-work'},
            current_task={'id': 'a', 'order': 'work-orders/000007/order.md', 'state': 'waiting'}))
        self.assertEqual(desk_view.read_desk(self.desk)[0]['activity'], {'phase': 'waiting', 'item': '000007'})
        edit_objectives(self.desk, lambda d: d.update(current_task=None))
        self.assertEqual(desk_view.read_desk(self.desk)[0]['activity'], {'phase': 'idle', 'item': None})

    def test_role_rest_after_completion_is_idle_but_preserves_the_run_switch(self):
        init_desk(self.desk)
        def resting(data):
            data.update(run={'enabled': False, 'owner_hold': False, 'set_by': 'role:worker'},
                        current_task=None, closed_tasks=[{'order':'work-orders/000003/order.md'}])
        edit_objectives(self.desk, resting)
        facts, summary = desk_view.read_desk(self.desk)
        self.assertEqual(facts['activity'], {'phase':'idle', 'item':None})
        self.assertEqual(facts['completed'], [])  # closure alone is not a paper leaving the desk
        self.assertEqual(summary['counts']['completed'], 1)
        self.assertEqual(summary['run'], {'state':'off', 'setBy':'role'})
        edit_objectives(self.desk, lambda data: data.update(current_task={
            'order':'work-orders/000004/order.md', 'state':'open'}))
        self.assertEqual(desk_view.read_desk(self.desk)[0]['activity']['phase'], 'stopped')

    def test_run_timer_summary_is_fixed_vocabulary(self):
        init_desk(self.desk)
        self.assertEqual(desk_view.read_desk(self.desk)[1]['runTimer'], {'state': 'none', 'minutesRemaining': None})
        now = time.time()
        timer = {'minutes': 30, 'started_at': now, 'deadline': now + 1500, 'deadline_utc': '2026-11-29T12:00:00Z'}
        edit_objectives(self.desk, lambda d: d.update(run={
            'enabled': True, 'owner_hold': False, 'set_by': 'owner:visualizer', 'run_id': 'a' * 32,
            'timer': timer, 'reason': f'x {MARK}'}))
        summary = desk_view.read_desk(self.desk)[1]
        self.assertEqual(summary['runTimer'], {'state': 'running', 'minutesRemaining': 25})
        desk_view.assert_clean(summary)
        edit_objectives(self.desk, lambda d: d['run']['timer'].update(deadline=now - 5))
        self.assertEqual(desk_view.read_desk(self.desk)[1]['runTimer'], {'state': 'draining', 'minutesRemaining': 0})
        edit_objectives(self.desk, lambda d: d['run'].update(enabled=False, set_by='timer:' + 'a' * 32))
        facts, summary = desk_view.read_desk(self.desk)
        self.assertEqual(summary['runTimer'], {'state': 'expired', 'minutesRemaining': None})
        self.assertEqual(summary['run'], {'state': 'off', 'setBy': 'timer'})
        self.assertEqual(facts['activity'], {'phase': 'stopped', 'item': None})
        self.assertNotIn(MARK, json.dumps(summary))
        edit_objectives(self.desk, lambda d: d.update(run={'enabled': False, 'owner_hold': True, 'set_by': 'owner:x',
                                                           'run_id': 'a' * 32, 'timer': timer}))
        self.assertEqual(desk_view.read_desk(self.desk)[1]['runTimer']['state'], 'none', 'a STOP has no timer')

    def test_missing_files_are_unknown_not_invented(self):
        self.desk.mkdir()
        facts, summary = desk_view.read_desk(self.desk, 'http://127.0.0.1:9')  # nothing listens on 9
        self.assertEqual(facts, {})
        self.assertEqual(summary['run'], {'state': 'unknown', 'setBy': 'unknown'})
        self.assertEqual(summary['currentTask'], 'unknown')
        self.assertEqual(summary['roles'], {'director': 'unknown', 'continuity': 'unknown',
                                            'worker': 'unknown', 'intake': 'unknown'})
        self.assertEqual(summary['monitor']['state'], 'unknown')
        self.assertIsNone(summary['monitor']['parked'])
        self.assertEqual(summary['mailpit']['reachable'], False)
        self.assertIsNone(summary['counts']['senderRecords'])
        # Corrupt objectives: no completed, activity or queue; folders still count.
        put(self.desk / 'current-objectives.json', '{not json')
        put(self.desk / 'originals' / '000001' / 'source.json', '{}')
        put(self.desk / 'work-orders' / '000001' / 'order.md', order_text('000001'))
        facts, _ = desk_view.read_desk(self.desk)
        self.assertEqual(facts, {'received': ['000001']})
        publication = desk_view.Publisher().publish(facts)
        self.assertEqual(publication['packets'][0]['facts'], {'received': ['000001']})

    def test_capture_allowlist_preserves_original_timestamp_and_drops_untrusted_fields(self):
        init_desk(self.desk)
        stamp = '2026-11-29T12:00:00.123456+00:00'
        put(self.desk / 'inbox' / '000001' / 'source.json', json.dumps({
            'number': '000001', 'source': 'mailpit', 'received_utc': stamp,
            'source_id': MARK, 'attachments': [{'file': MARK}], 'subject': MARK, 'sender': MARK + '@evil.test'}))
        put(self.desk / 'originals' / '000002' / 'source.json', json.dumps({
            'number': '000002', 'source': 'desk-drop', 'received_utc': '2026-11-29T12:00:01Z'}))
        for number, source, received in [('000003', 'guessed', stamp), ('000004', 'mailpit', '2026-02-30T12:00:00Z'),
                                         ('000005', 'mailpit', '2026-11-29T12:00:00-05:00')]:
            put(self.desk / 'inbox' / number / 'source.json', json.dumps(
                {'number': number, 'source': source, 'received_utc': received}))
        put(self.desk / 'inbox' / '000006' / 'source.json', 'broken')
        captures = {}
        facts, _ = desk_view.read_desk(self.desk, captures=captures)
        self.assertEqual(captures, {'000001': {'source': 'mailpit', 'receivedAt': stamp},
                                   '000002': {'source': 'desk-drop', 'receivedAt': '2026-11-29T12:00:01Z'}})
        publisher = desk_view.Publisher()
        publisher.publish({'received': []})
        result = publisher.publish(facts, captures=captures)
        events = [p for p in result['packets'] if p['kind'] == 'event']
        self.assertEqual([p['item'] for p in events], facts['received'])
        self.assertEqual(events[0]['capture']['receivedAt'], stamp)
        self.assertNotIn('capture', events[-1])
        self.assertNotIn(MARK, json.dumps(result))
        desk_view.assert_clean(result)

    def test_retained_receipts_survive_heartbeats_and_resume_with_a_bounded_tail(self):
        publisher = desk_view.Publisher()
        publisher.publish({'received': []})
        result = publisher.publish({'received': ['000001', '000002']}, captures={
            '000001': {'source': 'mailpit', 'receivedAt': '2026-11-29T12:00:00Z'}})
        self.assertEqual([p['kind'] for p in result['packets']], ['snapshot', 'event', 'event', 'snapshot'])
        heartbeat = publisher.publish({'received': ['000001', '000002']})
        self.assertEqual(result['packets'], heartbeat['packets'])
        resumed = desk_view.Publisher.resume(heartbeat, desk_view.DEFAULT_RUN)
        self.assertEqual(resumed.publish({'received': ['000001', '000002']})['packets'], result['packets'])
        for i in range(3, 180):
            result = publisher.publish({'received': [f'{n:06d}' for n in range(1, i + 1)]})
        self.assertLessEqual(len(result['packets']), desk_view.MAX_PUBLICATION_PACKETS)
        self.assertEqual(result['packets'][0]['kind'], 'snapshot')
        self.assertEqual(result['packets'][-1]['kind'], 'snapshot')
        self.assertEqual(len(result['packets'][-1]['facts']['received']), 179)
        reset = publisher.publish({'received': []})
        self.assertTrue(publisher.restarted)
        self.assertEqual([p['kind'] for p in reset['packets']], ['snapshot'])

    def test_publisher_sequence_and_regression(self):
        publisher = desk_view.Publisher('desk-view')
        first = publisher.publish({'received': ['000001']}, now_ms=1_000_000)
        again = publisher.publish({'received': ['000001']}, now_ms=1_000_000)
        self.assertEqual(first['packets'][0]['seq'], 1)
        self.assertEqual(again['packets'][0]['seq'], 1)
        self.assertGreater(again['generatedAt'], first['generatedAt'])  # never a repeated stamp with new text
        grown = publisher.publish({'received': ['000001', '000002']})
        self.assertEqual(grown['packets'][-1]['seq'], 3)
        self.assertEqual(grown['scope']['run'], 'desk-view')
        shrunk = publisher.publish({'received': ['000002']})
        self.assertTrue(publisher.restarted)
        self.assertRegex(shrunk['scope']['run'], r'^desk-view-r[0-9]+$')
        self.assertEqual(shrunk['packets'][0]['seq'], 1)
        queue = lambda *items: {'workerQueue': {'queueId': 'receiving', 'pending': [
            {'submission': n, 'item': n, 'revision': 1} for n in items]}}
        again = desk_view.Publisher('desk-view')
        again.publish(queue('000001'))
        again.publish(queue())
        self.assertFalse(again.restarted)
        again.publish(queue('000001'))  # the reader refuses a re-entered submission: new run instead
        self.assertTrue(again.restarted)
        with self.assertRaises(ValueError):
            desk_view.assert_clean({'x': 'someone@example.test'})
        with self.assertRaises(ValueError):
            desk_view.assert_clean({'x': 'two words'})

    def test_out_resumes_its_own_run_and_sequence(self):
        init_desk(self.desk)
        put(self.desk / 'originals' / '000001' / 'source.json', '{}')
        out = self.outside / 'obs.json'
        with redirect_stdout(StringIO()):
            desk_view.main(['--root', str(self.desk), '--out', str(out)])
            first = json.loads(out.read_text(encoding='utf-8'))
            desk_view.main(['--root', str(self.desk), '--out', str(out)])
            same = json.loads(out.read_text(encoding='utf-8'))
            put(self.desk / 'originals' / '000002' / 'source.json', '{}')
            desk_view.main(['--root', str(self.desk), '--out', str(out)])
            grown = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual([p['packets'][-1]['seq'] for p in (first, same, grown)], [1, 1, 3])
        self.assertGreater(same['generatedAt'], first['generatedAt'])
        self.assertEqual(grown['scope'], desk_view.scope_for('desk-view'))
        # After a restart run, --out keeps that run instead of flipping back to plain --run.
        restarted = dict(grown, scope=desk_view.scope_for('desk-view-r1234'))
        out.write_text(json.dumps(restarted), encoding='utf-8')
        with redirect_stdout(StringIO()):
            desk_view.main(['--root', str(self.desk), '--out', str(out)])
        kept = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual((kept['scope']['run'], kept['packets'][-1]['seq']), ('desk-view-r1234', 3))
        publisher = desk_view.Publisher('desk-view-r1234', 1, {'received': ['000001']})
        publisher.publish({'received': []})
        first = publisher.run
        publisher.publish({'received': ['000002']})
        publisher.publish({'received': []})
        self.assertNotEqual(publisher.run, first)  # unique even within one second
        self.assertRegex(publisher.run, r'^desk-view-r[0-9]+$')


class Robustness(DeskViewBase):
    """One malformed, redirected or slow source leaves only its own facts out."""

    def test_wrong_typed_json_never_raises(self):
        self.hostile_desk()
        d = self.desk
        put(d / 'output' / 'receiving-ledger.json', json.dumps({
            'orders': {'000001': ['not', 'a', 'key'], '000002': 'K', '000003': 7, '4111111111111111': 'K'},
            'shipments': {'K': 'a string, not a shipment', 'L': {'submissions': 'nope'}}}))
        put(d / '.monitor' / 'monitor.json', '{"state": "running", "at": Infinity, "records": ["x"]}')
        put(d / '.monitor' / 'state.json', '{"receipts": ["parked"]}')
        put(d / '.monitor' / 'supervisor.json', '[1, 2]')
        edit_objectives(d, lambda o: o.update(closed_tasks={'a': 1}, parked_tasks='x', run=['on'],
                                              current_task={'order': ['000002'], 'state': {'x': 1}}))
        facts, summary = desk_view.read_desk(d)
        desk_view.assert_clean(desk_view.Publisher().publish(facts))
        desk_view.assert_clean(summary)
        self.assertEqual(facts['dispatched'], [])
        self.assertEqual(facts['completed'], [])
        self.assertNotIn('activity', facts)
        self.assertIsNone(summary['monitor']['ageSeconds'])
        self.assertEqual(summary['unreadable'], [])
        self.assertEqual(summary['counts']['ledgerUnmatched'], 1)

    def test_a_failing_step_drops_only_its_facts(self):
        self.hostile_desk()
        original = desk_view._ledger
        self.addCleanup(setattr, desk_view, '_ledger', original)

        def broken(*args):
            args[1]['dispatched'] = ['t-000001']
            raise OverflowError('boom')
        desk_view._ledger = broken
        facts, summary = desk_view.read_desk(self.desk)
        self.assertNotIn('dispatched', facts)
        self.assertIn('received', facts)
        self.assertIn('reviews', facts)
        self.assertEqual(summary['unreadable'], ['ledger'])
        out = self.outside / 'obs.json'
        with redirect_stdout(StringIO()):
            self.assertEqual(desk_view.main(['--root', str(self.desk), '--out', str(out)]), 0)

    def test_over_long_numbers_are_never_ids(self):
        init_desk(self.desk)
        d = self.desk
        put(d / 'originals' / '000001' / 'source.json', '{}')
        put(d / 'originals' / ('9' * 200) / 'source.json', '{}')
        put(d / 'originals' / '4111111111111111' / 'source.json', '{}')
        put(d / 'review-pile' / '4111111111111111-card.md', 'x')
        put(d / 'review-pile' / '000777-not-an-item.md', 'x')
        put(d / 'review-pile' / '000001-real.md', 'x')
        edit_objectives(d, lambda o: o.update(closed_tasks=[{'order': 'work-orders/4111111111111111/order.md'},
                                                            {'order': '9' * 130}]))
        facts, _ = desk_view.read_desk(d)
        text = json.dumps(facts)
        self.assertNotIn('4111111111111111', text)
        self.assertNotIn('9' * 10, text)
        self.assertNotIn('000777', text)
        self.assertEqual(facts['received'], ['000001'])
        self.assertEqual(facts['reviews'], ['r-000001-1', 'r-desk-1', 'r-desk-2'])

    def test_junctions_and_symlinks_out_of_the_desk_are_not_followed(self):
        init_desk(self.desk)
        d, evil = self.desk, self.tmp / 'evil'
        put(d / 'originals' / '000001' / 'source.json', '{}')
        put(evil / 'items' / '000666' / 'source.json', '{}')
        put(evil / 'pile' / '000001-leak.md', 'x')
        put(evil / 'mon' / 'monitor.json', json.dumps({'state': 'running', 'records': {}, 'at': time.time()}))
        put(evil / 'out' / 'receiving-ledger.json', json.dumps({'orders': {}, 'shipments': {}}))
        put(evil / 'order' / 'order.md', order_text('000002'))
        made = [junction(d / 'no-work', evil / 'items'), junction(d / 'originals' / '000666', evil / 'items'),
                junction(d / 'review-pile', evil / 'pile'), junction(d / '.monitor', evil / 'mon'),
                junction(d / 'output', evil / 'out'), junction(d / 'work-orders' / '000002', evil / 'order')]
        if not all(made):
            self.skipTest('directory junctions or symlinks cannot be created here')
        facts, summary = desk_view.read_desk(d)
        self.assertEqual(facts['received'], ['000001'])
        self.assertNotIn('reviews', facts)
        self.assertNotIn('dispatched', facts)
        self.assertEqual(summary['monitor']['state'], 'unknown')
        self.assertEqual(summary['counts']['ordersWritten'], 0)
        self.assertEqual(facts['workerQueue']['pending'], [])
        self.assertIsNone(summary['counts']['noWork'])
        try:
            os.symlink(evil / 'mon' / 'monitor.json', d / 'current-objectives.json.link')
        except OSError:
            return
        self.assertIsNone(desk_view._json(d, 'current-objectives.json.link'))

    def test_mailpit_redirect_proxy_and_slowness_are_refused(self):
        good = FakeMailpit(['x@desk.test'])
        self.addCleanup(good.close)

        def redirect(handler):
            handler.send_response(302)
            handler.send_header('Location', good.url + '/api/v1/messages')
            handler.send_header('Content-Length', '0')
            handler.end_headers()
        bouncer = Server(redirect)
        self.addCleanup(bouncer.close)
        self.assertIsNone(desk_view.mailpit_ids(bouncer.url))
        self.assertTrue(bouncer.hits)
        self.assertEqual(good.paths, [])

        def proxy(handler):
            handler.send_response(500)
            handler.send_header('Content-Length', '0')
            handler.end_headers()
        fake_proxy = Server(proxy)
        self.addCleanup(fake_proxy.close)
        saved = {k: os.environ.get(k) for k in ('HTTP_PROXY', 'http_proxy', 'NO_PROXY', 'no_proxy')}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in saved.items()])
        for key in ('HTTP_PROXY', 'http_proxy'):
            os.environ[key] = fake_proxy.url
        for key in ('NO_PROXY', 'no_proxy'):
            os.environ.pop(key, None)
        found = desk_view.mailpit_ids(good.url)
        self.assertEqual(found['ids'], {'x@desk.test'})
        self.assertEqual(fake_proxy.hits, [])

        def slow(handler):
            time.sleep(3)
            handler.send_response(200)
            handler.end_headers()
        sloth = Server(slow)
        self.addCleanup(sloth.close)
        began = time.monotonic()
        self.assertIsNone(desk_view.mailpit_ids(sloth.url))
        self.assertLess(time.monotonic() - began, desk_view.MAILPIT_BUDGET_S + 1.0)


class Refusals(DeskViewBase):
    def run_main(self, *args):
        err = StringIO()
        with redirect_stderr(err), redirect_stdout(StringIO()):
            code = desk_view.main(['--root', str(self.desk), *args])
        return code, err.getvalue()

    def test_out_inside_desk_is_refused_and_nothing_written(self):
        init_desk(self.desk)
        before = sorted(p.relative_to(self.desk) for p in self.desk.rglob('*'))
        for target in (self.desk / 'view.json', self.desk / 'output' / 'view.json', self.desk):
            for flag in ('--out', '--summary-out'):
                code, err = self.run_main(flag, str(target))
                self.assertEqual(code, 2)
                self.assertIn('inside the desk', err)
        self.assertEqual(sorted(p.relative_to(self.desk) for p in self.desk.rglob('*')), before)

    def test_non_loopback_serve_and_mailpit_are_refused(self):
        init_desk(self.desk)
        for host in ('0.0.0.0', '192.168.1.20', '::', 'localhost', '127.0.0.2', 'example.test'):
            code, err = self.run_main('--serve', '--host', host)
            self.assertEqual(code, 2, host)
            with self.assertRaises(ValueError):
                desk_view.check_bind(host)
        for url in ('http://192.168.1.20:8025', 'https://127.0.0.1:8025', 'http://mail.example.test',
                    'http://127.0.0.1:8025/api/v1/send'):
            code, _ = self.run_main('--mailpit', url)
            self.assertEqual(code, 2, url)

    def test_viewer_that_holds_the_desk_is_refused(self):
        viewer = self.tmp / 'viewer'
        put(viewer / 'prototype' / 'index.html', '<html></html>')
        desk = viewer / 'desk'
        init_desk(desk)
        with self.assertRaises(ValueError):
            desk_view.make_server(desk, viewer, '127.0.0.1', 0, None)
        with self.assertRaises(ValueError):
            desk_view.make_server(desk, desk, '127.0.0.1', 0, None)


class Serve(DeskViewBase):
    def setUp(self):
        super().setUp()
        self.hostile_desk()
        self.viewer = self.tmp / 'viewer'
        put(self.viewer / 'prototype' / 'index.html', '<html>viewer</html>')
        put(self.viewer / 'prototype' / 'app.mjs', 'export {}')
        put(self.viewer / 'prototype' / 'observation-source.json', '{"enabled": false}')
        put(self.viewer / '.secret', 'hidden')
        put(self.viewer / 'BUILD_PROMPTS.md', 'notes')
        put(self.viewer / 'prototype' / 'README.md', 'notes')
        put(self.viewer / 'prototype' / 'evidence' / 'shot.png', 'png')
        put(self.viewer / 'prototype' / 'a.test.mjs', 'test')
        put(self.viewer / 'references' / 'ref.png', 'png')
        put(self.viewer / 'assets' / 'ok.png', 'png')
        put(self.viewer / 'assets' / 'build.py', 'code')
        put(self.tmp / 'outside.txt', 'outside')
        self.server, self.view = desk_view.make_server(self.desk, self.viewer, '127.0.0.1', 0, None)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]

    def get(self, path, method='GET', host=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        conn.request(method, path, headers={'Host': host or f'127.0.0.1:{self.port}'})
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response.status, response.getheader('Content-Type'), body

    def test_serves_viewer_feed_and_overlay(self):
        status, ctype, body = self.get('/observations.json')
        self.assertEqual((status, ctype), (200, 'application/json'))
        publication = json.loads(body)
        self.assertEqual(publication['profile'], desk_view.PROFILE)
        self.assertNotIn(MARK, body.decode())
        status, _, body = self.get('/prototype/observation-source.json')
        setup = json.loads(body)
        self.assertEqual(setup, desk_view.source_settings(publication['scope']['run']))
        self.assertTrue(setup['enabled'])
        status, _, body = self.get('/desk-summary.json')
        self.assertNotIn(MARK, body.decode())
        self.assertEqual(self.get('/prototype/')[2], b'<html>viewer</html>')
        self.assertEqual(self.get('/prototype/app.mjs')[1], 'text/javascript; charset=utf-8')
        self.assertEqual(self.get('/')[0], 302)
        self.assertEqual(self.get('/favicon.ico')[1:], ('image/x-icon', (REPO / 'tools' / 'desk.ico').read_bytes()))
        _, _, cached = self.get('/observations.json')
        self.assertEqual(json.loads(cached)['generatedAt'], publication['generatedAt'])  # cached within 1 s
        time.sleep(desk_view.CACHE_S + 0.1)
        _, _, fresh = self.get('/observations.json')
        self.assertGreater(json.loads(fresh)['generatedAt'], publication['generatedAt'])
        self.assertEqual(json.loads(fresh)['packets'][0]['seq'], publication['packets'][0]['seq'])

    def test_read_only_and_contained(self):
        for path in ('/../outside.txt', '/%2e%2e/outside.txt', '/.secret', '/prototype/../../outside.txt',
                     '/C:/Windows/win.ini', '/prototype/missing.js', '/BUILD_PROMPTS.md', '/prototype/README.md',
                     '/prototype/evidence/shot.png', '/prototype/a.test.mjs', '/references/ref.png',
                     '/assets/build.py'):
            self.assertEqual(self.get(path)[0], 404, path)
        self.assertEqual(self.get('/assets/ok.png')[0], 200)
        for method in ('POST', 'PUT', 'DELETE'):
            self.assertEqual(self.get('/observations.json', method=method)[0], 405)
        self.assertEqual(self.get('/observations.json', host='evil.test')[0], 421)
        self.assertEqual(self.get('/observations.json', host=f'localhost:{self.port}')[0], 421)
        self.assertEqual(self.get('/sandbox/state')[0], 404)  # no --control: no controls
        self.assertEqual(self.get('/sandbox/run', method='POST')[0], 405)


def proof_desk(d: Path, outside: Path) -> None:
    """Real desk shapes (ECH-10 contest desk): an answered email order, a desk-drop order, a no-work item,
    an order still waiting for its Worker wake, and owner-only files that must never be served."""
    init_desk(d)
    stamps = {'000001': '2026-11-30T02:15:29.903000+00:00', '000002': '2026-11-30T06:03:58.982644+00:00',
              '000003': '2026-11-30T07:27:08.255000+00:00', '000004': '2026-11-30T08:57:47.960000+00:00'}
    for n, folder, source in (('000001', 'originals', 'mailpit'), ('000002', 'originals', 'desk-drop'),
                              ('000003', 'no-work', 'mailpit'), ('000004', 'originals', 'mailpit')):
        put(d / folder / n / 'source.json', json.dumps({'number': n, 'source': source, 'received_utc': stamps[n],
                                                         'sender_kind': f'{MARK}'}))
        if source == 'mailpit':
            put(d / folder / n / 'message.eml', f'From: buyer-{MARK}@supplier.test\n\nslip attached {MARK}\n')
    put(d / 'originals' / '000002' / 'ticket.md', f'# Desk drop {MARK}\n')
    for n in ('000001', '000002', '000004'):
        put(d / 'originals' / n / 'attachments' / '001.csv', f'sku,qty\nNUT-{MARK},100\n')
        put(d / 'work-orders' / n / 'order.md', order_text(n))
    put(d / 'work-orders' / '000001' / 'packing-slip-SH-G1-01.csv', 'sku,qty\n')
    put(d / 'work-orders' / '000002' / 'packing-slip.csv', 'sku,qty\n')
    put(d / 'work-orders' / '000004' / 'packing-slip-SH-G1-04.csv', 'sku,qty\n')
    put(d / 'output' / 'receiving-report-PO-G1-01.md', f'# Receiving report PO-G1-01 {MARK}\n')
    put(d / 'output' / 'receiving-report-PO-G1-02.md', '# Receiving report PO-G1-02\n')
    put(d / 'output' / 'replies' / '000001.eml', f'To: buyer-{MARK}@supplier.test\n\nReceived in full.\n')
    copy = d / 'output' / 'replies' / '000001-destination.eml'
    put(copy, 'To: buyer@supplier.test\n\nReceived in full.\n')
    reply = {'state': 'sent', 'reply_message_id': '<r1@desk.test>', 'copy': 'output/replies/000001.eml',
             'destination': {'unique': True, 'copy': 'output/replies/000001-destination.eml',
                             'sha256': hashlib.sha256(copy.read_bytes()).hexdigest()},
             'proven_delivery': {'at': '2026-11-30T02:20:18+00:00', 'evidence': 'unique', 'matched': 1, 'proven': 1}}
    key1, key2 = json.dumps(['PO-G1-01', 'SH-G1-01']), json.dumps(['PO-G1-02', 'SH-G1-02'])
    put(d / 'output' / 'receiving-ledger.json', json.dumps({'version': 1, 'orders': {'000001': key1, '000002': key2},
        'shipments': {
            key1: {'po': 'PO-G1-01', 'submissions': [{'order': '000001', 'route': 'email',
                   'registered_at': '2026-11-30T02:19:00.000000+00:00', 'report': 'output/receiving-report-PO-G1-01.md',
                   'slip': 'work-orders/000001/packing-slip-SH-G1-01.csv', 'reply': reply}]},
            key2: {'po': 'PO-G1-02', 'submissions': [{'order': '000002', 'route': 'desk-drop',
                   'registered_at': '2026-11-30T06:06:36.416583+00:00', 'report': 'output/receiving-report-PO-G1-02.md',
                   'report_registered_at': '2026-11-30T06:08:20.123000+00:00',
                   'slip': 'work-orders/000002/packing-slip.csv', 'reply': {}}]}}}))
    receipts = {'intake:000001': {'at': 1796004960.6545599, 'started': True, 'settled': True,
                                  'settled_at': 1796005006.8061411, 'session_id': f'local-{MARK}'},
                'worker:order:000001': {'at': 1796005006.7887933, 'started': True, 'settled': True,
                                        'settled_at': 1796005103.7077007, 'attempts': 1, 'input_id': f'{MARK}'},
                'intake:000004': {'at': 1796028000.0, 'started': True, 'settled': True, 'settled_at': 1796028030.0}}
    put(d / '.monitor' / 'state.json', json.dumps({'receipts': receipts}))
    edit_objectives(d, lambda data: data.update(closed_tasks=[
        {'id': 'order-000001', 'order': 'work-orders/000001/order.md', 'state': 'closed'},
        {'id': 'order-000002', 'order': 'work-orders/000002/order.md', 'state': 'closed'}]))
    for name in ('owner/signing-key.txt', 'mail.json', 'sender-records/000001.json', 'role-bindings.json',
                 'roles/worker/AGENTS.md', 'AGENTS.md', 'operator/notes.md'):
        put(d / name, f'secret {MARK} {CANARY}')
    put(outside / 'order.md', f'outside {CANARY}')


class WorkList(DeskViewBase):
    def test_current_wait_and_owner_stop_are_not_labeled_working(self):
        proof_desk(self.desk,self.outside)
        edit_objectives(self.desk,lambda d: d.update(run={'enabled':True},current_task={
            'order':'work-orders/000004/order.md','state':'waiting'}))
        read = lambda: desk_view.read_work_list(self.desk,item_numbers={'000004'})[0][0]['state']
        self.assertEqual(read(),'waiting')
        edit_objectives(self.desk,lambda d: d.update(run={'enabled':False,'owner_hold':True}))
        self.assertEqual(read(),'held')

    def test_closed_work_and_verified_outcomes_are_separate(self):
        proof_desk(self.desk, self.outside)
        read = lambda: desk_view.read_desk(self.desk)
        self.assertEqual(read()[0]['completed'], ['000001', '000002'])
        report = self.desk / 'output/receiving-report-PO-G1-02.md'
        renamed = report.with_suffix('.hold')
        report.rename(renamed)
        facts, summary = read()
        self.assertEqual(summary['counts']['closedTasks'], 2)
        self.assertEqual(facts['completed'], ['000001'])
        renamed.rename(report)
        self.assertEqual(read()[0]['completed'], ['000001', '000002'])
        # A report for an email still awaiting its reply is not outbound proof.
        ledger = self.desk / 'output/receiving-ledger.json'
        data = json.loads(ledger.read_bytes())
        sub = data['shipments'][data['orders']['000002']]['submissions'][0]
        sub.update(route='email', reply={'state': 'none'})
        put(ledger, json.dumps(data))
        self.assertEqual(read()[0]['completed'], ['000001'])
        sub['reply']['state'] = 'not-requested'
        put(ledger, json.dumps(data))
        self.assertEqual(read()[0]['completed'], ['000001', '000002'])

    def test_only_exact_closed_booking_adds_a_calendar_outcome(self):
        proof_desk(self.desk, self.outside)
        edit_objectives(self.desk, lambda d: d['closed_tasks'].extend([
            {'order': 'work-orders/000003/order.md'}, {'order':'work-orders/000004/order.md'}]))
        self.assertNotIn('000004', desk_view.read_desk(self.desk)[0]['completed'])
        def booking(number):
            return {'id': 'evt-' + number, 'order_id': number, 'title': 'Demo', 'timezone': 'UTC',
                    'start_utc': '2026-12-01T09:00:00Z', 'end_utc': '2026-12-01T10:00:00Z'}
        put(self.desk / 'output/calendar/calendar.json', json.dumps(
            {'version': 1, 'events': list(map(booking, ['000003','000004','000088']))}))
        self.assertEqual(desk_view.read_desk(self.desk)[0]['completed'], ['000001','000002','000004'])

    def test_exact_batch_beyond_work_page_and_held_item_in_work_page(self):
        proof_desk(self.desk, self.outside)
        for n in range(5, 110):
            (self.desk / 'inbox' / f'{n:06d}').mkdir(parents=True)
        edit_objectives(self.desk, lambda d: d.update(parked_tasks=[{'order':'work-orders/000004/order.md'}]))
        rows, _ = desk_view.read_work_list(self.desk)
        self.assertEqual(len(rows), 100)
        self.assertIn('000004', {r['number'] for r in rows})
        self.assertNotIn('000001', {r['number'] for r in rows})
        exact, _ = desk_view.read_work_list(self.desk, item_numbers={'000001'})
        self.assertEqual((len(exact), exact[0]['outBasis']), (1, 'reply-delivered'))

    def test_accepted_conflict_reply_needs_its_own_current_receipt(self):
        proof_desk(self.desk, self.outside)
        edit_objectives(self.desk, lambda d: d['closed_tasks'].append({'order':'work-orders/000004/order.md'}))
        reply = {'state':'sent', 'body_sha256':'a'*64, 'reply_message_id':'<testing@desk.test>'}
        put(self.desk / 'output/calendar/requests.json', json.dumps(
            {'version':1,'orders':{'000004':{'status':'conflict','reply':reply}}}))
        read = lambda: desk_view.read_desk(self.desk)[0]['completed']
        self.assertNotIn('000004', read())
        path = self.desk / 'output/calendar/replies/000004-receipt.json'
        record = dict(reply,order='000099',version=1,verified=True,at='2026-11-30T12:10:00Z')
        put(path,json.dumps(record))
        self.assertNotIn('000004', read())
        record['order']='000004'
        put(path,json.dumps(record))
        self.assertIn('000004', read())
        record['verified']=False
        put(path,json.dumps(record))
        self.assertNotIn('000004', read())

    def test_rows_carry_only_source_backed_stamps_words_and_file_kinds(self):
        proof_desk(self.desk, self.outside)
        rows, files = desk_view.read_work_list(self.desk)
        by = {row['number']: row for row in rows}
        self.assertEqual([row['number'] for row in rows], ['000004', '000003', '000002', '000001'])
        self.assertEqual(by['000001'], {
            'number': '000001', 'inAt': '2026-11-30T02:15:29.903Z', 'source': 'email',
            'intake': {'wokenAt': desk_view.utc_stamp(1796004960655), 'settledAt': desk_view.utc_stamp(1796005006806),
                       'state': 'settled'},
            'worker': {'wokenAt': desk_view.utc_stamp(1796005006789), 'settledAt': desk_view.utc_stamp(1796005103708),
                       'state': 'settled', 'attempts': 1},
            'outAt': '2026-11-30T02:20:18.000Z', 'outBasis': 'reply-delivered', 'state': 'done',
            'files': ['attachment-1', 'message', 'order', 'reply', 'report', 'slip']})
        self.assertEqual((by['000002']['outAt'], by['000002']['outBasis'], by['000002']['source']),
                         ('2026-11-30T06:08:20.123Z', 'report-registered', 'desk-drop'))
        self.assertEqual(by['000002']['files'], ['attachment-1', 'order', 'report', 'slip', 'ticket'])
        self.assertEqual((by['000003']['state'], by['000003']['files']), ('no-work', ['message']))
        self.assertNotIn('outAt', by['000003'])
        self.assertEqual(by['000004']['state'], 'ordered')
        self.assertNotIn('worker', by['000004'])   # no wake receipt: nothing is guessed
        self.assertNotIn('outAt', by['000004'])
        self.assertEqual(by['000004']['files'], ['attachment-1', 'message', 'order', 'slip'])  # the lone slip
        self.assertEqual(files['000001']['report'], 'output/receiving-report-PO-G1-01.md')
        desk_view.assert_clean({'rows': rows})
        text = json.dumps(rows)
        for needle in (MARK, '@', 'PO-', 'SH-', 'output/', 'local-', CANARY):
            self.assertNotIn(needle, text)

    def test_legacy_report_has_no_guessed_out_time(self):
        proof_desk(self.desk, self.outside)
        path = self.desk / 'output' / 'receiving-ledger.json'
        book = json.loads(path.read_bytes())
        entry = book['shipments'][book['orders']['000002']]['submissions'][0]
        for value in (None, 'not-a-time'):
            if value is None:
                entry.pop('report_registered_at')
            else:
                entry['report_registered_at'] = value
            put(path, json.dumps(book))
            rows, _ = desk_view.read_work_list(self.desk)
            physical = next(row for row in rows if row['number'] == '000002')
            self.assertNotIn('outAt', physical)
            self.assertNotIn('outBasis', physical)
            self.assertIn('report', physical['files'])
            self.assertEqual(physical['state'], 'done')

    def test_unproven_reply_has_no_out_time(self):
        proof_desk(self.desk, self.outside)
        put(self.desk / 'output' / 'replies' / '000001-destination.eml', 'changed\n')
        rows, _ = desk_view.read_work_list(self.desk)
        self.assertNotIn('outAt', {row['number']: row for row in rows}['000001'])

    def test_path_shapes(self):
        ok = [('message', '000001', 'originals/000001/message.eml'), ('message', '000003', 'no-work/000003/message.eml'),
              ('ticket', '000002', 'originals/000002/ticket.md'), ('order', '000001', 'work-orders/000001/order.md'),
              ('attachment-1', '000001', 'originals/000001/attachments/001.csv'),
              ('slip', '000002', 'work-orders/000002/packing-slip.csv'),
              ('report', '000001', 'output/receiving-report-PO-G1-01.md'), ('reply', '000001', 'output/replies/000001.eml')]
        for kind, number, path in ok:
            self.assertTrue(desk_view.desk_file_pattern(kind, number).fullmatch(path), path)
        bad = [('reply', '000001', 'output/replies/000002.eml'), ('order', '000001', 'work-orders/000002/order.md'),
               ('report', '000001', 'output/receiving-report-PO-../../owner.md'), ('report', '000001', 'mail.json'),
               ('report', '000001', 'output\\receiving-report-PO-G1-01.md'), ('reply', '000001', 'owner/000001.eml'),
               ('reply', '000001', 'output/replies/000001-destination.eml'), ('slip', '000001', '.monitor/state.json'),
               ('attachment-1', '000001', 'originals/000001/attachments/../message.eml'),
               ('attachment-1', '000001', 'originals/000001/attachments/x.csv:stream'),
               ('message', '000001', 'sender-records/000001/message.eml')]
        for kind, number, path in bad:
            self.assertFalse(desk_view.desk_file_pattern(kind, number).fullmatch(path), path)
        self.assertIsNone(desk_view.desk_file_pattern('mail', '000001'))

    def test_settled_needs_its_own_time_and_stamps_before_2020_are_refused(self):
        at = 1796004960.655
        self.assertEqual(desk_view._receipt({'at': at, 'settled': True}),
                         {'wokenAt': desk_view.utc_stamp(1796004960655), 'state': 'woken'})
        self.assertEqual(desk_view._receipt({'settled': True, 'settled_at': 'not a time'}), {})
        self.assertEqual(desk_view._receipt({'at': at, 'settled': True, 'settled_at': at + 1})['state'], 'settled')
        for value in (0, 1, 1000, 1_577_836_799, '2019-12-31T23:59:59Z', '1970-01-01T00:00:01Z'):
            self.assertIsNone(desk_view._iso(value), value)
        self.assertEqual(desk_view._iso(1_577_836_800), '2020-01-01T00:00:00.000Z')


class ServeDeskFiles(DeskViewBase):
    def setUp(self):
        super().setUp()
        proof_desk(self.desk, self.outside)
        self.viewer = self.tmp / 'viewer'
        put(self.viewer / 'prototype' / 'index.html', '<html>viewer</html>')
        self.server, self.view = desk_view.make_server(self.desk, self.viewer, '127.0.0.1', 0, None)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]

    def get(self, path, method='GET', host=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        conn.request(method, path, headers={'Host': host or f'127.0.0.1:{self.port}'})
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response.status, dict(response.getheaders()), body

    def fresh(self):
        self.view.texts = None
        self.view.work_text = None

    def test_work_list_route(self):
        status, headers, body = self.get('/work-list.json')
        self.assertEqual((status, headers['Content-Type']), (200, 'application/json'))
        work = json.loads(body)
        self.assertEqual(work['profile'], desk_view.WORK_LIST_PROFILE)
        self.assertEqual(len(work['rows']), 4)
        self.assertFalse(work['unreadable'])
        self.assertTrue(desk_view.STAMP.fullmatch(work['generatedAt']))
        for needle in (MARK, '@', 'PO-', CANARY):
            self.assertNotIn(needle, body.decode())
        self.assertEqual(self.get('/work-list.json', host='evil.test')[0], 421)

    def test_allowlisted_files_are_served_as_inert_text(self):
        expected = {'/desk-file/000001/message': 'originals/000001/message.eml',
                    '/desk-file/000001/attachment-1': 'originals/000001/attachments/001.csv',
                    '/desk-file/000001/order': 'work-orders/000001/order.md',
                    '/desk-file/000001/slip': 'work-orders/000001/packing-slip-SH-G1-01.csv',
                    '/desk-file/000001/report': 'output/receiving-report-PO-G1-01.md',
                    '/desk-file/000001/reply': 'output/replies/000001.eml',
                    '/desk-file/000002/ticket': 'originals/000002/ticket.md',
                    '/desk-file/000003/message': 'no-work/000003/message.eml',
                    '/desk-file/000004/slip': 'work-orders/000004/packing-slip-SH-G1-04.csv'}
        for route, relative in expected.items():
            status, headers, body = self.get(route)
            self.assertEqual(status, 200, route)
            self.assertEqual(body, (self.desk / relative).read_bytes())
            self.assertEqual(headers['Content-Type'], 'text/plain; charset=utf-8')
            self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
            self.assertEqual(headers['Content-Disposition'], 'inline')
            self.assertEqual(headers['Cross-Origin-Resource-Policy'], 'same-origin')
            self.assertIn('sandbox', headers['Content-Security-Policy'])
        self.assertEqual(self.get('/desk-file/000001/message', host='evil.test')[0], 421)
        self.assertEqual(self.get('/desk-file/000001/message', host=f'localhost:{self.port}')[0], 421)
        self.assertEqual(self.get('/desk-file/000001/message', method='POST')[0], 405)

    def test_everything_else_is_not_found(self):
        for route in ('/desk-file/000001/mail', '/desk-file/000001/owner', '/desk-file/000001/destination',
                      '/desk-file/000001/attachment-2', '/desk-file/000001/attachment-0', '/desk-file/000001/ticket',
                      '/desk-file/1/message', '/desk-file/0000000001/message', '/desk-file/00000a/message',
                      '/desk-file/000009/message', '/desk-file/000003/order', '/desk-file/000004/reply',
                      '/desk-file/../owner/signing-key.txt', '/desk-file/000001/../../mail.json',
                      '/desk-file/000001%2Fmessage', '/desk-file/000001/%2e%2e', '/desk-file/000001/message/',
                      '/desk-file/000001\\message', '/desk-file/000001/MESSAGE', '/desk-file/', '/desk-file/000001',
                      '/mail.json', '/owner/signing-key.txt', '/.monitor/state.json', '/sender-records/000001.json',
                      '/role-bindings.json', '/AGENTS.md', '/output/receiving-ledger.json'):
            self.assertEqual(self.get(route)[0], 404, route)

    def test_ledger_paths_outside_the_allowlist_are_never_followed(self):
        path = self.desk / 'output' / 'receiving-ledger.json'
        ledger = json.loads(path.read_text(encoding='utf-8'))
        submission = json.loads(json.dumps(ledger['shipments'][json.dumps(['PO-G1-01', 'SH-G1-01'])]['submissions'][0]))
        for report, copy, slip in (('mail.json', 'owner/signing-key.txt', '.monitor/state.json'),
                                   ('sender-records/000001.json', 'role-bindings.json', 'roles/worker/AGENTS.md'),
                                   ('output/../mail.json', 'output/replies/../../mail.json', 'work-orders/000001/../../AGENTS.md'),
                                   ('C:/Windows/win.ini', '../elsewhere/order.md', 'operator/notes.md')):
            with self.subTest(report):
                entry = dict(submission, report=report, slip=slip, reply=dict(submission['reply'], copy=copy))
                ledger['shipments'][json.dumps(['PO-G1-01', 'SH-G1-01'])]['submissions'][0] = entry
                path.write_text(json.dumps(ledger), encoding='utf-8')
                (self.desk / 'work-orders' / '000001' / 'packing-slip-SH-G1-01.csv').unlink(missing_ok=True)
                self.fresh()
                for kind in ('report', 'reply', 'slip'):
                    self.assertEqual(self.get(f'/desk-file/000001/{kind}')[0], 404, kind)
                row = {r['number']: r for r in json.loads(self.get('/work-list.json')[2])['rows']}['000001']
                self.assertFalse({'report', 'reply', 'slip'} & set(row['files']))

    def test_junctions_symlinks_hard_links_and_oversized_files_are_refused(self):
        refused = []
        if junction(self.desk / 'work-orders' / '000005', self.outside):  # outside/order.md behind a junction
            refused.append('/desk-file/000005/order')
        moved = self.tmp / 'moved-originals'
        shutil.move(str(self.desk / 'originals' / '000004'), str(moved))
        if junction(self.desk / 'originals' / '000004', moved):
            refused += ['/desk-file/000004/message', '/desk-file/000004/attachment-1']
        try:
            os.link(self.desk / 'output' / 'receiving-report-PO-G1-02.md', self.tmp / 'second-link.md')
            refused.append('/desk-file/000002/report')
        except OSError:
            pass
        put(self.desk / 'originals' / '000002' / 'ticket.md', 'x' * (desk_view.MAX_DESK_FILE_BYTES + 1))
        refused.append('/desk-file/000002/ticket')
        try:
            os.symlink(self.desk / 'mail.json', self.desk / 'originals' / '000001' / 'attachments' / '002.csv')
            refused.append('/desk-file/000001/attachment-2')  # a symlinked attachment is never listed
        except OSError:
            pass
        self.fresh()
        for route in refused:
            self.assertEqual(self.get(route)[0], 404, route)
        if len(refused) < 3:
            self.skipTest('junctions, symlinks or hard links cannot be created here')

    def test_a_pdf_is_served_as_a_download(self):
        pdf = b'%PDF-1.4' + bytes([10]) + b'% test' + bytes([10])
        (self.desk / 'originals' / '000001' / 'attachments' / '002.pdf').write_bytes(pdf)
        self.fresh()
        status, headers, body = self.get('/desk-file/000001/attachment-2')
        self.assertEqual((status, body), (200, pdf))
        self.assertEqual(headers['Content-Type'], 'application/pdf')
        self.assertEqual(headers['Content-Disposition'], 'attachment; filename="attachment.pdf"')
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')

    def test_the_served_bytes_come_from_one_checked_handle(self):
        relative = 'work-orders/000001/order.md'
        expected = (self.desk / relative).read_bytes()
        self.assertEqual(desk_view.read_desk_file(self.desk, 'order', '000001', relative), expected)
        real = os.fstat

        def changed(**fields):
            def fstat(fd):
                info = list(real(fd))
                for index, value in fields.items():
                    info[int(index[1:])] = value
                return os.stat_result(info)
            return fstat
        # stat_result order: mode, ino, dev, nlink, uid, gid, size, ...
        for label, fields in (('another file swapped in', {'i1': os.lstat(self.desk / relative).st_ino + 1}),
                              ('a second hard link', {'i3': 2}),
                              ('grown past the cap', {'i6': desk_view.MAX_DESK_FILE_BYTES + 1}),
                              ('not a regular file', {'i0': 0o040000})):
            with self.subTest(label), unittest.mock.patch.object(desk_view.os, 'fstat', changed(**fields)):
                self.assertIsNone(desk_view.read_desk_file(self.desk, 'order', '000001', relative))
        status, _, body = self.get('/desk-file/000001/order')
        self.assertEqual((status, body), (200, expected))

    def test_a_file_swapped_after_listing_is_checked_again_when_served(self):
        self.assertEqual(self.get('/desk-file/000001/order')[0], 200)
        target = self.desk / 'work-orders' / '000001'
        shutil.rmtree(target)
        if not junction(target, self.outside):
            self.skipTest('directory junctions or symlinks cannot be created here')
        self.assertEqual(self.get('/desk-file/000001/order')[0], 404)  # within the same cached listing


class FakeControl:
    Error = type('ControlError', (Exception,), {})

    def __init__(self):
        self.token, self.calls = 'tok-123', []

    def state(self):
        return {'connected': True, 'run': 'off', 'reason': '', 'work': {'running': False, 'sent': 0, 'total': 0}}

    def start(self):
        self.calls.append('start')
        return 'Run is on'

    def stop(self):
        self.calls.append('stop')
        return 'STOP signed'

    def send_work(self, count, **demo):
        if count == 7:
            raise self.Error('count must be one of (1, 5, 10)')
        if demo.get('test') is True and count == 2:
            error = self.Error('Send test job is available only on a marked, isolated loopback demo desk')
            error.status = 403
            raise error
        self.calls.append(('work', count, demo) if demo else ('work', count))
        return f'Sending {count} job(s)'


class ServeControl(DeskViewBase):
    """desk_view --control: the Viewer's Start, Stop and Send more work, behind the token and origin checks."""

    def setUp(self):
        super().setUp()
        init_desk(self.desk)
        self.viewer = self.tmp / 'viewer'
        put(self.viewer / 'prototype' / 'index.html', '<html>viewer</html>')
        self.control = FakeControl()
        self.server, _ = desk_view.make_server(self.desk, self.viewer, '127.0.0.1', 0, None, self.control)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]

    def post(self, path, body, token='tok-123', origin='same', host=None):
        headers = {'Host': host or f'127.0.0.1:{self.port}', 'Content-Type': 'application/json'}
        if token is not None:
            headers['X-Desk-Control'] = token
        if origin:
            headers['Origin'] = f'http://127.0.0.1:{self.port}' if origin == 'same' else origin
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        conn.request('POST', path, body=json.dumps(body) if not isinstance(body, bytes) else body, headers=headers)
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response.status, data

    def test_state_carries_the_token(self):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        conn.request('GET', '/sandbox/state', headers={'Host': f'127.0.0.1:{self.port}'})
        state = json.loads(conn.getresponse().read())
        conn.close()
        self.assertEqual((state['run'], state['token']), ('off', 'tok-123'))

    def test_start_stop_and_work_reach_the_control(self):
        self.assertEqual(self.post('/sandbox/run', {'action': 'start'})[0], 200)
        self.assertEqual(self.post('/sandbox/run', {'action': 'stop'}, origin=None)[0], 200)  # no Origin sent: ok
        status, body = self.post('/sandbox/work', {'count': 5})
        self.assertEqual((status, json.loads(body)['message']), (200, 'Sending 5 job(s)'))
        self.assertEqual(self.control.calls, ['start', 'stop', ('work', 5)])

    def test_demo_rate_and_test_job_reach_the_control_and_a_refused_demo_is_403(self):
        self.assertEqual(self.post('/sandbox/work', {'count': 1, 'test': True})[0], 200)
        self.assertEqual(self.post('/sandbox/work', {'count': 5, 'rate': 2})[0], 200)
        status, body = self.post('/sandbox/work', {'count': 2, 'test': True})
        self.assertEqual((status, json.loads(body)['ok']), (403, False))
        self.assertEqual(self.control.calls, [('work', 1, {'test': True}), ('work', 5, {'rate': 2})])

    def test_refusals(self):
        self.assertEqual(self.post('/sandbox/run', {'action': 'start'}, token=None)[0], 403)
        self.assertEqual(self.post('/sandbox/run', {'action': 'start'}, token='wrong')[0], 403)
        self.assertEqual(self.post('/sandbox/run', {'action': 'start'}, origin='http://evil.test')[0], 421)
        self.assertEqual(self.post('/sandbox/run', {'action': 'start'}, host='evil.test')[0], 421)
        self.assertEqual(self.post('/sandbox/run', {'action': 'launch'})[0], 400)
        self.assertEqual(self.post('/sandbox/work', {'count': '5'})[0], 400)
        self.assertEqual(self.post('/sandbox/work', {'count': True})[0], 400)
        self.assertEqual(self.post('/sandbox/work', b'[1]')[0], 400)
        self.assertEqual(self.post('/sandbox/work', b'x' * 2000)[0], 400)
        self.assertEqual(self.post('/sandbox/elsewhere', {'action': 'start'})[0], 405)
        status, body = self.post('/sandbox/work', {'count': 7})
        self.assertEqual((status, json.loads(body)['ok']), (409, False))
        self.assertEqual(self.control.calls, [])


class ControlBatches(DeskViewBase):
    """tools/desk_control.py: work batches never land in the desk or the repository; a failed feeder is shown."""

    def test_batch_folder_is_beside_the_desk_and_refused_inside_it(self):
        import desk_control
        init_desk(self.desk)
        control = desk_control.Control(self.desk, hermes_home=self.tmp / 'hh')
        folder = control.batch_folder('s1')
        self.assertEqual(folder.parent, (self.desk.parent / f'{self.desk.name}-work').resolve())
        in_repo = desk_control.Control(REPO / 'tools', hermes_home=self.tmp / 'hh')
        with self.assertRaises(desk_control.ControlError):
            in_repo.batch_folder('s3')

    def test_a_failed_feeder_reports_its_last_lines(self):
        import desk_control
        control = desk_control.Control(self.desk, hermes_home=self.tmp / 'hh')
        put(self.tmp / 'b' / 'feed.out', 'line one\nstart the inbox watcher first\n')

        class Done:
            def poll(self):
                return 2
        control.batch = {'dir': self.tmp / 'b', 'count': 3, 'proc': Done(), 'log': self.tmp / 'b' / 'feed.jsonl'}
        work = control.work_state()
        self.assertEqual((work['running'], work['exit']), (False, 2))
        self.assertIn('start the inbox watcher first', work['error'])


@unittest.skipUnless(NODE, 'node is not installed')
class ReaderAcceptance(DeskViewBase):
    """The viewer's own maintained reader accepts the publications and shows the desk state."""

    def reader(self, setup, publications):
        setup_file, pubs_file = self.tmp / 'setup.json', self.tmp / 'pubs.json'
        setup_file.write_text(json.dumps(setup), encoding='utf-8')
        pubs_file.write_text(json.dumps(publications), encoding='utf-8')
        result = subprocess.run([NODE, str(Path(__file__).with_name('desk_view_reader_check.mjs')), str(REPO),
                                 str(setup_file), str(pubs_file)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_reader_accepts_a_changing_desk(self):
        self.hostile_desk()
        mail = FakeMailpit([f'reply-1-{MARK}@desk.test'])
        self.addCleanup(mail.close)
        publisher = desk_view.Publisher('desk-view')
        pubs = [publisher.publish(desk_view.read_desk(self.desk, mail.url)[0])]
        pubs.append(publisher.publish(desk_view.read_desk(self.desk, mail.url)[0]))  # unchanged repeat
        put(self.desk / 'originals' / '000007' / 'source.json', '{}')
        (self.desk / 'review-pile' / f'000002-short-{MARK}.md').unlink()

        def advance(data):
            data['closed_tasks'].append({'id': 'b', 'order': 'work-orders/000002/order.md', 'state': 'closed'})
            data['current_task'] = {'id': 'c', 'order': 'work-orders/000003/order.md', 'state': 'open'}
        edit_objectives(self.desk, advance)
        pubs.append(publisher.publish(desk_view.read_desk(self.desk, mail.url)[0]))
        edit_objectives(self.desk, lambda d: d.update(run={
            'enabled': False, 'owner_hold': True, 'set_by': 'owner:signed', 'reason': 'stop'}))
        pubs.append(publisher.publish(desk_view.read_desk(self.desk, mail.url)[0]))
        self.assertEqual([p['packets'][-1]['seq'] for p in pubs], [1, 1, 3, 4])

        result = self.reader(desk_view.source_settings('desk-view'), pubs)
        self.assertEqual(result['source']['endpoint'], '/observations.json')
        by_call = {s['call']: s for s in result['states']}
        self.assertEqual(sorted(by_call), [1, 2, 3, 4], result['states'])
        self.assertTrue(all(s['status'] == 'current' for s in result['states']), result['states'])
        first, third, last = by_call[1]['view'], by_call[3]['view'], by_call[4]['view']
        self.assertEqual((first['received'], first['completed'], first['reviewCount']), (6, 1, 3))
        self.assertEqual((first['activity'], first['activeItem']), ('Working', '000002'))
        self.assertEqual(first['pending'], [{'submission': '000003', 'item': '000003', 'revision': 1}])
        self.assertEqual((first['dispatched'], first['delivered']), (['t-000001'], ['t-000001']))
        self.assertIsNone(first['director'])
        self.assertEqual(first['quality']['director'], 'unavailable')
        self.assertEqual((third['received'], third['completed'], third['reviewCount']), (7, 1, 2))
        self.assertEqual((third['activeItem'], third['pending']), ('000003', []))
        self.assertEqual((last['activity'], last['activeItem']), ('Stopped by owner', None))
        self.assertNotIn(MARK, json.dumps(result))

    def test_cold_reader_accepts_bounded_history_with_full_cumulative_facets(self):
        publisher = desk_view.Publisher()
        for count in range(161):
            items = [f'{n:06d}' for n in range(1, count + 1)]
            transfers = [f't-{n:06d}' for n in range(1, count + 1)]
            result = publisher.publish({'received': items, 'completed': items, 'reviews': [],
                                        'dispatched': transfers, 'delivered': transfers,
                                        'activity': {'phase': 'idle', 'item': None}})
        self.assertLessEqual(len(result['packets']), desk_view.MAX_PUBLICATION_PACKETS)
        self.assertLess(len(json.dumps(result).encode()), 2_000_000)
        # A resume can encounter an older packet-count-only publication. It must
        # enforce the new aggregate limits even when the latest facts are unchanged.
        legacy = dict(result)
        legacy['packets'] = []
        for count in range(98, 161):
            items = [f'{n:06d}' for n in range(1, count + 1)]
            transfers = [f't-{n:06d}' for n in range(1, count + 1)]
            legacy['packets'].append({'kind': 'snapshot', 'seq': count * 2,
                                     'facts': {'received': items, 'completed': items, 'reviews': [],
                                               'dispatched': transfers, 'delivered': transfers,
                                               'activity': {'phase': 'idle', 'item': None}}})
        resumed = desk_view.Publisher.resume(legacy, desk_view.DEFAULT_RUN)
        kept = resumed.publish(legacy['packets'][-1]['facts'])
        self.assertLess(len(kept['packets']), len(legacy['packets']))
        for publication in (result, kept):
            loaded = self.reader(desk_view.source_settings(desk_view.DEFAULT_RUN), [publication])
            self.assertEqual(loaded['states'][0]['status'], 'current')
        result = self.reader(desk_view.source_settings(desk_view.DEFAULT_RUN), [result])
        current = result['states'][0]
        self.assertEqual(current['status'], 'current')
        self.assertEqual((current['view']['received'], current['view']['completed']), (160, 160))
        self.assertEqual(len(current['view']['delivered']), 160)
        self.assertEqual(current['cues'], [])

    def test_live_and_cold_desk_above_2048_keep_true_counts_and_recent_evidence(self):
        p = desk_view.Publisher()
        ids = [f'{i:06d}' for i in range(1, 2060)]
        queue = {'queueId':'receiving','pending':[{'submission':v,'item':v,'revision':1} for v in ids]}
        facts = {'received':ids,'completed':ids[1:],'activity':{'phase':'idle','item':None},
                 'workerQueue':queue,'reviews':[],'delivered':['t-'+v for v in ids]}
        a = p.publish(facts)
        self.assertNotIn('workerQueue', a['packets'][-1]['facts'])  # never present a truncated queue as complete
        self.assertLess(len(a['packets'][-1]['facts']['received']), desk_view.IDENTITY_WINDOW)
        b = p.publish(dict(facts,completed=ids))
        self.assertIn(ids[0], b['packets'][-1]['facts']['completed'])  # previously held, now proven
        c = p.publish(dict(facts,received=ids+['002060'],completed=ids),
                      captures={'002060':{'source':'desk-drop','receivedAt':'2026-11-29T12:00:00Z'}})
        out = self.reader(desk_view.source_settings(p.run), [a,b,c])
        self.assertEqual([row['status'] for row in out['states']], ['current']*3)
        row = out['states'][-1]
        self.assertEqual((row['view']['received'],row['view']['completed']), (2060,2059))
        self.assertFalse(row['view']['receivedIdentitiesComplete'])
        self.assertEqual([cue['item'] for cue in row['cues']], ['002060'])

    def test_reader_receives_two_new_routes_once_and_cold_attach_is_quiet(self):
        init_desk(self.desk)
        (self.desk / 'inbox').mkdir()
        publisher = desk_view.Publisher()
        pubs = [publisher.publish(desk_view.read_desk(self.desk)[0])]
        for number, source in [('000001', 'mailpit'), ('000002', 'desk-drop')]:
            put(self.desk / 'inbox' / number / 'source.json', json.dumps(
                {'number': number, 'source': source, 'received_utc': '2026-11-29T12:00:00.123456+00:00',
                 'subject': MARK}))
        captures = {}
        facts, _ = desk_view.read_desk(self.desk, captures=captures)
        pubs.extend([publisher.publish(facts, captures=captures), publisher.publish(facts, captures=captures)])
        # Two consumers of one publication cannot consume the transient occurrence.
        result = self.reader(desk_view.source_settings(desk_view.DEFAULT_RUN), pubs)
        self.assertTrue(all(s['status'] == 'current' for s in result['states']))
        cues = [cue for state in result['states'] for cue in state['cues']]
        self.assertEqual([(c['item'], c['capture']['source']) for c in cues],
                         [('000001', 'mailpit'), ('000002', 'desk-drop')])
        self.assertNotIn(MARK, json.dumps(result))
        cold = self.reader(desk_view.source_settings(desk_view.DEFAULT_RUN), [pubs[-1]])
        self.assertEqual(cold['states'][0]['view']['received'], 2)
        self.assertEqual(cold['states'][0]['cues'], [])

    def test_reader_accepts_an_empty_desk_and_a_bundled_setup(self):
        self.desk.mkdir()
        publication = desk_view.Publisher('desk-view').publish(desk_view.read_desk(self.desk)[0])
        result = self.reader(desk_view.source_settings('desk-view'), [publication])
        self.assertEqual(result['states'][0]['status'], 'current')
        self.assertIsNone(result['states'][0]['view']['received'])
        self.assertEqual(result['states'][0]['view']['quality']['received'], 'unavailable')


class Bundle(DeskViewBase):
    def test_bundle_of_the_real_viewer_is_slim_and_enabled(self):
        out = self.tmp / 'release' / 'viewer'
        result = make_viewer_bundle.build(REPO / 'visualizer', out)
        files = [p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()]
        self.assertEqual(result['files'], len(files))
        self.assertIn('prototype/index.html', files)
        self.assertIn('prototype/observation-feed.mjs', files)
        self.assertFalse([f for f in files if f.endswith('.test.mjs') or '/evidence/' in f or '/qa/' in f
                          or '/work-notes/' in f or f.startswith(('concepts/', 'references/'))])
        setup = json.loads((out / 'prototype' / 'observation-source.json').read_text(encoding='utf-8'))
        self.assertEqual(setup, desk_view.source_settings('desk-view'))
        credits = (out / 'CREDITS.md').read_text(encoding='utf-8')
        self.assertIn('AI-generated', credits)
        self.assertIn('TODO-RICK', credits)
        self.assertTrue(any(f.startswith('provenance/') for f in files))
        manifest = json.loads((out / 'BUNDLE_MANIFEST.json').read_text(encoding='utf-8'))
        self.assertEqual(len(manifest['files']), len(files) - 1)
        # Every image the reachable code names is present.
        self.assertIn('assets/recovered-20261127/pixel-arm-viewer-left.png', files)
        self.assertIn('assets/continuation-20261127/cast-and-room/aureus-parts.png', files)
        for name in ('photoreal-office-props/employee-trophy.webp', 'photoreal-office-props/oil-cooler.webp',
                     'photoreal-background/lark.webp', 'equipment-photographic/copier.webp'):
            self.assertIn('assets/' + name, manifest['files'])
        with self.assertRaises(make_viewer_bundle.BundleError):
            make_viewer_bundle.build(REPO / 'visualizer', out)  # not empty

    def test_dynamic_suffix_uses_reviewed_assets_not_sibling_files(self):
        source = self.tmp / 'visualizer'
        put(source / 'prototype' / 'index.html', '<img src="/favicon.ico"><script src="app.js"></script>')
        put(source / 'prototype' / 'app.js', "const p = '../assets/' + kind + '.webp';")
        put(source / 'assets' / 'trophy.webp', 'used')
        put(source / 'assets' / 'unused.webp', 'not approved for distribution')
        listing = source / 'release-files.txt'
        put(listing, 'assets/trophy.webp\n')
        with_assets = self.tmp / 'valid'
        make_viewer_bundle.build(source, with_assets)
        self.assertTrue((with_assets / 'assets' / 'trophy.webp').is_file())
        self.assertFalse((with_assets / 'assets' / 'unused.webp').exists())
        for bad in ('assets/missing.webp', 'assets/../orphan.webp'):
            put(listing, bad+'\n')
            with self.assertRaises(make_viewer_bundle.BundleError):
                make_viewer_bundle.build(source, self.tmp / 'invalid')

    def test_missing_referenced_asset_fails_loudly(self):
        source = self.tmp / 'visualizer'
        put(source / 'prototype' / 'index.html', '<script type="module" src="app.js"></script>')
        put(source / 'prototype' / 'app.js', "import './rig.js';\nconst a = '../assets/here.png';")
        put(source / 'prototype' / 'rig.js', 'const b = `arm-${side}.png`; const c = "gone/missing.webp";')
        put(source / 'assets' / 'here.png', 'png')
        put(source / 'assets' / 'arm-left.png', 'png')
        with self.assertRaises(make_viewer_bundle.BundleError) as caught:
            make_viewer_bundle.build(source, self.tmp / 'out')
        self.assertIn('gone/missing.webp', str(caught.exception))
        put(source / 'assets' / 'gone' / 'missing.webp', 'webp')
        result = make_viewer_bundle.build(source, self.tmp / 'out2')
        self.assertEqual(result['assets'], 3)

    def test_missing_or_excluded_code_and_excluded_assets_fail(self):
        source = self.tmp / 'visualizer'
        put(source / 'prototype' / 'index.html', '<script type="module" src="app.js"></script>')
        put(source / 'prototype' / 'app.js', "import {x} from './gone.js';")
        with self.assertRaises(make_viewer_bundle.BundleError) as caught:
            make_viewer_bundle.build(source, self.tmp / 'o1')
        self.assertIn('gone.js', str(caught.exception))
        put(source / 'prototype' / 'app.js', "import data from './qa/data.json' with {type: 'json'};")
        put(source / 'prototype' / 'qa' / 'data.json', '{}')
        with self.assertRaises(make_viewer_bundle.BundleError):
            make_viewer_bundle.build(source, self.tmp / 'o2')
        put(source / 'prototype' / 'app.js', "const img = 'robot-ref.png';")
        put(source / 'references' / 'robot-ref.png', 'png')
        with self.assertRaises(make_viewer_bundle.BundleError):
            make_viewer_bundle.build(source, self.tmp / 'o3')
        put(source / 'prototype' / 'app.js', "fetch('../shared/extra.json');")
        put(source / 'shared' / 'extra.json', '{"a": 1}')
        make_viewer_bundle.build(source, self.tmp / 'o4')
        self.assertTrue((self.tmp / 'o4' / 'shared' / 'extra.json').is_file())  # JSON outside prototype is kept

    def test_provenance_does_not_name_the_source_repository(self):
        out = self.tmp / 'release' / 'viewer'
        make_viewer_bundle.build(REPO / 'visualizer', out)
        for path in (out / 'provenance').rglob('*'):
            if path.is_file():
                text = path.read_text(encoding='utf-8')
                self.assertNotRegex(text, r'(?i)github\.com/')
                self.assertNotRegex(text, r'"repository"\s*:\s*"(?!withheld)')


if __name__ == '__main__':
    unittest.main()
