"""One receiving order in two steps: prepare (admit, register, reconcile, write the report) and finish
(verify, reply once for email, close). Model-free, stdlib only, JSON on stdout.

  python -B operator/receiving/order_step.py prepare --order 000012 [--rebuild] [--po PO --shipment SH]
  python -B operator/receiving/order_step.py finish  --order 000012

From the desk root (the Worker's working folder) nothing else is needed: --root defaults to the desk this
copy is installed in (DESK/operator/receiving/), else the current folder; --objectives to the checkout's
objectives.py named in DESK/operator/runtime.json (written by setup), else the one beside this checkout;
--session to the Worker row of DESK/role-bindings.json. --po/--shipment only when the order names them in
prose; they must agree with it.

It reuses the desk's own scripts (desk.py, ledger.py, reconcile.py, reply.py beside it) and the
Current Objectives command (objectives.py, from the checkout). Everything comes from the order's own
labelled fields, its folder and the desk records; nothing is matched with a test-specific pattern.

prepare:
  - refuses an incomplete order; a "Work requested: No" order is class no-work and nothing is done;
  - admits the task through objectives.py (task --id task-N --order work-orders/N/order.md --state open);
    a refused or held admission is class held and NOTHING else happens (no register, report or reply);
    a rerun while the order's task is already current admits nothing new;
  - derives the purchase order, shipment, route, slip and report path (output/receiving-report-PO.md),
    registers the slip in the ledger, reconciles from the ledger and writes the report;
  - writes the report's fixed wording itself (heading, flagged-item bullets, "What could not be
    determined") when one slip covers the purchase order, there are no data notes and every flagged item
    is a plain short receipt, over-shipment or missing line (`prose` written); otherwise the bare
    reconciler section, and the Worker writes the prose (`prose` needed);
  - prints the order's text and the sender record in its JSON, so the Worker need not open them;
  - never overwrites a report that differs from the reconciler's section: one that still verifies is
    kept as it is (the Worker's prose survives a rerun); one that does not is refused (report-exists)
    unless --rebuild is given, and even then a report the ledger records for a current order is never
    rebuilt. A rebuild first keeps the old report under output/report-backups/.
    The report is per purchase order: when the ledger records it for another shipment's current order
    and it does not name this order's slip yet, a new shipment of the same purchase order replaces it
    without --rebuild (report_state new-shipment, the old one backed up the same way);
  - an email whose sender record holds no single From or Message-ID is registered and worked (the ledger
    records its reply as not-possible); prepare notes it for the Director.
finish:
  - refuses unless this order's task is the current task;
  - verifies the report (and records it in the ledger, as reconcile.py --verify-report does);
  - email: sends the reply once, only to sender-records/N.json `from`, and only when no reply was ever
    attempted for the order; any earlier attempt (pending, accepted, sent, not-sent...) is reported and
    never sent again; an unproven delivery is checked, and stops with exit 3 instead of closing;
    under an owner STOP (objectives run.owner_hold not false, read just before the send) nothing is
    sent and the task stays open (class stopped);
  - email with reply not-possible, email whose order says no reply (reply not-requested: the order's
    WHERE THE RESULT GOES does not say "Email: a reply to ..."), and desk drop: sends nothing and closes,
    also under STOP (ECH-7 lets the admitted task close on its own order);
  - closes the task with the evidence and names the next waiting order, if any.

Exit codes: 0 done, 2 refused or stop (reason in the JSON), 3 needs judgment (listed in the JSON).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import desk  # noqa: E402
import ledger  # noqa: E402
import reconcile  # noqa: E402
import reply  # noqa: E402
from desk import DeskError, norm_id, order_field  # noqa: E402

DONE, REFUSED, JUDGMENT = 0, 2, 3
PO_LABELS = ('Purchase order', 'Purchase order number', 'Purchase order ID', 'PO', 'PO number', 'PO ID')
SHIPMENT_LABELS = ('Shipment', 'Shipment ID', 'Shipment number', 'ASN')
SLIP_LABELS = ('Packing slip', 'Slip')
ROUTE_LABELS = ('Source', 'Route', 'Arrived by', 'Channel')
SLIP_SUFFIXES = ('.csv', '.md', '.txt')
# The PO names the report file and the records folder: it must fit objectives.py's evidence path rule, and
# reconcile.py's Sources lines (one path without spaces), or the report could never verify.
SAFE_NAME = re.compile(r'(?!\.{1,2}$)[A-Za-z0-9_.-]*[A-Za-z0-9_-]')
DEFAULT_OBJECTIVES = Path(__file__).resolve().parents[2] / 'ethos' / 'objectives.py'
RUNTIME_POINTER = Path('operator') / 'runtime.json'  # {"ethos_runtime": CHECKOUT/runtime/ethos}, written by setup
REPLY_STATES_DONE = ('sent',)


class Stop(Exception):
    """Ends a step with an exit code and a JSON object (never a silent skip)."""

    def __init__(self, code: int, cls: str, reason: str, **extra):
        super().__init__(reason)
        self.code, self.result = code, dict({'class': cls, 'reason': reason}, **extra)


# --- Shared reading -----------------------------------------------------------------------------------

def order_path(number: str) -> str:
    return f'work-orders/{number}/order.md'


def work_requested(text: str) -> str | None:
    """'yes' / 'no' from the order's own `Work requested:` line (bold, case and full stops tolerated)."""
    for line in text.splitlines()[:12]:
        match = re.fullmatch(r'\s*work requested\s*:\s*(yes|no)\s*\.*\s*', line.replace('*', ''), re.IGNORECASE)
        if match:
            return match[1].lower()
    return None


