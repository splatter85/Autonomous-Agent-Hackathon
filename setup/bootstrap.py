"""Cold-start check and desk preparation for the receiving desk (called by Setup.cmd).

What it does: checks Python, installs the pinned Python packages (requirements.txt) into this
interpreter if they are missing, checks Hermes and Docker, creates the desk folders if missing,
copies the Operator guide and skills into the desk if missing, starts the loopback-only Mailpit
sandbox, writes its SMTP and HTTP endpoints to DESK/mail.json if missing (reply.py and invite.py
read it), makes the "Launch Desk" and "Stop Desk" shortcuts (setup/launch.py) in the desk folder, and
prints the next steps with this interpreter and absolute paths. --desktop-shortcut also puts them on the
Desktop; nothing goes there without it.
What it never does without --start: create Hermes profiles or sessions (setup/enroll.py does that), store
keys, or start the inbox watcher or monitor. Existing files are never overwritten.

  python -B setup/bootstrap.py [--desk PATH] [--dry-run] [--no-mailpit] [--smtp-port N] [--http-port N]
                               [--compose-project NAME] [--desktop-shortcut]
  python -B setup/bootstrap.py --verify [--desk PATH]
  python -B setup/bootstrap.py --start [--desk PATH] [--smtp-port N] [--permissions full|standard] [...]

Without --start it only prepares (the default, unchanged). --start then runs setup/start.py: enroll, the
owner key, one watcher and one monitor, the enrollment messages, and READY once every role is idle.

--compose-project (or AGENTWARE_COMPOSE_PROJECT) names the Mailpit Compose project; the default is
agentware-v15-ethos. A second, disposable desk on the same machine gives its own name and ports so it starts
its own Mailpit; a running default project is never reused for another desk (see start_mailpit).

--verify changes nothing: it checks Python, the packages, the repository pieces, the Hermes version
(read-only `hermes --version`), reports what the desk holds, and runs both unit suites.
"""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'setup'))
sys.path.insert(0, str(REPO / 'tools'))
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
import guided_mailpit
from intake_identity import intake_profile
from shown_path import shown_path  # noqa: E402
TESTED_HERMES = '0.23.4'
MIN_PYTHON = (3, 12)
REQUIREMENTS = REPO / 'requirements.txt'
COMPOSE = REPO / 'runtime' / 'ethos' / 'compose.yaml'
PROJECT = 'agentware-v15-ethos'  # the default Mailpit Compose project
PROJECT_NAME = re.compile(r'[a-z0-9][a-z0-9_-]{0,62}')  # what docker compose -p accepts
DEFAULT_DESK = REPO.parent / 'agentware-desk'
DESK_DIRS = ('inbox', 'originals', 'work-orders', 'review-pile', 'desk-drop', 'output', 'records',
             'roles/director', 'roles/continuity', 'roles/intake')
OPERATOR_SRC = REPO / 'runtime' / 'operator'
OPERATOR_FILES = ('OPERATOR.md', 'SKILLS.md', 'LESSONS.md', 'ITERATIVE_RESEARCH.md', 'DIRECTOR_ADVICE.md')
OPERATOR_DIRS = ('receiving', 'resilience', 'calendar')  # the skills SKILLS.md lists
MAIL_CONFIG = 'mail.json'  # the sandbox SMTP endpoint; in the desk root, which no role can write
DESK_MAILBOX = 'receiving-desk@agentware.local'  # the address the inbox watcher reads; replies come from it
REPO_PIECES = (
    'runtime/ethos/inbox.py', 'runtime/ethos/intake_step.py', 'runtime/ethos/monitor.py', 'runtime/ethos/monitor_policy.py',
    'runtime/ethos/objectives.py', 'runtime/ethos/owner_controls.py', 'runtime/ethos/peer_send.py',
    'runtime/ethos/intake_identity.py', 'runtime/ethos/shared_intake_plugin.py', 'runtime/ethos/peer_inspection.py', 'runtime/ethos/role_notes.py', 'runtime/ethos/local_files.py',
    'runtime/ethos/role-routes.json', 'runtime/ethos/compose.yaml',
    'runtime/ethos/plugins/ethos-intake-scope/plugin.yaml', 'runtime/ethos/plugins/ethos-intake-scope/__init__.py',
    'runtime/ethos/plugins/ethos-intake-scope/order_notice.py',
    'runtime/ethos/plugins/ethos-intake-scope/publication.py',
    'runtime/ethos/plugins/ethos-role-scope/plugin.yaml', 'runtime/ethos/plugins/ethos-role-scope/__init__.py',
    'runtime/operator/TASK_BOUNDARY.md', 'setup/PROMPT_01_SETUP_ETHOS_V0_25.md',
    'setup/enroll.py', 'setup/sample.py', 'setup/start.py', 'requirements.txt',
)
SAMPLE_CASE = REPO / 'checks' / 'operator' / 's3-mail-761-case'


