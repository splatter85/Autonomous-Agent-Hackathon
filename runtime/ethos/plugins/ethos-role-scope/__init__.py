"""Per-session pre_tool_call policy for the ETHOS Worker, Director and Continuity.

These three roles are ordinary chats in the owner's shared working profile, so this hook acts only
on the configured role sessions and on their Hermes lineage (a compression child or a delegate
reports the role's session as its conversation_id). Every other session passes through untouched.

For a role session the hook is an allow-list: a tool it does not name is refused, so a tool the host
adds later is not silently allowed. Side-effecting calls recheck the owner STOP (the desk record and
the external owner ledger) every time. Hermes ignores a hook that raises, which would let the tool
run, so every failure inside a role session is turned into a refusal here.

This is a Hermes tool policy, not an OS sandbox: every role runs as the same Windows user.
"""
import importlib.util
import json
import logging
import ntpath
import os
import re
import stat
import sys
from pathlib import Path, PureWindowsPath

logger = logging.getLogger(__name__)

SESSION = re.compile(r'local-[0-9a-f]{64}')
ROLES = ('worker', 'director', 'continuity')
PEERS = {'worker': ('director', 'continuity', 'intake'), 'director': ('worker', 'continuity'),
         'continuity': ('worker', 'director', 'intake')}
ALL_ROLES = ('worker', 'director', 'continuity', 'intake')
# Raw outside material and the spool's own state (every dot-folder) are never read by these roles.
NO_READ = frozenset({'inbox', 'originals', 'desk-drop'})
# The no-resend ledger and the sent copies are written only by the reviewed receiving scripts.
SCRIPT_OWNED = frozenset({('output', 'receiving-ledger.json'), ('output', 'receiving-ledger.json.tmp')})
NOTES = frozenset({'agents.md', 'agents.override.md', 'claude.md', 'hermes.md'})
# A foreground terminal command is capped so Hermes cannot promote a long one to a background process.
MAX_TIMEOUT = 600

ARGUMENTS = {
    'read_file': {'path', 'offset', 'limit'},
    'write_file': {'path', 'content'},
    'patch': {'path', 'old_string', 'new_string', 'replace_all', 'mode'},
    'search_files': {'path', 'pattern', 'target', 'file_glob', 'limit', 'offset', 'order', 'output_mode',
                     'context'},
    # Foreground only; the notify/heartbeat keys have no effect without background (Hermes normalizes them).
    'terminal': {'command', 'timeout', 'workdir', 'background', 'pty', 'notify', 'heartbeat',
                 'persist_on_release', 'notify_on_complete', 'watch_patterns'},
    'peer_send': {'to', 'text', 'operation_id'},
    'peer_status': {'message_id'},
    'peer_ack': {'message_id', 'claim_token'},
}
COMMON = frozenset({'read_file', 'write_file', 'patch', 'search_files', 'terminal', 'peer_send', 'peer_status',
                    'peer_ack', 'todo_list', 'skills_list', 'skill_view'})
ALLOWED = {
    # web_search/web_extract: the Worker's documented research route (operator/ITERATIVE_RESEARCH.md).
    'worker': COMMON | {'web_search', 'web_extract'},
    'director': COMMON,
    'continuity': COMMON,
}
# Host tools with no desk or outside effect; their arguments are the host's own.
NO_EFFECT = frozenset({'read_file', 'search_files', 'peer_status', 'peer_ack', 'todo_list', 'skills_list',
                       'skill_view'})

# Reviewed model-free commands, by script: {subcommand: (options, positional count)}.
# An option maps to 0 (flag), 1 (one value) or '*' (repeatable value). argparse accepts
# abbreviations and --opt=value, so anything that is not an exact option below is refused.
INVITE_READ = {'--order': 1, '--invite': 1, '--expect-date': 1, '--expect-start': 1, '--expect-end': 1,
               '--expect-zone': 1}