def worker_session(root: Path, given: str | None) -> str:
    """The enrolled Worker session: --session, which must be the desk's worker row, or that row itself."""
    try:
        roles = json.loads((root / 'role-bindings.json').read_text(encoding='utf-8-sig')).get('roles') or {}
    except (OSError, ValueError, AttributeError):
        roles = {}
    enrolled = (roles.get('worker') or {}).get('session_id') if isinstance(roles.get('worker'), dict) else None
    if given and enrolled and given != enrolled:
        raise Stop(REFUSED, 'session', 'the given --session is not the enrolled Worker session in role-bindings.json')
    if not (given or enrolled):
        raise Stop(REFUSED, 'session', 'no Worker session: pass --session (from your role notes) or enrol the '
                                       'Worker in role-bindings.json')
    return given or enrolled


class Objectives:
    """objectives.py through its own command line, as the Worker runs it."""

    def __init__(self, root: Path, script):
        self.root = root
        self.script = Path(script) if script else default_objectives(root)
        if not self.script.is_file():
            raise Stop(REFUSED, 'setup', f'objectives.py not found at {self.script}; pass --objectives '
                                         'CHECKOUT/runtime/ethos/objectives.py')

    def run(self, *args) -> tuple[bool, dict | str]:
        done = subprocess.run([sys.executable, '-B', str(self.script), '--root', str(self.root), *args],
                              capture_output=True, text=True)
        if done.returncode != 0:
            return False, (done.stderr or done.stdout).strip()
        try:
            return True, json.loads(done.stdout)
        except ValueError:
            return False, f'objectives.py printed no JSON: {done.stdout.strip()[:300]}'

    def status(self) -> dict:
        ok, data = self.run('status')
        if not ok:
            raise Stop(REFUSED, 'objectives', f'objectives.py status failed: {data}')
        return data


def default_objectives(root: Path) -> Path:
    """objectives.py from the checkout setup recorded in DESK/operator/runtime.json, else beside this checkout."""
    try:
        runtime = json.loads((root / RUNTIME_POINTER).read_text(encoding='utf-8-sig')).get('ethos_runtime')
        if isinstance(runtime, str) and runtime and (Path(runtime) / 'objectives.py').is_file():
            return Path(runtime) / 'objectives.py'
    except (OSError, ValueError, AttributeError):
        pass
    return DEFAULT_OBJECTIVES


def default_root() -> Path:
    """The desk this copy is installed in (DESK/operator/receiving/order_step.py), else the current folder."""
    installed = Path(__file__).resolve().parents[2]
    return installed if (installed / 'current-objectives.json').is_file() else Path.cwd()


def current_task_for(status: dict, number: str) -> dict | None:
    task = status.get('current_task')
    return task if isinstance(task, dict) and task.get('order') == order_path(number) else None


def report_name(po: str) -> str:
    """The report path the skill docs use: output/receiving-report-PO.md."""
    if not SAFE_NAME.fullmatch(po):
        raise Stop(JUDGMENT, 'needs-judgment', f'purchase order {po!r} cannot name a report file (letters, digits, '
                                               'dot, dash and underscore only; reconcile.py Sources lines take no '
                                               'spaces)',
                   needs_judgment=[f'purchase order {po!r} cannot be used in a file name; use the manual procedure'])
    return f'output/receiving-report-{po}.md'


# --- prepare ------------------------------------------------------------------------------------------

def _agreed(label: str, sources: dict, judgment: list) -> str | None:
    """One value from several sources (order field, slip column, argument); a disagreement is judgment."""
    given = {name: value for name, value in sources.items() if value}
    values = {norm_id(value) for value in given.values()}
    if len(values) > 1:
        judgment.append(f'{label} differs between sources: ' + ', '.join(f'{k} {v!r}' for k, v in given.items()))
        return None
    if not values:
        judgment.append(f'no {label} in the order\'s labelled fields or the slip; read the order and pass '
                        f'--{label.split()[0].lower()} only if the order names it')
        return None
    return values.pop()


def _field(text: str, labels, judgment: list) -> str | None:
    found = {}
    for label in labels:
        try:
            value = order_field(text, label)
        except DeskError as error:
            judgment.append(str(error))
            continue
        if value:
            found[label] = value
    if len({norm_id(v) for v in found.values()}) > 1:
        judgment.append('the order gives more than one value: ' + ', '.join(f'{k}: {v}' for k, v in found.items()))
        return None
    return next(iter(found.values()), None)


def _slip(root: Path, number: str, text: str, judgment: list) -> str | None:
    folder = desk.order_folder(root, number)
    named = _field(text, SLIP_LABELS, judgment)
    if named:
        candidate = Path(named.replace('\\', '/')).name
        path = folder / candidate
        if path.is_file():
            return path.relative_to(root).as_posix()
        judgment.append(f'the order names packing slip {named!r}, which is not in work-orders/{number}/')
        return None
    slips = sorted(p for p in folder.iterdir() if p.is_file() and 'slip' in p.name.lower()
                   and p.suffix.lower() in SLIP_SUFFIXES)
    if len(slips) == 1:
        return slips[0].relative_to(root).as_posix()
    judgment.append(f'{"no" if not slips else len(slips)} packing slip files in work-orders/{number}/'
                    + (f' ({", ".join(p.name for p in slips)}); the order must say which one' if slips else ''))
    return None


