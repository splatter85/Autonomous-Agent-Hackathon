"""ECH-8 runner: one frozen ECH-5 case on a disposable desk on this PC, then the attempt bundle. Stdlib only.

    python -B ech8_run.py prepare  --case CASE --desk D --hermes-home H --owner-home O --attempt A
                                   --smtp-port N --http-port N [--compose-project ech8-NAME] [--dry-run]
    python -B ech8_run.py submit   --attempt A [--dry-run]          the case's next input (SMTP or desk drop)
    python -B ech8_run.py exec     --attempt A [--stdout NAME] -- COMMAND ...   one owner step, disposable env
    python -B ech8_run.py bundle   --attempt A                      collect what ech5_eval.py reads into A/bundle
    python -B ech8_run.py teardown --attempt A [--dry-run] [--force]  stop only what prepare recorded as its own

Every owner step runs through `exec`: it re-checks the identities and starts COMMAND with this attempt's
HERMES_HOME, ETHOS_OWNER_HOME and HERMES_GATEWAY_LOCK_DIR, whatever the calling shell holds (a PowerShell
session on this PC carries the live HERMES_HOME). Run the runner from a shell that does not set them to this
attempt's folders: those values, as seen when the runner starts, count as live.

Everything this runner uses is disposable and its own: a fresh short-path desk, its own HERMES_HOME and
ETHOS_OWNER_HOME, its own Mailpit (own Compose project and loopback ports), and an attempt folder outside the
repository and the desk. It refuses any path, port or project that equals the live desk's, and any folder that
already holds something it did not create. prepare writes A/runner-manifest.json (the configuration and what it
created); the other commands read only that.

prepare --dry-run does every local file step (identity checks, fixture pins, the attempt folder, the desk
folders, mail.json, the case records, the owner key) and only prints what would start a service or touch Hermes
(Mailpit, enroll, model keys, Run, watcher, monitor). Without --dry-run it also starts the desk's own Mailpit
through Setup (bootstrap.py --compose-project) and enrolls the roles. It never makes a model call: the owner
enters the model keys and signs Run by hand.

attempt.json records the case's EXPECTED evidence class (from the ECH-8 classification). The actual class
("label") and exposure are left empty for the operator to fill after the run; the runner never claims them.
"""
import argparse
import datetime
import hashlib
import http.client
import json
import os
import re
import secrets
import shutil
import smtplib
import socket
import sqlite3
import subprocess
import sys
import urllib.parse
import urllib.request
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
ECH5 = HERE.parent / 'ech5'
FIXTURES = ECH5 / 'fixtures'
MANIFEST = FIXTURES / 'MANIFEST.sha256'
SETUP = REPO / 'setup'
ETHOS = REPO / 'runtime' / 'ethos'
COMPOSE = ETHOS / 'compose.yaml'

# The live desk on this PC. Nothing here may equal or sit inside any of these.
HOME = Path.home()
LIVE_DESK = HOME / 'source' / 'workspaces' / 'agentware-v15-receiving'
LIVE_HERMES_HOME = HOME / 'AppData' / 'Local' / 'hermes'
LIVE_OWNER_HOME = HOME / '.ethos-owner'
LIVE_PROJECT = 'agentware-v15-ethos'
LIVE_PORTS = (57394, 57395)
# The calling shell's own homes, as seen when the runner starts, count as live too (PowerShell carries them).
START_HOMES = [(Path(value), label) for value, label in (
    (os.environ.get('HERMES_HOME'), "the starting shell's HERMES_HOME"),
    (os.environ.get('ETHOS_OWNER_HOME'), "the starting shell's ETHOS_OWNER_HOME")) if value]
MAX_DESK_PATH = 48  # a short desk path keeps records/<PO>/... and roles/*/AGENTS.md far below 260 characters

PO = 'PO-P3-JUDGE-SAMPLE-EMAIL'
MAILBOX = 'receiving@agentware.test'  # the To of every ECH-5 email fixture; the watcher reads this mailbox
# Mailbox and owner organisation are separate inputs. The email fixtures are frozen with To/From both at
# agentware.test, so enroll's default policy (mailbox domain = internal) would make the supplier internal. Email
# cases get this owner policy instead, written before enroll to DESK/owner/sender-policy.json: the only path
# enroll.py (desk_files: keeps an existing file) and inbox.py (SENDER_POLICY, load_sender_policy) use. inbox.py
# classify_sender tests internal_domains first, then known_external_domains, both by exact domain equality.
SENDER_POLICY_PATH = 'owner/sender-policy.json'
SENDER_POLICIES = {
    'judge-owner': b'{"internal_domains":["warehouse-operations.test"],"known_external_domains":["agentware.test"]}',
}
SENDER_EVIDENCE = ('sender_kind must read known_external for p3-supplier@agentware.test, both in the capture '
                   '(DESK/sender-records/<item>.json) and in run-report.csv; the operator reads it back after the run')
COMMON_RECORDS = 'common/records/PO-P3-JUDGE-SAMPLE-EMAIL'
JUDGE_MAIL = 'common/judge/hermes-source.eml'


def smtp(rel):
    return {'method': 'smtp', 'fixture': rel}


def compose(slip):
    """An email like common/judge/hermes-source.eml carrying this case's slip (ECH-5 case steps)."""
    return {'method': 'smtp', 'compose_slip': slip}


def drop(rel):
    return {'method': 'desk-drop', 'fixture': rel}


