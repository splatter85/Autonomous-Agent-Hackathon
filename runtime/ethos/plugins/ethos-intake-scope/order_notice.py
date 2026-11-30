"""One native, no-reply work-order pointer from the bound Intake to the enrolled Worker."""
import json
import re
import sqlite3
import subprocess
import time
import uuid
from contextlib import asynccontextmanager, closing
from pathlib import Path
from urllib.parse import urlsplit

# Intake sends the pointer right after END OF ORDER; the spool archives once the work-order folder has
# been quiet for 4 s, on its next pass (2 s), so usually within about 7 s.
ARCHIVE_WAIT_SECONDS, ARCHIVE_POLL_SECONDS = 15.0, 0.25


def archived_hold(root, number, publication):
    """The admission hold for the order, waiting a bounded time for the spool to archive it."""
    deadline = time.monotonic() + ARCHIVE_WAIT_SECONDS
    while True:
        hold, _ = publication.admission_hold(root, number)
        if hold != publication.HOLD_UNARCHIVED or time.monotonic() >= deadline:
            return hold
        time.sleep(ARCHIVE_POLL_SECONDS)


@asynccontextmanager
async def worker_connection(hermes_bin):
    import asyncio
    from hermes_cli.gateway_client import GatewayClient
    from websockets.asyncio.client import connect

    ticket = await asyncio.to_thread(subprocess.run,
        [hermes_bin, '-p', 'default', 'gateway', 'attach', '--json'],
        capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
    grant = json.loads(ticket.stdout)
    url = urlsplit(grant['url'])
    if url.scheme not in ('ws', 'wss') or url.hostname not in ('127.0.0.1', '::1', 'localhost'):
        raise ValueError('the enrolled Worker gateway must be local')
    async with connect(grant['url'], subprotocols=grant['protocols'], proxy=None) as ws:
        if ws.subprotocol != 'hermes-gateway-v1':
            raise ValueError('unrecognized Worker gateway protocol')
        async with GatewayClient(ws) as client:
            yield client


def destination(scope, host_session, host_profile, host_route, path):
    from . import _regular, publication

    bindings_file = scope.root / 'role-bindings.json'
    _regular(bindings_file)
    bindings = json.loads(bindings_file.read_bytes())
    if bindings.get('schema') != 'ethos.role-bindings.v1':
        raise ValueError('desk binding unavailable')
    intake, worker = (bindings['roles'][role] for role in ('intake', 'worker'))
    if (scope.session_id != host_session or intake['session_id'] != host_session
            or host_profile != intake['profile'] or host_profile == 'default'
            or host_route != intake['route'] or host_route != f'agent:{host_profile}:local:dm:{host_session}'):
        raise ValueError('the current native turn is not enrolled Intake')
    sid = worker['session_id']
    if (worker['profile'] != 'default' or not re.fullmatch(r'local-[0-9a-f]{64}', sid) or sid == host_session
            or worker['route'] not in {f'agent:{p}:local:dm:{sid}' for p in ('default', 'main')}):
        raise ValueError('Worker binding unavailable')
    scope._run()
    desk = json.loads((scope.root / 'current-objectives.json').read_bytes())
    if desk.get('current_task') is not None:
        raise ValueError('Worker has an outstanding task; leave its current assignment in place')
    relative = path.relative_to(scope.root).as_posix()
    if any(task.get('order') == relative for task in desk.get('closed_tasks', [])):
        raise ValueError('this work order has already closed')
    if any(task.get('order') == relative for task in desk.get('parked_tasks') or []):
        raise ValueError('this work order already has a parked task')
    number = path.parent.name
    # ECH-6: the pointer goes only to an archived package that still matches its manifest. It waits up
    # to ARCHIVE_WAIT_SECONDS for the spool's archive; after that, or on any other hold, it is refused and
    # the monitor's order scan is the (visible) fallback.
    hold = archived_hold(scope.root, number, publication)
    if hold:
        raise ValueError(hold)
    manifest = scope.root / 'originals' / number / 'source.json'
    scope._chain(('originals', number))
    _regular(manifest)
    source = json.loads(manifest.read_bytes())
    if source.get('number') != number or source.get('source') not in ('desk-drop', 'mailpit'):
        raise ValueError('order has no matching captured item')
    with path.open('rb') as stream:
        header = [stream.readline(128).rstrip(b'\r\n') for _ in range(3)]
    if (header[:2] != [f'# Work order {number}'.encode('ascii'), b'']
            or header[2] not in (b'Work requested: Yes.', b'**Work requested:** Yes.')):
        raise ValueError('the order does not request Worker action')
    return sid


def saved_notice(db, operation):
    return db.execute('SELECT recipient,input_id,admission_id FROM notices WHERE operation=? AND refusal IS NULL',
                      (operation,)).fetchone()


def definite_refusal(exc):
    try:
        from hermes_cli.gateway_client import GatewayClientError, GatewayRPCError, NOT_SENT
    except ImportError:
        return None
    if isinstance(exc, GatewayRPCError):
        # Storage/lookup failures can also be emitted when publishing an already
        # committed admission. Only documented pre-admission fences release the slot.
        if exc.code == -32601:
            return 'unknown_method'
        if exc.code == 4001 and str(exc) in {'stale_generation', 'session_busy'}:
            return str(exc)
        return None
    if type(exc) is GatewayClientError and str(exc) == NOT_SENT:
        return 'not_sent'
    return None


async def send_notice(scope, params, *, host_session, host_profile, host_route, hermes_bin, connect=None):
    from . import _regular

    def check():
        if scope(tool_name='peer_send', args=params, session_id=host_session) is not None:
            raise ValueError('only a complete order pointer from the enrolled Intake is eligible')
        return destination(scope, host_session, host_profile, host_route, Path(params['text']))

    sid = check()
    op = params['operation_id']
    store = scope.root / '.intake-notices.sqlite'
    if store.exists() or store.is_symlink():
        _regular(store)
    with closing(sqlite3.connect(store)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS notices (operation TEXT NOT NULL, recipient TEXT NOT NULL, '
                   'input_id TEXT PRIMARY KEY, admission_id TEXT, refusal TEXT)')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS one_outstanding_notice ON notices(operation) WHERE refusal IS NULL')
        previous = saved_notice(db, op)
        if previous is not None:
            recipient, input_id, admission = previous
            return {'state': 'accepted' if admission else 'uncertain', 'recipient': recipient,
                    'input_id': input_id, 'admission_id': admission}
        async with (connect or worker_connection)(hermes_bin) as gw:
            snapshot = await gw.rpc('session.resume', session_id=sid, omit_messages=True)
            if (snapshot.get('session_id') != sid or snapshot.get('running') is not False
                    or any(snapshot.get(field) != [] for field in ('pending', 'prompts', 'open_requests'))):
                return {'state': 'not_submitted', 'reason': 'Worker is busy, queued, awaiting approval, or unknown'}
            if check() != sid:
                return {'state': 'not_submitted', 'reason': 'enrollment changed'}
            input_id = str(uuid.uuid4())
            with db:
                added = db.execute('INSERT OR IGNORE INTO notices VALUES (?, ?, ?, NULL, NULL)', (op, sid, input_id))
            if not added.rowcount:
                saved = saved_notice(db, op)
                if saved is None:
                    return {'state': 'not_submitted', 'reason': 'concurrent reservation was refused before admission'}
                recipient, input_id, admission = saved
                return {'state': 'accepted' if admission else 'uncertain', 'recipient': recipient,
                        'input_id': input_id, 'admission_id': admission}
            # The committed row prevents replay even if the process loses the RPC response.
            try:
                if check() != sid:
                    raise ValueError('binding changed before admission')
            except (OSError, ValueError, KeyError, TypeError):
                with db:
                    db.execute('UPDATE notices SET refusal=? WHERE input_id=?', ('controls_changed', input_id))
                return {'state': 'not_submitted', 'reason': 'controls or binding changed before admission'}
            try:
                reply = await gw.rpc('prompt.submit', session_id=sid, text=params['text'], input_id=input_id)
            except Exception as exc:
                refusal = definite_refusal(exc)
                if refusal is not None:
                    with db:
                        db.execute('UPDATE notices SET refusal=? WHERE input_id=?', (refusal, input_id))
                    return {'state': 'not_submitted', 'input_id': input_id, 'reason': refusal}
                return {'state': 'uncertain', 'input_id': input_id}
            aid = reply.get('admission_id') if isinstance(reply, dict) else None
            if not isinstance(aid, str) or not re.fullmatch('[0-9a-f]{32}', aid):
                return {'state': 'uncertain', 'input_id': input_id}
            with db:
                db.execute('UPDATE notices SET admission_id=? WHERE operation=? AND input_id=?', (aid, op, input_id))
            return {'state': 'accepted', 'input_id': input_id, 'admission_id': aid, 'recipient': sid}


def register_notice(ctx, scope):
    import asyncio
    from gateway.session_context import bound_session_key
    from hermes_constants import get_hermes_home, profile_name_for_home

    executable = ctx.get_config('hermes_bin', None) or 'hermes'
    def send(params, **host):
        if not host.get('task_id') or host.get('turn_origin'):
            return json.dumps({'state': 'not_submitted', 'reason': 'ordinary enrolled Intake turn required'})
        try:
            result = asyncio.run(send_notice(scope, params, host_session=host.get('session_id'),
                host_profile=profile_name_for_home(get_hermes_home()), host_route=bound_session_key(),
                hermes_bin=executable))
        except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
            result = {'state': 'unavailable', 'reason': 'inspect desk controls, enrolled bindings and receipt before retry'}
        return json.dumps(result)

    description = 'Notify only the enrolled Worker of one completed, work-requesting order. No reply is requested.'
    ctx.register_tool(name='peer_send', toolset='file', handler=send, schema={
        'name': 'peer_send', 'description': description, 'parameters': {'type': 'object',
        'properties': {'to': {'type': 'string', 'enum': ['worker']}, 'text': {'type': 'string',
            'description': 'Absolute path of the complete numbered order.md'},
            'operation_id': {'type': 'string', 'description': 'intake:order: followed by the item number'}},
        'required': ['to', 'text', 'operation_id'], 'additionalProperties': False}})