def _column_value(table: dict, role: str) -> str | None:
    values = {norm_id(row[role]) for row in table['rows'] if row.get(role)}
    return values.pop() if len(values) == 1 else None


def derive(root: Path, number: str, text: str, po_arg=None, shipment_arg=None) -> tuple[dict, list]:
    """PO, shipment, route, slip and report path from the order's own fields and folder. (info, judgment)"""
    judgment, info = [], {}
    info['slip'] = slip = _slip(root, number, text, judgment)
    table = None
    if slip:
        try:
            table = desk.read_table(desk.inside(root, slip), 'slip')
        except DeskError as error:
            judgment.append(f'packing slip unreadable: {error}')
    po = _agreed('purchase order', {'order': _field(text, PO_LABELS, judgment),
                                    'slip': table and _column_value(table, 'po'), 'argument': po_arg}, judgment)
    shipment = _agreed('shipment', {'order': _field(text, SHIPMENT_LABELS, judgment),
                                    'slip': table and _column_value(table, 'shipment'),
                                    'argument': shipment_arg}, judgment)
    info.update(po=po, shipment=shipment)
    record = root / 'sender-records' / f'{number}.json'
    info['route'] = 'email' if record.is_file() else 'desk-drop'
    stated = (_field(text, ROUTE_LABELS, judgment) or '').lower()
    if info['route'] == 'email' and re.search(r'desk[ -]?drop', stated):
        judgment.append(f'the order says it came by {stated!r}, but a sender record exists for {number}')
    from_line = order_field_safe(text, 'From')
    if (from_line and from_line.casefold() in ('desk drop', 'desk-drop', 'desk drop (no email address)')
            and stated in ('', 'desk drop', 'desk-drop')):
        # A non-email placeholder is harmless only when the item's own source line agrees.
        item_sources = re.findall(r'^[ \t]*(?:[-*][ \t]+)?Item[ \t]+(\d+);[ \t]*source[ \t]+([^;\r\n]+);',
                                  text, re.IGNORECASE | re.MULTILINE)
        if item_sources and all(n == number and kind.strip().casefold() in ('desk-drop', 'desk drop')
                                for n, kind in item_sources):
            from_line = None
    if info['route'] == 'desk-drop' and (re.search(r'e-?mail|mailpit', stated)
                                         or from_line or order_field_safe(text, 'Message-ID')):
        judgment.append(f'the order looks like email (From/Message-ID/source), but there is no '
                        f'sender-records/{number}.json: no confirmed sender, so no reply; record a dependency')
    if po:
        info['report'] = report_name(po)
        named = set(re.findall(r'output/[^\s`*)\]]+\.md', text))
        if named and named != {info['report']}:
            judgment.append(f'the order names {", ".join(sorted(named))}, not {info["report"]}')
    return info, judgment


def order_field_safe(text: str, label: str) -> str | None:
    try:
        return order_field(text, label)
    except DeskError:
        return label   # two values: certainly present


def _sender_judgment(root: Path, number: str, text: str) -> tuple[list, list]:
    """(blocking, notes) for an email order: the order must agree with the sender record."""
    try:
        target = ledger.reply_target(root, text, number)
    except ledger.NoReplyTarget as error:   # registered and worked; the ledger records the reply as not-possible
        return [], [f'no single From/Message-ID: worked, never answered; note it for the Director ({error})']
    except DeskError as error:
        return [f'sender record mismatch: {error}'], []
    notes = []
    raw = json.loads((root / 'sender-records' / f'{number}.json').read_text(encoding='utf-8'))
    if raw.get('reply_to') or raw.get('reply-to'):
        notes.append(f'the sender record has a reply_to; the reply goes only to `from` {target["to"]}. Note it in '
                     'the review pile for the Director')
    if order_field_safe(text, 'Reply-To'):
        notes.append(f'the order names a Reply-To; the reply goes only to `from` {target["to"]}. Note it in the '
                     'review pile for the Director')
    return [], notes


def _recorded_for_current(root: Path, po: str, report: str, number: str | None = None) -> bool:
    """True when the ledger records REPORT for the current order of order NUMBER's shipment (any shipment of
    PO when NUMBER is not registered). Another shipment's record does not block: the report is per purchase
    order, and a rebuild keeps the old one in output/report-backups/."""
    data = ledger.load(root)
    records = [record for record in data['shipments'].values() if record['po'] == norm_id(po)]
    try:
        mine = ledger.find(data, number)[0] if number is not None else None
    except DeskError:
        mine = None
    return any(entry.get('report') == report and entry['order'] == record['current']
               for record in records if mine is None or record is mine
               for entry in record['submissions'])


