"""setup/diagnose.py: redaction, UNKNOWN fallbacks, the leak self-check, failure summaries, the common shape.

Synthetic folders only. No Hermes state, Docker, desk or network is used (the Mailpit port in mail.json is closed).
"""
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('diagnose_under_test', REPO / 'setup' / 'diagnose.py')
diagnose = importlib.util.module_from_spec(spec)
sys.modules['diagnose_under_test'] = diagnose
spec.loader.exec_module(diagnose)

HOME = 'C:\\Users\\zed_tester'
USER = 'zed_tester'
UNKNOWN = diagnose.UNKNOWN
REAL = (diagnose.versions, diagnose.prerequisites)


def setUpModule():  # the version probes are slow and are exercised once, in test_timings_outcome_and_copies
    diagnose.versions = lambda: {'python': 'p', 'hermes': UNKNOWN, 'docker': UNKNOWN, 'git': UNKNOWN, 'os_build': UNKNOWN}
    diagnose.prerequisites = lambda: {'preflight_missing': [], 'long_paths_enabled': UNKNOWN}


def tearDownModule():
    diagnose.versions, diagnose.prerequisites = REAL


def red():
    return diagnose.Redactor(HOME, [USER])


def make_desk(root: Path, reply_ok=True) -> Path:
    desk = root / 'desk'
    item = desk / 'inbox' / '000001'
    item.mkdir(parents=True)
    (item / 'message.eml').write_text('Subject: Shipment PO-OP3-761\n\nbody-must-not-be-copied', encoding='utf-8')
    (item / 'source.json').write_text(json.dumps({'received_utc': '2026-11-29T10:00:00+00:00'}), encoding='utf-8')
    (desk / 'work-orders' / '000001').mkdir(parents=True)
    (desk / 'work-orders' / '000001' / 'order.md').write_text('# Work order 000001\nWork requested: yes\n', encoding='utf-8')
    (desk / 'output' / 'replies').mkdir(parents=True)
    report = desk / diagnose.REPORT_REL
    report.write_text('report text', encoding='utf-8')
    copy = desk / 'output' / 'replies' / '000001-destination.eml'
    copy.write_bytes(b'raw destination')
    reply = {'state': 'sent', 'reply_message_id': '<r@x>', 'proven_delivery': {'at': '2026-11-29T10:05:00+00:00'},
             'destination': {'unique': True, 'count': 1, 'copy': 'output/replies/000001-destination.eml',
                             'sha256': hashlib.sha256(b'raw destination').hexdigest()}}
    if not reply_ok:
        reply.update(state='duplicate', destination={'unique': False, 'count': 2})
    ledger = {'orders': {'000001': 'SH-1'}, 'shipments': {'SH-1': {'submissions': [
        {'order': '000001', 'report': diagnose.REPORT_REL, 'reply': reply}]}}}
    (desk / 'output' / 'receiving-ledger.json').write_text(json.dumps(ledger), encoding='utf-8')
    (desk / 'current-objectives.json').write_text(json.dumps({
        'run': {'enabled': False, 'owner_hold': True, 'set_by': 'local-operator', 'reason': 'owner stop', 'at': 1795000000.0},
        'current_task': None,
        'closed_tasks': [{'id': 't1', 'order': 'work-orders/000001/order.md', 'closed_at': '2026-11-29T10:06:00+00:00'}]}),
        encoding='utf-8')
    (desk / 'role-bindings.json').write_text('{}', encoding='utf-8')
    (desk / 'output' / 'replies' / '000001.eml').write_bytes(b'draft')
    (desk / 'records' / 'PO-OP3-761').mkdir(parents=True)
    for name in ('purchase-order.csv', 'dock-count.csv'):
        (desk / 'records' / 'PO-OP3-761' / name).write_bytes(b'x')
    (desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 9,
                                                'mailpit_http': 'http://127.0.0.1:9'}), encoding='utf-8')
    (desk / '.start').mkdir()
    (desk / '.start' / 'start-report.json').write_text(json.dumps({
        'started_at': 1795000000.0, 'finished_at': 1795000300.0,
        'owner_key': HOME.replace('\\', '/') + '/.ethos-owner/key', 'replies': {'worker': 'private reply text'},
        'readback': {'x': 'leaky'}, 'run_final': {'enabled': False, 'owner_hold': True, 'reason': 'private reason'},
        'steps': ['Owner controls'], 'ready': True}), encoding='utf-8')
    return desk