SPECS = {
    'objectives': {
        'status': ({}, 0), 'peer-status': ({}, 1), 'receipt': ({}, 2), 'hash': ({}, 1),
        'task': ({'--id': 1, '--order': 1, '--state': 1, '--evidence': '*', '--dependency': '*', '--close': 0,
                  '--no-order': 0}, 0),
        'pause': ({'--reason': 1, '--session': 1}, 0),
        'checkpoint': ({'--id': 1, '--next-step': 1, '--session': 1}, 0),
        'park': ({'--id': 1, '--session': 1}, 0), 'resume-parked': ({'--id': 1, '--session': 1}, 0),
        'stop': ({'--reason': 1}, 0),
    },
    'ledger': {
        'register': ({'--order': 1, '--slip': 1, '--po': 1, '--shipment': 1, '--route': 1, '--sender': 1,
                      '--message-id': 1, '--columns': '*'}, 0),
        'current': ({'--po': 1}, 0), 'show': ({'--order': 1}, 0),
    },
    'reconcile': {
        None: ({'--po': 1, '--purchase-order': 1, '--dock-count': 1, '--from-ledger': 0, '--slip': '*',
                '--columns': '*', '--format': 1, '--out': 1, '--verify-report': 1}, 0),
    },
    # `reply.py settle` is the owner's release of an uncertain reply; no role may run it.
    'reply': {
        'send': ({'--order': 1, '--to': 1, '--from-address': 1, '--body-file': 1, '--smtp-host': 1,
                  '--smtp-port': 1, '--dry-run': 0}, 0),
        'check': ({'--order': 1, '--mailpit': 1}, 0),
    },
    # The calendar skill. It writes output/calendar/ itself; no role writes there directly.
    'invite': {
        'inspect': (INVITE_READ, 0), 'book': (INVITE_READ, 0),
        'ask': ({**INVITE_READ, '--to': 1, '--from-address': 1, '--smtp-host': 1, '--smtp-port': 1,
                 '--dry-run': 0}, 0),
        'check-reply': ({'--order': 1, '--mailpit': 1}, 0),
    },
    # The reviewed role-to-role sender; it resolves identity and destination from role-bindings.json.
    'peer_send': {
        None: ({'--from-session': 1, '--to': 1, '--text-file': 1, '--operation-id': 1, '--check': 1}, 0),
    },
}
COMPANION_COMMANDS = {('objectives', 'status'), ('objectives', 'peer-status'), ('objectives', 'receipt'),
                      ('peer_send', None)}
COMMANDS = {
    'worker': {(script, sub) for script, subs in SPECS.items() for sub in subs},
    'director': COMPANION_COMMANDS,
    'continuity': COMPANION_COMMANDS,
}
READ_ONLY_COMMANDS = {('objectives', 'status'), ('objectives', 'peer-status'), ('objectives', 'receipt'),
                      ('objectives', 'hash'), ('ledger', 'current'), ('ledger', 'show')}
# Stopping the desk is the safe direction, so a role may record a hold even under STOP.
STOP_COMMANDS = {('objectives', 'stop')}
PYTHONS = frozenset({'python', 'python3', 'python.exe'})
UNQUOTED = re.compile(r'[A-Za-z0-9_.,:/@+=%-]')


class Refused(ValueError):
    """A refusal whose fixed message may be shown to the model."""


def _block(role, reason):
    return {'action': 'block', 'message': f'ETHOS {role} scope: {reason}'}