def _superseded_by_new_shipment(root: Path, po: str, report: str, number: str | None) -> list[str]:
    """Orders of OTHER shipments of PO whose verified report REPORT is, when order NUMBER's shipment is new to it.

    The report is per purchase order and reconcile --from-ledger covers every shipment, so a new shipment's
    order must replace it. That is safe only when (a) the ledger records REPORT for the current order of
    another shipment of the PO, (b) not for the current order of NUMBER's shipment, and (c) the report's own
    Sources lines do not name NUMBER's slip, so it was written before this shipment existed (a report that
    already names it was written for this order: a hand edit there is never replaced without --rebuild).
    Empty when any of these fails; the normal guard then applies."""
    if number is None:
        return []
    data = ledger.load(root)
    try:
        mine, entry = ledger.find(data, number)
    except DeskError:
        return []
    owners, this_shipment = [], False
    for record in data['shipments'].values():
        if record['po'] != norm_id(po):
            continue
        recorded = any(e.get('report') == report and e['order'] == record['current'] for e in record['submissions'])
        if record is mine:
            this_shipment = recorded
        elif recorded:
            owners.append(record['current'])
    if this_shipment or not owners:
        return []
    text = desk.inside(root, report, write=True).read_text(encoding='utf-8-sig')
    named = {m[2] for line in text.splitlines() if (m := reconcile.SOURCE_LINE.fullmatch(line.strip()))
             and m[1] == 'Slip'}
    return [] if entry['slip'] in named else sorted(owners)


def _has_prose(root: Path, report: str, section: str) -> bool:
    """Whether the report on disk has any non-blank line that the bare reconciler section does not."""
    try:
        text = desk.inside(root, report, write=True).read_text(encoding='utf-8-sig')
    except (OSError, DeskError, ValueError):
        return True  # unknown: keep what is there and say it was kept
    bare = {line.strip() for line in section.splitlines()}
    return any(line.strip() and line.strip() not in bare for line in text.splitlines())


def write_report(root: Path, po: str, report: str, section: str, rebuild: bool, number: str | None = None) -> dict:
    """The overwrite guard. Returns {'state', ...}; raises Stop on a refusal."""
    path = desk.inside(root, report, write=True)
    if not path.exists():
        desk.write_text(path, section)
        return {'state': 'written'}
    if path.read_bytes() == section.encode('utf-8'):
        return {'state': 'unchanged'}
    problems = reconcile.verify_report(root, report, po=po)
    if not problems:
        return {'state': 'kept', 'note': 'the report differs from the bare section but verifies; your text is kept'}
    earlier = _superseded_by_new_shipment(root, po, report, number)
    if earlier:
        backup = _backup(root, path)
        desk.write_text(path, section)
        return {'state': 'new-shipment', 'backup': backup, 'old_problems': problems, 'earlier_orders': earlier,
                'note': f'the report covered order(s) {", ".join(earlier)} of other shipments of this purchase order; '
                        'it now covers every shipment. The old report, with its prose, is kept at ' + backup
                        + '; write the prose again for the whole purchase order'}
    if not rebuild:
        raise Stop(REFUSED, 'report-exists', f'{report} exists, differs from a fresh reconciliation and does not '
                   'verify; nothing was overwritten. Read it, then rerun with --rebuild to replace it (the old '
                   'one is kept in output/report-backups/)', report=report, verify_problems=problems)
    if _recorded_for_current(root, po, report, number):
        raise Stop(REFUSED, 'report-recorded', f'{report} is recorded in the ledger as the verified report of this '
                   "shipment's current order; it is never rebuilt. Ask the Director", report=report, verify_problems=problems)
    backup = _backup(root, path)
    desk.write_text(path, section)
    return {'state': 'rebuilt', 'backup': backup, 'old_problems': problems}


def _backup(root: Path, path: Path) -> str:
    """Keep the old report under output/report-backups/ before it is replaced (never deleted)."""
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = f'output/report-backups/{path.stem}.{stamp}.md'
    desk.write_bytes(desk.inside(root, backup, write=True), path.read_bytes())
    return backup


# --- fixed report wording (the Worker's own wording across ~75 verified reports) ------------------------

NO_SUPERSEDE = 'No earlier order is superseded by this one; this is the first slip recorded for the shipment.'


def _unit(line: dict) -> str:
    units = {u.strip() for u in line['units'].get('po') or [] if u and u.strip()}
    return f' {units.pop()}' if len(units) == 1 else ''


def _flag_text(line: dict, po: str) -> tuple[str, str] | None:
    """(bullet, what-could-not-be-determined line) for a plain flag, or None when the Worker must word it."""
    checks = {name: line[name] for name in reconcile.CHECK_NAMES}
    if any(check and check['flag'] in ('units', 'unreadable') for check in checks.values()):
        return None
    sku, o, s, c = line['sku'], line['ordered'], line['shipped'], line['counted']
    present = (line['on_po'], line['on_slip'], line['counted_at_dock'])
    sp, ds, dp = checks['slip_vs_po'], checks['dock_vs_slip'], checks['dock_vs_po']
    if present == (True, True, True) and None not in (o, s, c):
        if sp is None and ds and dp and ds['flag'] == dp['flag'] == 'short' and ds.get('by') == dp.get('by'):
            n = ds['by']
            return (f"- {sku}: the supplier's slip claims {s} and the purchase order ordered {o}, but the dock "
                    f'counted {c} - the shipment is short-received by {n} units against both the slip and the '
                    'purchase order. Cause of the difference is not known.',
                    f'- Why {n} fewer {sku} units were counted at the dock than the slip and the purchase order '
                    "show: nothing in the owner's records explains it, and cause is not known.")
        if ds is None and sp and dp and sp['flag'] == dp['flag'] == 'over' and sp.get('by') == dp.get('by'):
            n = sp['by']
            return (f"- {sku}: the purchase order ordered {o}, but the supplier's slip claims {s} and the dock "
                    f'counted {c} - the shipment is over-shipped against the purchase order by {n} units, and '
                    f'over-received by {n} units against the ordered quantity. Cause of the difference is not known.',
                    f'- Why {n} more {sku} units were shipped and received than the purchase order ordered: '
                    "nothing in the owner's records explains it, and cause is not known.")
        return None
    if present == (True, False, False) and o is not None and ds is None:
        return (f'- {sku}: the purchase order ordered {o}{_unit(line)}, but the item is not on the packing slip and '
                'not in the dock count; whether it is short or arrives in another shipment is not known.',
                f'- Whether the {o}{_unit(line)} of {sku} missing from this shipment will still arrive: no owner '
                'record says so.')
    return None


