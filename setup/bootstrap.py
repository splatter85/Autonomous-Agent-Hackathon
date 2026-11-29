"""Cold-start check and desk preparation for the receiving desk (called by Setup.cmd).

What it does: checks prerequisites, creates the desk folders if missing, copies the Operator
guide into the desk if missing, starts the loopback-only Mailpit sandbox, writes its SMTP and HTTP
endpoints to DESK/mail.json if missing (reply.py and invite.py read it), prints the owner steps.
What it never does: create Hermes profiles, enroll roles, write role-bindings.json, store keys,
or start the inbox watcher or monitor. Existing files are never overwritten.

  python -B setup/bootstrap.py [--desk PATH] [--dry-run] [--no-mailpit]
  python -B setup/bootstrap.py --verify
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TESTED_HERMES = '0.23.4'
MIN_PYTHON = (3, 12)
COMPOSE = REPO / 'runtime' / 'ethos' / 'compose.yaml'
PROJECT = 'agentware-v15-ethos'
DESK_DIRS = ('inbox', 'originals', 'work-orders', 'review-pile', 'desk-drop', 'output')
OPERATOR_SRC = REPO / 'runtime' / 'operator'
OPERATOR_FILES = ('OPERATOR.md', 'SKILLS.md', 'LESSONS.md', 'ITERATIVE_RESEARCH.md', 'DIRECTOR_ADVICE.md')
MAIL_CONFIG = 'mail.json'  # the sandbox SMTP endpoint; in the desk root, which no role can write


class SetupError(Exception):
    def __init__(self, step, problem, action):
        super().__init__(problem)
        self.step, self.problem, self.action = step, problem, action


def run(cmd, timeout=60):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=REPO)


def check_python():
    if sys.version_info < MIN_PYTHON:
        raise SetupError('Python', f'Python {sys.version.split()[0]} found, 3.12 or newer required',
                         'install Python 3.12+ and run Setup.cmd again')
    return sys.version.split()[0]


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


def operator_files():
    """Operator guide files that are published into the desk (relative to runtime/operator)."""
    found = [Path(name) for name in OPERATOR_FILES if (OPERATOR_SRC / name).is_file()]
    for src in sorted((OPERATOR_SRC / 'receiving').iterdir()):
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


def start_mailpit():
    cmd = ['docker', 'compose', '-p', PROJECT, '-f', str(COMPOSE)]
    up = run(cmd + ['up', '-d'], timeout=300)
    if up.returncode:
        raise SetupError('Mailpit', 'docker compose could not start Mailpit: ' + up.stderr.strip()[-300:],
                         'check Docker, then run Setup.cmd again')
    ports = {}
    for name, port in (('http', 8025), ('smtp', 1025)):
        out = run(cmd + ['port', 'mailpit', str(port)]).stdout.strip()
        if not out:
            raise SetupError('Mailpit', f'no published port for {port}', 'run docker compose ps and retry')
        ports[name] = out.splitlines()[0]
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


def owner_steps(desk, ports):
    py = 'python -B'
    http = f'http://{ports["http"]}' if ports else '<MAILPIT_HTTP>'
    return f"""
Owner steps (this setup does not do these):
  1. Role sessions: create the four Hermes role sessions (Worker, Director, Continuity in the working
     profile; Intake in its own profile) as in runtime/ethos/README.md "Enrolled role layout", then write
     {desk}\role-bindings.json from setup/role-bindings.example.json.
  2. Model keys: `hermes model` for the working profile and `hermes -p agentware-v15-work-intake model`
     for Intake (choose OpenAI, then OpenAI API, and enter your own key). Keys never go in this repository
     (see .env.example).
  3. Objective: {py} runtime/ethos/objectives.py --root "{desk}" init --mode rolling --objective "Process authorized synthetic receiving work."
  4. Owner key for the signed STOP/start control (optional): {py} runtime/ethos/owner_controls.py --root "{desk}" init-owner-key
  5. Role notes (desk must be off and idle): {py} runtime/ethos/role_notes.py --root "{desk}" --bindings "{desk}\role-bindings.json"
  6. Operator install: this setup copied the Operator files to {desk}/operator. Then apply the paragraph in
     runtime/operator/TASK_BOUNDARY.md to the Worker's project instructions only, and refresh the Worker only:
     hermes sessions refresh-prompts --session <full Worker session id> --json   (always include --session;
     details in runtime/operator/README.md).
  7. Intake scope hook: install and enable runtime/ethos/plugins/ethos-intake-scope in the Intake profile only
     (runtime/ethos/install.json, component "intake-scope"). Never enable it in the working profile.

