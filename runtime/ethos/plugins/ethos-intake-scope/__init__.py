"""Fail-closed pre_tool_call policy for one local ETHOS Intake session.

This is a Hermes tool policy, not an OS sandbox. A trusted operator owns the
folder structure and installs only reviewed hooks in the Intake profile.
"""
import json
import ntpath
import os
import re
import stat
from pathlib import Path, PureWindowsPath

from . import publication

READ_ROOTS = frozenset({'inbox', 'work-orders', 'review-pile'})
WRITE_ROOTS = frozenset({'work-orders', 'review-pile'})
# Spool-written facts the reply helper trusts; never Intake's to write, even if WRITE_ROOTS widens.
NEVER_WRITE = frozenset({'sender-records', 'originals', 'inbox', 'no-work'})
LOCAL_FILES = frozenset({('current-objectives.json',), ('roles', 'intake', 'AGENTS.md')})
ARGUMENTS = {
    'read_file': {'path', 'offset', 'limit'},
    'write_file': {'path', 'content'},
    'search_files': {'path', 'target', 'pattern', 'limit', 'offset'},
    'peer_send': {'to', 'text', 'operation_id'},
    'tool_describe': {'names'},
    'peer_status': {'message_id'},
    'peer_ack': {'message_id', 'claim_token'},
}


HEADER_LINES = ('Work requested: Yes.', 'Work requested: No.', '**Work requested:** Yes.',
                '**Work requested:** No.')


class OrderHeader(ValueError):
    """A finished order whose header the monitor and the order notice would not read."""


class NotCurrent(ValueError):
    """A numbered write outside the one item Intake is working on, or into a published order."""


def _check_order_header(number, content):
    # Split exactly as the readers do: on LF, one trailing CR removed (no other line breaks).
    lines = [line[:-1] if line.endswith(chr(13)) else line for line in content.split(chr(10))]
    if not any(line.strip() for line in lines) or [l for l in lines if l.strip()][-1].strip() != 'END OF ORDER':
        return  # an unfinished draft may use any header
    exact = lines[:-1] if lines[-1] == '' else lines
    if exact[-1] != 'END OF ORDER':
        raise OrderHeader('a finished order ends with the line `END OF ORDER` exactly: no spaces around it and '
                          'no blank line after it.')
    if lines[:2] != [f'# Work order {number}', ''] or len(lines) < 3 or lines[2] not in HEADER_LINES:
        raise OrderHeader(
            f'a finished order must start with the lines `# Work order {number}`, a blank line, and exactly '
            'one of `Work requested: Yes.` or `Work requested: No.` (nothing after it on that line). Anything '
            'else, such as a question for the Director or a partly approved request, belongs in the body '
            'below the header.')


def _block(reason):
    return {'action': 'block', 'message': f'ETHOS Intake scope: {reason}'}