def fixed_report(result: dict, section: str, *, po: str, shipment: str, number: str, route: str,
                 supersedes: str | None) -> str | None:
    """The whole report in the fixed wording, or None when any part needs the Worker's own words."""
    if len(result['slips']) != 1 or result['issues']:
        return None
    flagged = [line for line in result['lines'] if line['flagged']]
    texts = [_flag_text(line, po) for line in flagged]
    if any(text is None for text in texts):
        return None
    lead = (f"This order's slip replaces order {supersedes}; the shipment is counted once." if supersedes
            else NO_SUPERSEDE)
    drop = ' (desk drop)' if route == 'desk-drop' else ''
    head = [f'# Receiving report for {po}', '',
            f'Purchase order {po}. Shipment {shipment} against order {number}{drop}. {lead}', '']
    if not flagged:
        tail = ['', '## Result', '', 'No differences. Every item on the packing slip matches the purchase order and '
                'the dock count. Nothing is flagged.', '', '## What could not be determined', '',
                '- Nothing: every quantity on the slip, the purchase order and the dock count was readable, and no '
                'item is missing from any source.']
    else:
        others = [line['sku'] for line in result['lines'] if not line['flagged']]
        tail = ['', '## Flagged items', ''] + [bullet for bullet, _ in texts]
        if len(others) == 1:
            tail += ['', f'The other item ({others[0]}) matches across the purchase order, the packing slip and the '
                         'dock count.']
        elif others:
            tail += ['', f'The other {len(others)} items ({", ".join(others)}) match across the purchase order, the '
                         'packing slip and the dock count.']
        tail += ['', '## What could not be determined', ''] + [line for _, line in texts]
        tail.append('- Every quantity the slip, the purchase order and the dock count list was readable.')
    return '\n'.join(head) + '\n' + section + '\n'.join(tail) + '\n'


def _stopped(step: str, number: str, body) -> tuple[int, dict]:
    """Run BODY(out); a Stop or a desk refusal becomes its exit code and JSON, never a silent skip."""
    out = {'step': step, 'order': number}
    try:
        return body(out)
    except Stop as stop:
        return stop.code, dict(out, **stop.result)
    except DeskError as error:
        return REFUSED, dict(out, **{'class': 'refused', 'reason': str(error)})


def prepare(root: Path, number: str, **options) -> tuple[int, dict]:
    return _stopped('prepare', number, lambda out: _prepare(out, root, number, **options))


def finish(root: Path, number: str, **options) -> tuple[int, dict]:
    return _stopped('finish', number, lambda out: _finish(out, root, number, **options))