Inbox watcher (separate from the monitor):
  start : {py} runtime/ethos/inbox.py --root "{desk}" --mailpit {http} watch
  status: {py} runtime/ethos/inbox.py --root "{desk}" status
  stop  : {py} runtime/ethos/inbox.py --root "{desk}" stop

Monitor (start it yourself once roles are enrolled):
  start : {py} runtime/ethos/monitor.py --root "{desk}" --supervise
  status: {py} runtime/ethos/monitor.py --root "{desk}" --status
  stop  : {py} runtime/ethos/monitor.py --root "{desk}" --stop

Stop the email sandbox: docker compose -p {PROJECT} -f runtime/ethos/compose.yaml down
Verify the code (both unit suites): Setup.cmd --verify
"""


def verify():
    env = dict(os.environ)
    env['TMPDIR'] = env.get('TMPDIR') or tempfile.gettempdir()
    suites = (('ethos', ['-s', 'runtime/ethos/tests']),
              ('operator', ['-s', 'runtime/operator', '-p', 'test_*.py']))
    for name, args in suites:
        print(f'[verify] {name} unit tests ...', flush=True)
        if subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover'] + args, cwd=REPO, env=env).returncode:
            raise SetupError(f'{name} tests', 'unit tests failed',
                             'read the output above; do not use this checkout until they pass')
    print('[verify] both suites passed')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', default=str(REPO.parent / 'agentware-desk'),
                    help='desk folder (default: agentware-desk next to this checkout)')
    ap.add_argument('--cwd', default=None, help='folder a relative --desk is resolved against (Setup.cmd passes the caller folder)')
    ap.add_argument('--dry-run', action='store_true', help='check and report; create and start nothing')
    ap.add_argument('--no-mailpit', action='store_true', help='skip Docker and the email sandbox')
    ap.add_argument('--verify', action='store_true', help='run both unit suites and exit')
    args = ap.parse_args(argv)
    step = 'Python'
    try:
        print(f'[1/5] Python {check_python()} ok')
        if args.verify:
            step = 'tests'
            verify()
            return 0
        step = 'Hermes'
        print(f'[2/5] Hermes {check_hermes()} ok')
        step = 'Docker'
        if args.no_mailpit:
            print('[3/5] Docker skipped (--no-mailpit)')
        else:
            print(f'[3/5] Docker {check_docker()} ok')
        step = 'Desk'
        desk = Path(args.desk)
        if not desk.is_absolute():
            desk = Path(args.cwd or os.getcwd()) / desk
        desk = desk.resolve()
        if desk == REPO or REPO in desk.parents:
            raise SetupError('Desk', f'{desk} is inside the repository checkout', 'choose a desk outside it with --desk')
        made = prepare_desk(desk, args.dry_run)
        verb = 'would create' if args.dry_run else 'created'
        print(f'[4/5] Desk {desk}: {verb} {len(made)} item(s); existing files, including operator/ files, are never overwritten or refreshed')
        step = 'Mailpit'
        ports = None
        if args.no_mailpit or args.dry_run:
            print('[5/5] Mailpit not started (%s)' % ('--no-mailpit' if args.no_mailpit else 'dry run'))
        else:
            ports = start_mailpit()
            print(f'[5/5] Mailpit up on loopback: http {ports["http"]}, smtp {ports["smtp"]}')
            print(f'      Mail endpoints: {write_mail_config(desk, ports)}')
        print(owner_steps(desk, ports))
        if args.dry_run:
            print('DRY RUN complete: nothing was created or started. Run again without --dry-run to set up.')
        else:
            print('SETUP OK: prerequisites passed and the desk is prepared. Enrollment still needs the owner steps above.')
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
