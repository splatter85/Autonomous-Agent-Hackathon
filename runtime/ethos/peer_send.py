"""Send one role-to-role message through the documented Hermes gateway route. Model-free.

  python -B RUNTIME/peer_send.py --root DESK --from-session OWN_SESSION --to director|continuity|worker \
      --text-file FILE --operation-id ID
  python -B RUNTIME/peer_send.py --root DESK --check ID

The sender and the destination are both resolved from DESK/role-bindings.json just before sending;
a typed name is never identity. The text file must lie in the sender's own writable area (Worker:
output/, Director and Continuity: roles/<role>/) and is sent verbatim under one fixed header line
naming the sender role. Refused under an owner STOP (desk record or owner ledger); a role's idle
pause does not block it. The destination must be idle with nothing queued or awaiting approval.

A receipt DESK/.peer-sends/ID.json is written before anything can cross the gateway:
prepared -> submitting -> sent | uncertain, or refused (nothing was admitted; the same ID may be
tried again). A sent or uncertain ID is never sent again. `check` reads the receipt back and looks
the input up, read-only, in the destination's native admission store; not finding it proves nothing.
The connection uses the operator principal: this proves transport, not who wrote the text.
"""
import argparse
import asyncio
import hashlib
import json
import re
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor  # noqa: E402
import objectives  # noqa: E402
import owner_controls  # noqa: E402
from local_files import local_directory, regular_file, serialized, write_json  # noqa: E402
from peer_inspection import enrolled_peer  # noqa: E402

ROLES = ('worker', 'director', 'continuity')
MAX_TEXT = 8192
OPERATION = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}')
RECEIPTS = '.peer-sends'
NEVER_AGAIN = ('submitting', 'sent', 'uncertain')


class Refused(ValueError):
    pass


def header(role: str) -> str:
    return f'[ETHOS peer message from the {role}]'


def receipt_path(root: Path, operation: str) -> Path:
    if not isinstance(operation, str) or not OPERATION.fullmatch(operation):
        raise Refused('operation id must be 1-80 letters, digits, dots, dashes or underscores')
    return root / RECEIPTS / f'{operation}.json'


def sender_role(root: Path, session: str) -> str:
    for role in ROLES:
        try:
            if enrolled_peer(root, role)[1] == session:
                return role
        except (OSError, ValueError, KeyError):
            continue
    raise Refused('--from-session is not an enrolled Worker, Director or Continuity session')


def own_text(root: Path, role: str, value: str) -> str:
    raw = Path(value)
    path = (raw if raw.is_absolute() else root / raw).resolve()
    try:
        parts = tuple(p.casefold() for p in path.relative_to(root.resolve()).parts)
    except ValueError:
        raise Refused('the text file must be inside the desk') from None
    area = ('output',) if role == 'worker' else ('roles', role)
    if len(parts) <= len(area) or parts[:len(area)] != area:
        raise Refused(f'the text file must be under {"/".join(area)}/, the sender\'s own writable area')
    if not regular_file(path) or path.stat().st_nlink != 1:
        raise Refused('the text file must be a single-link regular file')
    data = path.read_bytes()
    if len(data) > MAX_TEXT:
        raise Refused(f'the text is over {MAX_TEXT} bytes; send a shorter message or point to a desk file')
    text = data.decode('utf-8-sig')
    if not text.strip():
        raise Refused('the text is empty')
    return text


def controls_open(root: Path) -> bool:
    try:
        run = objectives.load(root).get('run')
    except (OSError, ValueError):
        return False
    return isinstance(run, dict) and run.get('owner_hold') is False and not owner_controls.ledger_stopped(root)


def refused_before_admission(error) -> bool:
    """The gateway's documented pre-admission fences, as in the Intake order notice."""
    if not isinstance(error, dict):
        return False
    code, message = error.get('code'), error.get('message')
    return code == -32601 or (code == 4001 and message in ('stale_generation', 'session_busy'))