class Redaction(unittest.TestCase):
    def test_home_and_user_in_every_spelling(self):
        r = red()
        for text in (HOME + '\\x', HOME.replace('\\', '/') + '/x', HOME.replace('\\', '\\\\') + '\\\\x',
                     'c:\\users\\ZED_TESTER\\x', '/c/Users/zed_tester/x', 'login zed_tester ok'):
            out = r.text(text)
            self.assertNotIn(USER, out.lower(), text)
        self.assertIn('<home>', r.text(HOME + '\\x'))
        self.assertIn('<user>', r.text('login zed_tester ok'))

    def test_key_like_values_dropped(self):
        r = red()
        out = r.text('OPENROUTER_API_KEY=abc123 and "GH_TOKEN": "tok" and DB_PASSWORD: hunter2 X_SECRET=\'s\' Y_CREDENTIALS=c')
        for secret in ('abc123', '"tok"', 'hunter2', "'s'", '=c'):
            self.assertNotIn(secret, out)
        self.assertIn('OPENROUTER_API_KEY', out)
        self.assertIn('"GH_TOKEN": "<redacted>"', out)

    def test_json_stays_valid_after_redaction(self):
        text = r.text(json.dumps({'SOME_KEY': 12345, 'ok': 'fine'})) if (r := red()) else ''
        self.assertEqual(json.loads(text)['ok'], 'fine')

    def test_sk_bearer_and_long_runs(self):
        r = red()
        run = 'A1b2' * 12
        out = r.text(f'sk-live1234567890abcdef Bearer eyJhbGciOi.abc_def-1 key={run} {run} token')
        self.assertNotIn('sk-live', out)
        self.assertNotIn('eyJhbGciOi', out)
        self.assertNotIn(run, out)
        self.assertEqual(r.text('a 64 hex digest ' + 'ab' * 32), 'a 64 hex digest ' + 'ab' * 32)

    def test_leaks_detected(self):
        r = red()
        self.assertTrue(r.leaks('x ' + HOME + ' y'))
        self.assertTrue(r.leaks('Zed_Tester'))
        self.assertEqual(r.leaks('<home> <user>'), [])


class NoDesk(unittest.TestCase):
    def test_unknown_fallbacks_and_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'diag'
            data, leaks = diagnose.build(Path(tmp) / 'no-desk', out, red=red())
            self.assertEqual(leaks, [])
            for key in ('source', 'versions', 'prerequisites', 'timings', 'outcome', 'route_observed',
                        'observation', 'unattended', 'failures', 'evidence_hashes'):
                self.assertIn(key, data)
            t, o = data['timings'], data['outcome']
            for key in ('setup_seconds', 'check_seconds', 'start_to_ready_seconds', 'trigger_utc', 'report_saved_utc',
                        'reply_destination_utc', 'task_closed_utc', 'trigger_to_report_seconds',
                        'trigger_to_reply_seconds', 'trigger_to_task_close_seconds'):
                self.assertEqual(t[key], UNKNOWN, key)
            self.assertEqual(t['stop']['state'], UNKNOWN)
            self.assertFalse(o['report_present'])
            self.assertEqual(o['one_threaded_reply']['value'], UNKNOWN)
            self.assertEqual(o['mailpit']['total'], UNKNOWN)
            self.assertEqual(data['route_observed'], UNKNOWN)
            self.assertEqual(data['unattended'], UNKNOWN)
            self.assertEqual(data['source']['harness'], 'hermes')
            self.assertTrue((out / 'diagnostics.json').is_file() and (out / 'diagnostics.md').is_file())
            self.assertEqual(set(data['evidence_hashes']), {'monitor-status.json'})