class SetupError(Exception):
    def __init__(self, step, problem, action):
        super().__init__(problem)
        self.step, self.problem, self.action = step, problem, action


def run(cmd, timeout=60):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=REPO)


def interpreter() -> str:
    return f'{sys.executable} (Python {sys.version.split()[0]}, {platform.architecture()[0]})'


def py_exe() -> str:
    return f'"{Path(sys.executable).as_posix()}"'


def py_command() -> str:
    """How every printed step calls Python: this exact interpreter, so packages and versions match."""
    return py_exe() + ' -B'


def script(rel: str) -> str:
    return f'"{(REPO / rel).as_posix()}"'


def check_python():
    if sys.version_info < MIN_PYTHON:
        raise SetupError('Python', f'Python {sys.version.split()[0]} found, 3.12 or newer required',
                         'install 64-bit Python 3.12+ from python.org and run Setup.cmd again')
    return interpreter()


def requirements() -> dict[str, str]:
    """{package: pinned version} from requirements.txt (lines of the form name==version)."""
    pins = {}
    for line in REQUIREMENTS.read_text(encoding='utf-8').splitlines():
        line = line.split('#', 1)[0].strip()
        if line:
            name, sep, version = line.partition('==')
            if not sep:
                raise SetupError('Python packages', f'requirements.txt line {line!r} is not name==version',
                                 'restore requirements.txt from the repository')
            pins[name.strip()] = version.strip()
    return pins


def missing_packages(pins) -> list[str]:
    importlib.invalidate_caches()
    return [name for name in pins if importlib.util.find_spec(name) is None]


def check_packages(install: bool, dry_run: bool = False) -> str:
    pins = requirements()
    missing = missing_packages(pins)
    fix = f'{py_exe()} -m pip install -r "{REQUIREMENTS.as_posix()}"'
    if missing and dry_run:
        return 'would install ' + ', '.join(f'{n}=={pins[n]}' for n in missing)
    if missing and install:
        print(f'      installing {", ".join(missing)} into {sys.executable} ...', flush=True)
        done = subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(REQUIREMENTS)], cwd=REPO)
        missing = missing_packages(pins) if done.returncode == 0 else missing
    if missing:
        raise SetupError('Python packages', f'missing {", ".join(missing)} in {sys.executable}',
                         f'run: {fix}   (needs internet access to PyPI), then run Setup.cmd again')
    found = []
    for name, pinned in pins.items():
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            version = 'unknown'
        found.append(f'{name} {version}' + ('' if version == pinned else f' (tested: {pinned}; other versions UNVERIFIED)'))
    return ', '.join(found)


def check_hermes():
    exe = shutil.which('hermes')
    if not exe:
        raise SetupError('Hermes', 'the hermes command was not found on PATH',
                         f'install Hermes Agent (tested: v{TESTED_HERMES}) and run Setup.cmd again')
    try:
        out = run([exe, '--version']).stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SetupError('Hermes', f'hermes --version failed: {exc}', 'repair the Hermes installation') from None
    match = re.search(r'v(\d+\.\d+\.\d+)', out)
    if not match:
        raise SetupError('Hermes', 'could not read the Hermes version from hermes --version',
                         'check that hermes runs on its own')
    version = match.group(1)
    note = '' if version == TESTED_HERMES else f' (tested on v{TESTED_HERMES}; other versions are UNVERIFIED)'
    return version + note