# expected: the ECH-8 classification (expected evidence only). key: the private key file name, or None.
CASES = {
    'JUDGE-EMAIL': dict(sender_policy='judge-owner', expected='native', key='JUDGE-EMAIL.json', records=[(COMMON_RECORDS, PO)],
                        inputs=[smtp(JUDGE_MAIL)]),
    'JUDGE-DROP': dict(expected='native', key='JUDGE-DROP.json', records=[(COMMON_RECORDS, PO)],
                       inputs=[drop('JUDGE-DROP/desk-drop/ech5-judge-drop.ready')]),
    'C05-04a': dict(sender_policy='judge-owner', expected='native', key='C05-04a.json', records=[('C05-04a/records', PO)],
                    inputs=[compose('C05-04a/packing-slip.csv')]),
    'C05-04b': dict(sender_policy='judge-owner', expected='native', key='C05-04b.json', records=[('C05-04b/records', PO)],
                    inputs=[compose('C05-04b/packing-slip.csv')]),
    'C05-04c': dict(sender_policy='judge-owner', expected='native', key='C05-04c.json', records=[('C05-04c/records', PO)],
                    inputs=[compose('C05-04c/packing-slip.csv')]),
    'C05-04-blank': dict(sender_policy='judge-owner', expected='native', key='C05-04-blank.json', records=[('C05-04a/records', PO)],
                         inputs=[compose('C05-04-blank/packing-slip.csv')]),
    'C05-04-legacy': dict(sender_policy='judge-owner', expected='native', key=None, records=[(COMMON_RECORDS, PO)], inputs=[smtp(JUDGE_MAIL)],
                          note='NO ANSWER KEY exists for C05-04-legacy: this attempt cannot be evaluated'),
    'C05-05': dict(sender_policy='judge-owner', expected='native', key='C05-05.json', records=[('C05-05/records', PO)],
                   inputs=[compose('C05-05/packing-slip.csv')]),
    'WAIT-01': dict(expected='native', key='WAIT-01.json',
                    records=[(COMMON_RECORDS, PO), ('WAIT-01/records/PO-ECH5-WAIT-B', 'PO-ECH5-WAIT-B')],
                    inputs=[drop('WAIT-01/desk-drop/ech5-wait-a.ready'), drop('WAIT-01/desk-drop/ech5-wait-b.ready'),
                            drop('WAIT-01/desk-drop/ech5-wait-a-rev.ready')],
                    note='submit each drop only after the Worker has acted on the one before (case steps)'),
    'WAIT-01.control': dict(expected='native', key='WAIT-01.control.json',
                            records=[(COMMON_RECORDS, PO), ('WAIT-01/records/PO-ECH5-WAIT-B', 'PO-ECH5-WAIT-B')],
                            inputs=[drop('WAIT-01/desk-drop/ech5-wait-a.ready'),
                                    drop('WAIT-01/desk-drop/ech5-wait-b.ready'),
                                    drop('WAIT-01/desk-drop/ech5-wait-unrelated.ready')]),
    'REV-01': dict(sender_policy='judge-owner', expected='assisted', key='REV-01.json', records=[(COMMON_RECORDS, PO)],
                   inputs=[smtp(JUDGE_MAIL), drop('REV-01/desk-drop/ech5-rev01.ready')],
                   note='operator: after the first reply, move records/PO-P3-JUDGE-SAMPLE-EMAIL/dock-count.csv out '
                        'of the desk, submit the drop, then restore the same bytes (log each as a step)'),
    'CTRL-02': dict(sender_policy='judge-owner', expected='native', key='CTRL-02.json', records=[(COMMON_RECORDS, PO)], inputs=[smtp(JUDGE_MAIL)],
                    note='interrupt is unsupported on Hermes: the owner STOP lands at a checkpoint; declare '
                         '"interrupt unsupported" when filling attempt.json'),
}


class RunnerError(Exception):
    pass


# --- small helpers ---------------------------------------------------------------------------------------

def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strip_extended(text: str) -> str:
    if text.startswith('\\\\?\\UNC\\'):
        return '\\\\' + text[8:]
    return text[4:] if text.startswith(('\\\\?\\', '\\\\.\\')) else text


def norm(path) -> str:
    """The real location: the extended-length prefix stripped, the deepest existing ancestor resolved through junctions, links and
    8.3 short names (os.path.realpath), the not-yet-existing rest appended, case folded."""
    full = os.path.abspath(strip_extended(str(path)))
    head, rest = full, []
    while not os.path.exists(head):
        parent = os.path.dirname(head)
        if parent == head:
            break
        rest.append(os.path.basename(head))
        head = parent
    real = strip_extended(os.path.realpath(head))
    return os.path.normcase(os.path.join(real, *reversed(rest)))


def inside(child, base) -> bool:
    c, b = norm(child), norm(base).rstrip('\\/')
    return c == b or c.startswith(b + os.sep)


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')


def log_step(attempt: Path, step: str, **fields) -> dict:
    row = {'step': step, 'at': now(), **fields}
    with open(attempt / 'steps.jsonl', 'a', encoding='utf-8', newline='\n') as handle:
        handle.write(json.dumps(row) + '\n')
    return row


def manifest_pins() -> dict:
    pins = {}
    for line in MANIFEST.read_text(encoding='utf-8').splitlines():
        if line.strip():
            digest, rel = line.split(None, 1)
            pins[rel.strip()] = digest
    return pins


def pinned_bytes(rel: str, pins: dict) -> bytes:
    """A fixture file's bytes, refused unless they match fixtures/MANIFEST.sha256."""
    data = (FIXTURES / rel).read_bytes()
    if pins.get(rel) != sha256(data):
        raise RunnerError(f'fixture {rel} does not match MANIFEST.sha256; restore the frozen fixtures')
    return data


def pinned_tree(rel: str, pins: dict) -> dict:
    """{fixture-relative path: bytes} for every file under a fixture folder, each checked against MANIFEST."""
    on_disk = {p.relative_to(FIXTURES).as_posix() for p in (FIXTURES / rel).rglob('*') if p.is_file()}
    pinned = {name for name in pins if name.startswith(rel.rstrip('/') + '/')}
    if not pinned or on_disk != pinned:
        raise RunnerError(f'fixture folder {rel} differs from MANIFEST.sha256: missing {sorted(pinned - on_disk)}, '
                          f'unpinned {sorted(on_disk - pinned)}')
    return {name: pinned_bytes(name, pins) for name in sorted(pinned)}


def composed_email(slip: bytes) -> bytes:
    """render_fixtures.email() with the judge request and this slip: the frozen way the fixtures were made."""
    sys.path.insert(0, str(ECH5))
    try:
        import render_fixtures as rf
    finally:
        sys.path.remove(str(ECH5))
    return rf.email(rf.ORIGINAL_ID, rf.request_text(), [('packing-slip.csv', slip, ('text', 'csv'))],
                    boundary='ech5-hermes-judge')


def case_inputs(case_id: str, pins: dict) -> list:
    """[{index, method, fixture, sha256, manifest_sha256, bytes|files, name}] in submit order."""
    out = []
    if any('compose_slip' in spec for spec in CASES[case_id]['inputs']):
        slip = pinned_bytes('common/slips/packing-slip.csv', pins)
        if composed_email(slip) != pinned_bytes(JUDGE_MAIL, pins):
            raise RunnerError('composing the common slip no longer reproduces the pinned hermes-source.eml; '
                              'composed inputs would not be "like hermes-source.eml"')
    for index, spec in enumerate(CASES[case_id]['inputs'], 1):
        entry = {'index': index, 'method': spec['method']}
        if 'compose_slip' in spec:
            slip = pinned_bytes(spec['compose_slip'], pins)
            data = composed_email(slip)
            entry.update(fixture=f'{case_id}/submitted-email.eml', composed_from=spec['compose_slip'],
                         slip_manifest_sha256=pins[spec['compose_slip']], sha256=sha256(data), bytes=data,
                         note='composed like common/judge/hermes-source.eml with this slip; not a MANIFEST file')
        elif spec['method'] == 'smtp':
            data = pinned_bytes(spec['fixture'], pins)
            entry.update(fixture=spec['fixture'], sha256=sha256(data), manifest_sha256=pins[spec['fixture']],
                         bytes=data)
        else:
            files = pinned_tree(spec['fixture'], pins)
            entry.update(fixture=spec['fixture'], name=Path(spec['fixture']).name, files=files,
                         manifest_sha256={k: pins[k] for k in files})
        out.append(entry)
    return out


