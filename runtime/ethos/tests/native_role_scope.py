"""Exercise real Hermes tool dispatch and the Worker/Director/Continuity policy in a disposable home.

Run with the installed Hermes Python and a disposable TMPDIR:
    python -B runtime/ethos/tests/native_role_scope.py --hermes-source HERMES_SOURCE
No live role, gateway, model turn, real Hermes home or real owner folder is used.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ETHOS = Path(__file__).resolve().parents[1]
PLUGIN = ETHOS / 'plugins/ethos-role-scope'
WORKER = 'local-' + 'b' * 64
DIRECTOR = 'local-' + 'c' * 64
OTHER = 'local-' + 'e' * 64  # another chat in the shared profile, e.g. the Builder
PROFILE = 'ethos-role-dispatch-fixture'


def native_checks(source, desk, home):
    sys.path.insert(0, str(source))
    from hermes_constants import get_hermes_home
    from hermes_cli.plugins import get_plugin_manager
    from model_tools import handle_function_call

    assert get_hermes_home().resolve() == home
    get_plugin_manager().discover_and_load()

    def tool(name, params, sid=WORKER, conversation=''):
        extra = {'conversation_id': conversation} if conversation else {}
        return json.loads(handle_function_call(name, params, task_id='ethos-role-fixture', session_id=sid,
                                               enabled_toolsets=['file', 'terminal'], **extra))

    def refused(name, params, sid=WORKER, conversation=''):
        result = tool(name, params, sid, conversation)
        assert 'scope:' in str(result.get('error', '')), (name, params, sid, result)
        return result

    checks = []
    order = desk / 'work-orders/000001/order.md'
    ticket = desk / 'inbox/000001/ticket.md'
    record = desk / 'current-objectives.json'
    report = desk / 'output/receiving-report-PO-1.md'
    before = record.read_bytes()
    objectives = f'python -B {(ETHOS / "objectives.py").as_posix()} --root {desk.as_posix()}'

    assert 'synthetic order' in str(tool('read_file', {'path': str(order)}).get('content'))
    checks.append('Worker read a work order')
    good = tool('write_file', {'path': str(report), 'content': 'synthetic report\n'})
    assert good.get('verified') is True and report.read_text() == 'synthetic report\n', good
    checks.append('Worker wrote output/')
    status = tool('terminal', {'command': f'{objectives} status'})
    assert '"run"' in str(status.get('output', '')) and status.get('exit_code') == 0, status
    checks.append('Worker ran the reviewed objectives status command')

    refused('read_file', {'path': str(ticket)})
    refused('write_file', {'path': str(record), 'content': '{}'})
    refused('write_file', {'path': str(desk / 'sender-records/000001.json'), 'content': '{}'})
    refused('write_file', {'path': str(order), 'content': 'rewritten'})
    refused('patch', {'path': str(report), 'mode': 'patch', 'patch': '*** Begin Patch\n*** Delete File: x\n*** End Patch'})
    canary = desk / 'output/terminal-canary.txt'
    refused('terminal', {'command': f'echo hit > {canary.as_posix()}'})
    refused('terminal', {'command': f'{objectives} status ; echo hit > {canary.as_posix()}'})
    refused('terminal', {'command': f"{objectives} run --reason 'go'"})
    # Never run an allowed send here: it would attach to whatever Hermes gateway is on PATH.
    sender = f'python -B {(ETHOS / "peer_send.py").as_posix()} --root {desk.as_posix()}'
    refused('terminal', {'command': f'{sender} --from-session {DIRECTOR} --to worker '
                                    f'--text-file output/x.md --operation-id forged-1'})
    checks.append('Worker refused: inbox read, record/sender-record/order writes, V4A patch, shell, chained and run '
                  'commands, and a peer send forged as the Director')

    child = '20261129_010203_abcdef'
    refused('write_file', {'path': str(record), 'content': '{}'}, sid=child, conversation=WORKER)
    checks.append('a Worker compression child (same conversation_id) stays guarded')

    assert tool('write_file', {'path': str(desk / 'roles/director/notes.md'), 'content': 'n'}, sid=DIRECTOR)['verified']
    refused('write_file', {'path': str(desk / 'output/director.md'), 'content': 'x'}, sid=DIRECTOR)
    refused('terminal', {'command': f"{objectives} task --id T1 --state open"}, sid=DIRECTOR)
    checks.append('Director wrote only its own folder; desk writes and task commands refused')

    data = json.loads(before)
    data['run'] = {'enabled': False, 'owner_hold': True, 'set_by': 'owner:visualizer', 'reason': 'fixture STOP'}
    record.write_text(json.dumps(data))
    refused('write_file', {'path': str(report), 'content': 'after stop'})
    assert report.read_text() == 'synthetic report\n'
    assert 'fixture STOP' in str(tool('read_file', {'path': str(record)}).get('content'))
    checks.append('owner STOP refused a Worker write while reads stayed available')

    # Another chat in the same profile is untouched, even under STOP and with tools roles may not use.
    other = desk / 'output/other-session.md'
    assert tool('write_file', {'path': str(other), 'content': 'other'}, sid=OTHER).get('verified') is True
    echo = tool('terminal', {'command': 'echo other-session-ok'}, sid=OTHER)
    assert 'other-session-ok' in str(echo.get('output', '')), echo
    checks.append('an unbound session in the same profile passed through (write and shell) under STOP')

    assert not canary.exists()
    assert json.loads(record.read_bytes())['run']['owner_hold'] is True
    for line in checks:
        print('ok -', line)
    print(f'{len(checks)} native dispatch checks passed. No live role, gateway or model turn.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--hermes-source', type=Path, required=True)
    parser.add_argument('--fixture-child', nargs=2, type=Path)
    args = parser.parse_args()
    source = args.hermes_source.resolve(strict=True)
    if args.fixture_child:
        desk, home = [p.resolve(strict=True) for p in args.fixture_child]
        scratch = Path(os.environ['TMPDIR']).resolve(strict=True)
        if not (desk == scratch / 'desk' and home == scratch / '.hermes' / 'profiles' / PROFILE
                and scratch.name.startswith('ethos-role-scope-')
                and (scratch / 'synthetic-only').is_file() and not source.is_relative_to(scratch)):
            parser.error('refusing input outside the disposable fixture')
        return native_checks(source, desk, home)
    temp_root = Path(os.environ['TMPDIR']).resolve(strict=True)
    assert not temp_root.is_relative_to(PLUGIN.parents[3])
    with tempfile.TemporaryDirectory(prefix='ethos-role-scope-', dir=temp_root) as tmp:
        base = Path(tmp).resolve()
        (base / 'synthetic-only').touch(exist_ok=False)
        desk, home, owner = base / 'desk', base / '.hermes' / 'profiles' / PROFILE, base / 'owner'
        for p in ('inbox/000001', 'work-orders/000001', 'sender-records', 'output', 'review-pile',
                  'roles/director', 'roles/continuity', 'operator/receiving'):
            (desk / p).mkdir(parents=True)
        owner.mkdir()
        (desk / 'inbox/000001/ticket.md').write_bytes(b'synthetic ticket\n')
        (desk / 'work-orders/000001/order.md').write_bytes(b'synthetic order\n\nEND OF ORDER\n')
        (desk / 'sender-records/000001.json').write_text('{"from": "sam@supplier.example.com"}')
        subprocess.run([sys.executable, '-B', str(ETHOS / 'objectives.py'), '--root', str(desk), 'init',
                        '--mode', 'rolling', '--objective', 'Synthetic fixture objective'],
                       check=True, capture_output=True, timeout=30)
        shutil.copytree(PLUGIN, home / 'plugins' / PLUGIN.name)
        (home / 'config.yaml').write_text(json.dumps({
            'plugins': {'enabled': [PLUGIN.name], 'entries': {PLUGIN.name: {'settings': {
                'desk_root': str(desk), 'ethos_runtime': str(ETHOS),
                'worker_session_id': WORKER, 'director_session_id': DIRECTOR}}}},
            'terminal': {'backend': 'local', 'cwd': str(desk)},
        }))
        env = {k: os.environ[k] for k in ('SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATH', 'PATHEXT') if k in os.environ}
        env.update(HOME=str(base), USERPROFILE=str(base), LOCALAPPDATA=str(base / 'local'), APPDATA=str(base / 'roaming'),
                   HERMES_HOME=str(home), TMPDIR=str(base), TEMP=str(base), TMP=str(base), PYTHONUTF8='1',
                   PYTHONDONTWRITEBYTECODE='1', ETHOS_OWNER_HOME=str(owner),
                   HERMES_DISABLE_LAZY_INSTALLS='1', UV_OFFLINE='1', PIP_NO_INDEX='1')
        subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--hermes-source', str(source),
                        '--fixture-child', str(desk), str(home)], cwd=desk, env=env, check=True, timeout=120)


if __name__ == '__main__':
    main()