def _metadata(path):
    m = path.lstat()
    if (stat.S_ISLNK(m.st_mode) or
            getattr(m, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError('redirected paths are not allowed')
    return m


def _regular(path):
    m = _metadata(path)
    if not stat.S_ISREG(m.st_mode) or m.st_nlink != 1:
        raise ValueError('expected a single-link regular file')


def _directory(path):
    if not stat.S_ISDIR(_metadata(path).st_mode):
        raise ValueError('expected a local directory')


def _reserved(name):
    if hasattr(ntpath, 'isreserved'):
        return ntpath.isreserved(name)
    return PureWindowsPath(name).is_reserved()


def _normal_component(part):
    return (re.fullmatch(r'[A-Za-z0-9_. -]+', part) and part not in {'.', '..'}
            and not part.endswith((' ', '.')) and not _reserved(part))


class IntakeScope:
    def __init__(self, root, session_id, *, notice_enabled=False):
        self.root = Path(root)
        if (not self.root.is_absolute() or self.root.drive.startswith('\\\\')
                or '..' in self.root.parts or not re.fullmatch(r'local-[0-9a-f]{64}', session_id)):
            raise ValueError('require an absolute local desk and exact ordinary session')
        self.session_id = session_id
        self.notice_enabled = notice_enabled is True
        self._check_root()

    def _check_root(self):
        for part in reversed((self.root, *self.root.parents)):
            _directory(part)

    def _path(self, raw):
        if not isinstance(raw, str):
            raise ValueError('expected an absolute native desk path')
        p = Path(raw)
        if not p.is_absolute() or not p.is_relative_to(self.root):
            raise ValueError('outside the desk')
        parts = p.relative_to(self.root).parts
        if not parts or not all(_normal_component(part) for part in parts):
            raise ValueError('invalid path component')
        self._check_root()
        return p, parts

    def _chain(self, parts, *, missing=False):
        cur = self.root
        for index, name in enumerate(parts, 1):
            cur /= name
            try:
                _directory(cur)
            except FileNotFoundError:
                # Owners make the scope root; native write_file may create nested work-order dirs.
                if missing and index > 1:
                    return
                raise

    def _run(self, *, resting_ok=False):
        """Owner hold or unknown state: always refused. Run off by an enrolled role with no owner hold
        is the Worker resting between orders (objectives.idle_pause), not a STOP: with resting_ok,
        Intake may still read and write its own folders. The order notice wakes the Worker, so it
        keeps requiring Run on; the monitor offers a complete order to a resting Worker itself."""
        file = self.root / 'current-objectives.json'
        _regular(file)
        data = json.loads(file.read_bytes())
        run = data['run']
        if data['schema'] != 'ethos.current-objectives.v1' or run['owner_hold'] is not False:
            raise ValueError('run unknown or owner-held')
        resting = (run['enabled'] is False and isinstance(run.get('set_by'), str)
                   and run['set_by'].startswith('role:'))
        if run['enabled'] is not True and not (resting_ok and resting):
            raise ValueError('run is off')

    def _search(self, p, parts, args):
        if parts[0] not in READ_ROOTS or args.get('target') != 'files' or args.get('pattern') != '*':
            raise ValueError('only literal name listing in an approved folder is allowed')
        self._chain(parts)
        # The native search backend may walk the directory recursively. Reject redirected
        # entries first rather than teach its alternate traversal modes to the model.
        def raise_error(exc):
            raise exc
        for parent, dirs, files in os.walk(p, followlinks=False, onerror=raise_error):
            for name in dirs:
                _directory(Path(parent) / name)
            for name in files:
                _regular(Path(parent) / name)

    def _current_item_only(self, parts):
        """Numbered work-orders/N and review-pile/N writes: only the current eligible item (the
        monitor's rule, publication.current_item: a later item only after every older completed item
        is archived, frozen PUB-01), and nothing under a work order once its order.md is complete,
        except a complete order older than its item's capture (the monitor wakes Intake to redo it).
        Drafts stay writable. A write the guard already allowed can still land after the order is
        completed or archived (PUB-03a, a labelled known gap)."""
        if not publication.NUMBER.fullmatch(parts[1]):
            return
        number = parts[1]
        current = publication.current_item(self.root, publication.parked_intake_items(self.root))
        if number == current:
            return  # its order is a draft, or complete but older than the item (Intake is woken to redo it)
        if publication.has_complete_order(self.root / 'work-orders' / number / 'order.md'):
            raise NotCurrent(f'work order {number} is complete, so its work-orders and review-pile folders are '
                             'closed to Intake. A late attachment or correction cannot be added by Intake; the '
                             'owner or operator must add it.')
        pending = publication.archive_pending(self.root)
        if current is None and pending:
            raise NotCurrent(f'item {number} is not eligible yet: item {pending} is complete and not yet archived. '
                             'The next item becomes eligible once the spool archives it (a few seconds).')
        raise NotCurrent(f'item {number} is not the current eligible item'
                         + (f' ({current}); write only its order and notes.' if current else
                            '; no captured item is waiting for an order.'))

    def _send(self, args):
        path, parts = self._path(args.get('text'))
        if (args.get('to') != 'worker' or len(parts) != 3 or parts[0] != 'work-orders'
                or not re.fullmatch(r'[0-9]{6,}', parts[1]) or parts[2] != 'order.md'
                or args.get('operation_id') != f'intake:order:{parts[1]}'):
            raise ValueError('only one completed order path to the enrolled Worker is allowed')
        self._chain(parts[:-1])
        _regular(path)
        with path.open('rb') as stream:
            last = b''
            for last in stream:
                pass
        if last.rstrip(b'\r\n') != b'END OF ORDER':
            raise ValueError('the work order is not complete')

    def __call__(self, *, tool_name, args, session_id='', **_):
        if self.session_id != session_id:
            return _block('not the enrolled Intake session')
        if tool_name not in ARGUMENTS or not isinstance(args, dict) or set(args) - ARGUMENTS[tool_name]:
            return _block('tool or arguments not allowed')
        try:
            if tool_name in ('peer_status', 'peer_ack'):
                # The actual peer adapter authenticates sender, receipt and claim.
                return None
            if tool_name == 'tool_describe':
                # Hermes defers the pointer's schema on real model turns. The
                # lookup is read-only; no generic catalog or tool_call grant.
                if not self.notice_enabled or args.get('names') != ['peer_send']:
                    raise ValueError('only the configured pointer schema is available')
                self._run()
                return None
            if tool_name == 'peer_send':
                self._run()
                self._send(args)
                return None
            path, parts = self._path(args.get('path'))
            if tool_name == 'read_file' and parts in LOCAL_FILES:
                self._chain(parts[:-1])
                _regular(path)
                return None
            self._run(resting_ok=True)
            if tool_name == 'search_files':
                self._search(path, parts, args)
            elif tool_name == 'read_file':
                if len(parts) < 2 or parts[0] not in READ_ROOTS:
                    raise ValueError('read outside approved folders')
                self._chain(parts[:-1])
                _regular(path)
            else:
                if (len(parts) < 2 or parts[0] not in WRITE_ROOTS or parts[0] in NEVER_WRITE
                        or not isinstance(args.get('content'), str)):
                    raise ValueError('writes must stay in work-orders or review-pile')
                self._chain(parts[:-1], missing=True)
                try:
                    _regular(path)
                except FileNotFoundError:
                    pass
                self._current_item_only(parts)
                if (len(parts) == 3 and parts[0] == 'work-orders' and parts[2] == 'order.md'
                        and re.fullmatch(r'[0-9]{6,}', parts[1])):
                    _check_order_header(parts[1], args['content'])
        except (OrderHeader, NotCurrent) as exc:
            return _block(str(exc))
        except (OSError, ValueError, KeyError, TypeError):
            return _block('path, run state or order does not meet the desk policy')
        return None


def register(ctx):
    try:
        policy = IntakeScope(ctx.get_config('desk_root', ''), ctx.get_config('session_id', ''),
                             notice_enabled=ctx.get_config('order_notice', False))
    except (OSError, ValueError, TypeError):
        def deny_unconfigured(**_):
            return _block('desk or session configuration unavailable')
        policy = deny_unconfigured
    ctx.register_hook('pre_tool_call', policy)
    if isinstance(policy, IntakeScope) and policy.notice_enabled:
        from .order_notice import register_notice
        register_notice(ctx, policy)