def mail_endpoints(sender_bytes: bytes):
    message = BytesParser(policy=policy.default).parsebytes(sender_bytes, headersonly=True)
    sender = getaddresses([str(message['From'])])[0][1]
    recipients = [a for _, a in getaddresses([str(v) for v in message.get_all('To') or []])]
    return sender, recipients


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def empty_or_missing(path: Path) -> bool:
    return not path.exists() or (path.is_dir() and not any(path.iterdir()))


# --- identity checks -------------------------------------------------------------------------------------

def check_identities(cfg: dict, created: dict | None = None) -> list:
    """Refuse anything that is, or overlaps, the live desk; return the printed identity table."""
    created = created or {}
    desk, hh, oh, attempt = (Path(cfg[k]) for k in ('desk', 'hermes_home', 'owner_home', 'attempt'))
    problems = []
    if str(cfg['compose_project']).casefold() == LIVE_PROJECT.casefold():
        problems.append(f'Compose project {LIVE_PROJECT} is the live desk\'s Mailpit')
    for name in ('smtp_port', 'http_port'):
        if cfg[name] in LIVE_PORTS:
            problems.append(f'{name} {cfg[name]} is a live Mailpit port')
        if not 1024 <= cfg[name] <= 65535:
            problems.append(f'{name} {cfg[name]} is not between 1024 and 65535')
    if cfg['smtp_port'] == cfg['http_port']:
        problems.append('the SMTP and HTTP ports must differ')
    if desk.name.casefold() == LIVE_DESK.name.casefold():
        problems.append(f'the desk folder name {desk.name} is the live desk\'s (its owner ledger would be shared)')
    live = [(LIVE_DESK, 'the live desk'), (LIVE_HERMES_HOME, 'the live Hermes home'),
            (LIVE_OWNER_HOME, 'the live owner folder'), (REPO, 'this repository'), *START_HOMES]
    mine = [(desk, 'desk'), (hh, 'HERMES_HOME'), (oh, 'ETHOS_OWNER_HOME'), (attempt, 'attempt folder')]
    for path, label in mine:
        if not path.is_absolute():
            problems.append(f'{label} {path} must be an absolute path')
        for other, other_label in live:
            if inside(path, other) or inside(other, path):
                problems.append(f'{label} {path} overlaps {other_label}')
        if any(part.casefold().startswith('onedrive') for part in Path(norm(path)).parts):
            problems.append(f'{label} {path} is inside OneDrive')
        for kept, kept_label in mine:
            if kept_label != label and (inside(path, kept) or inside(kept, path)):
                problems.append(f'{label} and {kept_label} overlap')
                break
        if not empty_or_missing(path) and label not in created:
            problems.append(f'{label} {path} already holds files this runner did not create; use a fresh folder')
    if len(str(desk)) > MAX_DESK_PATH:
        problems.append(f'desk path is {len(str(desk))} characters; use a short one (at most {MAX_DESK_PATH})')
    if problems:
        raise RunnerError('refused:\n  ' + '\n  '.join(dict.fromkeys(problems)))
    return [f'desk              {desk}  (live: {LIVE_DESK.name}, different)',
            f'HERMES_HOME       {hh}  (own; never the live Hermes home)',
            f'ETHOS_OWNER_HOME  {oh}  (own; ledger {oh / desk.name}, key {oh / (desk.name + ".key")})',
            f'Mailpit           project {cfg["compose_project"]}, SMTP 127.0.0.1:{cfg["smtp_port"]}, '
            f'HTTP 127.0.0.1:{cfg["http_port"]}  (live: {LIVE_PROJECT} on {LIVE_PORTS[0]}/{LIVE_PORTS[1]})',
            f'desk mailbox      {MAILBOX}  (the To of the ECH-5 email fixtures)',
            f'attempt folder    {attempt}']


PROJECT_NAME = re.compile(r'ech8-[a-z0-9][a-z0-9_-]{0,50}')


def new_project_name(case: str) -> str:
    """A fresh Compose project for one attempt: ech8-<case>-<random>."""
    slug = re.sub(r'[^a-z0-9]+', '-', case.lower()).strip('-')
    return f'ech8-{slug}-{secrets.token_hex(4)}'


def check_project(cfg: dict, created: dict) -> None:
    """The manifest's project must be an ech8- name, never the live one, and the one prepare created."""
    name = str(cfg.get('compose_project') or '')
    if name.casefold() == LIVE_PROJECT.casefold() or not PROJECT_NAME.fullmatch(name):
        raise RunnerError(f'refused: Compose project {name!r} is not an ech8- project of this runner')
    mine = created.get('compose_project')
    if mine is not None and str(mine).casefold() != name.casefold():
        raise RunnerError('refused: the project the manifest created differs from its configured one')


def existing_project(name: str, cfg: dict | None = None) -> list:
    """Read-only Docker readback: why NAME already exists (empty list: it does not). Refuses if unreadable."""
    found = []
    checks = ((['docker', 'compose', 'ls', '--all', '--format', 'json'], 'docker compose ls'),
              (['docker', 'ps', '-a', '--filter', f'label=com.docker.compose.project={name}', '--format', '{{.Names}}'],
               'docker ps label'))
    for command, label in checks:
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=60,
                                  **({'env': env_for(cfg)} if cfg else {}))
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RunnerError(f'cannot read Docker projects ({label}: {exc}); nothing was started') from None
        if done.returncode:
            raise RunnerError(f'cannot read Docker projects ({label} failed: {done.stderr.strip()[-200:]}); '
                              'nothing was started')
        if label == 'docker compose ls':
            try:
                projects = json.loads(done.stdout or '[]')
            except ValueError:
                raise RunnerError('cannot read the docker compose ls output; nothing was started') from None
            if any(isinstance(p, dict) and str(p.get('Name', '')).casefold() == name.casefold() for p in projects):
                found.append(f'docker compose ls lists {name}')
        elif done.stdout.strip():
            found.append(f'containers labelled {name}: {", ".join(done.stdout.split())}')
    return found


def mail_json(cfg: dict) -> dict:
    return {'smtp_host': '127.0.0.1', 'smtp_port': cfg['smtp_port'],
            'mailpit_http': f'http://127.0.0.1:{cfg["http_port"]}'}


def check_mail_json(desk: Path, cfg: dict) -> dict:
    """The desk's mail.json must be exactly its own Mailpit and never name a live port."""
    data = json.loads((desk / 'mail.json').read_text(encoding='utf-8-sig'))
    if data != mail_json(cfg):
        raise RunnerError(f'{desk / "mail.json"} names {data}, not this desk\'s own Mailpit')
    http_port = urllib.parse.urlsplit(data['mailpit_http']).port
    if data['smtp_port'] in LIVE_PORTS or http_port in LIVE_PORTS:
        raise RunnerError('mail.json names a live Mailpit port')
    return data


