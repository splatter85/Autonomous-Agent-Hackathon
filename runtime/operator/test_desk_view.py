"""tools/desk_view.py and tools/make_viewer_bundle.py on scratch desks: no model, no live desk.

Runs in the operator suite. The reader-acceptance tests run the viewer's own observation-feed.mjs
under node when node is installed, and are skipped otherwise.
"""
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

    def hostile_desk(self):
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
        put(d / 'output' / 'receiving-ledger.json', json.dumps({'version': 1, 'orders': {'000001': key, '000002': key},
            'shipments': {key: {'current': f'cur-{MARK}', 'po': f'PO-{MARK}-1', 'shipment': f'SH-{MARK}-1',
                                'submissions': [
                                    {'order': '000001', 'report': f'output/report-{MARK}.md',
                                     'reply': {'state': 'sent', 'reply_message_id': f'<reply-1-{MARK}@desk.test>'}},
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

    def test_publisher_sequence_and_regression(self):
        publisher = desk_view.Publisher('desk-view')
        first = publisher.publish({'received': ['000001']}, now_ms=1_000_000)
        again = publisher.publish({'received': ['000001']}, now_ms=1_000_000)
        self.assertEqual(first['packets'][0]['seq'], 1)
        self.assertEqual(again['packets'][0]['seq'], 1)
        self.assertGreater(again['generatedAt'], first['generatedAt'])  # never a repeated stamp with new text
        grown = publisher.publish({'received': ['000001', '000002']})
        self.assertEqual(grown['packets'][0]['seq'], 2)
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
        self.assertEqual([p['packets'][0]['seq'] for p in (first, same, grown)], [1, 1, 2])
        self.assertGreater(same['generatedAt'], first['generatedAt'])
        self.assertEqual(grown['scope'], desk_view.scope_for('desk-view'))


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
        _, _, cached = self.get('/observations.json')
        self.assertEqual(json.loads(cached)['generatedAt'], publication['generatedAt'])  # cached within 1 s
        time.sleep(desk_view.CACHE_S + 0.1)
        _, _, fresh = self.get('/observations.json')
        self.assertGreater(json.loads(fresh)['generatedAt'], publication['generatedAt'])
        self.assertEqual(json.loads(fresh)['packets'][0]['seq'], publication['packets'][0]['seq'])

    def test_read_only_and_contained(self):
        for path in ('/../outside.txt', '/%2e%2e/outside.txt', '/.secret', '/prototype/../../outside.txt',
                     '/C:/Windows/win.ini', '/prototype/missing.js'):
            self.assertEqual(self.get(path)[0], 404, path)
        for method in ('POST', 'PUT', 'DELETE'):
            self.assertEqual(self.get('/observations.json', method=method)[0], 405)
        self.assertEqual(self.get('/observations.json', host='evil.test')[0], 421)
        self.assertEqual(self.get('/observations.json', host=f'localhost:{self.port}')[0], 421)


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
        self.assertEqual([p['packets'][0]['seq'] for p in pubs], [1, 1, 2, 3])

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
        self.assertEqual((third['received'], third['completed'], third['reviewCount']), (7, 2, 2))
        self.assertEqual((third['activeItem'], third['pending']), ('000003', []))
        self.assertEqual((last['activity'], last['activeItem']), ('Stopped by owner', None))
        self.assertNotIn(MARK, json.dumps(result))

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
        with self.assertRaises(make_viewer_bundle.BundleError):
            make_viewer_bundle.build(REPO / 'visualizer', out)  # not empty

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


if __name__ == '__main__':
    unittest.main()
