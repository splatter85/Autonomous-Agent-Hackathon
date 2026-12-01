"""Disposable Viewer control and paced-feed regressions; fake tools, processes and SMTP only."""
import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_feed_and_skills_diff import FeedBase, FakeClock, REPO, SCHEDULE, feed, load

control = load('desk_control_under_test', REPO / 'tools' / 'desk_control.py')
state = feed.feed_state


class ControlBase(FeedBase):
    def setUp(self):
        super().setUp()
        alias = mock.patch.dict(sys.modules, {'feed': feed})
        alias.start()
        self.addCleanup(alias.stop)
        self.objectives()
        for name in ('inbox', 'work-orders', 'no-work', 'owner'):
            (self.desk / name).mkdir()
        (self.desk / 'owner/sender-policy.json').write_text(
            json.dumps({'known_external_domains': ['supplier.test']}), encoding='utf-8')
        self.tools, self.spawns = [], []
        self.on_tool = self.on_spawn = None
        self.controller = self.new_control()

    def objectives(self, run=None, **changes):
        value = {'schema': 'ethos.current-objectives.v1', 'revision': 1,
                 'run': {'enabled': True, 'owner_hold': False} if run is None else run,
                 'current_task': None, 'closed_tasks': [], 'parked_tasks': []}
        value.update(changes)
        (self.desk / 'current-objectives.json').write_text(json.dumps(value), encoding='utf-8')

    def new_control(self):
        return control.Control(self.desk, self.root / 'isolated-hermes',
                               runner=self.runner, spawn=self.spawn)

    def runner(self, argv, **kwargs):
        self.tools.append(argv)
        if self.on_tool:
            self.on_tool(argv)
        return subprocess.CompletedProcess(argv, 0, '', '')

    def spawn(self, argv, **kwargs):
        self.spawns.append(argv)
        if self.on_spawn:
            self.on_spawn(argv)
        return SimpleNamespace(poll=lambda: None)

    def batch(self, count=2):
        folder = state.root(self.desk) / 'batch-fixture'
        folder.mkdir(parents=True)
        state.publish(self.desk, folder, count, state.epoch(self.desk))
        state.status(folder, 'starting')
        self.log = folder / 'feed.jsonl'
        return folder

    def smtp_schedule(self, count=2):
        self.schedule.write_text(json.dumps({'items': [
            {'at_seconds': 0, 'kind': 'smtp', 'label': f'item-{i + 1}',
             'source': SCHEDULE['items'][0]['source']} for i in range(count)]}), encoding='utf-8')

    def paced(self, clock=None, deliver=None, *, managed=False, max_pending=1, min_spacing=0):
        clock = clock or FakeClock()
        with (mock.patch.object(feed.ech8, 'smtp_deliver', deliver or self.deliver),
              contextlib.redirect_stdout(io.StringIO())):
            return feed.run(self.desk, self.schedule, self.log, False, clock=clock.time,
                            sleep=clock.sleep, poll=1, managed=managed,
                            max_pending=max_pending, min_spacing=min_spacing)

    def order(self, number, yes=True):
        folder = self.desk / 'work-orders' / number
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'order.md').write_text(
            f"# Work order {number}\n\nWork requested: {'Yes' if yes else 'No'}.\n\nEND OF ORDER\n",
            encoding='utf-8')