def check_docker():
    if not shutil.which('docker'):
        raise SetupError('Docker', 'docker was not found on PATH (needed only for the Mailpit email sandbox)',
                         'install Docker Desktop, or rerun with --no-mailpit to skip the email route')
    try:
        ok = run(['docker', 'info'], timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    if not ok:
        raise SetupError('Docker', 'the Docker daemon is not answering',
                         'start Docker Desktop and run Setup.cmd again, or use --no-mailpit')
    return 'running'


def preflight(no_mailpit: bool) -> list[str]:
    """Cheap up-front probe of the four prerequisites (Python, packages, Hermes, Docker): one line per missing item
    with its next step. Only informational; each step below still fails on its own with its exact message."""
    todo = []
    if sys.version_info < MIN_PYTHON:
        todo.append('Python 3.12+: install 64-bit Python from python.org')
    try:
        missing = missing_packages(requirements())
    except (OSError, SetupError):
        missing = []
    if missing:
        todo.append(f'packages {", ".join(missing)}: Setup.cmd installs them (needs internet access to PyPI)')
    if not shutil.which('hermes'):
        todo.append(f'Hermes: install Hermes Agent (tested: v{TESTED_HERMES})')
    if not no_mailpit and not shutil.which('docker'):
        todo.append('Docker: install Docker Desktop, or rerun with --no-mailpit')
    return todo


def operator_files():
    """Operator guide and skill files that are published into the desk (relative to runtime/operator)."""
    found = [Path(name) for name in OPERATOR_FILES if (OPERATOR_SRC / name).is_file()]
    for folder in OPERATOR_DIRS:
        for src in sorted((OPERATOR_SRC / folder).iterdir()):
            if src.is_file() and src.suffix in ('.md', '.py'):
                found.append(src.relative_to(OPERATOR_SRC))
    return found


def prepare_desk(desk, dry_run):
    """Create only what is missing. Returns what was (or would be) created."""
    if desk.exists() and not desk.is_dir():
        raise SetupError('Desk', f'{desk} exists and is not a folder', 'choose another path with --desk')
    made = []
    for name in DESK_DIRS:
        if not (desk / name).exists():
            made.append(desk / name)
            if not dry_run:
                (desk / name).mkdir(parents=True, exist_ok=True)
    for rel in operator_files():
        target = desk / 'operator' / rel
        if target.exists():
            continue
        made.append(target)
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(OPERATOR_SRC / rel, target)
    return made


def mail_config_names(desk: Path, ports) -> bool:
    """True when DESK/mail.json already names these published SMTP and HTTP ports (the desk uses them)."""
    try:
        mail = json.loads((desk / MAIL_CONFIG).read_text(encoding='utf-8-sig'))
        return (mail.get('smtp_port') == _published(ports['smtp'], 'SMTP')[1]
                and str(mail.get('mailpit_http', '')).endswith(f':{_published(ports["http"], "HTTP")[1]}'))
    except (OSError, ValueError, AttributeError, SetupError):
        return False


def configured_ports(project: str) -> dict | None:
    """The host ports a project's (possibly stopped) Mailpit container was created with, as HOST:PORT, read from
    `docker inspect` (read-only). None when that is no evidence either way: no single container (after
    `docker compose down`) or ports left to Docker (an empty HostPort)."""
    ids = run(['docker', 'ps', '-a', '-q', '--filter', f'label=com.docker.compose.project={project}',
               '--filter', 'label=com.docker.compose.service=mailpit']).stdout.split()
    if len(ids) != 1:
        return None
    try:
        bindings = json.loads(run(['docker', 'inspect', '--format', '{{json .HostConfig.PortBindings}}',
                                   ids[0]]).stdout or 'null') or {}
        ports = {}
        for name, inner in (('smtp', '1025'), ('http', '8025')):
            [binding] = bindings[f'{inner}/tcp']
            if not str(binding.get('HostPort') or '').isdigit():
                return None
            ports[name] = f'{binding.get("HostIp") or "127.0.0.1"}:{binding["HostPort"]}'
        return ports
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def start_mailpit(smtp_port: int | None = None, http_port: int | None = None, project: str = PROJECT,
                  desk: Path | None = None, explicit_project: bool = False):
    """Start the Mailpit sandbox of Compose project PROJECT, or reuse it as it runs.

    A running Mailpit is never recreated: `up -d` with another port setting would replace the container
    under a desk whose mail.json names its current ports. --smtp-port or --http-port that differs from the
    running one is refused. One Mailpit and its desk mailbox serve one desk: a second desk's watcher would
    read the same mailbox. So the default project, running or stopped (`up` revives its mailbox volume), serves
    another desk than the default one only when that desk's mail.json names its running ports, or, stopped,
    the ports its container was last created with (then `up` reuses those ports, so nothing is recreated); with no
    such evidence (no container after `down`, or Docker-picked ports) a desk with a mail.json keeps the earlier
    behaviour, since it may be the machine's own desk that owns the project's volume; or when
    the owner names the default project on purpose with the --compose-project flag (explicit_project); any other
    desk gives its own --compose-project and ports."""
    cmd = ['docker', 'compose', '-p', project, '-f', str(COMPOSE)]
    down = f'docker compose -p {project} -f "{COMPOSE.as_posix()}" down'
    running = {}
    for name, inner in (('smtp', '1025'), ('http', '8025')):
        out = run(cmd + ['port', 'mailpit', inner]).stdout.strip()
        if out:
            running[name] = out.splitlines()[0]
    if running.get('smtp'):
        for name, asked in (('smtp', smtp_port), ('http', http_port)):
            if asked and running.get(name) and _published(running[name], name.upper())[1] != asked:
                raise SetupError('Mailpit', f'the Mailpit sandbox (Compose project {project}) already runs with '
                                 f'{name.upper()} on {running[name]}, not the asked port {asked}; the port flag would '
                                 'recreate it under any desk that uses it',
                                 f'run again without the port flags to reuse it, or, if no other desk uses it, stop '
                                 f'it ({down}) and run Setup.cmd again')
    shared = project == PROJECT and not explicit_project and desk is not None and desk.resolve() != DEFAULT_DESK.resolve()
    if shared:
        has_config = (desk / MAIL_CONFIG).is_file()
        if running.get('smtp') and not (running.get('http') and mail_config_names(desk, running)):
            problem = (f'{desk.as_posix()}/mail.json is a stale mail.json: it does not name the running Mailpit of '
                       f'Compose project {project}' if has_config else
                       f'the Mailpit sandbox of Compose project {project} already runs, and this desk has no '
                       'mail.json naming it: this desk would share another desk\'s mailbox')
        elif not running.get('smtp') and not has_config:
            problem = (f'Compose project {project} is not running, but starting it would revive its mailbox for '
                       f'{desk.as_posix()}, which has no mail.json of its own: it may be another desk\'s Mailpit')
        elif not running.get('smtp'):
            last = configured_ports(project)
            if last is None:
                problem = None  # no evidence of another desk: the earlier behaviour for the desk with a mail.json
            elif not mail_config_names(desk, last):
                problem = (f'{desk.as_posix()}/mail.json is a stale mail.json: it does not name the ports the stopped '
                           f'Mailpit of Compose project {project} was last created with '
                           f'({last.get("smtp", "unknown")} / {last.get("http", "unknown")}); starting it would revive '
                           'another desk\'s mailbox')
            else:
                problem = None
                smtp_port = smtp_port or _published(last['smtp'], 'SMTP')[1]
                http_port = http_port or _published(last['http'], 'HTTP')[1]
        else:
            problem = None
        if problem:
            raise SetupError('Mailpit', problem,
                             'give this desk its own Mailpit (--compose-project NAME --smtp-port N --http-port N, free '
                             f'loopback ports), use --no-mailpit, or pass --compose-project {PROJECT} on purpose if '
                             'this machine has no other desk')
    if not running.get('smtp'):
        env = dict(os.environ, AGENTWARE_SMTP_PORT=str(smtp_port) if smtp_port else '',
                   AGENTWARE_HTTP_PORT=str(http_port) if http_port else '')
        up = subprocess.run(cmd + ['up', '-d'], capture_output=True, text=True, timeout=300, cwd=REPO, env=env)
        if up.returncode:
            raise SetupError('Mailpit', 'docker compose could not start Mailpit: ' + up.stderr.strip()[-300:],
                             'check Docker, then run Setup.cmd again')
    ports = {}
    for name, port in (('http', 8025), ('smtp', 1025)):
        out = run(cmd + ['port', 'mailpit', str(port)]).stdout.strip()
        if not out:
            raise SetupError('Mailpit', f'no published port for {port}', 'run docker compose ps and retry')
        ports[name] = out.splitlines()[0]
    for name, asked in (('smtp', smtp_port), ('http', http_port)):
        if asked and _published(ports[name], name.upper())[1] != asked:
            raise SetupError('Mailpit', f'Mailpit publishes {name.upper()} on {ports[name]}, not the asked port {asked}',
                             f'stop it ({down}) and run Setup.cmd again')
    return ports


def _published(address, label):
    """HOST:PORT as `docker compose port` prints it ([::1]:PORT for IPv6) -> (host as printed, port)."""
    host, sep, port = address.strip().rpartition(':')
    if not sep or not host or not port.isdigit():
        raise SetupError('Mailpit', f'cannot read the published {label} address {address!r}',
                         'run docker compose ps and retry')
    return host, int(port)


def write_mail_config(desk, ports):
    """Write DESK/mail.json from Mailpit's published addresses ({'smtp': HOST:PORT, 'http': HOST:PORT})
    unless the file exists.

    Returns a one-line note. An existing file is never overwritten; if it names other endpoints the note
    says so, because the owner must then correct it (Docker can publish new ports after a restart)."""
    smtp_host, smtp_port = _published(ports['smtp'], 'SMTP')
    http_host, http_port = _published(ports['http'], 'HTTP')
    wanted = {'smtp_host': smtp_host.strip('[]'), 'smtp_port': smtp_port,
              'mailpit_http': f'http://{http_host}:{http_port}'}
    path = desk / MAIL_CONFIG
    try:
        with open(path, 'x', encoding='utf-8', newline='\n') as handle:
            handle.write(json.dumps(wanted, indent=2) + '\n')
        return f'wrote {path}'
    except FileExistsError:
        try:
            existing = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError):
            existing = None
        if existing == wanted:
            return f'{path} already names this endpoint'
        return (f'WARNING: {path} exists and was not changed, but Mailpit now publishes SMTP on '
                f'{wanted["smtp_host"]}:{wanted["smtp_port"]} and HTTP on {wanted["mailpit_http"]}; '
                'correct that file yourself')