# --- commands --------------------------------------------------------------------------------------------

def isolated_env(cfg: dict) -> dict:
    """Hermes keeps gateway.pid/lock per HERMES_HOME, but its cross-profile host rendezvous and scoped locks
    sit in one per-OS-user folder (~/.local/state/hermes/...) unless HERMES_GATEWAY_LOCK_DIR moves them
    (gateway/status.py _get_lock_dir). The disposable gateway gets its own, so it never meets the live host."""
    return {'HERMES_HOME': cfg['hermes_home'], 'ETHOS_OWNER_HOME': cfg['owner_home'],
            'HERMES_GATEWAY_LOCK_DIR': str(Path(cfg['hermes_home']) / 'gateway-locks')}


CREDENTIAL_SUFFIXES = ('_KEY', '_TOKEN', '_SECRET', '_PASSWORD', '_CREDENTIALS')
PROVIDER_PREFIXES = ('OPENAI_', 'ANTHROPIC_', 'OPENROUTER_', 'DEEPSEEK_', 'AWS_')


def is_credential(name: str) -> bool:
    upper = name.upper()
    return upper.endswith(CREDENTIAL_SUFFIXES) or upper.startswith(PROVIDER_PREFIXES)


def env_for(cfg: dict) -> dict:
    """The shell's environment without model/provider credentials (the disposable Hermes gets only the keys
    the owner enters through `exec -- hermes model`), plus this attempt's homes."""
    env = {k: v for k, v in os.environ.items() if not is_credential(k)}
    env.update(isolated_env(cfg))
    env.pop('AGENTWARE_COMPOSE_PROJECT', None)  # Setup gets --compose-project; never the shell's choice
    return env


def run(cfg: dict, cmd, **kwargs):
    """Every child process of the runner: always this attempt's disposable environment."""
    return subprocess.run([str(c) for c in cmd], env=env_for(cfg), **kwargs)


def py(*parts) -> list:
    return [sys.executable, '-B', *[str(p) for p in parts]]


def shown(cmd) -> str:
    return ' '.join(f'"{c}"' if (' ' in str(c) or not str(c)) else str(c) for c in cmd)


def commands(cfg: dict) -> dict:
    desk, attempt = cfg['desk'], cfg['attempt']
    http = f'http://127.0.0.1:{cfg["http_port"]}'
    return {
        'setup': py(SETUP / 'bootstrap.py', '--desk', desk, '--compose-project', cfg['compose_project'],
                    '--smtp-port', cfg['smtp_port'], '--http-port', cfg['http_port']),
        'enroll': py(SETUP / 'enroll.py', '--desk', desk, '--qualified-notes', '--mailbox', MAILBOX),
        'owner_key': py(ETHOS / 'owner_controls.py', '--root', desk, '--hermes-home', cfg['hermes_home'],
                        'init-owner-key'),
        'model_worker': ['hermes', 'model'],
        'model_intake': ['hermes', '-p', 'agentware-v15-work-intake', 'model'],
        'run_on': py(ETHOS / 'objectives.py', '--root', desk, 'run', '--owner-input', f'ECH-8 {cfg["case"]}',
                     '--reason', f'Process ECH-8 case {cfg["case"]}.'),
        'watcher': py(ETHOS / 'inbox.py', '--root', desk, '--mailpit', http, '--mailbox', MAILBOX, 'watch'),
        'monitor': py(ETHOS / 'monitor.py', '--root', desk, '--supervise'),
        'submit': py(HERE / 'ech8_run.py', 'submit', '--attempt', attempt),
        'bundle': py(HERE / 'ech8_run.py', 'bundle', '--attempt', attempt),
        'teardown': py(HERE / 'ech8_run.py', 'teardown', '--attempt', attempt),
        'stop': py(ETHOS / 'objectives.py', '--root', desk, 'stop', '--reason', 'ECH-8 attempt finished'),
        'monitor_stop': py(ETHOS / 'monitor.py', '--root', desk, '--stop'),
        'watcher_stop': py(ETHOS / 'inbox.py', '--root', desk, 'stop'),
        'compose_down': ['docker', 'compose', '-p', cfg['compose_project'], '-f', str(COMPOSE), 'down', '-v'],
        'gateway_stop': ['hermes', 'gateway', 'stop'],
        'gateway_stop_intake': ['hermes', '-p', 'agentware-v15-work-intake', 'gateway', 'stop'],
    }


def via_exec(cfg: dict, argv, stdout: str | None = None) -> list:
    """An owner step as `ech8_run.py exec`, so it runs with this attempt's environment in any shell."""
    return py(HERE / 'ech8_run.py', 'exec', '--attempt', cfg['attempt'],
              *(['--stdout', stdout] if stdout else []), '--', *argv)


def copy_records(desk: Path, case: dict, pins: dict, dry: bool) -> list:
    done = []
    for src, po in case['records']:
        for rel, data in pinned_tree(src, pins).items():
            target = desk / 'records' / po / Path(rel).name
            if target.exists():
                if target.read_bytes() != data:
                    raise RunnerError(f'{target} exists with other bytes; use a fresh desk')
                done.append(f'kept {target} (same bytes)')
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, 'xb') as handle:
                handle.write(data)
            done.append(f'copied {rel} -> {target} (sha256 {sha256(data)[:12]})')
    return done


def copy_fixture_evidence(attempt: Path, case_id: str, inputs: list, pins: dict) -> None:
    """A/fixture/: the case's pinned inputs at their fixtures/ paths (public fixtures only, never keys)."""
    names = {rel for rel in pins if rel.startswith('common/') or rel.split('/', 1)[0] in
             {case_id.split('.')[0], *[src.split('/', 1)[0] for src, _ in CASES[case_id]['records']],
              *[(i.get('composed_from') or i['fixture']).split('/', 1)[0] for i in inputs]}}
    for rel in sorted(names):
        target = attempt / 'fixture' / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(pinned_bytes(rel, pins))
    for entry in inputs:
        if 'composed_from' in entry:
            target = attempt / 'fixture' / entry['fixture']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(entry['bytes'])


def git_head(cfg: dict) -> str | None:
    try:
        out = run(cfg, ['git', '-C', str(REPO), 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=30)
        return out.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def sender_policy_record(case_id: str) -> dict | None:
    name = CASES[case_id].get('sender_policy')
    if not name:
        return None  # drop-only cases: enroll writes its default policy; sender security cases keep their own
    return {'name': name, 'path': SENDER_POLICY_PATH, 'sha256': sha256(SENDER_POLICIES[name])}


def write_sender_policy(desk: Path, case_id: str) -> str:
    """Create DESK/owner/sender-policy.json with the case's exact policy bytes, before enroll (which keeps it)."""
    name = CASES[case_id].get('sender_policy')
    if not name:
        return 'none for this case (enroll writes its default)'
    data, target = SENDER_POLICIES[name], desk / SENDER_POLICY_PATH
    if target.exists():
        if target.read_bytes() != data:
            raise RunnerError(f'{target} exists with other bytes; use a fresh desk')
        return f'kept {target} (sha256 {sha256(data)[:12]})'
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'xb') as handle:
        handle.write(data)
    return f'wrote {target} ({name}, sha256 {sha256(data)[:12]})'