class DeskControlTest(ControlBase):
    def test_run_and_idle_pause_admit_but_off_hold_unknown_and_timer_refuse_before_generation(self):
        for run in ({'enabled': True, 'owner_hold': False},
                    {'enabled': False, 'owner_hold': False, 'set_by': 'role:worker:fixture'}):
            with self.subTest(allowed=run):
                self.objectives(run)
                self.assertIsNone(self.controller._admit_work())
                self.assertIsNone(feed.stop_state(self.desk))
        timed = {'enabled': True, 'owner_hold': False, 'run_id': 'fixture',
                 'timer': {'deadline': time.time() - 10}}
        for run in ({'enabled': False, 'owner_hold': False},
                    {'enabled': True, 'owner_hold': True},
                    {'enabled': True, 'owner_hold': None},
                    {'enabled': 1, 'owner_hold': False},
                    timed, dict(timed, enabled=False, set_by='timer:fixture')):
            with self.subTest(blocked=run):
                self.objectives(run)
                with self.assertRaises(control.ControlError):
                    self.controller.send_work(1)
                self.assertIsNotNone(feed.stop_state(self.desk))
        self.assertEqual((self.tools, self.spawns), ([], []))
        self.assertIsNone(state.active(self.desk))

    def test_sender_policy_is_required_before_generation_or_batch_publication(self):
        policy = self.desk / 'owner/sender-policy.json'
        for content in (None, '{}', '[]', '{"known_external_domains": [""]}'):
            with self.subTest(content=content):
                if content is None:
                    policy.unlink(missing_ok=True)
                else:
                    policy.write_text(content, encoding='utf-8')
                with self.assertRaisesRegex(control.ControlError, 'valid known supplier domain'):
                    self.controller.send_work(1)
                self.assertIsNone(state.active(self.desk))
        self.assertEqual((self.tools, self.spawns), ([], []))

    def test_stop_epoch_cancels_old_batch_after_start_and_a_fresh_controller(self):
        original_epoch = state.epoch(self.desk)
        self.controller.stop()
        stop_epoch = state.epoch(self.desk)
        self.assertNotEqual(original_epoch, stop_epoch)
        self.assertTrue(state.stopped(self.desk))
        self.new_control().start()
        self.assertFalse(state.stopped(self.desk))
        self.assertIsNotNone(state.cancelled(self.desk, original_epoch))
        self.assertIsNone(state.cancelled(self.desk, stop_epoch))

    def test_a_newer_stop_during_start_survives_the_old_start_acknowledgment(self):
        self.controller.stop()
        before_start = state.epoch(self.desk)
        other = self.new_control()

        def stop_during_sign(argv):
            if 'sign-control' in argv and argv[-1] == 'start':
                other.stop()
        self.on_tool = stop_during_sign
        self.controller.start()
        self.assertNotEqual(state.epoch(self.desk), before_start)
        self.assertTrue(state.stopped(self.desk))
        self.assertIsNotNone(state.cancelled(self.desk, state.epoch(self.desk)))

    def test_cross_controller_submission_lock_and_durable_single_flight(self):
        other = self.new_control()
        refused = []

        def concurrent_submit(argv):
            if Path(argv[2]).name == 'make_jobs.py':
                with self.assertRaises(control.ControlError) as caught:
                    other.send_work(1)
                refused.append(str(caught.exception))
        self.on_tool = concurrent_submit
        self.controller.send_work(1)
        self.assertEqual(len(refused), 1)
        self.assertIn('locked', refused[0])
        self.assertEqual(len(self.spawns), 1)
        original = state.active(self.desk)
        with self.assertRaisesRegex(control.ControlError, 'unknown exit'):
            self.new_control().send_work(1)
        self.assertEqual(state.active(self.desk), original)
        self.assertEqual(len(self.spawns), 1)

    def test_a_live_feeder_lock_prevents_another_batch_without_an_in_memory_owner(self):
        with feed.feed_lock(state.root(self.desk) / 'feeder'):
            with self.assertRaisesRegex(control.ControlError, 'batch is still'):
                self.new_control().send_work(1)
        self.assertEqual((self.tools, self.spawns), ([], []))

    def test_unknown_durable_status_requires_stop_and_a_free_lease_before_recovery(self):
        folder = self.batch(count=1)
        state.status(folder, 'broken', exit=0)
        observer = self.new_control()
        original_epoch = state.active(self.desk)['epoch']
        self.assertTrue(observer.work_state()['running'])
        with self.assertRaisesRegex(control.ControlError, 'unknown exit'):
            observer.send_work(1)
        self.assertEqual((self.tools, self.spawns), ([], []))
        with mock.patch.object(observer, '_sign') as sign:
            with feed.feed_lock(state.root(self.desk) / 'feeder'):
                observer.stop()
                observer.start()
                self.assertFalse(state.stopped(self.desk))
                self.assertIsNotNone(state.cancelled(self.desk, original_epoch))
                self.assertTrue(observer.work_state()['running'])
                with self.assertRaisesRegex(control.ControlError, 'unknown exit'):
                    observer.send_work(1)
                self.assertEqual((self.tools, self.spawns), ([], []))
            self.assertEqual(sign.call_args_list, [mock.call('stop'), mock.call('start')])
        self.assertFalse(observer.work_state()['running'])
        self.assertEqual(state.read(folder / 'status.json')['state'], 'broken')
        observer.send_work(1)
        self.assertEqual(len(self.spawns), 1)
        self.assertNotEqual(state.active(self.desk)['folder'], folder)
        self.assertIsNone(state.cancelled(self.desk, state.active(self.desk)['epoch']))

    def test_malformed_middle_log_line_does_not_hide_valid_later_counts(self):
        folder = self.batch(count=5)
        state.status(folder, 'finished', exit=0)
        self.log.write_text(
            '{"label":"one","result":"sent"}\nnot-json\n'
            '{"label":"two","result":"sent"}\n'
            '{"label":"one","result":"sent"}\n'
            '{"label":"three","result":"dropped"}\n', encoding='utf-8')
        observed = self.new_control().work_state()
        self.assertEqual((observed['sent'], observed['total'], observed['running']), (3, 5, False))

    def test_stop_during_generation_prevents_spawn_and_persists_cancellation(self):
        def stop_during_generation(argv):
            if Path(argv[2]).name == 'make_jobs.py':
                self.new_control().stop()
        self.on_tool = stop_during_generation
        with self.assertRaisesRegex(control.ControlError, 'will not resume'):
            self.controller.send_work(1)
        active = state.active(self.desk)
        self.assertIsNotNone(state.cancelled(self.desk, active['epoch']))
        self.assertEqual(self.spawns, [])
        self.assertEqual(state.read(active['folder'] / 'status.json')['state'], 'failed')

    def test_stop_during_spawn_cancels_the_delayed_child_even_after_start(self):
        self.on_spawn = lambda argv: self.new_control().stop()
        self.controller.send_work(1)
        active = state.active(self.desk)
        self.new_control().start()
        self.assertFalse(state.stopped(self.desk))
        self.assertIsNotNone(state.cancelled(self.desk, active['epoch']))
        # Run the delayed child admission with valid synthetic mail; no generated job or real process is used.
        self.log = active['folder'] / 'feed.jsonl'
        self.smtp_schedule(1)
        self.assertEqual(self.paced(managed=True), 2)
        self.assertEqual(self.sent, [])
        self.assertEqual(state.read(active['folder'] / 'status.json')['state'], 'stopped')