def _prepare(out: dict, root: Path, number: str, *, session=None, objectives=None, rebuild=False, po=None,
             shipment=None) -> tuple[int, dict]:
    try:
        text = desk.complete_order_text(root, number)
    except DeskError as error:
        return REFUSED, dict(out, **{'class': 'incomplete', 'reason': str(error)})
    if work_requested(text) == 'no':
        return REFUSED, dict(out, **{'class': 'no-work', 'reason': 'the order header says Work requested: No; '
                                                                   'nothing was done'})
    out['session'] = worker_session(root, session)[:16]
    tasks = Objectives(root, objectives)
    status = tasks.status()
    task = current_task_for(status, number)
    if task:
        out['admit'] = {'state': 'already-current', 'task': task.get('id'), 'task_state': task.get('state')}
    else:
        ok, admitted = tasks.run('task', '--id', f'task-{number}', '--order', order_path(number), '--state', 'open')
        task = admitted.get('current_task') if ok and isinstance(admitted, dict) else None
        if not task or task.get('order') != order_path(number):
            return REFUSED, dict(out, **{'class': 'held', 'reason': 'task admission was refused or held; nothing '
                                         'was registered, written or sent', 'admit': admitted})
        out['admit'] = {'state': 'admitted', 'task': task['id'], 'revision': admitted.get('revision')}
    info, judgment = derive(root, number, text, po, shipment)
    out.update(info)
    notes = []
    if judgment:
        return JUDGMENT, dict(out, **{'class': 'needs-judgment', 'needs_judgment': judgment,
                                      'reason': 'the order could not be read unambiguously; nothing was registered'})
    sources, problems = reconcile.approved_sources(root, info['po'])
    problems += [f'owner record missing: {p.relative_to(root).as_posix()}' for p in sources.values() if not p.is_file()]
    if problems or len(sources) != 2:
        return JUDGMENT, dict(out, **{'class': 'needs-judgment', 'needs_judgment': problems,
                                      'reason': "the owner's records are missing or not usable: a dependency for "
                                                'the Director; nothing was registered'})
    if info['route'] == 'email':
        blocking, notes = _sender_judgment(root, number, text)
        if blocking:
            return JUDGMENT, dict(out, **{'class': 'needs-judgment', 'needs_judgment': blocking,
                                          'reason': 'the order and its sender record disagree: no reply; ask Intake '
                                                    'once, then record a dependency. Nothing was registered'})
    try:
        registered = ledger.register(root, order=number, slip=info['slip'], po=info['po'],
                                     shipment=info['shipment'], route=info['route'])
    except DeskError as error:
        return JUDGMENT, dict(out, **{'class': 'needs-judgment', 'needs_judgment': [f'register refused: {error}'],
                                      'reason': 'ledger.py refused the registration; nothing was written'})
    record, entry = ledger.find(ledger.load(root), number)
    status_now = entry['status']
    out['register'] = {'status': registered['status'], 'entry_status': status_now, 'current': record['current'],
                       'supersedes': entry.get('supersedes'), 'duplicate_of': entry.get('duplicate_of'),
                       'issues': entry['issues'], 'reply': registered['reply']}
    if entry.get('redelivery_of'):
        out['register']['redelivery_of'] = entry['redelivery_of']
        evidence = 'output/receiving-ledger.json'
        ok, closed = tasks.run('task', '--id', task['id'], '--order', order_path(number),
                               '--close', '--evidence', evidence)
        return (DONE if ok else REFUSED), dict(out, **{
            'class': 'redelivery' if ok else 'close-refused', 'close': closed,
            'reason': 'exact redelivery: the current slip was preserved, no report was replaced, and no reply was sent',
            'evidence': [evidence] if ok else []})
    if (entry.get('reply') or {}).get('state') == ledger.NOT_REQUESTED:
        out['register']['reply_not_requested'] = entry['reply'].get('reason')
    if status_now != 'new':
        notes.append(f'register status is {status_now}'
                     + (f' (supersedes order {entry["supersedes"]}: say so in the heading, and that the shipment is '
                        'counted once)' if entry.get('supersedes') else ''))
    if status_now not in ('new', 'revision') or record['current'] != number:
        reason = (f'order {number} is {status_now}' + (f' of {entry["duplicate_of"]}' if entry.get('duplicate_of') else '')
                  + ('' if record['current'] == number else f'; the current order is {record["current"]}'))
        return JUDGMENT, dict(out, **{'class': 'needs-judgment', 'needs_judgment': [reason] + notes,
                                      'reason': 'no report is written for this order; follow MATCH_SHIPMENT.md for '
                                                'its status'})
    try:
        result = reconcile.reconcile(root, po=info['po'], purchase_order=sources['purchase_order'],
                                     dock_count=sources['dock_count'], from_ledger=True)
    except DeskError as error:
        return JUDGMENT, dict(out, **{'class': 'needs-judgment', 'needs_judgment': [f'reconcile refused: {error}'],
                                      'reason': 'reconcile.py refused; no report was written'})
    section = reconcile.markdown(result)
    full = fixed_report(result, section, po=info['po'], shipment=info['shipment'], number=number,
                        route=info['route'], supersedes=entry.get('supersedes'))
    out['report_state'] = write_report(root, info['po'], info['report'], full or section, rebuild, number)
    state = out['report_state']['state']
    if state == 'kept' and not _has_prose(root, info['report'], section):
        out['report_state'] = dict(out['report_state'], note='the report differs from the bare section but '
                                   'verifies; it has no prose of its own, so the prose is still needed')
        out['prose'] = 'needed'
    else:
        out['prose'] = 'kept' if state == 'kept' else 'written' if full else 'needed'
    flagged = {line['sku']: {check: line[check]['text'] for check in reconcile.CHECK_NAMES if line[check]}
               for line in result['lines'] if line['flagged']}
    unreadable = [line['sku'] for line in result['lines']
                  if any(line[f'{field}'] is None and line[present] for field, present in
                         (('ordered', 'on_po'), ('shipped', 'on_slip'), ('counted', 'counted_at_dock')))]
    if unreadable:
        notes.append(f'unreadable or mixed-unit quantities for {", ".join(unreadable)}: flag them, never fill them in')
    out['reconcile'] = {'flagged': flagged, 'matching': [l['sku'] for l in result['lines'] if not l['flagged']],
                        'data_notes': result['issues'], 'shipments': [s['shipment'] for s in result['slips']],
                        'orders': [s['order'] for s in result['slips']]}
    out['needs_judgment'] = notes
    out['order_text'] = text
    if info['route'] == 'email':
        try:
            out['sender'] = {k: v for k, v in ledger.sender_record(root, number).items()
                             if k in ('from', 'reply_to', 'message_id', 'subject')}
        except DeskError as error:
            out['sender'] = {'unreadable': str(error)}
    if out['prose'] == 'needed' and flagged:
        out['next'] = ('write one sentence per flagged item and "What could not be determined" around the section '
                       '(keep its table and Sources lines), then run finish')
    elif out['prose'] == 'written' and flagged:
        out['next'] = ('the report is complete in the fixed wording; add a sentence only for a sender claim in the '
                       'order about a flagged item (ORDER_STEP.md), then run finish')
    else:
        out['next'] = 'run finish'
    if notes:
        return JUDGMENT, dict(out, **{'class': 'needs-judgment',
                                      'reason': 'the report is written; settle the listed points before finish'})
    return DONE, dict(out, **{'class': 'ready'})