def judge_compose_project(desk: Path, *, legacy: str) -> str:
    """Use a stable path-derived sandbox; do not adopt an existing shared mailbox by default."""
    path = Path(desk).resolve()
    stamp = path / '.start' / 'judge-compose-project.json'
    if stamp.is_file():
        try:
            name = json.loads(stamp.read_bytes())['name']
            if isinstance(name, str) and PROJECT_NAME.fullmatch(name):
                return name
        except (OSError, ValueError, KeyError, TypeError):
            pass
    if (path / MAIL_CONFIG).is_file():
        return legacy  # prior releases: the pinned endpoints in mail.json are still required
    suffix = hashlib.sha256(os.path.normcase(str(path)).encode('utf-8')).hexdigest()[:24]
    return f'agent-desk-judge-{suffix}'


def next_steps(desk: Path, ports, project: str | None = None) -> str:
    from intake_identity import shared_key
    if shared_key(desk):
        return ('Continue in Agent Desk Setup to verify your four Hermes sessions and this desk\'s file-only Intake. '
                'If interrupted, reopen the same Setup and keep your saved choices. Do not start a monitor by hand.')
    py = py_command()
    d = desk.as_posix()
    http = f'http://{ports["http"]}' if ports else 'MAILPIT_HTTP'
    compose_stop = (f'Stop the email sandbox: docker compose -p {project} -f "{COMPOSE.as_posix()}" down\n'
                    if project and ports else '')
    return f"""
Python for every step below: {sys.executable}
Next steps, in order (run them from any folder; all paths are absolute):
  1. Verify the existing signed-in route in the working profile (reuse it; never give Setup a password or key;
     for another provider, add --provider NAME --model MODEL to both enroll commands below):
       hermes model
  2. Enroll the four roles (Intake profile, sessions, the Intake guard plugin, then role notes). See the commands
     first. --qualified-notes lets the roles act when Run is on; enroll runs no guard dispatch probe. Worker,
     Director and Continuity get full tool and file access; --role-guard adds the optional role guard (see README):
       {py} {script('setup/enroll.py')} --desk "{d}" --qualified-notes --dry-run
       {py} {script('setup/enroll.py')} --desk "{d}" --qualified-notes
  3. Verify the route for the separate Intake profile that step 2 created; its Hermes chat is "ETHOS Work Intake (v15)":
       hermes -p {intake_profile(desk)} model
  4. Turn the desk on (Run on; an owner STOP still overrides it):
       {py} {script('runtime/ethos/objectives.py')} --root "{d}" run --owner-input "judge setup" --reason "Process the sandbox sample."
  5. Terminal A, inbox watcher (keep it open; replies need `watch`, not `scan`):
       {py} {script('runtime/ethos/inbox.py')} --root "{d}" --mailpit {http} --mailbox {DESK_MAILBOX} watch
  6. Terminal B, monitor (keep it open; it wakes Intake and the Worker):
       {py} {script('runtime/ethos/monitor.py')} --root "{d}" --supervise
  7. Send the sample shipment email:
       {py} {script('setup/sample.py')} --desk "{d}"

Status : {py} {script('runtime/ethos/monitor.py')} --root "{d}" --status
STOP   : {py} {script('runtime/ethos/objectives.py')} --root "{d}" stop --reason "owner stop"
Stop the processes: {py} {script('runtime/ethos/monitor.py')} --root "{d}" --stop   and
                    {py} {script('runtime/ethos/inbox.py')} --root "{d}" stop
{compose_stop}Check this checkout (changes nothing): Setup.cmd --verify
"""