class DeskBackpressureTest(ControlBase):
    def archived_order(self, number):
        import inbox
        item = self.desk / 'inbox' / number
        item.mkdir()
        source = item / 'source.json'
        source.write_text(json.dumps({'number': number, 'source': 'desk-drop',
                                      'source_id': number}), encoding='utf-8')
        (item / 'ticket.md').write_text('Synthetic receiving fixture', encoding='utf-8')
        self.order(number)
        attachment = self.desk / 'work-orders' / number / 'packing-slip.csv'
        attachment.write_text('part,quantity\nfixture,10\n', encoding='utf-8')
        (self.desk / 'originals').mkdir(exist_ok=True)
        # Simulate a completed, settled write after capture without sleeping or relying
        # on other test modules to disable the real archive gate.
        written_at = time.time() - inbox.ARCHIVE_SETTLE_SECONDS - 5
        for path, mtime in ((source, written_at - 5), (attachment.with_name('order.md'), written_at),
                            (attachment, written_at + 1)):
            os.utime(path, (mtime, mtime))
        with mock.patch.dict(os.environ, {inbox.SETTLE_ENV: str(inbox.ARCHIVE_SETTLE_SECONDS)}):
            moved, _, held = inbox.complete_orders(self.desk / 'inbox', self.desk / 'work-orders',
                                                   self.desk / 'originals', self.desk / 'no-work')
        self.assertEqual((moved, held), ([number], []))
        return attachment

    def test_archived_integrity_hold_releases_capacity_but_ready_inbox_and_unarchived_work_stay_counted(self):
        from local_files import publication
        changed = self.archived_order('000101')
        self.archived_order('000102')
        (self.desk / 'inbox/000103').mkdir()
        self.order('000104')  # not yet archived: this must not be classified as a hold that releases capacity
        self.assertEqual(state.workload(self.desk), (4, 0))
        manifest = self.desk / 'originals/000101/package.json'
        saved_manifest = manifest.read_bytes()
        changed.write_text('part,quantity\nfixture,99\n', encoding='utf-8')
        hold, _ = publication.admission_hold(self.desk, '000101')
        self.assertTrue(hold.startswith(publication.HOLD_CHANGED))
        self.assertEqual(state.workload(self.desk), (3, 1))
        self.assertEqual(manifest.read_bytes(), saved_manifest)
        self.assertEqual(changed.read_text(), 'part,quantity\nfixture,99\n')
        self.assertEqual(publication.admission_hold(self.desk, '000101')[0], hold)

    def test_only_unrecorded_noninbox_candidates_are_checked_for_archive_holds(self):
        from local_files import publication
        for number in ('000101', '000102', '000103', '000104', '000105'):
            attachment = self.archived_order(number)
            attachment.write_text('changed after publication\n', encoding='utf-8')
        (self.desk / 'inbox/000104').mkdir()  # an inbox presence keeps its capacity despite an archive collision
        self.objectives(closed_tasks=[{'order': '000101'}],
                        parked_tasks=[{'order': '000102', 'state': 'waiting'}],
                        current_task={'order': '000103', 'state': 'open'})
        with mock.patch.object(publication, 'admission_hold', wraps=publication.admission_hold) as check:
            self.assertEqual(state.workload(self.desk), (2, 3))
        self.assertEqual(check.call_args_list, [mock.call(self.desk.resolve(), '000105')])

    def test_archive_qualification_uncertainty_does_not_create_free_capacity(self):
        from local_files import publication
        self.archived_order('000101')
        self.assertEqual(state.workload(self.desk), (1, 0))
        with mock.patch.object(publication, 'admission_hold', side_effect=OSError('fixture read failure')):
            with self.assertRaisesRegex(state.StateError, 'cannot be qualified'):
                state.workload(self.desk)
        for hold in (publication.HOLD_UNARCHIVED, 'unknown qualification result', False):
            with self.subTest(hold=hold), mock.patch.object(publication, 'admission_hold', return_value=(hold, None)):
                with self.assertRaisesRegex(state.StateError, 'cannot be qualified'):
                    state.workload(self.desk)
        self.assertEqual(state.workload(self.desk), (1, 0))

    def test_redirected_archive_is_not_used_to_release_capacity(self):
        import local_files
        self.archived_order('000101')
        original_check = local_files.is_redirected
        for redirected in (self.desk / 'originals', self.desk / 'originals/000101'):
            with (self.subTest(path=redirected.name),
                  mock.patch.object(local_files, 'is_redirected',
                                    side_effect=lambda path: path == redirected or original_check(path)),
                  mock.patch.object(local_files.publication, 'admission_hold') as qualify):
                with self.assertRaisesRegex(state.StateError, 'source cannot be verified'):
                    state.workload(self.desk)
                qualify.assert_not_called()
        self.assertEqual(state.workload(self.desk), (1, 0))

    def test_existing_capacity_reservation_is_released_when_published_archives_become_held(self):
        from local_files import publication
        attachments = [self.archived_order(number) for number in ('000101', '000102', '000103')]
        self.assertEqual(state.workload(self.desk), (3, 0))
        self.batch(count=1)
        self.smtp_schedule(1)
        feed.append(self.log, event='start', started_at=1000.0, schedule='fixture')
        feed.append(self.log, event='capacity', pending=3, terminal=0, previous_labels=[])
        self.assertEqual(feed.finished_labels(self.rows()), {})
        for attachment in attachments:
            (attachment.parent / '.temporary-fixture').write_text('extra package member', encoding='utf-8')
        self.assertEqual(state.workload(self.desk), (0, 3))
        clock = FakeClock(lambda timer: self.hold(True) if timer.now > 1005 else None)
        self.assertEqual(self.paced(clock, managed=True, max_pending=2), 0)
        self.assertEqual(len(self.sent), 1)
        capacity = [row for row in self.rows() if row.get('event') == 'capacity']
        self.assertEqual([(row['pending'], row['terminal']) for row in capacity], [(3, 0)])
        self.assertIn('restart', [row.get('event') for row in self.rows()])
        for number in ('000101', '000102', '000103'):
            self.assertTrue(publication.admission_hold(self.desk, number)[0].startswith(publication.HOLD_CHANGED))

    def test_backlog_unions_inbox_orders_and_current_task_without_double_counting(self):
        for number in ('000001', '000002'):
            (self.desk / 'inbox' / number).mkdir()
        for number in ('000001', '000003', '000004', '000005', '000006'):
            self.order(number, yes=number != '000004')
        (self.desk / 'no-work/000004').mkdir()
        self.objectives(closed_tasks=[{'order': 'work-orders/000003/order.md'}],
                        parked_tasks=[{'order': '000005', 'state': 'waiting'}],
                        current_task={'order': '000006', 'state': 'waiting'})
        self.assertEqual(state.workload(self.desk), (2, 4))
        (self.desk / 'inbox/000001').rmdir()
        self.assertEqual(state.workload(self.desk), (2, 4))
        self.objectives(closed_tasks=[{'order': '000003'}], parked_tasks=[
            {'order': '000005', 'state': 'waiting'}, {'order': '000006', 'state': 'waiting'}],
            current_task={'order': '000007', 'state': 'open'})
        self.assertEqual(state.workload(self.desk), (3, 4))

    def test_unimported_delivery_reserves_capacity_and_stop_while_backpressured_wins(self):
        folder = self.batch()
        self.smtp_schedule()
        self.assertEqual(state.workload(self.desk), (0, 0))
        clock = FakeClock(lambda _: self.new_control().stop())
        self.assertEqual(self.paced(clock, managed=True), 2)
        self.assertEqual(len(self.sent), 1)
        pressure = [row for row in self.rows() if row.get('event') == 'backpressure']
        self.assertEqual(pressure[0]['pending'], 1)
        self.assertEqual(state.read(folder / 'status.json')['state'], 'stopped')
        self.assertEqual(state.workload(self.desk), (0, 0))

    def test_stop_after_pending_is_logged_prevents_the_smtp_effect(self):
        self.batch(count=1)
        self.smtp_schedule(1)
        append = feed.append

        def stop_after_pending(log, **row):
            result = append(log, **row)
            if row.get('result') == 'pending':
                self.new_control().stop()
            return result
        with mock.patch.object(feed, 'append', stop_after_pending):
            self.assertEqual(self.paced(managed=True), 2)
        self.assertEqual(self.sent, [])
        attempts = [row for row in self.rows() if row.get('result')]
        self.assertEqual([row['result'] for row in attempts], ['pending', 'not-sent'])
        self.assertEqual(attempts[0]['attempt'], attempts[1]['attempt'])

    def test_unimported_reservation_survives_a_feeder_restart(self):
        self.smtp_schedule()
        clock = FakeClock(lambda _: self.hold(True))
        self.assertEqual(self.paced(clock), 2)
        self.assertEqual(len(self.sent), 1)
        self.objectives()
        checks = []

        def reconcile_after_two_checks(timer):
            checks.append(len(self.sent))
            if len(checks) == 2:
                self.objectives(closed_tasks=[{'order': '000001'}])
            if timer.now > 1010:
                self.hold(True)
        restarted = FakeClock(reconcile_after_two_checks)
        restarted.now = clock.now
        self.assertEqual(self.paced(restarted), 0)
        self.assertEqual(checks[:2], [1, 1])
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(sum(row.get('event') == 'capacity' for row in self.rows()), 1)

    def test_capacity_release_keeps_actual_minimum_spacing_after_overdue_sends(self):
        self.smtp_schedule(3)
        (self.desk / 'inbox/000009').mkdir()
        times = []
        closed = []

        def progress(timer):
            if timer.now >= 1030:
                (self.desk / 'inbox/000009').rmdir() if (self.desk / 'inbox/000009').exists() else None
                closed[:] = [{'order': '000009'}] + [
                    {'order': f'{i + 1:06d}'} for i in range(len(times))]
                self.objectives(closed_tasks=closed)
            if timer.now > 1080:
                self.hold(True)
        clock = FakeClock(progress)

        def deliver(*args):
            times.append(clock.time())
            return self.deliver(*args)
        self.assertEqual(self.paced(clock, deliver, min_spacing=15), 0)
        self.assertEqual(times, [1030, 1045, 1060])

    def test_waiting_and_parked_initial_work_release_capacity_for_a_new_order(self):
        self.smtp_schedule(1)
        for number in ('000001', '000002'):
            (self.desk / 'inbox' / number).mkdir()
            self.order(number)

        def park_existing(timer):
            self.objectives(current_task={'order': '000001', 'state': 'waiting'},
                            parked_tasks=[{'order': '000002', 'state': 'waiting'}])
            if timer.now > 1005:
                self.hold(True)
        self.assertEqual(self.paced(FakeClock(park_existing), max_pending=2), 0)
        self.assertEqual(len(self.sent), 1)

    def test_newly_sent_work_that_waits_does_not_block_the_next_fresh_order(self):
        self.smtp_schedule()

        def wait_for_dependency(timer):
            self.order('000001')
            self.objectives(current_task={'order': '000001', 'state': 'waiting'})
            if timer.now > 1005:
                self.hold(True)
        self.assertEqual(self.paced(FakeClock(wait_for_dependency)), 0)
        self.assertEqual(len(self.sent), 2)

    def test_fully_refused_smtp_does_not_reserve_capacity_for_a_delivery_that_never_happened(self):
        self.smtp_schedule()

        def refuse_first(*args):
            self.deliver(*args)
            return {'receiving@agentware.test': 'fixture refusal'} if len(self.sent) == 1 else {}
        clock = FakeClock(lambda timer: self.hold(True) if timer.now > 1003 else None)
        self.assertEqual(self.paced(clock, refuse_first), 0)
        self.assertEqual(len(self.sent), 2)
        self.assertIn('refused', [row.get('result') for row in self.rows()])