# --- finish -------------------------------------------------------------------------------------------

def _reply_state(root: Path, number: str) -> dict:
    return ledger.find(ledger.load(root), number)[1].get('reply') or {}


def _finish_superseded(out, root, number, task, tasks, record, entry, mailpit, get):
    """Settle a previously reserved reply, without ever sending or rewriting a report."""
    recorded = entry.get('reply') or {}
    out = dict(out, superseded_by=record['current'], reply_state=recorded.get('state'))
    proof = reply.verified_destination_copy(root, number, recorded)
    if not proof and recorded.get('state') in reply.CHECKABLE and recorded.get('attempt'):
        try:
            out['check'] = reply.check(root, order=number, mailpit=mailpit, get=get)
        except (DeskError, OSError, ValueError) as error:
            out['check'] = {'error': str(error)}
    record, entry = ledger.find(ledger.load(root), number)
    recorded = entry.get('reply') or {}
    out.update(superseded_by=record['current'], reply_state=recorded.get('state'))
    proof = reply.verified_destination_copy(root, number, recorded)
    source = ledger.sender_record(root, number)
    if (not proof or record['current'] == number or not source['from']
            or source['from'].casefold() != (recorded.get('to') or '').casefold()
            or source['message_id'] != recorded.get('message_id')):
        return JUDGMENT, dict(out, **{'class': 'superseded-reply-unverified',
                                     'reason': 'earlier delivery is not uniquely proven; no reply resent, '
                                               'no report replaced, and the task remains open'})
    evidence = [proof, 'output/receiving-ledger.json']
    args = ['task', '--id', task['id'], '--order', order_path(number), '--close']
    for item in evidence:
        args += ['--evidence', item]
    ok, closed = tasks.run(*args)
    return (DONE if ok else REFUSED), dict(out, **{
        'class': 'superseded-delivered' if ok else 'close-refused', 'close': closed,
        'evidence': evidence, 'reason': 'confirmed earlier delivery; no reply resent or report replaced'})


def next_waiting(root: Path, status: dict) -> str | None:
    """The oldest complete Work-requested-Yes order with no current, parked or closed task."""
    taken = {task.get('order') for task in [status.get('current_task') or {}, *(status.get('parked_tasks') or []),
                                            *(status.get('closed_tasks') or [])] if isinstance(task, dict)}
    folder = root / 'work-orders'
    for item in sorted(folder.iterdir() if folder.is_dir() else (), key=lambda p: p.name):
        if not re.fullmatch(r'\d{6,}', item.name) or order_path(item.name) in taken:
            continue
        try:
            text = desk.complete_order_text(root, item.name)
        except DeskError:
            continue
        if work_requested(text) == 'yes':
            return item.name
    return None