async def send(root: Path, *, from_session: str, to: str, text_file: str, operation: str,
               open_gateway=None) -> dict:
    root = local_directory(Path(root).absolute())
    path = receipt_path(root, operation)
    role = sender_role(root, from_session)
    if to not in ROLES or to == role:
        raise Refused('--to must be one of the other roles: ' + ', '.join(r for r in ROLES if r != role))
    body = f'{header(role)}\n{own_text(root, role, text_file)}'
    digest = hashlib.sha256(body.encode('utf-8')).hexdigest()
    profile, sid = enrolled_peer(root, to)
    local_directory(root / RECEIPTS, create=True)
    with serialized(root, '.peer-sends-lock.sqlite'):
        previous = None
        if path.exists() or path.is_symlink():
            if not regular_file(path):
                raise Refused('the receipt path is not a regular file')
            previous = json.loads(path.read_bytes())
            if (previous.get('from'), previous.get('to'), previous.get('sha256')) != (role, to, digest):
                raise Refused('this operation id was already used for a different message')
            if previous.get('state') in NEVER_AGAIN:
                return dict(previous, note='already handed to the gateway; never sent again. Use check.')
        if not controls_open(root):
            raise Refused('the owner STOP is in force; nothing was sent')
        attempt = (previous or {}).get('attempt', 0) + 1
        receipt = {'operation_id': operation, 'from': role, 'from_session': from_session, 'to': to,
                   'to_session': sid, 'profile': profile, 'sha256': digest, 'bytes': len(body.encode('utf-8')),
                   'attempt': attempt, 'state': 'prepared', 'at': time.time(),
                   'input_id': str(uuid.uuid5(uuid.NAMESPACE_URL, f'ethos-peer-send:{root.as_posix()}:{operation}:{attempt}'))}
        write_json(path, receipt, replace=True)  # lands before any request can cross the gateway

        def refuse(reason):
            receipt.update(state='refused', reason=reason)
            write_json(path, receipt, replace=True)
            return receipt

        try:
            gw = await (open_gateway or monitor.Gateway.open)(profile)
        except Exception:
            return refuse('no gateway for the destination profile')
        try:
            try:  # nothing submitted yet: any failure here is a refusal before admission
                info, error = await gw.rpc('session.resume', session_id=sid, omit_messages=True)
            except Exception:
                info, error = None, 'transport lost during resume'
            if error is not None or not isinstance(info, dict) or info.get('session_id') != sid:
                return refuse('the destination session could not be resumed')
            if (info.get('running') is not False
                    or any(info.get(key) != [] for key in ('pending', 'prompts', 'open_requests'))):
                return refuse('the destination is busy, queued, awaiting approval or unknown; try again later')
            if not controls_open(root) or enrolled_peer(root, to) != (profile, sid):
                return refuse('owner controls or the destination changed before sending')
            receipt['state'] = 'submitting'  # from here the request may cross: never resent if unproven
            write_json(path, receipt, replace=True)
            try:
                result, error = await gw.rpc('prompt.submit', session_id=sid, text=body, input_id=receipt['input_id'])
            except Exception:
                result, error = None, 'transport lost mid-send'
            aid = result.get('admission_id') if isinstance(result, dict) else None
            if error is None and isinstance(aid, str) and aid:
                receipt.update(state='sent', admission_id=aid)
            elif refused_before_admission(error):
                return refuse(f"the gateway refused before admission: {error.get('message')}")
            else:
                receipt['state'] = 'uncertain'
            write_json(path, receipt, replace=True)
            return receipt
        finally:
            close = getattr(gw, 'close', None)
            if close is not None:
                try:
                    await close()
                except Exception:
                    pass


def check(root: Path, operation: str, hermes_home: Path) -> dict:
    root = local_directory(Path(root).absolute())
    path = receipt_path(root, operation)
    if not regular_file(path):
        raise Refused('no receipt for this operation id')
    with serialized(root, '.peer-sends-lock.sqlite'):
        receipt = json.loads(path.read_bytes())
        if receipt.get('state') in ('submitting', 'uncertain', 'sent'):
            db = monitor.role_db(root, receipt['to'], hermes_home)
            try:
                rows = monitor.store_rows(db, 'select admission_id, status, outcome from session_admissions '
                                              'where target_session_id=? and request_id=?',
                                          (receipt['to_session'], receipt['input_id']))
            except RuntimeError:
                return dict(receipt, native='admission store unavailable; delivery not confirmed')
            landed = [row for row in rows if row[2] != 'rejected']
            if landed:
                aid, status, outcome = landed[-1]
                if receipt['state'] != 'sent':
                    receipt.update(state='sent', admission_id=aid)
                    write_json(path, receipt, replace=True)
                return dict(receipt, native={'admission_id': aid, 'status': status, 'outcome': outcome})
            if receipt['state'] != 'sent':
                return dict(receipt, native='not found; that proves nothing. Never resend; ask the owner.')
        return receipt


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     allow_abbrev=False)
    parser.add_argument('--root', required=True, help='desk root')
    parser.add_argument('--from-session', help="the sender's own enrolled session id")
    parser.add_argument('--to', choices=ROLES)
    parser.add_argument('--text-file', help="message file in the sender's own writable area")
    parser.add_argument('--operation-id', help='a new id for this message (letters, digits, . _ -)')
    parser.add_argument('--check', metavar='OPERATION_ID', help='read back one receipt instead of sending')
    parser.add_argument('--hermes-home', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    sending = (args.from_session, args.to, args.text_file, args.operation_id)
    if args.check is not None and any(v is not None for v in sending):
        parser.error('--check takes only --root')
    if args.check is None and any(v is None for v in sending):
        parser.error('send needs --from-session, --to, --text-file and --operation-id')
    try:
        if args.check is None:
            result = asyncio.run(send(Path(args.root), from_session=args.from_session, to=args.to,
                                      text_file=args.text_file, operation=args.operation_id))
        else:
            result = check(Path(args.root), args.check, args.hermes_home or owner_controls.default_hermes_home())
    except (OSError, ValueError, KeyError) as error:
        print(json.dumps({'error': str(error)}))
        return 2
    print(json.dumps(result, indent=2))
    return {'sent': 0, 'uncertain': 3, 'submitting': 3, 'refused': 4}.get(result.get('state'), 0)


if __name__ == '__main__':
    sys.exit(main())