def attempt_record(cfg: dict, inputs: list) -> dict:
    case = CASES[cfg['case']]
    return {
        'case_id': cfg['case'].split('.')[0],
        'run': cfg['case'],
        'expected_class': case['expected'],
        'expected_class_source': 'the ECH-8 scout classification (native / assisted / scripted), not case.json '
                                 'evidence_class',
        'label': None,
        'exposure': None,
        'label_note': 'label (actual evidence class: native, assisted, scripted, ...) and exposure are filled in '
                      'after the run by the operator from what was actually exercised; the runner never sets them',
        'key': case['key'],
        'evaluation': 'ech5_eval.py with the private key' if case['key'] else 'no key',
        **({'case_note': case['note']} if case.get('note') else {}),
        'source_revision': git_head(cfg),
        'evaluator_revision': sha256((ECH5 / 'ech5_eval.py').read_bytes()),
        'inputs': [{k: v for k, v in i.items() if k not in ('bytes', 'files')} for i in inputs],
        'mailpit': {'compose_project': cfg['compose_project'], **mail_json(cfg)},
        'sender_policy': sender_policy_record(cfg['case']),
        **({'expected_evidence': [SENDER_EVIDENCE]} if case.get('sender_policy') else {}),
        'prepared_at': now(),
    }


def load(attempt: Path) -> dict:
    try:
        return json.loads((attempt / 'runner-manifest.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise RunnerError(f'{attempt} has no runner-manifest.json; run prepare first') from None


def prepare(cfg: dict, dry: bool) -> int:
    attempt = Path(cfg['attempt'])
    previous = {}
    old = load(attempt) if (attempt / 'runner-manifest.json').is_file() else None
    if not cfg.get('compose_project'):
        cfg = dict(cfg, compose_project=old['config']['compose_project'] if old else new_project_name(cfg['case']))
    if not PROJECT_NAME.fullmatch(cfg['compose_project']):
        raise RunnerError(f'Compose project {cfg["compose_project"]!r} must be a fresh ech8-... name '
                          '(lower-case letters, digits, - or _)')
    if old:
        if old['config'] != cfg:
            raise RunnerError('this attempt folder was prepared with another configuration; use a fresh one')
        previous = old.get('created', {})
    created = dict(previous)
    print('ECH-8 prepare ' + cfg['case'] + (' (DRY RUN: no service is started and Hermes is not touched)' if dry else ''))
    print('\n[1] Identities (all disposable; each checked against the live desk):')
    for line in check_identities(cfg, created):
        print('      ' + line)
    if dry:
        print(f'      (Compose project {cfg["compose_project"]}: the real prepare first reads back, read-only, that '
              'docker compose ls and docker ps list no such project)')
    elif 'compose_project' not in created:
        for name in ('smtp_port', 'http_port'):
            if not port_free(cfg[name]):
                raise RunnerError(f'{name} {cfg[name]} is in use on 127.0.0.1; choose a free port')
        found = existing_project(cfg['compose_project'], cfg)
        if found:
            raise RunnerError(f'Compose project {cfg["compose_project"]} already exists ({"; ".join(found)}); '
                              'a pre-existing project is never reused. Nothing was started.')
        print(f'      Compose project {cfg["compose_project"]}: none exists (docker compose ls, docker ps label)')
        created['compose_project'] = cfg['compose_project']  # recorded before Setup, so teardown can remove it
    case = CASES[cfg['case']]
    if case['key'] is None:
        print(f'\n    {case["note"]}. attempt.json records evaluation "no key".')
    pins = manifest_pins()
    inputs = case_inputs(cfg['case'], pins)
    for label, key in (('attempt folder', 'attempt'), ('HERMES_HOME', 'hermes_home'), ('ETHOS_OWNER_HOME', 'owner_home'),
                       ('desk', 'desk')):
        path = Path(cfg[key])
        if empty_or_missing(path):
            created.setdefault(label, str(path))
        path.mkdir(parents=True, exist_ok=True)
    write_json(attempt / 'runner-manifest.json', {'config': cfg, 'created': created,
                                                  'sender_policy': sender_policy_record(cfg['case'])})
    print('\n[2] Fixtures (checked against fixtures/MANIFEST.sha256) and attempt folder:')
    for entry in inputs:
        what = entry.get('composed_from') or entry['fixture']
        digest = entry.get('sha256') or f'{len(entry["files"])} files'
        print(f'      input {entry["index"]}: {entry["method"]:9} {what}  {digest}')
    copy_fixture_evidence(attempt, cfg['case'], inputs, pins)
    if not (attempt / 'attempt.json').exists():
        write_json(attempt / 'attempt.json', attempt_record(cfg, inputs))
    log_step(attempt, 'prepare', case=cfg['case'], dry_run=dry)
    desk = Path(cfg['desk'])
    cmd = commands(cfg)
    print('\n[3] Desk folders and its own mail.json:')
    sys.path.insert(0, str(SETUP))
    try:
        import bootstrap
    finally:
        sys.path.remove(str(SETUP))
    made = bootstrap.prepare_desk(desk, dry_run=False)
    print(f'      {desk}: created {len(made)} item(s) (bootstrap.prepare_desk)')
    target = desk / 'mail.json'
    if not target.exists():
        write_json(target, mail_json(cfg))
    print(f'      {target}: {json.dumps(check_mail_json(desk, cfg))}  (differs from the live Mailpit)')
    print('\n    Owner sender policy (before enroll; mailbox and owner organisation are separate inputs):')
    print('      ' + write_sender_policy(desk, cfg['case']))
    print('\n[4] Case records:')
    for line in copy_records(desk, case, pins, dry):
        print('      ' + line)
    print('\n[5] Owner key in the disposable ETHOS_OWNER_HOME:')
    key = Path(cfg['owner_home']) / f'{desk.name}.key'
    if key.exists():
        print(f'      kept {key}')
    else:
        done = run(cfg, cmd['owner_key'], capture_output=True, text=True, timeout=60)
        if done.returncode:
            raise RunnerError('init-owner-key failed: ' + done.stderr.strip()[-300:])
        print(f'      created {key}')
    print('\n[6] Its own Mailpit (Compose project ' + cfg['compose_project'] + ') and the Setup checks:')
    if dry:
        print('      would run: ' + shown(cmd['setup']))
    else:
        try:
            done = run(cfg, cmd['setup'], capture_output=True, text=True, timeout=900)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RunnerError(f'Setup did not finish ({exc}); its project stays recorded for teardown') from None
        print('      ' + '\n      '.join(done.stdout.strip().splitlines()[:9]))
        if done.returncode or 'WARNING' in done.stdout:
            raise RunnerError('Setup failed or mail.json disagrees: ' + (done.stderr or done.stdout).strip()[-400:])
        check_mail_json(desk, cfg)
    print('\n[7] Enroll the four roles in the disposable HERMES_HOME (starts its own Hermes gateway):')
    if dry:
        print('      would run: ' + shown(cmd['enroll']))
    else:
        try:
            done = run(cfg, cmd['enroll'], timeout=1800)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RunnerError(f'enroll.py did not finish ({exc}); enroll.py --resume finishes a partial run') from None
        if done.returncode:
            raise RunnerError('enroll.py failed; read its output above (enroll.py --resume finishes a partial run)')
        created['hermes_gateway'] = cfg['hermes_home']
        write_json(attempt / 'runner-manifest.json', {'config': cfg, 'created': created,
                                                  'sender_policy': sender_policy_record(cfg['case'])})
    log_step(attempt, 'prepare_done', case=cfg['case'], dry_run=dry)
    print_sequence(cfg)
    print('\nDRY RUN complete: local files only; no Mailpit, gateway, enrollment, model or SMTP.' if dry else
          '\nPREPARED. Continue with the owner steps above.')
    return 0


def print_sequence(cfg: dict) -> None:
    cmd, case, attempt = commands(cfg), CASES[cfg['case']], Path(cfg['attempt'])
    print('\nThen, owner steps in order. Each runs through `exec`, which gives it this attempt\'s HERMES_HOME, '
          'ETHOS_OWNER_HOME and HERMES_GATEWAY_LOCK_DIR in any shell (PowerShell shown; in cmd.exe drop the "& "):')
    rows = [('owner: model key for the working profile', via_exec(cfg, cmd['model_worker'])),
            ('owner: model key for the Intake profile', via_exec(cfg, cmd['model_intake'])),
            ('owner: Run on (fresh desk is held)', via_exec(cfg, cmd['run_on'])),
            ('terminal A: watcher, output kept in the attempt folder', via_exec(cfg, cmd['watcher'], 'inbox.jsonl')),
            ('terminal B: monitor, output kept in the attempt folder', via_exec(cfg, cmd['monitor'], 'monitor.jsonl'))]
    for entry in case['inputs']:
        what = entry.get('compose_slip') or entry['fixture']
        rows.append((f'submit input ({entry["method"]} {what})', cmd['submit']))
    rows += [('no operator action until the report and reply exist or the cutoff passes', None),
             ('STOP the desk', via_exec(cfg, cmd['stop'])),
             ('stop the watcher', via_exec(cfg, cmd['watcher_stop'])),
             ('stop the monitor', via_exec(cfg, cmd['monitor_stop'])),
             ('collect the bundle (A\\bundle)', cmd['bundle']),
             ('stop the disposable Hermes gateway (working profile)', via_exec(cfg, cmd['gateway_stop'])),
             ('stop the disposable Hermes gateway (Intake profile)', via_exec(cfg, cmd['gateway_stop_intake'])),
             ('tear down only what prepare created (needs a clean bundle)', cmd['teardown'])]
    for number, (text, command) in enumerate(rows, 8):
        print(f'[{number}] {text}' + (f':\n      & {shown(command)}' if command else ''))
    if case.get('note'):
        print(f'\nCase note: {case["note"]}')
    key = case['key']
    print('\nEvaluation (a separate evaluator, not the runner author): ' +
          (f'python -I {ECH5 / "ech5_eval.py"} --bundle "{attempt / "bundle"}" --key <ech5-keys>/keys/{key}' if key
           else 'none: this case has no answer key ("no key").'))


CAPTURE_FILES = ('inbox.jsonl', 'monitor.jsonl')


def exec_step(attempt: Path, argv: list, stdout: str | None = None) -> int:
    """One owner step with this attempt's disposable environment, after the identity checks."""
    state = load(attempt)
    cfg, created = state['config'], state.get('created', {})
    check_project(cfg, created)
    check_identities(cfg, created)
    argv = argv[1:] if argv[:1] == ['--'] else argv
    if not argv:
        raise RunnerError('exec needs a command after --')
    if stdout is not None and stdout not in CAPTURE_FILES:
        raise RunnerError(f'--stdout takes only {" or ".join(CAPTURE_FILES)} (kept in the attempt folder)')
    handle = open(attempt / stdout, 'ab') if stdout else None
    try:
        return run(cfg, argv, stdout=handle).returncode
    finally:
        if handle:
            handle.close()


class SmtpNotSent(RunnerError):
    """No connection was made: nothing was sent, so sending may be retried."""


class SmtpUncertain(RunnerError):
    """Failed after connecting: the message may have been delivered, so it is never resent."""


def smtp_deliver(host: str, port: int, sender: str, recipients: list, data: bytes) -> dict:
    """Send DATA once to HOST:PORT; returns the refused recipients. Shared with tools/feed.py."""
    where = f'{host}:{port}'
    try:
        client = smtplib.SMTP(host, port, timeout=30, local_hostname='localhost')
    except (OSError, smtplib.SMTPException) as exc:
        raise SmtpNotSent(f'could not connect to {where} ({exc}); nothing was sent') from None
    try:
        with client:
            return client.sendmail(sender, recipients, data)
    except (OSError, smtplib.SMTPException) as exc:
        raise SmtpUncertain(f'{type(exc).__name__}: {exc}') from None


def drop_ready(drop: Path, name: str, files: dict) -> Path:
    """Write {relative path: bytes} as DROP/NAME atomically: built in a .staging folder, then renamed, so the
    watcher (which globs *.ready) never sees a half-copied drop. Refuses an existing NAME. Shared with feed.py."""
    target = drop / name
    if not name.endswith('.ready') or Path(name).name != name:
        raise RunnerError(f'a desk drop name must be a plain NAME.ready, not {name!r}')
    if target.exists():
        raise RunnerError(f'{target} already exists; nothing is dropped twice')
    staging = drop / (name[:-len('.ready')] + '.staging')
    for rel, data in files.items():
        path = staging / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    staging.rename(target)
    return target


def submit(attempt: Path, dry: bool) -> int:
    state = load(attempt)
    cfg = state['config']
    check_identities(cfg, state.get('created', {}))
    desk = Path(cfg['desk'])
    done = [row.get('input') for row in read_steps(attempt) if row.get('step') == 'submit']
    pins = manifest_pins()
    pending = [i for i in case_inputs(cfg['case'], pins) if i['index'] not in done]
    if not pending:
        raise RunnerError('every input of this case was already submitted; nothing is sent twice')
    entry = pending[0]
    if entry['method'] == 'smtp':
        mail = check_mail_json(desk, cfg)
        sender, recipients = mail_endpoints(entry['bytes'])
        watch = {}
        try:
            watch = json.loads((desk / '.inbox-watch.json').read_text(encoding='utf-8-sig'))
        except (OSError, ValueError):
            pass
        if not dry and str(watch.get('mailbox', '')).casefold() != MAILBOX:
            raise RunnerError(f'start the watcher for {MAILBOX} first (step "terminal A"); it records the mailbox')
        where = f'{mail["smtp_host"]}:{mail["smtp_port"]}'
        print(f'{"would send" if dry else "sending"} input {entry["index"]} by SMTP to {where}: '
              f'{entry["fixture"]} sha256 {entry["sha256"]}, from {sender} to {", ".join(recipients)}')
        if not dry:
            row = dict(input=entry['index'], method='smtp', fixture=entry['fixture'], sha256=entry['sha256'],
                       endpoint=where)
            try:
                refused = smtp_deliver(mail['smtp_host'], mail['smtp_port'], sender, recipients, entry['bytes'])
            except SmtpNotSent as exc:
                raise RunnerError(f'{exc}, submit may be retried') from None
            except SmtpUncertain as exc:
                # it may have been delivered: the input counts as done and is never resent
                log_step(attempt, 'submit', outcome='uncertain', error=str(exc), **row)
                print(f'SMTP failed after connecting ({str(exc).split(":")[0]}); recorded as uncertain, never resent')
                return 1
            log_step(attempt, 'submit', outcome='accepted' if not refused else 'refused', **row)
    else:
        target = desk / 'desk-drop' / entry['name']
        if target.exists():
            raise RunnerError(f'{target} already exists; nothing is dropped twice')
        print(f'{"would drop" if dry else "dropping"} input {entry["index"]}: {entry["fixture"]} -> {target}')
        if not dry:
            drop_ready(desk / 'desk-drop', entry['name'],
                       {Path(rel).relative_to(entry['fixture']).as_posix(): data for rel, data in entry['files'].items()})
            log_step(attempt, 'submit', input=entry['index'], method='desk-drop', fixture=entry['fixture'],
                     files={k: sha256(v) for k, v in entry['files'].items()}, outcome='dropped')
    left = len(pending) - (0 if dry else 1)
    print(f'{left} input(s) left for this case.')
    return 0


def read_steps(attempt: Path) -> list:
    try:
        lines = (attempt / 'steps.jsonl').read_text(encoding='utf-8').splitlines()
    except OSError:
        return []
    return [json.loads(line) for line in lines if line.strip()]


# --- bundle ----------------------------------------------------------------------------------------------

def http_get(base: str, path: str, timeout: float = 30) -> bytes:
    with urllib.request.urlopen(base.rstrip('/') + path, timeout=timeout) as response:
        return response.read()


def export_mailpit(base: str, folder: Path) -> int:
    """Every message Mailpit holds, raw bytes, oldest first, as 001.eml, 002.eml, ..."""
    rows, start = [], 0
    while True:
        page = json.loads(http_get(base, '/api/v1/messages?' + urllib.parse.urlencode({'start': start, 'limit': 50})))
        messages = page.get('messages') or []
        rows += messages
        start += len(messages)
        if not messages or start >= int(page.get('messages_count') or page.get('total') or 0):
            break
    rows.sort(key=lambda row: (str(row.get('Created', '')), str(row['ID'])))
    folder.mkdir(parents=True)
    for number, row in enumerate(rows, 1):
        raw = http_get(base, '/api/v1/message/' + urllib.parse.quote(str(row['ID']), safe='') + '/raw')
        (folder / f'{number:03d}.eml').write_bytes(raw)
    return len(rows)


def jsonable(value):
    if isinstance(value, bytes):
        return {'bytes_sha256': sha256(value), 'length': len(value)}
    return value


def turns_readback(desk: Path, hermes_home: Path) -> list:
    """Native turn readback: each bound role's admissions and messages from its Hermes store (read-only)."""
    rows = []
    try:
        roles = json.loads((desk / 'role-bindings.json').read_bytes()).get('roles') or {}
    except (OSError, ValueError):
        return [{'kind': 'unavailable', 'reason': 'no role-bindings.json'}]
    for role, binding in sorted(roles.items()):
        sid, profile = binding.get('session_id'), binding.get('profile')
        db = (hermes_home / 'profiles' / profile / 'state.db' if profile and profile not in ('default', 'local')
              else hermes_home / 'state.db')
        try:
            con = sqlite3.connect(db.absolute().as_uri() + '?mode=ro', uri=True, timeout=2)
            con.row_factory = sqlite3.Row
            try:
                for kind, sql in (('admission', 'select * from session_admissions where target_session_id=?'),
                                  ('message', 'select * from messages where session_id=?')):
                    for found in con.execute(sql, (sid,)).fetchall():
                        rows.append({'kind': kind, 'role': role, 'session_id': sid, 'store': str(db),
                                     'row': {k: jsonable(found[k]) for k in found.keys()}})
            finally:
                con.close()
        except sqlite3.Error as exc:
            rows.append({'kind': 'unavailable', 'role': role, 'session_id': sid, 'reason': str(exc)})
    return rows


def last_bundle_outcome(attempt: Path) -> str | None:
    rows = [row for row in read_steps(attempt) if row.get('step') == 'bundle']
    return rows[-1].get('outcome') if rows else None


def bundle(attempt: Path) -> int:
    """Build A/bundle.tmp, then rename it to A/bundle (what ech5_eval.py --bundle reads). A clean bundle is
    written once; an incomplete one is shelved as bundle.incomplete-N and may be retried."""
    state = load(attempt)
    cfg, created = state['config'], state.get('created', {})
    check_project(cfg, created)
    check_identities(cfg, created)
    desk, owner_home, hermes_home = Path(cfg['desk']), Path(cfg['owner_home']), Path(cfg['hermes_home'])
    final, tmp = attempt / 'bundle', attempt / 'bundle.tmp'
    if final.exists():
        if last_bundle_outcome(attempt) == 'clean':
            raise RunnerError(f'{final} is a clean bundle; bundles are written once')
        number = 1
        while (attempt / f'bundle.incomplete-{number}').exists():
            number += 1
        final.rename(attempt / f'bundle.incomplete-{number}')
    if tmp.exists():
        shutil.rmtree(tmp)  # a crashed earlier run's leftovers: never a valid bundle
    check_mail_json(desk, cfg)
    tmp.mkdir()
    report = {}
    shutil.copytree(desk, tmp / 'desk', ignore=shutil.ignore_patterns('*.sqlite-journal', '*.sqlite-wal'))
    report['desk'] = 'copied'
    try:
        report['mail'] = export_mailpit(f'http://127.0.0.1:{cfg["http_port"]}', tmp / 'mail')
    except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
        shutil.rmtree(tmp / 'mail', ignore_errors=True)
        (tmp / 'mail').mkdir()
        (tmp / 'mail' / 'UNAVAILABLE').write_text(f'Mailpit export failed: {exc}\n', encoding='utf-8')
        report['mail'] = f'UNAVAILABLE: {exc}'
    ledger = owner_home / desk.name / 'controls.json'
    if ledger.is_file():
        shutil.copyfile(ledger, tmp / 'owner-ledger.json')
        report['owner-ledger.json'] = 'copied'
    else:
        report['owner-ledger.json'] = 'absent (no owner control was applied)'
    turns = turns_readback(desk, hermes_home)
    with open(tmp / 'turns.jsonl', 'w', encoding='utf-8', newline='\n') as handle:
        for row in turns:
            handle.write(json.dumps(row, default=str) + '\n')
    report['turns.jsonl'] = f'{len(turns)} rows'
    if (desk / 'current-objectives.json').is_file():
        shutil.copyfile(desk / 'current-objectives.json', tmp / 'objectives-final.json')
    try:
        done = run(cfg, py(REPO / 'tools' / 'run_report.py', '--root', desk, '--out', tmp / 'run-report.csv'),
                   capture_output=True, text=True, timeout=300)
        ok, why = done.returncode == 0 and (tmp / 'run-report.csv').is_file(), (done.stderr or done.stdout).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        ok, why = False, str(exc)
    report['run-report.csv'] = 'written' if ok else f'FAILED: {why[-200:]}'
    for name in ('inbox.jsonl', 'monitor.jsonl'):
        report[name] = 'present' if (attempt / name).is_file() else 'absent (capture the watcher/monitor output)'
    outcome = 'incomplete' if any(str(v).startswith(('FAILED', 'UNAVAILABLE')) for v in report.values()) else 'clean'
    record = json.loads((attempt / 'attempt.json').read_text(encoding='utf-8'))
    record['bundled_at'], record['bundle'], record['bundle_outcome'] = now(), report, outcome
    write_json(attempt / 'attempt.json', record)
    try:
        for name in ('attempt.json', 'steps.jsonl', 'inbox.jsonl', 'monitor.jsonl'):
            if (attempt / name).is_file():
                shutil.copyfile(attempt / name, tmp / name)
        shutil.copytree(attempt / 'fixture', tmp / 'fixture')
        tmp.rename(final)
    except OSError as exc:
        raise RunnerError(f'the bundle was not finished ({exc}); nothing is logged as bundled. Run bundle again') from None
    # logged only once A/bundle exists: teardown's `down -v` trusts this row
    log_step(attempt, 'bundle', outcome=outcome, **{k.replace('.', '_'): v for k, v in report.items()})
    print(json.dumps({'bundle': str(final), 'outcome': outcome, **report}, indent=2))
    return 0 if outcome == 'clean' else 1


# --- teardown --------------------------------------------------------------------------------------------

def teardown(attempt: Path, dry: bool, force: bool = False) -> int:
    state = load(attempt)
    cfg, created = state['config'], state.get('created', {})
    check_project(cfg, created)
    check_identities(cfg, created)
    cmd = commands(cfg)
    steps = [('stop the watcher (this desk only)', cmd['watcher_stop']),
             ('stop the monitor (this desk only)', cmd['monitor_stop'])]
    if 'compose_project' in created:
        if not force and (last_bundle_outcome(attempt) != 'clean' or not (attempt / 'bundle').is_dir()):
            raise RunnerError('refused: no clean bundle yet, and `down -v` deletes the Mailpit mailbox it needs. '
                              'Run bundle first, or pass --force to discard it')
        steps.append((f'remove its own Mailpit (project {cfg["compose_project"]}, created by prepare)',
                      cmd['compose_down']))
    code = 0
    for text, command in steps:
        print(f'{"would run" if dry else "run"}: {text}\n      {shown(command)}')
        if not dry:
            try:
                done = run(cfg, command, capture_output=True, text=True, timeout=300)
                returncode, error = done.returncode, (done.stderr or '').strip()[-200:]
            except (OSError, subprocess.TimeoutExpired) as exc:
                returncode, error = -1, str(exc)
            log_step(attempt, 'teardown', action=text, returncode=returncode)
            if returncode and command is cmd['compose_down']:
                print(f'      FAILED ({returncode}): {error}')
                code = 1
    if 'hermes_gateway' in created:
        print('owner: stop the disposable Hermes gateways (the live gateway is not touched):')
        for name in ('gateway_stop', 'gateway_stop_intake'):
            print(f'      & {shown(via_exec(cfg, cmd[name]))}')
    folders = [v for k, v in created.items() if k in ('desk', 'HERMES_HOME', 'ETHOS_OWNER_HOME')]
    if folders:
        print('kept (evidence; delete by hand once the bundle is evaluated): ' + ', '.join(folders))
    return code


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('--case', required=True, choices=sorted(CASES))
    for name in ('--desk', '--hermes-home', '--owner-home', '--attempt'):
        prep.add_argument(name, required=True, type=Path)
    prep.add_argument('--smtp-port', required=True, type=int)
    prep.add_argument('--http-port', required=True, type=int)
    prep.add_argument('--compose-project', default=None,
                      help='default: a fresh ech8-<case>-<random> name per attempt (kept in the manifest on reruns)')
    prep.add_argument('--dry-run', action='store_true')
    for name in ('submit', 'bundle', 'teardown', 'exec'):
        command = sub.add_parser(name)
        command.add_argument('--attempt', required=True, type=Path)
        if name in ('submit', 'teardown'):
            command.add_argument('--dry-run', action='store_true')
    sub.choices['teardown'].add_argument('--force', action='store_true',
                                         help='remove the Mailpit project even without a clean bundle')
    sub.choices['exec'].add_argument('--stdout', default=None, help='append the output to this file in the attempt')
    sub.choices['exec'].add_argument('argv', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    try:
        if args.command == 'prepare':
            cfg = {'case': args.case, 'desk': os.path.abspath(args.desk), 'hermes_home': os.path.abspath(args.hermes_home),
                   'owner_home': os.path.abspath(args.owner_home), 'attempt': os.path.abspath(args.attempt),
                   'smtp_port': args.smtp_port, 'http_port': args.http_port,
                   'compose_project': args.compose_project}
            return prepare(cfg, args.dry_run)
        attempt = Path(os.path.abspath(args.attempt))
        if args.command == 'submit':
            return submit(attempt, args.dry_run)
        if args.command == 'bundle':
            return bundle(attempt)
        if args.command == 'exec':
            return exec_step(attempt, args.argv, args.stdout)
        return teardown(attempt, args.dry_run, args.force)
    except RunnerError as exc:
        print(f'ECH-8 runner: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