def _finish(out: dict, root: Path, number: str, *, session=None, objectives=None, mailpit=None, get=None,
            transport=None) -> tuple[int, dict]:
    out['session'] = worker_session(root, session)[:16]
    tasks = Objectives(root, objectives)
    status = tasks.status()
    task = current_task_for(status, number)
    if not task or task.get('state') not in ('open', 'waiting'):
        closed = any(isinstance(t, dict) and t.get('order') == order_path(number) for t in status.get('closed_tasks') or [])
        return REFUSED, dict(out, **{'class': 'not-current', 'closed': closed,
                                     'reason': f'order {number} is not the admitted current task'
                                               + (' (its task is already closed)' if closed else '')
                                               + '; nothing was verified, sent or closed'})
    out['task'] = task['id']
    try:
        record, entry = ledger.find(ledger.load(root), number)
    except DeskError as error:
        return REFUSED, dict(out, **{'class': 'not-registered', 'reason': f'{error}; run prepare first'})
    if (record['current'] != number and entry['status'] in ('new', 'revision') and entry['route'] == 'email'
            and (entry.get('reply') or {}).get('attempt')):
        return _finish_superseded(out, root, number, task, tasks, record, entry, mailpit, get)
    if entry['status'] not in ('new', 'revision') or record['current'] != number:
        return JUDGMENT, dict(out, **{'class': 'needs-judgment', 'reason': f'order {number} is {entry["status"]} and '
                                      f'the current order is {record["current"]}; follow MATCH_SHIPMENT.md',
                                      'needs_judgment': [f'register status {entry["status"]}']})
    po, route = record['po'], entry['route']
    report = report_name(po)
    out.update(po=po, shipment=record['shipment'], route=route, report=report)
    problems = reconcile.verify_report(root, report, po=po)
    out['verify'] = problems
    if problems:
        return JUDGMENT, dict(out, **{'class': 'report-problems', 'reason': 'the report does not verify; fix it '
                                      'and run finish again. Nothing was sent or closed'})
    ledger.record_report(root, po, desk.inside(root, report, write=True).relative_to(root).as_posix())
    evidence = [report, 'output/receiving-ledger.json']
    state = _reply_state(root, number) if route == 'email' else {}
    if route == 'email' and state.get('state') == 'none':
        # A ledger entry registered before the destination check: the order still decides (fail-closed).
        destination, why = ledger.reply_destination(root, number, desk.complete_order_text(root, number))
        if destination != 'reply':
            state = ledger.mark_not_requested(root, number, why)
    if state.get('state') in ledger.NO_REPLY_STATES:
        # No single From or Message-ID (not-possible), or Intake's order says no reply (not-requested): the order
        # is worked and closed, never answered. Like a desk drop, this sends nothing and closes, also under STOP.
        out['send'] = {'status': state['state'], 'reason': state.get('reason')}
        out['reply_state'] = state['state']
    elif route == 'email':
        to = ledger.sender_record(root, number)['from'] or ''
        if to.casefold() != (state.get('to') or '').casefold():
            return REFUSED, dict(out, **{'class': 'send-refused', 'reason': f'the sender record `from` {to} is not '
                                         f'the ledger recipient {state.get("to")}; nothing was sent'})
        never_tried = (state.get('state') == 'none' and not state.get('reply_message_id')
                       and not state.get('previous_attempts') and not state.get('proven_delivery'))
        if never_tried:
            # CTRL-01/02: read the owner's STOP fresh, just before the one send; under STOP nothing is sent.
            run = tasks.status().get('run')
            if not isinstance(run, dict) or run.get('owner_hold') is not False:
                return REFUSED, dict(out, **{'class': 'stopped', 'reason': 'owner STOP: the owner hold is in force or '
                                             'unknown; no reply was sent and the task was not closed. Wait for '
                                             'the owner to start the run again'})
            args = dict(order=number, to=to, mailpit=mailpit, get=get)
            if transport:
                args['transport'] = transport
            try:
                out['send'] = reply.send(root, **args)
            except reply.Uncertain as error:
                out['send'] = {'status': 'uncertain', 'detail': str(error)}
            except DeskError as error:
                return REFUSED, dict(out, **{'class': 'send-refused', 'reason': f'reply.py refused: {error}',
                                             'reply_state': _reply_state(root, number).get('state')})
        else:
            out['send'] = {'status': 'not-sent-again', 'reply_state': state.get('state'),
                           'note': 'a reply was already attempted for this order; it is never sent again here'}
        state = _reply_state(root, number)
        if state.get('state') in ('pending', 'accepted'):
            try:
                out['check'] = reply.check(root, order=number, mailpit=mailpit, get=get)
            except (DeskError, OSError, ValueError) as error:
                out['check'] = {'error': str(error)}
            state = _reply_state(root, number)
        out['reply_state'] = state.get('state')
        if state.get('state') not in REPLY_STATES_DONE:
            return JUDGMENT, dict(out, **{'class': 'reply-uncertain', 'reason': f'the reply is {state.get("state")}, '
                                          'not proven sent: never resend. Set the task waiting with a dependency '
                                          'for the Director or the owner; the task was not closed',
                                          'needs_judgment': [f'reply state {state.get("state")}']})
        latest, settled = ledger.find(ledger.load(root), number)
        if latest['current'] != number:
            return _finish_superseded(out, root, number, task, tasks, latest, settled, mailpit, get)
        evidence = [report, f'output/replies/{number}.eml', 'output/receiving-ledger.json']
    args = ['task', '--id', task['id'], '--order', order_path(number), '--close']
    for item in evidence:
        args += ['--evidence', item]
    ok, closed = tasks.run(*args)
    out['close'] = closed
    if not ok:
        return REFUSED, dict(out, **{'class': 'close-refused', 'reason': f'objectives.py refused the close: {closed}'})
    out['evidence'] = evidence
    out['next_order'] = next_waiting(root, tasks.status())
    return DONE, dict(out, **{'class': 'done'})


# --- command line -------------------------------------------------------------------------------------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest='step', required=True)
    for name in ('prepare', 'finish'):
        step = steps.add_parser(name)
        step.add_argument('--root', help='desk root (default: the desk this copy is installed in, else the '
                                         'current folder)')
        step.add_argument('--order', required=True, help='work order number, e.g. 000012')
        step.add_argument('--session', help="enrolled Worker session (default: role-bindings.json's worker row)")
        step.add_argument('--objectives', help='CHECKOUT/runtime/ethos/objectives.py (default: DESK/operator/'
                                               'runtime.json, else beside this checkout)')
        if name == 'prepare':
            step.add_argument('--rebuild', action='store_true', help='replace a report that no longer verifies')
            step.add_argument('--po', help='only when the order names the purchase order in prose')
            step.add_argument('--shipment', help='only when the order names the shipment in prose')
    args = parser.parse_args(argv)
    try:
        root = desk.desk_root(args.root or default_root())
        desk.order_folder(root, args.order)
        if args.step == 'prepare':
            code, result = prepare(root, args.order, session=args.session, objectives=args.objectives,
                                   rebuild=args.rebuild, po=args.po, shipment=args.shipment)
        else:
            code, result = finish(root, args.order, session=args.session, objectives=args.objectives)
    except Stop as stop:
        code, result = stop.code, dict({'step': args.step, 'order': args.order}, **stop.result)
    except DeskError as error:
        code, result = REFUSED, {'step': args.step, 'order': args.order, 'class': 'refused', 'reason': str(error)}
    except Exception as error:   # never a silent failure: the JSON names it and nothing further is done
        code, result = REFUSED, {'step': args.step, 'order': args.order, 'class': 'error',
                                 'reason': f'{type(error).__name__}: {error}',
                                 'trace': traceback.format_exc(limit=3)}
    result['exit'] = code
    print(json.dumps(result, indent=2, default=str))
    return code


if __name__ == '__main__':
    sys.exit(main())