class DemoDeskTest(ControlBase):
    def test_only_the_untouched_setup_hold_can_sign_fresh_demo_start(self):
        fresh = {'enabled':False,'owner_hold':True,'set_by':'local-operator','reason':control.SETUP_HOLD}
        self.objectives(fresh)
        with mock.patch.object(control,'demo_refusal',return_value=None), mock.patch(
                'owner_controls.sign_control') as sign:
            self.assertTrue(self.controller.state()['demo']['freshSetupHold'])
            self.objectives(dict(fresh,set_by='owner:visualizer',owner_input={'channel':'visualizer'}))
            with self.assertRaises(control.ControlError):
                self.controller.start_fresh_demo_test()
            self.assertFalse(sign.called)
            self.objectives(fresh)
            self.controller.start_fresh_demo_test()
            self.assertEqual(sign.call_count,1)
            self.assertEqual(sign.call_args.args[1],'start')
            self.assertEqual(self.spawns,[])
            with self.assertRaises(control.ControlError):
                self.controller.start_fresh_demo_test()
            self.assertEqual(sign.call_count,1)

    """Input-rate mode and Send test job: only on a marked isolated loopback demo desk."""

    def fake_jobs(self, routes=('drop', 'smtp', 'smtp', 'drop', 'smtp', 'drop')):
        def make(argv):
            if Path(argv[2]).name == 'make_jobs.py':
                jobs = Path(argv[argv.index('--out') + 1])
                count = int(argv[argv.index('--count') + 1])
                for number in range(1, count + 1):
                    folder = jobs / f'job-{number:02d}'
                    folder.mkdir(parents=True)
                    (folder / 'job.json').write_text(json.dumps({'po': f'PO-{number}', 'route': routes[number - 1]}))
        self.on_tool = make

    def schedule_of(self):
        return json.loads((state.active(self.desk)['folder'] / 'schedule.json').read_text(encoding='utf-8'))['items']

    def test_a_desk_without_the_marker_refuses_both_with_403_and_says_why(self):
        self.assertFalse(self.controller.state()['demo']['enabled'])
        self.assertIn('not a marked demo desk', self.controller.state()['demo']['reason'])
        for call in (lambda: self.controller.send_work(1, test=True), lambda: self.controller.send_work(5, rate=2)):
            with self.assertRaises(control.Refused) as caught:
                call()
            self.assertEqual(caught.exception.status, 403)
        self.assertEqual((self.tools, self.spawns), ([], []))
        self.assertIsNone(state.active(self.desk))

    def test_marking_requires_the_feeder_checks_and_binds_to_this_desk(self):
        self.mail({'smtp_host': '127.0.0.1', 'smtp_port': 57394, 'mailpit_http': 'http://127.0.0.1:28025'})
        with self.assertRaisesRegex(control.Refused, 'live Mailpit port'):
            control.mark_demo(self.desk)
        self.mail({'smtp_host': '127.0.0.1', 'smtp_port': 21025, 'mailpit_http': 'http://192.0.2.7:28025'})
        with self.assertRaisesRegex(control.Refused, 'not loopback'):
            control.mark_demo(self.desk)
        self.assertFalse((state.root(self.desk) / control.DEMO_MARKER).exists())
        self.mail({'smtp_host': '127.0.0.1', 'smtp_port': 21025, 'mailpit_http': 'http://127.0.0.1:28025'})
        control.mark_demo(self.desk)
        self.assertEqual(self.controller.state()['demo'], {'enabled': True})
        state.write(state.root(self.desk) / control.DEMO_MARKER, {'demo': True, 'desk': str(self.root / 'other')})
        self.assertIn('another desk', control.demo_refusal(self.desk))
        control.mark_demo(self.desk, on=False)
        self.assertIn('not a marked demo desk', control.demo_refusal(self.desk))

    def test_live_desk_name_is_never_a_demo_desk_even_with_a_marker(self):
        live = self.root / 'agentware-v15-receiving'
        live.mkdir()
        (live / 'mail.json').write_text((self.desk / 'mail.json').read_text())
        state.write(state.root(live) / control.DEMO_MARKER, {'demo': True, 'desk': str(live.resolve())})
        self.assertIn('live desk', control.demo_refusal(live))

    def test_rate_mode_is_a_fixed_input_schedule_with_a_backlog_cap_not_queue_pacing(self):
        control.mark_demo(self.desk)
        self.fake_jobs()
        for bad in (dict(count=21, rate=2), dict(count=5, rate=5), dict(count=5, rate=True), dict(count=20)):
            with self.subTest(bad=bad), self.assertRaises(control.ControlError):
                self.controller.send_work(**bad)
        message = self.controller.send_work(3, rate=2)
        self.assertIn('input rate of 2 a minute', message)
        self.assertEqual([item['at_seconds'] for item in self.schedule_of()], [0, 30, 60])
        argv = self.spawns[0]
        self.assertEqual(argv[argv.index('--backlog-cap') + 1], str(control.BACKLOG_CAP))
        self.assertNotIn('--max-pending', argv)
        self.assertEqual(state.read(state.active(self.desk)['folder'] / 'batch.json')['mode'], 'rate')

    def test_mixed_calendar_is_opt_in_to_marked_rate_batches_only(self):
        with self.assertRaises(control.Refused):
            self.controller.send_work(3, rate=2, calendar=True)
        control.mark_demo(self.desk)
        self.fake_jobs()
        for args in (dict(count=1, test=True, calendar=True), dict(count=5, calendar=True),
                     dict(count=3, rate=2, calendar='yes')):
            with self.assertRaises(control.ControlError):
                self.controller.send_work(**args)
        self.assertEqual(self.tools, [])
        self.controller.send_work(3, rate=2, calendar=True)
        maker = next(argv for argv in self.tools if any(str(v).endswith('make_jobs.py') for v in argv))
        self.assertEqual(maker[-2:], ['--job-mix', 'mixed'])
        folder = state.active(self.desk)['folder']
        self.assertTrue(state.read(folder / 'batch.json')['calendarMixed'])
        self.assertTrue(self.controller.measure(folder)['calendarMixed'])
        self.assertEqual([item['at_seconds'] for item in self.schedule_of()], [0, 30, 60])

    def test_count_mode_is_unchanged(self):
        self.fake_jobs()
        self.controller.send_work(5)
        argv = self.spawns[0]
        self.assertEqual(argv[argv.index('--max-pending') + 1], str(control.MAX_PENDING))
        self.assertNotIn('--backlog-cap', argv)
        self.assertEqual([item['at_seconds'] for item in self.schedule_of()], [0, 15, 30, 45, 60])

    def sent_row(self, folder, label, result='sent', mid='<feed-t-1@supplier.test>'):
        feed.append(folder / 'feed.jsonl', label=label, result=result, message_id=mid, attempt='a1')

    def capture(self, number, mid, folder='inbox'):
        item = self.desk / folder / number
        item.mkdir(parents=True)
        (item / 'source.json').write_text(json.dumps({'number': number, 'source': 'mailpit', 'source_id': 'mp1',
                                                      'received_utc': '2026-11-30T10:00:00+00:00'}))
        (item / 'message.eml').write_bytes(f'From: a@supplier.test\r\nMessage-ID: {mid}\r\n\r\nbody'.encode())

    def test_send_test_job_sends_one_mail_fixture_and_refuses_a_repeat_until_resolved(self):
        control.mark_demo(self.desk)
        self.fake_jobs()
        self.assertIn('one test job', self.controller.send_work(1, test=True))
        items = self.schedule_of()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['job'], 'job-02')  # the first smtp job, never a desk drop
        self.assertTrue(items[0]['label'].endswith('-test-job'))
        argv = self.spawns[0]
        self.assertIn('--backlog-cap', argv)
        self.assertNotIn('--max-pending', argv)
        folder = state.active(self.desk)['folder']
        record = state.read(state.root(self.desk) / 'test-job.json')
        self.assertEqual((record['batch'], record['label']), (folder.name, items[0]['label']))
        with self.assertRaisesRegex(control.ControlError, 'still being sent'):
            self.controller.send_work(1, test=True)
        for bad in (dict(count=5, test=True), dict(count=1, test=True, rate=2), dict(count=1, test='yes')):
            with self.subTest(bad=bad), self.assertRaises(control.ControlError):
                self.controller.send_work(**bad)
        # The feeder finished; an uncertain send, then a sent one without a reply: a second click is refused.
        state.status(folder, 'finished', exit=0)
        self.sent_row(folder, items[0]['label'], 'uncertain')
        with self.assertRaisesRegex(control.ControlError, 'uncertain.*Nothing is resent'):
            self.new_control().send_work(1, test=True)
        (folder / 'feed.jsonl').unlink()
        self.sent_row(folder, items[0]['label'])
        observer = self.new_control()
        with self.assertRaisesRegex(control.ControlError, r'no reply or report yet \(not captured'):
            observer.send_work(1, test=True)
        self.capture('000012', '<feed-t-1@supplier.test>')
        rows = [{'number': '000012', 'inAt': '2026-11-30T10:00:00.000Z'}]
        with mock.patch('desk_view.read_work_list', return_value=(rows, {})):
            with self.assertRaisesRegex(control.ControlError, r'item 000012'):
                observer.send_work(1, test=True)
            job = observer.state()['work']['testJob']
        self.assertEqual((job['label'], job['messageId'], job['item'], job['batch']),
                         (items[0]['label'], '<feed-t-1@supplier.test>', '000012', folder.name))
        rows[0].update(outAt='2026-11-30T10:01:35.000Z', outBasis='reply-delivered')
        self.assertEqual(len(self.spawns), 1)
        with mock.patch('desk_view.read_work_list', return_value=(rows, {})):
            observer.send_work(1, test=True)
        self.assertEqual(len(self.spawns), 2)

    def test_stop_then_start_clears_an_unresolved_test_job_with_a_fresh_fixture(self):
        control.mark_demo(self.desk)
        self.fake_jobs()
        self.controller.send_work(1, test=True)
        folder = state.active(self.desk)['folder']
        state.status(folder, 'finished', exit=0)
        self.sent_row(folder, self.schedule_of()[0]['label'], 'uncertain')
        other = self.new_control()
        other.stop()
        other.start()
        other.send_work(1, test=True)
        self.assertEqual(len(self.spawns), 2)
        self.assertNotEqual(state.active(self.desk)['folder'], folder)

    def test_measure_reports_only_observed_sends_completions_and_latency(self):
        folder = self.batch(count=3)
        state.write(folder / 'batch.json', {'mode': 'rate', 'rate': 2, 'count': 3})
        state.status(folder, 'finished', exit=0)
        self.sent_row(folder, 'j1', mid='<m1@supplier.test>')
        self.sent_row(folder, 'j2', mid='<m2@supplier.test>')
        feed.append(folder / 'feed.jsonl', label='j3', result='dropped', drop='j3.ready', attempt='a3')
        self.capture('000001', '<m1@supplier.test>', folder='originals')
        self.capture('000002', '<m2@supplier.test>')
        rows = [{'number': '000001', 'inAt': '2026-11-30T10:00:00.000Z', 'outAt': '2026-11-30T10:02:00.000Z',
                 'outBasis': 'reply-delivered'}, {'number': '000002', 'inAt': '2026-11-30T10:00:30.000Z'}]
        with mock.patch('desk_view.read_work_list', return_value=(rows, {})):
            measure = self.new_control().work_state()['measure']
        self.assertEqual({k: measure[k] for k in ('mode', 'inputPerMinute', 'sent', 'completed', 'backlog')},
                         {'mode': 'rate', 'inputPerMinute': 2, 'sent': 3, 'completed': 1, 'backlog': 2})
        self.assertEqual((measure['latency']['medianSeconds'], measure['latency']['count']), (120.0, 1))
        self.assertIn('not completed throughput', measure['inputNote'])
        self.assertEqual([job.get('item') for job in measure['jobs']], ['000001', '000002', None])
        with mock.patch('desk_view.read_work_list', side_effect=OSError('locked')):
            unknown = self.new_control().work_state()['measure']
        self.assertEqual(unknown['sent'], 3)
        self.assertNotIn('completed', unknown)
        self.assertNotIn('backlog', unknown)
        self.assertIn('completionUnknown', unknown)

    def test_feeder_backlog_cap_ends_the_fixed_timeline_without_waiting(self):
        self.schedule.write_text(json.dumps({'items': [
            {'at_seconds': at, 'kind': 'smtp', 'label': f'item-{i + 1}', 'source': SCHEDULE['items'][0]['source']}
            for i, at in enumerate((0, 30, 60))]}), encoding='utf-8')
        times = []
        clock = FakeClock()

        def deliver(*args):
            times.append(clock.time())
            (self.desk / 'inbox' / f'{len(times):06d}').mkdir()  # each arrival waits on the desk
            return self.deliver(*args)
        with (mock.patch.object(feed.ech8, 'smtp_deliver', deliver), contextlib.redirect_stdout(io.StringIO())):
            code = feed.run(self.desk, self.schedule, self.log, False, clock=clock.time, sleep=clock.sleep,
                            poll=1, backlog_cap=2)
        self.assertEqual(code, feed.CAPPED)
        self.assertEqual(times, [1000, 1030])  # on the input schedule, never delayed for pressure
        capped = [row for row in self.rows() if row.get('event') == 'backlog-capped']
        self.assertEqual(len(capped), 1)
        self.assertIn('backlog-capped: 2 desk items waiting (cap 2)', capped[0]['reason'])

    def test_managed_capped_batch_status_names_the_cap(self):
        folder = self.batch(count=1)
        self.smtp_schedule(1)
        (self.desk / 'inbox/000001').mkdir()
        clock = FakeClock()
        with (mock.patch.object(feed.ech8, 'smtp_deliver', self.deliver), contextlib.redirect_stdout(io.StringIO())):
            code = feed.run(self.desk, self.schedule, self.log, False, clock=clock.time,
                            sleep=clock.sleep, poll=1, managed=True, backlog_cap=1)
        self.assertEqual((code, self.sent), (feed.CAPPED, []))
        status = state.read(folder / 'status.json')
        self.assertEqual((status['state'], status['exit'], status['capped']), ('stopped', 3, True))
        work = self.new_control().work_state()
        self.assertTrue(work['capped'])
        self.assertIn('backlog-capped', work['error'])


if __name__ == '__main__':
    unittest.main()