def start_args(args):
    """setup/start.py's arguments, with enroll.py's route defaults for anything not given."""
    sys.path.insert(0, str(REPO / 'setup'))
    import enroll
    return argparse.Namespace(permissions=args.permissions, provider=args.provider or enroll.DEFAULT_PROVIDER,
                              model=args.model or enroll.DEFAULT_MODEL,
                              reasoning=args.reasoning or enroll.DEFAULT_REASONING, timeout=args.timeout,
                              role_plan=getattr(args, "role_plan", None))


def rerun_command(desk: Path, args) -> str:
    """The same Setup.cmd --start command, with an absolute desk, for every 'Next:' line."""
    parts = ['Setup.cmd', '--start', '--desk', f'"{desk}"']
    project = getattr(args, 'compose_project', PROJECT)
    named = project != PROJECT or getattr(args, 'explicit_project', False)
    for flag, value in (('--compose-project', project if named else None),
                        ('--smtp-port', args.smtp_port), ('--http-port', getattr(args, 'http_port', None)),
                        ('--provider', args.provider), ('--model', args.model), ('--reasoning', args.reasoning),
                        ('--role-plan', getattr(args, 'role_plan', None))):
        if value is not None:
            parts += [flag, subprocess.list2cmdline([str(value)])]
    if args.permissions != 'full':
        parts += ['--permissions', args.permissions]
    if args.no_mailpit:
        parts.append('--no-mailpit')
    if args.timeout != 900:
        parts += ['--timeout', f'{args.timeout:g}']
    return ' '.join(parts)


