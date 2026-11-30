"""Exercise the monitor against Hermes admission writes in a disposable profile, without a gateway socket."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

WORKER = 'local-' + '7' * 64
HERE = Path(__file__).resolve().parent


def exercise(root, source):
    home = root / 'home'
    home.mkdir()
    os.environ['HERMES_HOME'] = str(home)
    sys.path[:0] = [str(HERE.parent), str(source)]
    from persistence_assembly import close_stores_under, open_persistence, profile_scope
    from persistence.conversation.sessions import NewSession
    import monitor
    import objectives

    (root / 'role-bindings.json').write_text(json.dumps({'schema': 'ethos.role-bindings.v1',
        'roles': {'worker': {'session_id': WORKER, 'profile': 'default', 'route': f'agent:main:local:dm:{WORKER}'}}}),
        encoding='utf-8')
    objectives.prepare(root, 'One synthetic objective', 'rolling')
    objectives.resume(root, 'isolated qualification', WORKER, None)
    objectives.set_task(root, 'fixture-job', None, 'open', [], [], False)
    try:
        with open_persistence(profile_scope(home=home)) as store:
            store.sessions.create(NewSession(session_id=WORKER, source='local'))
            epoch = store.runtime.begin_epoch(instance_id='isolated-monitor-fixture')
            submits = []

            def admit(request, text):
                row, created = store.admissions.admit(epoch=epoch, principal_id='fixture-native', session_id=WORKER,
                                                      request_id=request, payload={'text': text})
                assert created
                return row

            def complete(row):
                claim = store.admissions.claim(epoch=epoch, session_id=WORKER)
                assert claim.admission_id == row.admission_id
                store.admissions.settle(epoch=epoch, admission_id=claim.admission_id, generation=claim.generation,
                                        outcome='completed')

            class LocalAdapter:
                async def rpc(self, method, **args):
                    assert args['session_id'] == WORKER  # also rejects any companion destination
                    if method == 'session.resume':
                        pending = [{'admission_id': a.admission_id} for a in store.admissions.list(session_id=WORKER)
                                   if a.status == 'queued']
                        return {'session_id': WORKER, 'running': False, 'pending': pending,
                                'open_requests': [], 'prompts': []}, None
                    assert method == 'prompt.submit'
                    row = admit(args['input_id'], args['text'])
                    submits.append(row)
                    return {'admission_id': row.admission_id}, None

            def scan():
                return asyncio.run(monitor.run_once(root, 'worker', LocalAdapter(), home, dry_run=False))

            ordinary = admit('first-input', 'Do one synthetic job')
            complete(ordinary)
            assert scan()['submitted'] and len(submits) == 1
            wake = submits[0]
            complete(wake)
            for _ in range(3):
                assert 'exact Worker recovery' in scan()['reason'] and len(submits) == 1
            state = json.loads((root / '.monitor/state.json').read_bytes())
            origin = state['receipts']['worker:task:fixture-job']  # open-task wakes key on the task
            assert origin['admission_id'] == wake.admission_id and origin['quiet_recovery'] is True
            assert origin['input_id'] == wake.request_id
            restarted = subprocess.run([sys.executable, '-B', str(HERE / 'test_monitor.py'),
                                        '--isolated-scan', str(root)], check=True, capture_output=True, text=True,
                                       timeout=20)
            after_restart = json.loads(restarted.stdout)
            assert after_restart['calls'] == ['session.resume']
            assert 'exact Worker recovery' in after_restart['record']['reason']

            incoming = admit('real-queued-input', 'A new authorized input')
            assert scan()['reference'] == incoming.admission_id and len(submits) == 1
            complete(incoming)
            assert scan()['submitted'] and len(submits) == 2
            objectives.checkpoint(root, 'fixture-job', 'Verify saved result at destination', WORKER)
            complete(submits[-1])
            assert scan()['submitted'] and len(submits) == 3
            complete(submits[-1])
            before_pause = objectives.load(root)
            try:
                objectives.pause(root, 'Await a fresh authorized dock count', WORKER)
            except ValueError as exc:
                assert 'state waiting' in str(exc)
            else:
                raise AssertionError('an open task must not turn Run off')
            assert objectives.load(root) == before_pause
            objectives.set_task(root, 'fixture-job', None, 'waiting', [], ['fresh authorized dock count'], False)
            paused = objectives.pause(root, 'Await a fresh authorized dock count', WORKER)
            assert paused['current_task']['id'] == 'fixture-job' and paused['current_task']['state'] == 'waiting'
            assert paused['run']['enabled'] is False and paused['run']['owner_hold'] is False
            # A Worker's own pause is a role rest (idle pause), not an owner hold.
            held = scan()
            assert 'idle pause' in held['reason'] and not held['submitted'] and len(submits) == 3
            native = store.admissions.get(admission_id=wake.admission_id)
            assert native.outcome == 'completed' and native.generation > 0
            return {'ordinary_admission': ordinary.admission_id, 'recovery_admission': wake.admission_id,
                    'generation': native.generation, 'initial_recovery_wakes': 1, 'extra_wakes_after_restart': 0,
                    'queued_original_consumed': incoming.admission_id, 'fresh_checkpoint_continued': True,
                    'open_task_pause_refused': True, 'waiting_task_pause_prevented_wake': True,
                    'transport': 'fixture; no network or model'}
    finally:
        close_stores_under(home)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hermes-source', type=Path, required=True)
    source = parser.parse_args().hermes_source.resolve(strict=True)
    scratch = Path(os.environ['TMPDIR']).resolve(strict=True)
    if scratch.is_relative_to(HERE.parents[2]) or scratch.is_relative_to(source):
        raise ValueError('TMPDIR must be outside this checkout and Hermes source')
    with tempfile.TemporaryDirectory(prefix='agentware-wake-native-', dir=scratch) as temp:
        result = exercise(Path(temp).resolve(), source)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
