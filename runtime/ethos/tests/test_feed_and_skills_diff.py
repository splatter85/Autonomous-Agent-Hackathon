"""tools/feed.py (paced feeder) and tools/skills_diff.py. Temp folders and a fake SMTP only; no desk, Mailpit,
Hermes or live path is touched (the live paths are pointed at throwaway folders)."""
import contextlib
import importlib.util
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


feed = load('feed_under_test', REPO / 'tools' / 'feed.py')
skills_diff = load('skills_diff_under_test', REPO / 'tools' / 'skills_diff.py')
ECH5 = 'docs/campaigns/ETHOS-CONVERGENCE-HARDENING/ech5/fixtures'
SCHEDULE = {
    'records': [{'source': 'checks/operator/quote-case/owner-records', 'po': 'PO-OP2-731'}],
    'items': [
        {'at_seconds': 0, 'kind': 'smtp', 'label': 'one', 'source': f'{ECH5}/common/judge/hermes-source.eml'},
        {'at_seconds': 60, 'kind': 'drop', 'label': 'two', 'source': 'checks/operator/quote-case/desk-drop'},
        {'at_seconds': 120, 'kind': 'smtp', 'label': 'three', 'compose': 'ech5',
         'source': f'{ECH5}/C05-04a/packing-slip.csv'},
    ]}


class FakeClock:
    def __init__(self, on_sleep=None):
        self.now, self.on_sleep = 1000.0, on_sleep

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += max(seconds, 1)
        if self.on_sleep:
            self.on_sleep(self)


class FeedBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        live = self.root / 'live'
        for name, value in (('LIVE_DESK', live / 'agentware-v15-receiving'), ('LIVE_HERMES_HOME', live / 'hermes'),
                            ('LIVE_OWNER_HOME', live / '.ethos-owner')):
            patch = mock.patch.object(feed.ech8, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.desk = self.root / 'desk'
        self.desk.mkdir()
        self.mail({'smtp_host': '127.0.0.1', 'smtp_port': 21025, 'mailpit_http': 'http://127.0.0.1:28025'})
        (self.desk / '.inbox-watch.json').write_text(json.dumps({'mailbox': 'receiving@agentware.test'}))
        self.hold(False)
        self.schedule = self.root / 'schedule.json'
        self.schedule.write_text(json.dumps(SCHEDULE))
        self.log = self.root / 'feed.jsonl'
        self.sent = []

    def mail(self, data):
        (self.desk / 'mail.json').write_text(json.dumps(data))

    def hold(self, value):
        (self.desk / 'current-objectives.json').write_text(json.dumps({'run': {'enabled': True, 'owner_hold': value}}))

    def deliver(self, host, port, sender, recipients, data):
        self.sent.append((host, port, sender, recipients, data))
        return {}

    def run_feed(self, clock=None, dry=False, deliver=None, desk=None):
        clock = clock or FakeClock()
        with mock.patch.object(feed.ech8, 'smtp_deliver', deliver or self.deliver), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = feed.run(desk or self.desk, self.schedule, self.log, dry, clock=clock.time, sleep=clock.sleep)
        return code, out.getvalue()

    def rows(self):
        return feed.read_log(self.log)


class FeedTest(FeedBase):
    def test_sends_each_item_once_at_its_time_with_fresh_headers_and_unchanged_body(self):
        code, _ = self.run_feed()
        self.assertEqual(code, 0)
        self.assertEqual(len(self.sent), 2)
        host, port, sender, recipients, data = self.sent[0]
        self.assertEqual((host, port, sender, recipients), ('127.0.0.1', 21025, 'p3-supplier@agentware.test',
                                                            ['receiving@agentware.test']))
        original = (REPO / ECH5 / 'common/judge/hermes-source.eml').read_bytes()
        self.assertNotIn(b'<p3-judge-sample@agentware.test>', data)
        self.assertIn(b'Message-ID: <feed-one-', data)
        self.assertEqual(re.split(rb'\r?\n\r?\n', data, maxsplit=1)[1],
                         re.split(rb'\r?\n\r?\n', original, maxsplit=1)[1])
        drop = self.desk / 'desk-drop' / 'two.ready'
        self.assertEqual((drop / 'ticket.md').read_bytes(),
                         (REPO / 'checks/operator/quote-case/desk-drop/ticket.md').read_bytes())
        self.assertFalse((self.desk / 'desk-drop' / 'two.staging').exists())
        self.assertTrue((self.desk / 'records' / 'PO-OP2-731' / 'purchase-order.csv').is_file())
        results = [(r['label'], r['result']) for r in self.rows() if r.get('result')]
        self.assertEqual(results, [('one', 'pending'), ('one', 'sent'), ('two', 'pending'), ('two', 'dropped'),
                                   ('three', 'pending'), ('three', 'sent')])
        planned = [r['planned_at_seconds'] for r in self.rows() if r.get('result') == 'sent']
        self.assertEqual(planned, [0, 120])

    def test_a_restart_never_resends_a_logged_item(self):
        def stop_after_first(clock):
            if self.sent:
                self.hold(True)
        self.assertEqual(self.run_feed(FakeClock(stop_after_first))[0], 2)
        self.assertEqual(len(self.sent), 1)
        self.hold(False)
        code, out = self.run_feed()
        self.assertEqual(code, 0)
        self.assertIn('skip one', out)
        self.assertEqual(len(self.sent), 2)  # "three" only; "one" is never resent and "two" was a drop
        self.assertEqual(sum(1 for r in self.rows() if r.get('result') == 'sent' and r['label'] == 'one'), 1)
        self.assertEqual(self.rows()[-1]['event'], 'finished')
        self.assertTrue(any(r.get('event') == 'restart' for r in self.rows()))
        self.sent.clear()
        self.assertEqual(self.run_feed()[0], 0)
        self.assertEqual(self.sent, [])

    def test_a_crash_mid_send_counts_as_sent_and_a_refused_connection_is_retried(self):
        self.log.write_text(json.dumps({'event': 'start', 'started_at': 0}) + '\n'
                            + json.dumps({'label': 'one', 'result': 'pending'}) + '\n{"torn')

        def not_sent(*args):
            raise feed.ech8.SmtpNotSent('could not connect')
        with self.assertRaises(feed.FeedError):
            self.run_feed(deliver=not_sent)  # "one" pending -> skipped; "two" dropped; "three" not sent
        self.assertEqual([r['result'] for r in self.rows() if r.get('label') == 'three'], ['pending', 'not-sent'])
        self.assertEqual(self.run_feed()[0], 0)
        self.assertEqual([s[2] for s in self.sent], ['p3-supplier@agentware.test'])  # only "three", once
        self.assertEqual(len(self.sent), 1)

    def test_an_uncertain_send_is_never_resent(self):
        def uncertain(*args):
            raise feed.ech8.SmtpUncertain('SMTPServerDisconnected')
        self.assertEqual(self.run_feed(deliver=uncertain)[0], 0)
        self.assertEqual(self.run_feed()[0], 0)
        self.assertEqual(self.sent, [])

    def test_stop_halts_sending_and_the_flag_is_only_read(self):
        self.hold(True)
        before = (self.desk / 'current-objectives.json').read_bytes()
        code, out = self.run_feed()
        self.assertEqual((code, self.sent), (2, []))
        self.assertIn('STOP', out)
        self.assertEqual((self.desk / 'current-objectives.json').read_bytes(), before)
        (self.desk / 'current-objectives.json').write_text('{not json')
        self.assertEqual(self.run_feed()[0], 2)
        self.assertEqual(self.sent, [])

    def test_stop_while_waiting_stops_before_the_next_item(self):
        def stop_later(clock):
            if clock.now > 1030:
                self.hold(True)
        self.assertEqual(self.run_feed(FakeClock(stop_later))[0], 2)
        self.assertEqual(len(self.sent), 1)
        self.assertFalse((self.desk / 'desk-drop' / 'two.ready').exists())
        self.assertEqual(self.rows()[-1]['event'], 'stopped')

    def test_dry_run_sends_copies_and_logs_nothing(self):
        code, out = self.run_feed(dry=True)
        self.assertEqual(code, 0)
        self.assertEqual(self.sent, [])
        self.assertFalse(self.log.exists())
        self.assertFalse((self.desk / 'records').exists())
        self.assertFalse((self.desk / 'desk-drop').exists())
        self.assertIn('would send', out)

    def test_ctrl_c_stops_and_logs(self):
        def interrupt(clock):
            raise KeyboardInterrupt
        self.assertEqual(self.run_feed(FakeClock(interrupt))[0], 130)
        self.assertEqual(self.rows()[-1]['event'], 'interrupted')

    def test_live_desk_ports_and_remote_smtp_are_refused(self):
        live = feed.ech8.LIVE_DESK
        live.mkdir(parents=True)
        for desk in (live, live / 'inner', self.root / 'other' / 'agentware-v15-receiving'):
            desk.mkdir(parents=True, exist_ok=True)
            with self.assertRaises(feed.FeedError):
                self.run_feed(desk=desk)
        for mail in ({'smtp_host': '127.0.0.1', 'smtp_port': 57394, 'mailpit_http': 'http://127.0.0.1:28025'},
                     {'smtp_host': '127.0.0.1', 'smtp_port': 21025, 'mailpit_http': 'http://127.0.0.1:57395'},
                     {'smtp_host': 'mail.example.test', 'smtp_port': 25}):
            self.mail(mail)
            with self.assertRaises(feed.FeedError):
                self.run_feed()
        self.assertEqual(self.sent, [])
        self.mail({'smtp_host': '127.0.0.1', 'smtp_port': 21025})
        self.log = self.desk / 'feed.jsonl'
        with self.assertRaises(feed.FeedError):
            self.run_feed()

    def test_a_changed_or_unpinned_fixture_and_bad_schedules_are_refused(self):
        bad = dict(SCHEDULE, items=[dict(SCHEDULE['items'][0], kind='trap')])
        self.schedule.write_text(json.dumps(bad))
        with self.assertRaises(feed.FeedError):
            self.run_feed()
        dup = dict(SCHEDULE, items=[SCHEDULE['items'][0], dict(SCHEDULE['items'][1], label='ONE')])
        self.schedule.write_text(json.dumps(dup))
        with self.assertRaises(feed.FeedError):
            self.run_feed()
        with mock.patch.object(feed.hashlib, 'sha256') as digest:
            digest.return_value.hexdigest.return_value = '0' * 64
            with self.assertRaises(feed.FeedError):
                feed.pinned(REPO / 'checks/operator/quote-case/desk-drop/ticket.md')

    def test_the_shipped_schedule_dry_runs_and_names_no_trap_or_answer_files(self):
        self.schedule = REPO / 'tools' / 'feed-schedules' / 'gauntlet-20m-hermes.json'
        code, out = self.run_feed(dry=True)
        self.assertEqual(code, 0)
        data = json.loads(self.schedule.read_text())
        self.assertEqual(data['official_slots'], [])
        self.assertEqual(len(data['slots']), 10)
        sources = ' '.join(i['source'] for i in data['items']) + ' '.join(r['source'] for r in data['records'])
        for word in ('trap', 'key', 'expected', 'selftest'):
            self.assertNotIn(word, sources.lower())
        self.assertIn('UNSUPPORTED slots', out)


class FeedSafetyTest(FeedBase):
    def test_a_second_feeder_on_the_same_log_is_refused_while_the_first_holds_the_lock(self):
        with feed.feed_lock(self.log):
            with self.assertRaises(feed.LockHeld) as caught:
                self.run_feed()
            self.assertIn('another feeder is running', str(caught.exception))
        self.assertEqual(self.sent, [])
        self.assertEqual(self.run_feed()[0], 0)  # released: a later run proceeds
        self.assertEqual(len(self.sent), 2)

    def test_a_row_written_by_another_feeder_is_seen_before_the_pending_row(self):
        def other_feeder_sends_three(clock):
            if len(self.sent) == 1 and not any(r.get('label') == 'three' for r in self.rows()):
                feed.append(self.log, label='three', result='sent')
        self.assertEqual(self.run_feed(FakeClock(other_feeder_sends_three))[0], 0)
        self.assertEqual(len(self.sent), 1)  # "three" was not sent again
        self.assertEqual([r['result'] for r in self.rows() if r.get('label') == 'three'], ['sent'])

    def test_any_done_row_blocks_a_label_even_if_not_sent_follows(self):
        rows = [{'label': 'one', 'result': 'pending'}, {'label': 'one', 'result': 'not-sent'},
                {'label': 'two', 'result': 'not-sent'}]
        self.assertEqual(feed.finished_labels(rows), {'one': 'pending'})
        self.log.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        self.assertEqual(self.run_feed()[0], 0)
        self.assertEqual(len(self.sent), 1)  # "three" only; "one" stays blocked
        self.assertTrue((self.desk / 'desk-drop' / 'two.ready').is_dir())  # "two" was only not-sent: retried

    def test_a_torn_last_line_is_ended_before_the_next_row(self):
        self.log.write_text(json.dumps({'label': 'one', 'result': 'pending'}) + '\n{"label": "two", "res')
        feed.append(self.log, label='x', result='not-sent')
        lines = self.log.read_text().split('\n')
        self.assertEqual((json.loads(lines[2])['label'], json.loads(lines[2])['result']), ('x', 'not-sent'))
        self.assertEqual([r['label'] for r in feed.read_log(self.log)], ['one', 'x'])

    def test_a_drop_that_fails_before_publishing_is_not_sent_and_cleaned(self):
        real = feed.ech8.drop_ready

        def fail_before_rename(drop, name, files):
            (drop / (name[:-6] + '.staging')).mkdir(parents=True)
            raise OSError('disk full')
        with mock.patch.object(feed.ech8, 'drop_ready', fail_before_rename), self.assertRaises(feed.FeedError):
            self.run_feed()
        self.assertEqual([r['result'] for r in self.rows() if r.get('label') == 'two'], ['pending', 'not-sent'])
        self.assertEqual(list((self.desk / 'desk-drop').iterdir()), [])
        with mock.patch.object(feed.ech8, 'drop_ready', real):
            self.assertEqual(self.run_feed()[0], 0)
        self.assertTrue((self.desk / 'desk-drop' / 'two.ready').is_dir())

    def test_an_unclear_drop_stays_pending(self):
        def renamed_then_failed(drop, name, files):
            (drop / name).mkdir(parents=True)
            raise OSError('lost')
        with mock.patch.object(feed.ech8, 'drop_ready', renamed_then_failed), self.assertRaises(feed.FeedError):
            self.run_feed()
        self.assertEqual([r['result'] for r in self.rows() if r.get('label') == 'two'], ['pending'])
        self.assertEqual(feed.finished_labels(self.rows()).get('two'), 'pending')

    def test_non_finite_times_and_bad_input_fail_cleanly(self):
        for at in (float('nan'), float('inf')):
            self.schedule.write_text(json.dumps({'items': [dict(SCHEDULE['items'][0], at_seconds=at)]}))
            with self.assertRaises(feed.FeedError):
                self.run_feed()
        self.schedule.write_bytes(b'\xff\xfe not utf-8')
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(feed.main(['--desk', str(self.desk), '--schedule', str(self.schedule),
                                        '--log', str(self.log)]), 1)
        self.assertIn('FEED FAILED', err.getvalue())


make_jobs = load('make_jobs_under_test', REPO / 'tools' / 'make_jobs.py')
SALT ='00112233445566778899aabbccddeeff'  # an explicit test salt; real runs draw a secret one


class MakeJobsTest(FeedBase):
    def generate(self, seed=11, count=10):
        jobs, expected = make_jobs.make_jobs(seed, count, 'kestrel-fasteners.test', 'receiving@agentware.test', SALT)
        out, exp = self.root / 'jobs', self.root / 'private' / 'expected.json'
        make_jobs.write(out, exp, self.desk, jobs, expected)
        return out, exp, expected

    def test_jobs_are_distinct_cover_the_mix_and_repeat_from_the_seed(self):
        jobs, expected = make_jobs.make_jobs(11, 10, 'kestrel-fasteners.test', 'r@agentware.test', SALT)
        self.assertEqual((jobs, expected), make_jobs.make_jobs(11, 10, 'kestrel-fasteners.test', 'r@agentware.test', SALT))
        other, _ = make_jobs.make_jobs(12, 10, 'kestrel-fasteners.test', 'r@agentware.test', SALT)
        self.assertNotEqual(jobs, other)
        rows = expected['jobs'].values()
        self.assertEqual(len({r['po'] for r in rows}), 10)
        self.assertEqual(len({r['shipment'] for r in rows}), 10)
        self.assertEqual({r['situation'] for r in rows}, set(make_jobs.SITUATIONS))
        self.assertEqual({r['route'] for r in rows}, {'smtp', 'drop'})
        exact = [r for r in rows if r['situation'] == 'exact-match']
        self.assertFalse(any(i['differs'] for r in exact for i in r['items']))
        self.assertTrue(all(any(i['differs'] for i in r['items']) for r in rows
                            if r['situation'] not in ('exact-match', 'unit-of-measure')))
        uom = [i for r in rows if r['situation'] == 'unit-of-measure' for i in r['items'] if i['slip_uom'] == 'PK']
        self.assertTrue(uom and all(i['units_per_pack'] > 1 and not i['differs'] for i in uom))

    def test_the_seed_alone_does_not_reproduce_ids_or_the_situation_mapping(self):
        _, a = make_jobs.make_jobs(2611, 10, 'kestrel-fasteners.test', 'r@agentware.test', SALT)
        _, b = make_jobs.make_jobs(2611, 10, 'kestrel-fasteners.test', 'r@agentware.test', 'ff' * 16)
        self.assertTrue({r['po'] for r in a['jobs'].values()}.isdisjoint(r['po'] for r in b['jobs'].values()))
        mapping = [[r['situation'] for r in x['jobs'].values()] for x in
                   (make_jobs.make_jobs(2611, 10, 'kestrel-fasteners.test', 'r@agentware.test', f'{n:032x}')[1]
                    for n in range(1, 6))]
        self.assertGreater(len({tuple(m) for m in mapping}), 1)
        self.assertEqual(a['salt'], SALT)
        with self.assertRaises(make_jobs.JobError):
            make_jobs.make_jobs(2611, 10, 'kestrel-fasteners.test', 'r@agentware.test', '')

    def test_the_cli_draws_a_new_salt_needs_a_desk_and_keeps_the_salt_out_of_the_jobs(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            make_jobs.main(['--seed', '1', '--out', str(self.root / 'j0'), '--expected', str(self.root / 'e0.json')])
        pos = []
        for n in (1, 2):
            out, exp = self.root / f'j{n}', self.root / 'private' / f'e{n}.json'
            with contextlib.redirect_stdout(io.StringIO()) as printed:
                self.assertEqual(make_jobs.main(['--seed', '2611', '--count', '3', '--out', str(out),
                                                 '--expected', str(exp), '--desk', str(self.desk)]), 0)
            data = json.loads(exp.read_text())
            self.assertNotIn(data['salt'], printed.getvalue())
            for path in out.rglob('*'):
                if path.is_file():
                    self.assertNotIn(data['salt'].encode(), path.read_bytes())
            pos.append({r['po'] for r in data['jobs'].values()})
        self.assertTrue(pos[0].isdisjoint(pos[1]))

    def test_live_desk_and_live_hermes_home_are_refused(self):
        jobs, expected = make_jobs.make_jobs(1, 1, 'kestrel-fasteners.test', 'r@agentware.test', SALT)
        live = self.root / 'live'
        with mock.patch.object(make_jobs, 'LIVE_DESK', live / 'agentware-v15-receiving'), \
                mock.patch.object(make_jobs, 'LIVE_HERMES_HOME', live / 'hermes'):
            for out, exp in ((live / 'agentware-v15-receiving' / 'jobs', self.root / 'e.json'),
                             (self.root / 'j', live / 'hermes' / 'e.json'),
                             (self.root / 'j', live / 'agentware-v15-receiving' / 'e.json')):
                with self.assertRaises(make_jobs.JobError):
                    make_jobs.write(out, exp, self.desk, jobs, expected)

    def test_expected_outcomes_stay_out_of_the_inputs_and_the_desk(self):
        out, exp, expected = self.generate()
        self.assertFalse(make_jobs.inside(exp, out) or make_jobs.inside(exp, self.desk))
        words = (b'situation', b'differs', b'ordered_each', b'short-shipment', b'exact-match', b'expected')
        for path in out.rglob('*'):
            if path.is_file():
                data = path.read_bytes()
                for word in words:
                    self.assertNotIn(word, data, f'{path.name} holds {word!r}')
        jobs, expected = make_jobs.make_jobs(11, 2, 'kestrel-fasteners.test', 'r@agentware.test', SALT)
        for bad_out, bad_exp in ((self.root / 'o1', self.root / 'o1' / 'expected.json'),
                                 (self.root / 'o2', self.desk / 'expected.json'),
                                 (self.desk / 'jobs', self.root / 'e3.json'),
                                 (REPO / 'tmp-jobs', self.root / 'e4.json'),
                                 (out, self.root / 'e5.json')):
            with self.assertRaises(make_jobs.JobError):
                make_jobs.write(bad_out, bad_exp, self.desk, jobs, expected)
            self.assertFalse(bad_exp.exists())
        self.assertFalse((REPO / 'tmp-jobs').exists())
        with self.assertRaises(make_jobs.JobError):
            make_jobs.make_jobs(1, 2, 'Not A Domain', 'r@agentware.test', SALT)

    def test_the_feeder_sends_generated_jobs_and_refuses_a_changed_one(self):
        out, _, expected = self.generate(count=2)
        self.schedule.write_text(json.dumps({'items': [
            {'at_seconds': 0, 'kind': 'job', 'label': 'g1', 'job': 'job-01'},
            {'at_seconds': 60, 'kind': 'job', 'label': 'g2', 'job': 'job-02'}]}))
        with self.assertRaises(feed.FeedError):
            self.run_feed()  # no --jobs
        clock = FakeClock()
        with mock.patch.object(feed.ech8, 'smtp_deliver', self.deliver), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(feed.run(self.desk, self.schedule, self.log, False, clock=clock.time,
                                      sleep=clock.sleep, jobs=out), 0)
        for job_id, row in expected['jobs'].items():
            for name in ('purchase-order.csv', 'dock-count.csv'):
                self.assertEqual((self.desk / 'records' / row['po'] / name).read_bytes(),
                                 (out / job_id / 'records' / name).read_bytes())
        routes = [r['route'] for r in expected['jobs'].values()]
        self.assertEqual(len(self.sent), routes.count('smtp'))
        for host, port, sender, recipients, data in self.sent:
            self.assertEqual((sender, recipients), ('dispatch@kestrel-fasteners.test', ['receiving@agentware.test']))
            self.assertIn(b'Message-ID: <feed-g', data)
        drops = sorted(p.name for p in (self.desk / 'desk-drop').iterdir()) if routes.count('drop') else []
        self.assertEqual(len(drops), routes.count('drop'))
        self.assertEqual(sorted(r['result'] for r in self.rows() if r.get('result') not in (None, 'pending')),
                         sorted('sent' if r == 'smtp' else 'dropped' for r in routes))
        (out / 'job-01' / 'records' / 'dock-count.csv').write_text('changed')
        self.log = self.root / 'feed-2.jsonl'
        with self.assertRaises(feed.FeedError):
            feed.run(self.desk, self.schedule, self.log, True, jobs=out)

    def test_the_native_schedule_names_ten_jobs_two_minutes_apart(self):
        data = json.loads((REPO / 'tools/feed-schedules/gauntlet-20m-hermes-native.json').read_text())
        self.assertEqual([i['at_seconds'] for i in data['items']], list(range(0, 1200, 120)))
        self.assertEqual({i['kind'] for i in data['items']}, {'job'})
        self.assertEqual(len({i['job'] for i in data['items']}), 10)
        out, _, _ = self.generate(seed=data['pins']['seed'], count=data['pins']['count'])
        self.schedule = REPO / 'tools/feed-schedules/gauntlet-20m-hermes-native.json'
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(feed.run(self.desk, self.schedule, self.log, True, jobs=out), 0)


class SkillsDiffTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / 'hermes'

    def put(self, rel, text):
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def snap(self, name):
        out = self.root / f'{name}.json'
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(skills_diff.main(['snapshot', '--hermes-home', str(self.home), '--out', str(out)]), 0)
        return out

    def test_diff_reports_created_patched_removed_and_reuse_unknown_without_contents(self):
        self.put('skills/ops/alpha/SKILL.md', 'SECRET-ALPHA-BODY')
        self.put('skills/ops/beta/SKILL.md', 'beta')
        self.put('skills/.usage.json', json.dumps({'alpha': {'created_at': 't0', 'created_by': 'agent',
                                                             'patch_count': 0, 'patch_generation': 1}}))
        self.put('profiles/intake/skills/gamma/SKILL.md', 'gamma')
        before = self.snap('before')
        self.put('skills/ops/alpha/SKILL.md', 'SECRET-ALPHA-BODY-2')
        (self.home / 'skills/ops/beta/SKILL.md').unlink()
        self.put('skills/new/delta/SKILL.md', 'SECRET-DELTA')
        self.put('skills/.usage.json', json.dumps({
            'alpha': {'created_at': 't0', 'created_by': 'agent', 'patch_count': 1, 'patch_generation': 2,
                      'last_patched_at': 't1'},
            'delta': {'created_at': 't2', 'created_by': 'worker', 'patch_count': 0}}))
        after = self.snap('after')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(skills_diff.main(['diff', str(before), str(after)]), 0)
        text = out.getvalue()
        self.assertIn('## Profile `default`', text)
        self.assertNotIn('intake', text)  # unchanged profile is not listed
        self.assertIn('### Added\n- `new/delta`', text)
        self.assertIn('### Removed\n- `ops/beta`', text)
        self.assertIn('- `ops/alpha`\n  - changed `skills/ops/alpha/SKILL.md`', text)
        self.assertIn("### Created (usage record)\n- `delta`: created_at='t2'", text)
        self.assertIn("patch_count 0 -> 1", text)
        self.assertIn('UNKNOWN: no usage record shows a skill being reused', text)
        self.assertNotIn('SECRET', text)
        self.assertNotIn('SECRET', before.read_text() + after.read_text())

    def test_reuse_is_shown_only_from_a_usage_field(self):
        self.put('skills/a/SKILL.md', 'a')
        self.put('skills/.usage.json', json.dumps({'a': {'created_at': 't0', 'use_count': 0}}))
        before = self.snap('b')
        self.put('skills/.usage.json', json.dumps({'a': {'created_at': 't0', 'use_count': 2}}))
        after = self.snap('a')
        text = skills_diff.diff(skills_diff.read_snapshot(before), skills_diff.read_snapshot(after))
        self.assertIn('### Reuse evidence (usage record)\n- `a`: use_count 0 -> 2', text)
        self.assertNotIn('UNKNOWN', text)

    def test_live_hermes_home_is_refused_unless_allowed_and_never_written(self):
        self.put('skills/a/SKILL.md', 'a')
        out = self.root / 's.json'
        with mock.patch.object(skills_diff, 'LIVE_HERMES_HOME', self.home), \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(skills_diff.main(['snapshot', '--hermes-home', str(self.home), '--out', str(out)]), 1)
            self.assertFalse(out.exists())
            self.assertEqual(skills_diff.main(['snapshot', '--hermes-home', str(self.home), '--out', str(out),
                                               '--allow-live-read']), 0)
            inside = self.home / 'snap.json'
            self.assertEqual(skills_diff.main(['snapshot', '--hermes-home', str(self.home), '--out', str(inside),
                                               '--allow-live-read']), 1)
        self.assertFalse((self.home / 'snap.json').exists())
        self.assertEqual(sorted(p.relative_to(self.home).as_posix() for p in self.home.rglob('*') if p.is_file()),
                         ['skills/a/SKILL.md'])


if __name__ == '__main__':
    unittest.main()