class SyntheticDesk(unittest.TestCase):
    def run_build(self, tmp, **kw):
        desk = make_desk(Path(tmp), kw.pop('reply_ok', True))
        out = Path(tmp) / 'diag'
        data, leaks = diagnose.build(desk, out, red=red(), **kw)
        self.assertEqual(leaks, [])
        return desk, out, data

    def test_timings_outcome_and_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            diagnose.versions, diagnose.prerequisites = REAL
            try:
                desk, out, data = self.run_build(tmp)
            finally:
                setUpModule()
            t, o = data['timings'], data['outcome']
            self.assertEqual(t['start_to_ready_seconds'], 300.0)
            self.assertEqual(t['trigger_utc'], '2026-11-29T10:00:00Z')
            self.assertEqual(t['trigger_to_reply_seconds'], 300.0)
            # no recorded report time exists: the file time is only a hint and feeds no figure
            self.assertEqual(t['report_saved_utc'], UNKNOWN)
            self.assertEqual(t['trigger_to_report_seconds'], UNKNOWN)
            self.assertNotEqual(t['report_file_mtime_utc_hint'], UNKNOWN)
            self.assertNotIn(t['report_file_mtime_utc_hint'], (out / 'diagnostics.md').read_text(encoding='utf-8'))
            start_copy = json.loads((out / 'start-report.json').read_text(encoding='utf-8'))
            self.assertEqual(start_copy['run_final'], {'enabled': False, 'owner_hold': True})
            for secret in ('private reply text', 'leaky', 'private reason', 'owner_key', '.ethos-owner'):
                self.assertNotIn(secret, json.dumps(start_copy))
            self.assertEqual(t['trigger_to_task_close_seconds'], 360.0)
            self.assertEqual(t['stop']['state'], 'stopped (owner hold)')
            self.assertTrue(o['report_present'])
            self.assertEqual(o['report_sha256'], hashlib.sha256(b'report text').hexdigest())
            self.assertEqual(o['ledger_reply_state'], 'sent')
            self.assertEqual(o['ledger_destination_count'], 1)
            self.assertEqual(o['mailpit']['total'], UNKNOWN)  # closed port: never a guess
            self.assertEqual(len(o['run_report_rows']), 1)
            self.assertEqual(set(data['evidence_hashes']), {'start-report.json', 'monitor-status.json', 'run-report.csv'})
            for name, digest in data['evidence_hashes'].items():
                self.assertEqual(hashlib.sha256((out / name).read_bytes()).hexdigest(), digest)
            self.assertFalse(any('body-must-not-be-copied' in p.read_text(encoding='utf-8')
                                 for p in out.iterdir() if p.is_file()))
            self.assertNotIn(USER, (out / 'start-report.json').read_text(encoding='utf-8').lower())
            print('\n' + (out / 'diagnostics.md').read_text(encoding='utf-8'))

    def test_one_threaded_reply_only_on_checker_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, data = self.run_build(tmp)
            self.assertEqual(data['outcome']['one_threaded_reply']['run_report_reply_status'], 'sent')
            r = data['outcome']['one_threaded_reply']
            self.assertEqual((r['value'], r['sample_check_exit']), (True, 0))
        with tempfile.TemporaryDirectory() as tmp:
            desk = make_desk(Path(tmp))
            (desk / 'output' / 'replies' / '000001.eml').unlink()  # the sample checker no longer finds a finished run
            _, _ = diagnose.build(desk, Path(tmp) / 'd', red=red())
            self.assertEqual(json.loads((Path(tmp) / 'd' / 'diagnostics.json').read_text(encoding='utf-8'))
                             ['outcome']['one_threaded_reply']['value'], UNKNOWN)
        with tempfile.TemporaryDirectory() as tmp:
            _, _, data = self.run_build(tmp, reply_ok=False)
            self.assertIs(data['outcome']['one_threaded_reply']['value'], False)

    def test_route_and_unattended(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, data = self.run_build(tmp, route='assisted', observed=['watched all steps'], assisted=[])
            self.assertEqual(data['route_observed'], 'assisted')
            self.assertIs(data['unattended'], False)  # a non-native route is never unattended
        with tempfile.TemporaryDirectory() as tmp:
            _, _, data = self.run_build(tmp, route='native', observed=['x'], assisted=[])
            self.assertEqual(data['unattended'], UNKNOWN)  # empty assisted notes do not count as unattended
            self.assertEqual(data['observation']['covered'], ['x'])
        with tempfile.TemporaryDirectory() as tmp:
            _, _, data = self.run_build(tmp, route='native', watched=True)
            self.assertIs(data['unattended'], True)
        with tempfile.TemporaryDirectory() as tmp:
            _, _, data = self.run_build(tmp, route='assisted', watched=True, assisted=['typed the key'])
            self.assertIs(data['unattended'], False)


class Review(unittest.TestCase):
    def test_recorded_report_time_feeds_the_figure(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk = make_desk(Path(tmp))
            path = desk / 'output' / 'receiving-ledger.json'
            ledger = json.loads(path.read_text(encoding='utf-8'))
            ledger['shipments']['SH-1']['submissions'][0]['report_at'] = '2026-11-29T10:03:00+00:00'
            path.write_text(json.dumps(ledger), encoding='utf-8')
            t = diagnose.timings(desk, [])
            self.assertEqual((t['report_saved_utc'], t['trigger_to_report_seconds']), ('2026-11-29T10:03:00Z', 180.0))

    def test_password_and_authorization_fields(self):
        r = red()
        out = r.text(json.dumps({'password': 'hunter2', 'Authorization': 'Bearer abc.def', 'apikey': 'k1',
                                 'db_passphrase': 'pp', 'auth': 'a b c'}))
        for secret in ('hunter2', 'abc.def', 'k1', '"pp"', 'a b c'):
            self.assertNotIn(secret, out)
        self.assertEqual(set(json.loads(out)), {'password', 'Authorization', 'apikey', 'db_passphrase', 'auth'})
        self.assertNotIn('visible-secret', r.text('SOME_SECRET=visible-secret'))

    def test_short_hex_like_user_name_not_matched_inside_digests(self):
        r = diagnose.Redactor('C:\\Users\\cafe', ['cafe'])
        digest = 'deadbeef' + 'cafe' + 'f00d' * 4
        self.assertEqual(r.text('sha ' + digest), 'sha ' + digest)
        self.assertEqual(r.leaks(digest), [])
        self.assertEqual(r.text('login cafe ok'), 'login <user> ok')
        self.assertEqual(r.text('C:\\Users\\cafe\\x'), '<home>\\x')
        self.assertTrue(r.leaks('login cafe ok'))

    def test_unattended_follows_the_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            for route, watched, want in (('assisted', True, False), ('scripted', True, False), (UNKNOWN, True, UNKNOWN),
                                         ('native', False, UNKNOWN), ('native', True, True)):
                data, _ = diagnose.build(Path(tmp) / 'none', Path(tmp) / 'o', red=red(), route=route, watched=watched)
                self.assertEqual(data['unattended'], want, (route, watched))

    def test_non_object_json_does_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk = make_desk(Path(tmp))
            for rel in ('current-objectives.json', 'inbox/000001/source.json', 'output/receiving-ledger.json',
                        '.start/start-report.json'):
                (desk / rel).write_text('[1, 2]', encoding='utf-8')
            data, leaks = diagnose.build(desk, Path(tmp) / 'o', red=red())
            self.assertEqual((leaks, data['timings']['trigger_utc']), ([], UNKNOWN))

    def test_mailpit_get_bypasses_proxies(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            desk = make_desk(Path(tmp))
            seen = []
            real = diagnose.urllib.request.build_opener

            def spy(*handlers):
                seen.extend(handlers)
                return real(*handlers)
            with mock.patch.object(diagnose.urllib.request, 'build_opener', spy):
                diagnose.mailpit_counts(desk)
            self.assertTrue(any(isinstance(h, diagnose.urllib.request.ProxyHandler) and h.proxies == {} for h in seen))

    def test_monitor_status_is_an_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk = Path(tmp)
            (desk / '.monitor').mkdir()
            (desk / '.monitor' / 'supervisor.json').write_text(json.dumps({'state': 'running', 'pid': 7, 'cmd': 'SECRET stuff'}))
            (desk / '.monitor' / 'monitor.json').write_text(json.dumps({'state': 'running', 'records': {'a': 1}, 'x': 'y'}))
            got = diagnose.monitor_status(desk)
            self.assertEqual(got['supervisor'], {'state': 'running', 'pid': 7})
            self.assertEqual(got['monitor'], {'state': 'running', 'record_count': 1})


class Failures(unittest.TestCase):
    def test_categories_exit_codes_hashes_and_no_raw_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'setup.log'
            body = ('[1/6] Python 3.14 ok\n[3/6] Hermes 0.23.4 ok\n[4/6] Docker running ok\n'
                    'SETUP FAILED at step "Mailpit": port 8025 busy OPENROUTER_API_KEY=sk-secretvalue123\n'
                    'Traceback (most recent call last):\n  File "' + HOME + '\\x.py"\nsetup exited with code 1\n')
            log.write_bytes(body.encode())
            info = diagnose.log_info(log)
            self.assertEqual(info['sha256'], hashlib.sha256(body.encode()).hexdigest())
            self.assertEqual(info['exit_code'], 1)
            self.assertEqual(info['failure_count'], 2)
            self.assertEqual(info['failures'][0], {'category': 'mailpit', 'phase': 'mailpit'})
            self.assertEqual(info['failures'][1]['phase'], 'docker')
            self.assertNotIn('secretvalue', json.dumps(info))
            self.assertNotIn('8025', json.dumps(info))
            out = Path(tmp) / 'diag'
            data, leaks = diagnose.build(Path(tmp) / 'none', out, [log], red=red())
            text = (out / 'diagnostics.json').read_text(encoding='utf-8') + (out / 'diagnostics.md').read_text(encoding='utf-8')
            self.assertNotIn('port 8025', text)
            self.assertNotIn('x.py', text)
            self.assertEqual(leaks, [])

    def test_missing_log_is_unknown(self):
        info = diagnose.log_info(Path('does-not-exist.log'))
        self.assertEqual((info['sha256'], info['exit_code']), (UNKNOWN, UNKNOWN))

    def test_failure_list_capped(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'a.log'
            log.write_text('ERROR x\n' * 500, encoding='utf-8')
            info = diagnose.log_info(log)
            self.assertEqual((len(info['failures']), info['failure_count']), (200, 500))


class SelfCheck(unittest.TestCase):
    def test_catches_a_leak_and_removes_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'bad.txt').write_text('path ' + HOME + '\\x', encoding='utf-8')
            (out / 'good.txt').write_text('<home>', encoding='utf-8')
            bad = diagnose.self_check(red(), out)
            self.assertEqual([name for name, _ in bad], ['bad.txt'])
            self.assertFalse((out / 'bad.txt').exists())
            self.assertTrue((out / 'good.txt').exists())

    def test_build_fails_loudly_when_redaction_is_broken(self):
        class Broken(diagnose.Redactor):
            def text(self, text):
                return text
        with tempfile.TemporaryDirectory() as tmp:
            desk = make_desk(Path(tmp))
            (desk / '.start' / 'start-report.json').write_text(json.dumps({'steps': ['at ' + HOME]}), encoding='utf-8')
            _, leaks = diagnose.build(desk, Path(tmp) / 'diag', red=Broken(HOME, [USER]))
            self.assertTrue(leaks)
            self.assertEqual(diagnose.main.__name__, 'main')

    def test_cli_refuses_out_inside_desk(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(diagnose.main(['--desk', tmp, '--out', str(Path(tmp) / 'out')]), 2)


if __name__ == '__main__':
    unittest.main()