def start_desk(desk: Path, args) -> int:
    sys.path.insert(0, str(REPO / 'setup'))
    import start
    return start.main(desk, start_args(args), rerun_command(desk, args))


def start_plan(desk: Path, args) -> str:
    s = start_args(args)
    choices = (f'per-role choices from {s.role_plan}' if s.role_plan else
               f'{s.provider} / {s.model}; reasoning {s.reasoning} except the Worker defaults to medium')
    return f"""
--start would then, without --dry-run (nothing below has been done):
  enroll the four roles ({choices}; qualified notes, permissions {s.permissions}),
  create the per-desk owner key outside the repository and the desk, hold a fresh desk (Run off until you sign
  start), read every session back, start one inbox watcher and one monitor supervisor (hidden), send one enrollment
  message to each role through the Hermes gateway, and print READY once all four are consumed and completed, every
  role is idle and no approval is open (timeout {s.timeout:g} s). Same command, safe to repeat:
    {rerun_command(desk, args)}"""


def make_shortcuts(desk: Path, args) -> str:
    """The launcher shortcuts (setup/launch.py) in the desk folder; on the Desktop only with --desktop-shortcut.
    A failure is a warning: the desk works without them."""
    sys.path.insert(0, str(REPO / 'setup'))
    import launch
    named = args.compose_project != PROJECT or args.explicit_project
    try:
        launch.record_env(desk)  # what this Setup ran with (HERMES_HOME and the like), for a double click
        made = launch.make_shortcuts(desk, desktop=args.desktop_shortcut,
                                     compose_project=args.compose_project if named else None,
                                     permissions=args.permissions, no_mailpit=args.no_mailpit,
                                     provider=args.provider, model=args.model, reasoning=args.reasoning,
                                     **({'role_plan': args.role_plan} if getattr(args, 'role_plan', None) else {}),
                                     timeout=args.timeout, port=getattr(args, 'port', None),
                                     viewer=getattr(args, 'viewer', None),
                                     viewer_current=getattr(args, 'viewer_current', None))
    except (OSError, subprocess.SubprocessError) as exc:
        return f'WARNING: the {launch.DISPLAY_NAME} shortcuts were not made ({exc}); the desk works without them'
    return 'made ' + ', '.join(shown_path(Path(p), desk) for p in made)


def check_repo_pieces() -> int:
    missing = [rel for rel in REPO_PIECES if not (REPO / rel).is_file()]
    if missing:
        raise SetupError('repository', 'missing ' + ', '.join(missing), 'use a complete checkout of this repository')
    sums = (SAMPLE_CASE / 'SHA256SUMS').read_text(encoding='utf-8').splitlines()
    for line in sums:
        digest, name = line.split(maxsplit=1)
        if hashlib.sha256((SAMPLE_CASE / name.lstrip('*')).read_bytes()).hexdigest() != digest:
            raise SetupError('repository', f'sample fixture {name.lstrip("*")} does not match SHA256SUMS',
                             'restore checks/operator/s3-mail-761-case from the repository')
    return len(REPO_PIECES) + len(sums)


def desk_report(desk: Path) -> list[str]:
    """What the desk holds, read-only. Informational: a fresh desk is expected to miss the enrolled parts."""
    if not desk.is_dir():
        return [f'{shown_path(desk)}: no desk yet (Setup.cmd creates it)']
    rows = []
    checks = [('mail.json', 'Setup.cmd with Mailpit'), ('current-objectives.json', 'enroll.py'),
              ('role-bindings.json', 'enroll.py'), ('owner/sender-policy.json', 'enroll.py'),
              ('AGENTS.md', 'enroll.py (Worker notes)')]
    checks += [(f'roles/{role}/AGENTS.md', f'enroll.py ({role} notes)') for role in ('director', 'continuity', 'intake')]
    for rel, maker in checks:
        rows.append(f'{"ok     " if (desk / rel).is_file() else "missing"} {rel}' + ('' if (desk / rel).is_file() else f'  <- {maker}'))
    try:
        roles = json.loads((desk / 'role-bindings.json').read_bytes()).get('roles') or {}
        rows.append(f'        role-bindings roles: {", ".join(sorted(roles)) or "none"}')
    except (OSError, ValueError, AttributeError):
        pass
    return [f'{shown_path(desk)}:'] + ['        ' + row for row in rows]


