"""Exercise real Hermes tool dispatch and the Intake policy in a disposable home."""
import argparse
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from unittest.mock import AsyncMock, patch

PLUGIN = Path(__file__).resolve().parents[1] / 'plugins/ethos-intake-scope'
SID = 'local-' + 'a' * 64
WORKER = 'local-' + 'b' * 64
PROFILE = 'ethos-dispatch-fixture'


def native_checks(source, desk, home):
    sys.path.insert(0, str(source))
    from hermes_constants import get_default_hermes_root, get_hermes_home
    from hermes_cli.plugins import get_plugin_manager
    from model_tools import handle_function_call

    assert get_hermes_home().resolve() == home
    assert get_default_hermes_root().resolve() == home.parent.parent
    manager = get_plugin_manager()
    manager.discover_and_load()
    from tools.registry import registry
    assert 'peer_send' in registry.get_tool_names_for_toolset('file'), 'order pointer was not registered'

    def tool(name, params, sid=SID):
        return json.loads(handle_function_call(name, params, task_id='ethos-intake-fixture', session_id=sid,
                                              enabled_toolsets=['file']))

    def refused(name, params, sid=SID):
        result = tool(name, params, sid)
        assert 'ETHOS Intake scope:' in str(result.get('error', '')), (name, result)

    ticket = desk / 'inbox/000001/ticket.md'
    order = desk / 'work-orders/000001/order.md'
    denied = desk / 'output/denied.md'
    original = ticket.read_bytes()
    assert 'synthetic ticket' in str(tool('read_file', {'path': str(ticket)}).get('content'))
    order_bytes = b'# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n'
    good = tool('write_file', {'path': str(order), 'content': order_bytes.decode()})
    assert good.get('verified') is True and order.read_bytes() == order_bytes, good
    pointer = {'to': 'worker', 'text': str(order), 'operation_id': 'intake:order:000001'}
    described = tool('tool_describe', {'names': ['peer_send']})
    assert 'peer_send' in described.get('tools', {}) and not described.get('errors'), described
    notice = tool('peer_send', pointer)
    assert notice.get('state') in ('not_submitted', 'unavailable'), notice
    from gateway.session_context import scoped_session_key
    from hermes_cli.gateway_client import GatewayClientError, GatewayRPCError, NOT_SENT
    gateway = AsyncMock()
    snapshot = {'session_id': WORKER, 'running': False, 'open_requests': [], 'prompts': [], 'pending': []}
    gateway.rpc.side_effect = [snapshot, GatewayRPCError('stale_generation', code=4001), snapshot, GatewayClientError(NOT_SENT),
                               snapshot, {'admission_id': 'c' * 32}]
    @asynccontextmanager
    async def synthetic_connection(_executable):
        yield gateway
    adapter, = [m for m in sys.modules.values()
                if str(getattr(m, '__file__', '')).endswith('order_notice.py') and hasattr(m, 'worker_connection')]
    with patch.object(adapter, 'worker_connection', synthetic_connection), scoped_session_key(f'agent:{PROFILE}:local:dm:{SID}'):
        for reason in ('stale_generation', 'not_sent'):
            rejected = tool('peer_send', pointer)
            assert rejected.get('state') == 'not_submitted' and rejected['reason'] == reason, rejected
        notice = tool('peer_send', pointer)
        assert notice.get('state') == 'accepted', notice
        assert tool('peer_send', pointer) == notice
    gateway.rpc.assert_awaited_with('prompt.submit', session_id=WORKER, text=str(order), input_id=notice['input_id'])
    assert gateway.rpc.await_count == 6
    with sqlite3.connect(desk / '.intake-notices.sqlite') as db:
        attempts = db.execute('SELECT input_id,refusal FROM notices ORDER BY rowid').fetchall()
    db.close()
    assert [row[1] for row in attempts] == ['stale_generation', 'not_sent', None]
    assert len({row[0] for row in attempts}) == 3
    for number, failure in (('000002', GatewayRPCError('storage_unavailable', code=5001)),
                            ('000003', GatewayRPCError('not_found', code=4001))):
        item = desk / 'inbox' / number
        item.mkdir()
        (item / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop'}))
        extra_order = desk / 'work-orders' / number / 'order.md'
        body = f'# Work order {number}\n\nWork requested: Yes.\n\nEND OF ORDER\n'
        assert tool('write_file', {'path': str(extra_order), 'content': body})['verified']
        extra = {'to': 'worker', 'text': str(extra_order), 'operation_id': f'intake:order:{number}'}
        gateway.reset_mock()
        gateway.rpc.side_effect = [snapshot, failure]
        with patch.object(adapter, 'worker_connection', synthetic_connection), scoped_session_key(f'agent:{PROFILE}:local:dm:{SID}'):
            first = tool('peer_send', extra)
            second = tool('peer_send', extra)
        assert first['state'] == second['state'] == 'uncertain' and first['input_id'] == second['input_id']
        assert gateway.rpc.await_count == 2  # one snapshot, one submission
    # Rotate one disposable native transcript. A physical child ID is intentionally
    # unbound even when the stable conversation ID matches the enrollment.
    from persistence_assembly import open_persistence, profile_scope
    from persistence.conversation.lineage import CompressionChild
    from persistence.conversation.messages import NewMessage
    from persistence.conversation.sessions import NewSession
    child = 'ethos-disposable-compression-child'
    store = open_persistence(profile_scope(home=home))
    try:
        store.sessions.create(NewSession(session_id=SID, source='cli'))
        store.lineage.publish_compression_child(SID, CompressionChild(session_id=child, source='cli'),
            [NewMessage.from_live({'role': 'user', 'content': 'Synthetic summary'})], require_compression_lease=False)
        assert store.lineage.tip(SID) == child and store.lineage.lineage(child)[0] == SID
        result = json.loads(handle_function_call('read_file', {'path': str(ticket)}, task_id='ethos-intake-fixture',
            session_id=child, conversation_id=SID, enabled_toolsets=['file']))
        assert 'not the enrolled Intake session' in result.get('error', ''), result
    finally:
        store.close()
    refused('write_file', {'path': str(denied), 'content': 'never write'})
    refused('write_file', {'path': str(ticket), 'content': 'never overwrite'})
    refused('patch', {'path': str(order), 'old_string': 'Order', 'new_string': 'No'})
    refused('read_file', {'path': str(ticket)}, 'other-session')
    assert not denied.exists() and ticket.read_bytes() == original
    assert order.read_bytes() == order_bytes
    switch = desk / 'current-objectives.json'
    data = json.loads(switch.read_bytes())
    data['run']['enabled'] = False
    switch.write_text(json.dumps(data))
    refused('read_file', {'path': str(ticket)})
    assert 'owner_hold' in str(tool('read_file', {'path': str(switch)}).get('content'))
    print('Native file-only dispatch passed one registered Intake pointer to a simulated Worker gateway; two definite refusals remained retryable, and an accepted pointer returned the same receipt on repeat. A native rotated compression child was refused despite its matching conversation root. No live role or model turn.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hermes-source', type=Path, required=True)
    parser.add_argument('--fixture-child', nargs=2, type=Path)
    args = parser.parse_args()
    source = args.hermes_source.resolve(strict=True)
    if args.fixture_child:
        desk, home = [p.resolve(strict=True) for p in args.fixture_child]
        scratch = Path(os.environ['TMPDIR']).resolve(strict=True)
        if not (desk == scratch / 'desk' and home == scratch / '.hermes' / 'profiles' / PROFILE
                and scratch.name.startswith('ethos-intake-scope-')
                and (scratch / 'synthetic-only').is_file() and not source.is_relative_to(scratch)):
            parser.error('refusing input outside the disposable fixture')
        return native_checks(source, desk, home)
    temp_root = Path(os.environ['TMPDIR']).resolve(strict=True)
    assert not temp_root.is_relative_to(PLUGIN.parents[3])
    with tempfile.TemporaryDirectory(prefix='ethos-intake-scope-', dir=temp_root) as tmp:
        base = Path(tmp).resolve()
        (base / 'synthetic-only').touch(exist_ok=False)
        desk, home = base / 'desk', base / '.hermes' / 'profiles' / PROFILE
        for p in ('inbox/000001', 'work-orders', 'review-pile', 'output'):
            (desk / p).mkdir(parents=True)
        (desk / 'inbox/000001/ticket.md').write_bytes(b'synthetic ticket\n')
        (desk / 'inbox/000001/source.json').write_text(json.dumps({'number': '000001', 'source': 'desk-drop'}))
        (desk / 'role-bindings.json').write_text(json.dumps({'schema': 'ethos.role-bindings.v1', 'roles': {
            'intake': {'session_id': SID, 'profile': PROFILE, 'route': f'agent:{PROFILE}:local:dm:{SID}'},
            'worker': {'session_id': WORKER, 'profile': 'default', 'route': f'agent:main:local:dm:{WORKER}'}}}))
        (desk / 'current-objectives.json').write_text(json.dumps({
            'schema': 'ethos.current-objectives.v1', 'run': {'enabled': True, 'owner_hold': False},
        }))
        shutil.copytree(PLUGIN, home / 'plugins' / PLUGIN.name)
        (home / 'config.yaml').write_text(json.dumps({
            'plugins': {'enabled': [PLUGIN.name], 'entries': {PLUGIN.name: {'settings': {
                'desk_root': str(desk), 'session_id': SID, 'order_notice': True,
                'hermes_bin': str(base / 'no-real-gateway-executable')}}}},
            'terminal': {'backend': 'local', 'cwd': str(desk)},
        }))
        env = {k: os.environ[k] for k in ('SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATH', 'PATHEXT') if k in os.environ}
        env.update(HOME=str(base), USERPROFILE=str(base), LOCALAPPDATA=str(base / 'local'), APPDATA=str(base / 'roaming'),
                   HERMES_HOME=str(home), TMPDIR=str(base), TEMP=str(base), TMP=str(base), PYTHONUTF8='1',
                   HERMES_DISABLE_LAZY_INSTALLS='1', UV_OFFLINE='1', PIP_NO_INDEX='1')
        subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--hermes-source', str(source),
                        '--fixture-child', str(desk), str(home)], cwd=desk, env=env, check=True, timeout=35)


if __name__ == '__main__':
    main()