def _metadata(path):
    m = path.lstat()
    if (stat.S_ISLNK(m.st_mode) or
            getattr(m, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise Refused('redirected paths are not allowed')
    return m


def _regular(path):
    m = _metadata(path)
    if not stat.S_ISREG(m.st_mode) or m.st_nlink != 1:
        raise Refused('expected a single-link regular file')


def _directory(path):
    if not stat.S_ISDIR(_metadata(path).st_mode):
        raise Refused('expected a local directory')


def _reserved(name):
    if hasattr(ntpath, 'isreserved'):
        return ntpath.isreserved(name)
    return PureWindowsPath(name).is_reserved()


def _normal_component(part):
    return (re.fullmatch(r'[A-Za-z0-9_. -]+', part) and part not in {'.', '..'}
            and not part.endswith((' ', '.')) and not _reserved(part))


def role_of(sessions, session_id, conversation_id):
    """The bound role, also for its compression children and delegates (same conversation_id)."""
    for key in (session_id, conversation_id):
        if isinstance(key, str) and key in sessions:
            return sessions[key]
    return None


def _same(a, b):
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def shell_words(command):
    """Split a Git Bash command into the exact words bash would pass, or refuse.

    Only a grammar without expansion, globbing, redirection, substitution or command separators is
    accepted: plain characters, single quotes, and double quotes that contain nothing bash expands.
    """
    if not isinstance(command, str) or not command.strip() or len(command) > 4000:
        raise Refused('expected one command')
    words, word, quote, started = [], [], None, False
    for index, c in enumerate(command):
        if quote is None and c in ' \t':
            if started:
                words.append(''.join(word))
                word, started = [], False
            continue
        if ord(c) < 32 or c == '\x7f':
            raise Refused('control characters and line breaks are not allowed in a command')
        if quote == "'":
            if c == "'":
                quote = None
            else:
                word.append(c)
        elif quote == '"':
            if c == '"':
                quote = None
            elif c in '$`!':
                raise Refused('shell expansion is not allowed in a command')
            elif c == '\\' and command[index + 1:index + 2] in ('', '"', '\\', '$', '`'):
                raise Refused('shell escapes are not allowed in a command')
            else:
                word.append(c)
        elif c in '\'"':
            quote, started = c, True
        elif UNQUOTED.fullmatch(c):
            word.append(c)
            started = True
        else:
            raise Refused('only a reviewed desk command is allowed: no pipes, redirection, separators, '
                          'variables or globs; quote Windows paths or use forward slashes')
    if quote is not None:
        raise Refused('unbalanced quotes')
    if started:
        words.append(''.join(word))
    return words


def _load_ledger_check(runtime):
    """owner_controls.ledger_stopped from the reviewed ETHOS runtime checkout."""
    for name in ('owner_controls.py', 'objectives.py', 'local_files.py'):
        _regular(runtime / name)
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location('ethos_role_scope_owner_controls', runtime / 'owner_controls.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = saved  # owner_controls adds its folder; keep the host's import path as it was
    for dependency in (module.objectives, sys.modules.get('local_files')):
        if dependency is None or not _same(Path(dependency.__file__).parent, runtime):
            raise Refused('owner controls resolved a module outside the ETHOS runtime')
    return module.ledger_stopped


class RoleScope:
    def __init__(self, root, runtime, sessions, ledger_dir=None):
        self.root = Path(root)
        self.runtime = Path(runtime)
        if (not self.root.is_absolute() or self.root.drive.startswith('\\\\') or '..' in self.root.parts
                or not self.runtime.is_absolute() or '..' in self.runtime.parts):
            raise ValueError('require an absolute local desk and ETHOS runtime folder')
        if not sessions or any(not SESSION.fullmatch(s) or r not in ROLES for s, r in sessions.items()):
            raise ValueError('require exact role sessions')
        self.sessions = dict(sessions)
        self.own = {role: sid for sid, role in self.sessions.items()}
        self.ledger_dir = Path(ledger_dir) if ledger_dir else None
        self._check_root()
        _directory(self.runtime)
        self.ledger_stopped = _load_ledger_check(self.runtime)

    # --- identity --------------------------------------------------------------------------------

    def role_for(self, session_id, conversation_id):
        return role_of(self.sessions, session_id, conversation_id)

    # --- paths -----------------------------------------------------------------------------------

    def _check_root(self):
        for part in reversed((self.root, *self.root.parents)):
            _directory(part)

    def _path(self, raw):
        if not isinstance(raw, str):
            raise Refused('expected an absolute desk path')
        p = Path(raw)
        if not p.is_absolute() or not p.is_relative_to(self.root):
            raise Refused('outside the desk; use absolute desk paths')
        parts = p.relative_to(self.root).parts
        if not parts or not all(_normal_component(part) for part in parts):
            raise Refused('invalid path component')
        self._check_root()
        return p, parts

    def _chain(self, parts, *, missing=False):
        cur = self.root
        for index, name in enumerate(parts, 1):
            cur /= name
            try:
                _directory(cur)
            except FileNotFoundError:
                # Owners make the top-level folders; native write_file may create nested ones.
                if missing and index > 1:
                    return
                raise

    def _readable(self, raw):
        p, parts = self._path(raw)
        top = parts[0].casefold()
        if top in NO_READ or top.startswith('.'):
            raise Refused('inbox, originals, desk drops and spool state are not readable by this role')
        return p, parts

    def _writable(self, role, raw, *, allow_note=False):
        p, parts = self._path(raw)
        folded = tuple(part.casefold() for part in parts)
        if any(part.startswith('.') for part in folded) or folded[-1] in NOTES:
            raise Refused('hidden files and role notes are not writable')
        if role == 'worker':
            note = len(folded) == 2 and folded[0] == 'review-pile'
            if note and not allow_note:
                raise Refused('review-pile takes new notes only, by write_file')
            output = len(folded) >= 2 and folded[0] == 'output'
            if not (output or note):
                raise Refused('writes are limited to output/ (and new review-pile notes)')
            if (folded in SCRIPT_OWNED or folded[:2] == ('output', 'calendar')
                    or (folded[:2] == ('output', 'replies') and folded[-1].endswith('.eml'))):
                raise Refused('the receiving ledger, sent reply copies and output/calendar/ are written only by the reviewed scripts')
            if note and (p.exists() or os.path.lexists(p)):
                raise Refused('review-pile notes are never overwritten')
        elif not (len(folded) >= 3 and folded[:2] == ('roles', role)):
            raise Refused(f'writes are limited to this role\'s own folder roles/{role}/')
        self._chain(parts[:-1], missing=True)
        try:
            _regular(p)
        except FileNotFoundError:
            pass
        return p, parts

    # --- owner STOP --------------------------------------------------------------------------------

    def _open(self):
        record = self.root / 'current-objectives.json'
        _regular(record)
        data = json.loads(record.read_bytes())
        run = data.get('run') if isinstance(data, dict) else None
        if (not isinstance(data, dict) or data.get('schema') != 'ethos.current-objectives.v1'
                or not isinstance(run, dict) or run.get('owner_hold') is not False):
            raise Refused('the owner STOP is in force or the run record cannot be read')
        if self.ledger_stopped(self.root, self.ledger_dir):
            raise Refused('the owner STOP is in force in the owner ledger')

    # --- terminal ----------------------------------------------------------------------------------

    def _scripts(self, role):
        scripts = {'objectives': self.runtime / 'objectives.py', 'peer_send': self.runtime / 'peer_send.py'}
        if role == 'worker':
            for name in ('ledger', 'reconcile', 'reply'):
                scripts[name] = self.root / 'operator' / 'receiving' / f'{name}.py'
            scripts['invite'] = self.root / 'operator' / 'calendar' / 'invite.py'
        return scripts

    def _script(self, role, word):
        if not ntpath.isabs(word) or not PureWindowsPath(word).drive:
            raise Refused('name the reviewed script by its absolute Windows path')
        for name, path in self._scripts(role).items():
            if _same(word, path):
                if path.is_relative_to(self.root):
                    self._chain(path.relative_to(self.root).parts[:-1])
                _regular(path)
                return name
        raise Refused('only the reviewed ETHOS and receiving scripts may be run')

    def _desk_file(self, value):
        raw = PureWindowsPath(value)
        return str(raw if raw.is_absolute() else PureWindowsPath(self.root) / raw)

    def _command(self, role, words):
        if not words or words[0].casefold() not in PYTHONS:
            raise Refused('only `python -B <reviewed script> --root <desk> ...` may be run')
        i = 1
        while i < len(words) and words[i] in ('-B', '-X'):
            if words[i] == '-X':
                if words[i + 1:i + 2] != ['utf8']:
                    raise Refused('interpreter option not allowed')
                i += 1
            i += 1
        if i >= len(words):
            raise Refused('no script named')
        script = self._script(role, words[i])
        rest = words[i + 1:]
        if rest[:1] != ['--root'] or len(rest) < 2 or not _same(rest[1], self.root):
            raise Refused('give --root first, naming this desk')
        rest = rest[2:]
        subs = SPECS[script]
        if None in subs:
            sub = None
        elif rest and rest[0] in subs:
            sub, rest = rest[0], rest[1:]
        else:
            raise Refused('subcommand not allowed')
        if (script, sub) not in COMMANDS[role]:
            raise Refused(f'{script} {sub or ""} is not allowed for this role'.replace('  ', ' '))
        options, count = subs[sub]
        seen, positionals, values = set(), [], {}
        j = 0
        while j < len(rest):
            token = rest[j]
            if token.startswith('-'):
                kind = options.get(token)
                if kind is None:
                    raise Refused(f'option {token} not allowed (write options out in full, separate from values)')
                if kind != '*' and token in seen:
                    raise Refused(f'option {token} given twice')
                seen.add(token)
                if kind == 0:
                    j += 1
                    continue
                if j + 1 >= len(rest) or rest[j + 1].startswith('-'):
                    raise Refused(f'option {token} needs a value that does not start with -')
                values.setdefault(token, []).append(rest[j + 1])
                j += 2
            else:
                positionals.append(token)
                j += 1
        if len(positionals) != count:
            raise Refused('unexpected arguments')
        if script == 'objectives':
            if sub in ('peer-status', 'receipt') and positionals[0] not in ALL_ROLES:
                raise Refused('unknown role')
            if sub == 'receipt' and not re.fullmatch(r'[0-9a-f]{32}', positionals[1]):
                raise Refused('expected a 32-digit native admission ID')
            if '--session' in values and values['--session'] != [self.own[role]]:
                raise Refused('--session must be this role\'s enrolled session')
        if script == 'reconcile':
            for option in ('--out', '--verify-report'):
                for value in values.get(option, []):
                    self._writable('worker', self._desk_file(value))
            for option in ('--purchase-order', '--dock-count'):
                for value in values.get(option, []):
                    self._readable(self._desk_file(value))
            for value in values.get('--slip', []):
                shipment, equals, path = value.partition('=')
                if not equals or not shipment:
                    raise Refused('--slip expects SHIPMENT=PATH')
                self._readable(self._desk_file(path))
        if script == 'ledger' and sub == 'register':
            for value in values.get('--slip', []):
                self._readable(self._desk_file(value))
        if script == 'invite':
            for value in values.get('--invite', []):
                self._readable(self._desk_file(value))
        if script == 'reply' and sub == 'send':
            body = values.get('--body-file', [''])[0]
            self._writable('worker', self._desk_file(body))
        if script == 'peer_send':
            if seen == {'--check'}:
                return True  # reads back one receipt
            if seen != {'--from-session', '--to', '--text-file', '--operation-id'}:
                raise Refused('peer_send takes --from-session, --to, --text-file and --operation-id, or --check alone')
            if values['--from-session'] != [self.own[role]]:
                raise Refused('--from-session must be this role\'s enrolled session')
            if values['--to'][0] not in PEERS[role] or values['--to'][0] == 'intake':
                raise Refused('--to must be one of this role\'s peers')
            self._writable(role, self._desk_file(values['--text-file'][0]))
        return (script, sub) in READ_ONLY_COMMANDS or (script, sub) in STOP_COMMANDS

    def _terminal(self, role, args):
        if args.get('background') or args.get('pty') or args.get('persist_on_release'):
            raise Refused('background and interactive terminals are not allowed')
        timeout = args.get('timeout')
        if timeout is not None and (type(timeout) is not int or not 0 < timeout <= MAX_TIMEOUT):
            raise Refused(f'timeout must be a whole number of seconds, at most {MAX_TIMEOUT}')
        workdir = args.get('workdir')
        cwd = self.root if role == 'worker' else self.root / 'roles' / role
        if workdir not in (None, '') and not _same(workdir, cwd):
            raise Refused('workdir must be this role\'s working directory')
        if not self._command(role, shell_words(args.get('command'))):
            self._open()

    # --- dispatch ----------------------------------------------------------------------------------

    def check(self, role, tool_name, args):
        if tool_name not in ALLOWED[role]:
            raise Refused(f'tool {tool_name!r} is not on this role\'s allow-list')
        if not isinstance(args, dict):
            raise Refused('arguments must be an object')
        if tool_name in ARGUMENTS and set(args) - ARGUMENTS[tool_name]:
            raise Refused('argument not allowed')
        if tool_name in ('read_file', 'search_files'):
            # Hermes search splits a missing path on whitespace and commas. Check only the part below
            # the desk root, so a root such as "C:/Users/x/My Desk" still works.
            raw = args.get('path', '')
            rel = str(raw)
            if isinstance(raw, str) and Path(raw).is_absolute() and Path(raw).is_relative_to(self.root):
                rel = str(Path(raw).relative_to(self.root))
            if re.search(r'[\s,]', rel):
                raise Refused('whitespace and commas are not allowed in a path below the desk root')
        if tool_name == 'read_file':
            p, parts = self._readable(args.get('path'))
            self._chain(parts[:-1])
            _regular(p)
        elif tool_name == 'search_files':
            p, parts = self._readable(args.get('path'))
            self._chain(parts[:-1])
            if stat.S_ISDIR(_metadata(p).st_mode):
                # The native backend walks recursively; refuse a tree with any redirected entry.
                def raise_error(exc):
                    raise exc
                for parent, dirs, files in os.walk(p, followlinks=False, onerror=raise_error):
                    for name in dirs:
                        _directory(Path(parent) / name)
                    for name in files:
                        _regular(Path(parent) / name)
            else:
                _regular(p)
        elif tool_name == 'write_file':
            if not isinstance(args.get('content'), str):
                raise Refused('content must be text')
            self._writable(role, args.get('path'), allow_note=True)
            self._open()
        elif tool_name == 'patch':
            if args.get('mode', 'replace') != 'replace':
                raise Refused('only replace-mode patch is allowed')
            p, _ = self._writable(role, args.get('path'))
            _regular(p)
            self._open()
        elif tool_name == 'terminal':
            self._terminal(role, args)
        elif tool_name == 'peer_send':
            if args.get('to') not in PEERS[role]:
                raise Refused('not one of this role\'s peers')
            self._open()
        elif tool_name not in NO_EFFECT:  # web research
            self._open()

    def hint(self, role):
        """Where the role's allowed commands live on this desk, shown after a refused command."""
        peers = '|'.join(p for p in PEERS[role] if p != 'intake')  # one of these
        runtime, desk = self.runtime, self.root
        lines = [f'Allowed commands, run with the terminal tool: python -B {runtime / "objectives.py"} --root {desk} '
                 f'status|task|... ; to message a peer role: python -B {runtime / "peer_send.py"} --root {desk} '
                 f'--from-session {self.own[role]} --to {peers} --text-file <file in your writable area> '
                 f'--operation-id <new id> (then --check <id>; never resend a sent or uncertain id).']
        if role == 'worker':
            lines.append(f'Also the operator scripts named in {desk / "operator" / "SKILLS.md"}.')
        return ' '.join(lines)

    def __call__(self, *, tool_name='', args=None, session_id='', conversation_id='', **_):
        role = self.role_for(session_id, conversation_id)
        if role is None:
            return None
        try:
            self.check(role, tool_name, args)
        except Refused as exc:
            reason = str(exc)
            if tool_name == 'terminal' or tool_name not in ALLOWED[role]:
                try:
                    reason = f'{reason}. {self.hint(role)}'
                except Exception:
                    pass  # the block stands without the hint
            return _block(role, reason)
        except Exception:
            return _block(role, 'path, run state or arguments do not meet the desk policy')
        return None


class Unconfigured:
    """The policy could not be built: refuse every tool for the configured role sessions only."""

    def __init__(self, sessions):
        self.sessions = dict(sessions)

    def __call__(self, *, session_id='', conversation_id='', **_):
        role = role_of(self.sessions, session_id, conversation_id)
        if role is None:
            return None
        return _block(role, 'desk or ETHOS runtime configuration unavailable')


def configured_sessions(ctx):
    sessions = {}
    for role in ROLES:
        sid = ctx.get_config(f'{role}_session_id', '')
        if sid in (None, ''):
            continue
        if not isinstance(sid, str) or not SESSION.fullmatch(sid) or sid in sessions:
            logger.error('ethos-role-scope: %s_session_id is not one exact local-<64 hex> session, or repeats one '
                         'from another role; that role is NOT guarded', role)
            continue
        sessions[sid] = role
    unguarded = [role for role in ROLES if role not in sessions.values()]
    if unguarded:
        logger.error('ethos-role-scope: CONFIGURATION ERROR: roles with no guarded session: %s',
                     ', '.join(unguarded))
    return sessions


def register(ctx):
    sessions = configured_sessions(ctx)
    if not sessions:
        logger.error('ethos-role-scope: no role session configured; no session is guarded')
        ctx.register_hook('pre_tool_call', Unconfigured({}))  # passes every session through
        return
    try:
        policy = RoleScope(ctx.get_config('desk_root', ''), ctx.get_config('ethos_runtime', ''), sessions,
                           ctx.get_config('owner_ledger_dir', '') or None)
    except Exception:
        logger.exception('ethos-role-scope: policy unavailable; refusing every tool for the role sessions')
        policy = Unconfigured(sessions)
    ctx.register_hook('pre_tool_call', policy)