def verify(desk: Path):
    print(f'[verify] packages: {check_packages(install=False)}', flush=True)
    print(f'[verify] repository: {check_repo_pieces()} files and fixture hashes present', flush=True)
    print(f'[verify] Hermes {check_hermes()} (version read only; no Hermes state is touched)', flush=True)
    report = desk_report(desk)
    print(f'[verify] desk {report[0]}')
    for line in report[1:]:
        print(f'[verify] {line}')
    env = dict(os.environ)
    env['TMPDIR'] = env.get('TMPDIR') or tempfile.gettempdir()
    suites = (('ethos', ['-s', 'runtime/ethos/tests']),
              ('operator', ['-s', 'runtime/operator', '-p', 'test_*.py']))
    for name, args in suites:
        print(f'[verify] {name} unit tests ...', flush=True)
        if subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover'] + args, cwd=REPO, env=env).returncode:
            raise SetupError(f'{name} tests', 'unit tests failed',
                             'read the output above; do not use this checkout until they pass')
    print('[verify] VERIFY OK: Python, packages, repository pieces, Hermes version and both unit suites passed')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', default=str(REPO.parent / 'agentware-desk'),
                    help='desk folder (default: agentware-desk next to this checkout)')
    ap.add_argument('--cwd', default=None, help='folder a relative --desk is resolved against (Setup.cmd passes the caller folder)')
    ap.add_argument('--dry-run', action='store_true', help='check and report; create, install and start nothing')
    ap.add_argument('--no-mailpit', action='store_true', help='skip the local email sandbox')
    ap.add_argument('--verify', action='store_true', help='check everything and run both unit suites; change nothing')
    ap.add_argument('--smtp-port', type=int, default=None,
                    help='publish Mailpit SMTP on this loopback port (default: pick a free port)')
    ap.add_argument('--http-port', type=int, default=None,
                    help='publish the Mailpit web/API on this loopback port (default: pick a free port)')
    ap.add_argument('--compose-project', default=None,
                    help=f'Mailpit Compose project (default {PROJECT}, or AGENTWARE_COMPOSE_PROJECT); a second desk '
                         'on this machine needs its own name and ports')
    ap.add_argument('--desktop-shortcut', action='store_true',
                    help='also put the Launch Desk and Stop Desk shortcuts on the Desktop (default: desk folder only)')
    start = ap.add_argument_group('one-command start (--start)')
    start.add_argument('--start', action='store_true',
                       help='after the checks: enroll, owner key, one watcher and one monitor, enrollment messages, '
                            'READY when every role is idle (see setup/start.py)')
    start.add_argument('--permissions', choices=('full', 'standard'), default='full',
                       help="full (default, the owner's choice): Worker, Director and Continuity unrestricted, no role "
                            'guard; standard: also the optional role guard. Intake keeps its guard either way')
    start.add_argument('--role-plan', type=Path, help='secret-free JSON with each role route; used with --start')
    start.add_argument('--provider', default=None, help='model provider for all four roles (enroll.py default)')
    start.add_argument('--model', default=None, help='model for all four roles (enroll.py default)')
    start.add_argument('--reasoning', default=None,
                       help='reasoning effort for the Director, Continuity and Intake (enroll.py default); the '
                            "Worker uses enroll.py's --worker-reasoning (default medium)")
    start.add_argument('--timeout', type=float, default=900,
                       help='seconds to wait for the enrollment messages and idle roles (default 900)')
    args = ap.parse_args(argv)
    for flag, port in (('--smtp-port', args.smtp_port), ('--http-port', args.http_port)):
        if port is not None and not 1024 <= port <= 65535:
            ap.error(f'{flag} must be between 1024 and 65535')
    if args.smtp_port is not None and args.smtp_port == args.http_port:
        ap.error('--smtp-port and --http-port must differ')
    args.explicit_project = bool(args.compose_project)  # only the flag names the default project on purpose
    args.compose_project = args.compose_project or os.environ.get('AGENTWARE_COMPOSE_PROJECT') or PROJECT
    if not PROJECT_NAME.fullmatch(args.compose_project):
        ap.error('--compose-project must be lower-case letters, digits, - or _ (as docker compose -p accepts)')
    if not (math.isfinite(args.timeout) and args.timeout > 0):
        ap.error('--timeout must be a positive number of seconds')
    if (args.provider or args.model or args.reasoning or args.role_plan or args.permissions != 'full') and not args.start:
        ap.error('--permissions, --provider, --model, --reasoning and --role-plan belong to --start')
    if args.role_plan:
        import enroll
        import role_plan
        try:
            args.role_plan = args.role_plan.resolve(strict=True)
            role_plan.load(args.role_plan, enroll.REASONING_LEVELS)
        except (ValueError, OSError) as exc:
            ap.error(f'invalid --role-plan: {exc}')
    if args.start and args.verify:
        ap.error('--start and --verify are separate runs')
    for stream in (sys.stdout, sys.stderr):  # Hermes prints symbols a cp1252 console cannot show
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    step = 'Python'
    try:
        desk = Path(args.desk)
        if not desk.is_absolute():
            desk = Path(args.cwd or os.getcwd()) / desk
        desk = desk.resolve()
        if args.explicit_project and not args.no_mailpit and (desk / guided_mailpit.PORTABLE_STATE).exists():
            ap.error("this desk already has a portable Mailpit; omit --compose-project")
        compose = not args.no_mailpit and guided_mailpit.uses_compose(
            desk, requested=args.explicit_project or bool(os.environ.get('AGENTWARE_COMPOSE_PROJECT')))
        if compose and not args.explicit_project and (desk / guided_mailpit.COMPOSE_STATE).is_file():
            args.compose_project = judge_compose_project(desk, legacy=args.compose_project)
            args.explicit_project = True
        todo = preflight(not compose)
        if len(todo) > 1:  # one gap is reported by its own step; several are listed together first
            print(f'Preflight: {len(todo)} prerequisites are missing. Fix them together:')
            for line in todo:
                print(f'      - {line}')
        print(f'[1/6] Python {check_python()} ok')
        if args.verify:
            step = 'verify'
            verify(desk)
            return 0
        step = 'Python packages'
        print(f'[2/6] Packages: {check_packages(install=not args.dry_run, dry_run=args.dry_run)}')
        step = 'Hermes'
        print(f'[3/6] Hermes {check_hermes()} ok')
        step = 'Docker'
        if args.no_mailpit:
            print('[4/6] Mailpit skipped (--no-mailpit)')
        elif compose:
            print(f'[4/6] Docker {check_docker()} ok (existing or explicitly selected Compose mailbox)')
        else:
            print('[4/6] Portable Windows Mailpit selected')
        step = 'Desk'
        if desk == REPO or REPO in desk.parents:
            raise SetupError('Desk', f'{desk} is inside the repository checkout', 'choose a desk outside it with --desk')
        if args.start:
            import enroll
            import role_plan
            try:
                selected = role_plan.select(desk, args.role_plan, enroll.REASONING_LEVELS)
            except (OSError, ValueError) as exc:
                raise SetupError('Role plan', str(exc), 'use existing choices or choose a new desk') from None
        made = prepare_desk(desk, args.dry_run)
        if args.start and selected is not None and not args.dry_run:
            try:
                args.role_plan = role_plan.remember(desk, selected, enroll.REASONING_LEVELS)
            except (OSError, ValueError) as exc:
                raise SetupError('Role plan', str(exc), 'check desk permissions or choose a new desk') from None
        verb = 'would create' if args.dry_run else 'created'
        print(f'[5/6] Desk {shown_path(desk)}: {verb} {len(made)} item(s); existing files, including operator/ files, are never overwritten or refreshed')
        step = 'Mailpit'
        ports = None
        if args.no_mailpit or args.dry_run:
            print('[6/6] Mailpit not started (%s)' % ('--no-mailpit' if args.no_mailpit else 'dry run'))
        elif compose:
            ports = start_mailpit(args.smtp_port, args.http_port, args.compose_project, desk,
                                  explicit_project=args.explicit_project)
            print(f'[6/6] Mailpit (Compose project {args.compose_project}) up on loopback: '
                  f'http {ports["http"]}, smtp {ports["smtp"]}')
            print(f'      Mail endpoints: {write_mail_config(desk, ports)}')
        else:
            try:
                ports = guided_mailpit.ensure_desk(desk, args.smtp_port, args.http_port, install=True)
            except guided_mailpit.MailpitError as err:
                raise SetupError('Mailpit', str(err), 'rerun setup for this desk') from None
            print(f'[6/6] Portable Mailpit up on loopback: http {ports["http"]}, smtp {ports["smtp"]}')
        if args.dry_run:
            print('      Shortcuts: would make Launch Desk and Stop Desk in the desk folder'
                  + (' and on the Desktop' if args.desktop_shortcut else ''))
        else:
            print(f'      Shortcuts: {make_shortcuts(desk, args)}')
        if args.start and not args.dry_run:
            print('SETUP OK: prerequisites passed and the desk is prepared. Starting the desk (--start).', flush=True)
            return start_desk(desk, args)
        print(next_steps(desk, ports, args.compose_project if compose else None))
        if args.start:
            print(start_plan(desk, args))
        if args.dry_run:
            print('DRY RUN complete: nothing was created, installed or started. Run again without --dry-run to set up.')
        else:
            print('SETUP OK: prerequisites passed and the desk is prepared. Continue with the next steps above.')
        return 0
    except SetupError as err:
        print(f'\nSETUP FAILED at step "{err.step}": {err.problem}\nNext: {err.action}', file=sys.stderr)
        return 1
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f'\nSETUP FAILED at step "{step}": {exc}\nNext: fix the problem named above and run Setup.cmd again',
              file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
