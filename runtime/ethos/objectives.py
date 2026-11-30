"""Inspect or pause the local desk. Native owner and Worker adapters are not enabled."""
import argparse
import asyncio
import hashlib
import json
import math
import ntpath
import re
import time
import uuid
from pathlib import Path, PureWindowsPath

from local_files import (canonical_order, is_redirected, local_directory, publication, regular_file, serialized,
                         write_json)

RECORD = 'current-objectives.json'
BINDINGS = 'role-bindings.json'


def reserved_name(name: str) -> bool:
    if hasattr(ntpath, 'isreserved'):
        return ntpath.isreserved(name)
    return PureWindowsPath(name).is_reserved()  # Python 3.12


def load(root: Path) -> dict:
    record = root / RECORD
    if not regular_file(record):
        raise ValueError('no initialized Current Objectives record')
    data = json.loads(record.read_bytes())
    if data.get('schema') != 'ethos.current-objectives.v1':
        raise ValueError('unrecognized Current Objectives record')
    return data


def prepare(root: Path, objective: str, mode: str) -> dict:
    if not objective.strip():
        raise ValueError('a standing objective is required')
    with serialized(root, '.objectives-lock.sqlite'):
        if (root / RECORD).exists() or is_redirected(root / RECORD):
            raise ValueError('Current Objectives already exists; not reset')
        data = {
            'schema': 'ethos.current-objectives.v1', 'revision': 1, 'standing_objective': objective,
            'mode': mode, 'run': {'enabled': False, 'owner_hold': False, 'set_by': 'setup',
                                  'reason': 'Staged pending native control qualification'},
            'current_task': None, 'closed_tasks': [],
        }
        write_json(root / RECORD, data, replace=True)
        return data


OWNER_CHANNELS = ('hermes-desktop:worker-chat', 'visualizer')


def owner_channel(receipt) -> str:
    """The owner routes are verified by owner_controls.py; this only checks the receipt it hands over."""
    channel = receipt.get('channel') if isinstance(receipt, dict) else None
    if channel not in OWNER_CHANNELS:
        raise ValueError('an owner control receipt from a verified owner route is required')
    return channel


def stop(root: Path, reason: str, receipt: dict | None = None, at: float | None = None) -> dict:
    """Place an owner hold. `at` is when the STOP was given (default now); a start older than it
    can never release it."""
    if not reason.strip():
        raise ValueError('a STOP reason is required')
    run = {'enabled': False, 'owner_hold': True, 'set_by': 'local-operator', 'reason': reason,
           'at': time.time() if at is None else at}
    if receipt is not None:
        run.update(set_by=f'owner:{owner_channel(receipt)}', owner_input=receipt)
    with serialized(root, '.objectives-lock.sqlite'):
        data = load(root)
        current = data['run']
        newer = current.get('at') if isinstance(current, dict) and current.get('owner_hold') is True else None
        if type(newer) in (int, float) and newer > run['at']:
            return data  # a newer STOP already holds the desk; an older one never replaces it
        data['run'] = run
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


class Superseded(ValueError):
    """A STOP given after this owner start is in force; the most recent owner action wins."""


# --- one-shot owner run timer ---------------------------------------------------------------------
# An owner start may carry a duration (owner_controls.py sign-control --action start
# --duration-minutes N). The deadline is computed once, when the start is applied, and lives in the
# run object with the run id that carried it, so it survives a monitor restart and can never end a
# later run. Only an owner start sets or replaces a timer; role transitions keep it unchanged.

TIMER_MAX_MINUTES = 10080  # one week
TIMER_STATES = ('none', 'running', 'draining', 'expired')
# Draining is bounded: this long after the deadline Run turns off even with a task still open (the
# task stays recorded, open, for the next run) or a Worker turn still reported active.
TIMER_DRAIN_GRACE_SECONDS = 30 * 60


def timer_minutes(value) -> int:
    """A positive whole number of minutes, at most one week; anything else is refused."""
    if type(value) is not int or not 1 <= value <= TIMER_MAX_MINUTES:
        raise ValueError(f'--duration-minutes must be a whole number from 1 to {TIMER_MAX_MINUTES}')
    return value


def utc_stamp(seconds: float) -> str:
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(seconds))


def owner_run(receipt: dict, channel: str, minutes: int | None, applied_at: float) -> dict:
    """The run object for an owner start: a fresh run id, and a timer when a duration was signed."""
    run = {'enabled': True, 'owner_hold': False, 'set_by': f'owner:{channel}',
           'reason': f'Owner start via {channel}', 'owner_input': receipt, 'run_id': uuid.uuid4().hex}
    if minutes is not None:
        deadline = applied_at + timer_minutes(minutes) * 60
        run['timer'] = {'minutes': minutes, 'started_at': applied_at, 'started_utc': utc_stamp(applied_at),
                        'deadline': deadline, 'deadline_utc': utc_stamp(deadline)}
    return run


def timer_expired_by_timer(run) -> bool:
    return (isinstance(run, dict) and isinstance(run.get('run_id'), str)
            and run.get('set_by') == f"timer:{run['run_id']}" and run.get('enabled') is False)


def timer_state(run, now: float | None = None) -> dict:
    """Fixed-vocabulary view of the run timer: none, running, draining or expired.

    draining: the deadline has passed but the run is still on (or idle-paused) because work it had
    already taken is finishing; no new work is offered. A held desk has no timer.
    """
    now = time.time() if now is None else now
    timer = run.get('timer') if isinstance(run, dict) else None
    deadline = timer.get('deadline') if isinstance(timer, dict) else None
    # A sane deadline is finite and before 2096 (a signed one is at most a week out); anything else,
    # hand-edited, is no timer rather than a crash in the monitor cycle.
    if (not isinstance(timer, dict) or type(deadline) not in (int, float) or not math.isfinite(deadline)
            or not 0 < deadline < 4e9 or run.get('owner_hold') is not False or not isinstance(run.get('run_id'), str)):
        return {'state': 'none'}
    view = {'run_id': run['run_id'], 'minutes': timer.get('minutes'), 'deadline_utc': timer.get('deadline_utc'),
            'remaining_seconds': max(0, int(deadline - now)),
            'drain_cap_utc': utc_stamp(deadline + TIMER_DRAIN_GRACE_SECONDS)}
    if timer_expired_by_timer(run):
        return dict(view, state='expired', remaining_seconds=0)
    return dict(view, state='running' if now < deadline else 'draining')


def timer_blocks_new_work(run, now: float | None = None) -> bool:
    return timer_state(run, now)['state'] in ('draining', 'expired')


def drain_overdue(run, now: float | None = None) -> bool:
    """The drain grace has run out: Run turns off whatever work is still open."""
    now = time.time() if now is None else now
    return (timer_state(run, now)['state'] == 'draining'
            and now >= run['timer']['deadline'] + TIMER_DRAIN_GRACE_SECONDS)


def draining_work(data: dict) -> bool:
    """Work the run had already taken and may finish after the deadline: an open current task while
    Run is on. A waiting, parked or paused task does not keep the run going."""
    task, run = data.get('current_task'), data.get('run')
    return (isinstance(task, dict) and task.get('state') == 'open'
            and isinstance(run, dict) and run.get('enabled') is True)


def expire_timer(root: Path, run_id: str, now: float | None = None) -> dict | None:
    """Monitor-only: turn Run off for the timed run `run_id` once its deadline has passed.

    Distinct from STOP: no owner hold, set_by timer:<run_id>. Under the lock it does nothing unless
    the desk still holds that exact run, its deadline has passed and no owner hold is in force, so an
    old deadline (or a stale monitor holding an old run id) never ends a newer run or touches a STOP.
    An open task holds expiry off only until the drain grace runs out; the task itself stays open.
    """
    now = time.time() if now is None else now
    with serialized(root, '.objectives-lock.sqlite'):
        data = load(root)
        run = data.get('run')
        if (not isinstance(run, dict) or run.get('run_id') != run_id or timer_expired_by_timer(run)
                or timer_state(run, now)['state'] != 'draining'
                or (draining_work(data) and not drain_overdue(run, now))):
            return None
        data['run'] = {'enabled': False, 'owner_hold': False, 'set_by': f'timer:{run_id}',
                       'reason': 'timer expired', 'run_id': run_id, 'timer': dict(run['timer'], expired_at=now,
                                                                              expired_utc=utc_stamp(now)),
                       'expired_from': {key: run.get(key) for key in ('set_by', 'enabled', 'reason')}}
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


def keep_timer(previous, run: dict) -> dict:
    """Role transitions (pause, run, idle resume) keep the owner's run id and deadline unchanged."""
    if isinstance(previous, dict) and isinstance(previous.get('run_id'), str):
        run['run_id'] = previous['run_id']
        if isinstance(previous.get('timer'), dict):
            run['timer'] = previous['timer']
    return run


def owner_release(root: Path, receipt: dict, given_at: float | None = None,
                  minutes: int | None = None, applied_at: float | None = None) -> dict:
    """Release an owner hold from a verified owner input. Library only: no CLI path reaches this.

    With given_at (when the owner typed or signed the start) the hold is released only if it was
    placed before that moment, checked under the same lock that writes the release, so a STOP given
    later always wins however the two interleave. A hold with no recorded time predates this rule.
    `minutes` (signed by the owner) makes the new run a timed run from `applied_at`.
    """
    channel = owner_channel(receipt)
    with serialized(root, '.objectives-lock.sqlite'):
        data = load(root)
        held_at = data['run'].get('at')
        if (given_at is not None and type(held_at) in (int, float) and data['run'].get('owner_hold') is True
                and held_at >= given_at):
            raise Superseded('a STOP given after this owner start is in force')
        if data['run'].get('owner_hold') is not True:
            raise ValueError('no owner hold in force; nothing to release')
        data['run'] = owner_run(receipt, channel, minutes, time.time() if applied_at is None else applied_at)
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


def owner_start_unheld(root: Path, receipt: dict, minutes: int | None, applied_at: float) -> dict:
    """An owner start with no hold in force: a timed start, or a start replacing a timed run.

    Library only (owner_controls.py). It replaces the run id, so any earlier timer stops counting.
    Refused under an owner hold: that is released only by owner_release, ordered against the STOP.
    """
    channel = owner_channel(receipt)
    with serialized(root, '.objectives-lock.sqlite'):
        data = load(root)
        if data['run'].get('owner_hold') is not False:
            raise Superseded('an owner hold is in force; only a release ordered against it may start')
        if minutes is None and not isinstance(data['run'].get('timer'), dict):
            raise ValueError('no owner hold in force')
        data['run'] = owner_run(receipt, channel, minutes, applied_at)
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


def enrolled_role(root: Path, session_id: str) -> str:
    """Bind a run transition to an enrolled native role session.

    The session id comes from the desk's own enrollment record, so a transition names the
    role it was made for. This is operator-attested identity, not proof of owner identity:
    it cannot release an owner hold, and the owner route records the input it acts on.
    """
    record = root / BINDINGS
    if not regular_file(record):
        raise ValueError('no role bindings record; cannot qualify a role session')
    for role, entry in (json.loads(record.read_bytes()).get('roles') or {}).items():
        if isinstance(entry, dict) and entry.get('session_id') == session_id:
            return role
    raise ValueError('session is not an enrolled role session')


def resume(root: Path, reason: str, session: str | None, owner_input: str | None) -> dict:
    if not reason.strip():
        raise ValueError('a run reason is required')
    if bool(session) == bool(owner_input):
        raise ValueError('exactly one of --session or --owner-input is required')
    if session:
        identity = f'role:{enrolled_role(root, session)}:{session[:16]}'
    elif owner_input.strip():
        identity = f'local-operator-reference:{owner_input.strip()}'
    else:
        raise ValueError('an owner input reference cannot be blank')
    with serialized(root, '.objectives-lock.sqlite'):
        data = load(root)
        if data['run'].get('owner_hold') is not False:
            raise ValueError('owner hold in force or unknown; a verified owner continuation is required')
        if timer_expired_by_timer(data['run']):
            raise ValueError('the owner run timer expired; a new signed owner start is required')
        # A role run never sets, extends or clears an owner timer: the run id and deadline stay.
        data['run'] = keep_timer(data['run'], {'enabled': True, 'owner_hold': False, 'set_by': identity,
                                               'reason': reason})
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


def idle_pause(run) -> bool:
    """Run turned off by an enrolled role with no owner hold: an idle pause, not a STOP."""
    return (isinstance(run, dict) and run.get('enabled') is False and run.get('owner_hold') is False
            and isinstance(run.get('set_by'), str) and run['set_by'].startswith('role:'))


def idle_resume(root: Path, expected_revision: int, reason: str, now: float | None = None) -> dict | None:
    """Monitor-only: turn Run back on for new work after a role's idle pause. Never touches a hold,
    and never after a run timer's deadline: no new work is taken then."""
    with serialized(root, '.objectives-lock.sqlite'):
        data = load(root)
        if (data.get('revision') != expected_revision or not idle_pause(data.get('run'))
                or timer_blocks_new_work(data.get('run'), now)):
            return None
        data['run'] = keep_timer(data['run'], {'enabled': True, 'owner_hold': False, 'set_by': 'monitor:new-work',
                                               'reason': reason, 'resumed_from': data['run']})
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


TASK_STATES = ('open', 'waiting', 'closed')


def worker_identity(root: Path, session_id: str) -> str:
    if enrolled_role(root, session_id) != 'worker':
        raise ValueError('only the enrolled Worker can record this transition')
    return f'role:worker:{session_id[:16]}'


def pause(root: Path, reason: str, session_id: str) -> dict:
    """Rest with no task or a waiting task; never strand open work or impersonate owner STOP."""
    if not reason.strip():
        raise ValueError('a resume condition is required')
    with serialized(root, '.objectives-lock.sqlite'):
        identity = worker_identity(root, session_id)
        data = load(root)
        if data['run'].get('owner_hold') is not False:
            raise ValueError('owner hold in force or unknown; leave it unchanged')
        if timer_expired_by_timer(data['run']):
            return data  # already off by the run timer; a pause would only hide that record
        current = data.get('current_task')
        if current is not None and (not isinstance(current, dict) or current.get('state') != 'waiting'):
            raise ValueError('pause requires no current task or a task in state waiting; keep open work running')
        run = keep_timer(data['run'], {'enabled': False, 'owner_hold': False, 'set_by': identity,
                                       'reason': reason.strip()})
        if data['run'] != run:
            data['run'] = run
            data['revision'] += 1
            write_json(root / RECORD, data, replace=True)
        return data


def checkpoint(root: Path, task_id: str, next_step: str, session_id: str) -> dict:
    """Record a new actionable continuation without altering approval, task state or Run."""
    if not next_step.strip():
        raise ValueError('an actionable next step is required')
    with serialized(root, '.objectives-lock.sqlite'):
        identity = worker_identity(root, session_id)
        data = load(root)
        current = data.get('current_task')
        if not isinstance(current, dict) or current.get('id') != task_id or current.get('state') != 'open':
            raise ValueError('checkpoint requires the matching open task')
        prior = current.get('checkpoint') or {}
        if prior.get('next_step') != next_step.strip():
            data['revision'] += 1
            current['checkpoint'] = {'revision': data['revision'], 'next_step': next_step.strip(),
                                     'set_by': identity}
            write_json(root / RECORD, data, replace=True)
        return data


def park(root: Path, task_id: str, session_id: str) -> dict:
    """Worker-only: set the waiting current task aside, still open, so a new order can be admitted.

    One task stays active; parked tasks are a list, each kept with its dependencies.
    """
    with serialized(root, '.objectives-lock.sqlite'):
        identity = worker_identity(root, session_id)
        data = load(root)
        current = data.get('current_task')
        if not isinstance(current, dict) or current.get('id') != task_id or current.get('state') != 'waiting':
            raise ValueError('park requires the matching current task in state waiting')
        data['parked_tasks'] = [*(data.get('parked_tasks') or []), dict(current, parked_by=identity)]
        data['current_task'] = None
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


def resume_parked(root: Path, task_id: str, session_id: str, expected_revision: int | None = None) -> dict:
    """Worker-only: make a parked task the active task again once no other task is active."""
    with serialized(root, '.objectives-lock.sqlite'):
        identity = worker_identity(root, session_id)
        data = load(root)
        check_revision(data, expected_revision)
        if data['run'].get('owner_hold') is not False:
            raise ValueError('owner hold in force or unknown; a parked task is not resumed under it')
        if timer_blocks_new_work(data.get('run')):
            raise ValueError('the owner run timer has passed its deadline; a parked task is not resumed '
                             'until the owner starts a new run')
        parked = data.get('parked_tasks') or []
        match = [task for task in parked if task.get('id') == task_id]
        if not match:
            raise ValueError('no parked task with that id')
        if data.get('current_task'):
            raise ValueError(f"task {data['current_task'].get('id')} is active; close or park it first")
        task = {key: value for key, value in match[0].items() if key != 'parked_by'}
        recheck_package(root, task)
        data['current_task'] = dict(task, state='open', resumed_by=identity)
        data['parked_tasks'] = [task for task in parked if task.get('id') != task_id]
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return data


def valid_relative_parts(parts: list[str]) -> bool:
    return all(re.fullmatch(r'[A-Za-z0-9_. -]+', part) and part not in ('.', '..')
               and not part.endswith((' ', '.')) and not reserved_name(part) for part in parts)


def relative_value(value: str, what: str) -> str:
    if not value or not valid_relative_parts(value.split('/')):
        raise ValueError(f'{what} must be recorded relative to the desk, with ordinary forward-slash paths')
    return value


def refuse_second_task(data: dict, task_id: str, order: str, root: Path) -> None:
    """One task per work order: a closed order gets no new task, and an order a parked task still
    holds gets no second one (a different current task is refused before this). Checked here,
    where tasks are written, not only where Intake's notice is sent."""
    holders = [('closed', task) for task in data.get('closed_tasks') or []]
    holders += [('parked', task) for task in data.get('parked_tasks') or []]
    for kind, task in holders:
        if (not isinstance(task, dict) or task.get('id') == task_id
                or canonical_order(task.get('order'), root) != order):
            continue
        if kind == 'closed':
            raise ValueError(f"work order {order} already closed as task {task.get('id')}; "
                             'a closed order gets no new task')
        raise ValueError(f"work order {order} already has {kind} task {task.get('id')}; "
                         'continue that task instead of opening a second one')


def previous_order(task) -> str | None:
    return task.get('order') if isinstance(task, dict) else None


def check_revision(data: dict, expected: int | None) -> None:
    """TASK-STALE-01: a transition quoting an older revision is a stale observation and changes nothing.

    The token is optional (a call without it behaves as before). `objectives.py status` and the output
    of every task command give the current revision; the monitor's wake text does not.
    """
    if expected is not None and data.get('revision') != expected:
        raise ValueError(f"stale observation: the desk record is at revision {data.get('revision')}, not "
                         f'{expected}; read objectives.py status and retry with the current revision')


def recheck_package(root: Path, task: dict) -> None:
    """Resuming a parked task with a work order re-runs the full admission check (same hold texts as
    task --order). A task that recorded a package binding is held if the manifest is no longer the one
    bound at admission; a task parked before ECH-6 (no binding) has its binding recorded now."""
    if not isinstance(task.get('order'), str):
        return
    bound = task.get('package')
    evidence = admit_package(root, task['order'])
    if not isinstance(bound, dict):
        task['package'] = evidence
        return
    if evidence.get('manifest_sha256') != bound.get('manifest_sha256'):
        raise ValueError(f'{publication.HOLD_CHANGED} (the archive manifest is not the one bound at admission); '
                         'the parked task was not resumed')


def admit_package(root: Path, order: str) -> dict:
    """ECH-6 consume boundary: recompute the archived package and bind its manifest digest to the task.

    A changed, unbound (legacy), incomplete, "No", no-work or unarchived order is held: the
    admission is refused with the publication hold text and nothing is recorded.
    """
    match = re.fullmatch(r'work-orders/([0-9]{6,})/order\.md', order)
    if not match:
        raise ValueError('a task admits only a numbered work order (work-orders/NNNNNN/order.md)')
    hold, evidence = publication.admission_hold(root, match.group(1))
    if hold:
        raise ValueError(f'{hold}; the task was not admitted (see monitor.py --status order_flags)')
    return evidence


def set_task(root: Path, task_id: str, order: str | None, state: str | None,
             evidence: list[str], dependencies: list[str], close: bool, no_order: bool = False,
             expected_revision: int | None = None) -> dict:
    """Worker-owned task transition on the one Current Objectives record.

    A work-order path is recorded in one spelling (work-orders/NNNNNN/order.md), and a close must
    name the order it finishes, or say it had none, so the Worker queue advances past it.
    """
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', task_id or ''):
        raise ValueError('a task id of letters, digits, dot, dash or underscore is required')
    if not close and state not in TASK_STATES[:-1]:
        raise ValueError('use --state open or waiting, or --close to close an admitted task')
    if order and no_order:
        raise ValueError('use --order or --no-order, not both')
    if order:
        order = relative_value(canonical_order(order, root), 'the order path')
    evidence = [relative_value(item, 'evidence') for item in evidence]
    with serialized(root, '.objectives-lock.sqlite'):
        data = load(root)
        check_revision(data, expected_revision)
        current = data.get('current_task')
        closed_tasks = data.get('closed_tasks') or []
        already_closed = any(task.get('id') == task_id for task in closed_tasks)
        if already_closed:
            if close and not (order or evidence or dependencies or no_order):
                return {'revision': data['revision'], 'current_task': current, 'closed_tasks': len(closed_tasks)}
            raise ValueError('task is already closed; use a new id for new work')
        if current and current.get('id') != task_id:
            raise ValueError(f"task {current.get('id')} is still open; close it first, or park it if it is waiting")
        if not current and any(task.get('id') == task_id for task in data.get('parked_tasks') or []):
            raise ValueError('task is parked; use resume-parked to make it active again')
        if close and current is None:
            raise ValueError('no matching open task to close')
        # CTRL-01/02 (ECH-7): an owner STOP (owner_hold true or unknown, as the monitor and resume-parked
        # read it) admits nothing new. The admitted task may still checkpoint, park or close on its order.
        if data['run'].get('owner_hold') is not False and (
                current is None or (order and order != previous_order(current))):
            raise ValueError('owner STOP: owner hold in force or unknown; no new task or work order is admitted '
                             'until the owner starts the run again; nothing was changed')
        if current is None and timer_blocks_new_work(data.get('run')):
            raise ValueError('the owner run timer has passed its deadline; no new task is admitted '
                             'until the owner starts a new run')
        if order and order != previous_order(current) and timer_blocks_new_work(data.get('run')):
            raise ValueError('the owner run timer has passed its deadline; an open task cannot take a '
                             'different work order until the owner starts a new run')
        if order:
            refuse_second_task(data, task_id, order, root)
        package = None
        if order and not close and order != previous_order(current):
            package = admit_package(root, order)
        previous = current or {}
        task = {'id': task_id, 'order': order or previous.get('order'), 'state': 'closed' if close else state,
                'evidence': list(dict.fromkeys([*previous.get('evidence', []), *evidence])),
                'dependencies': dependencies or (previous.get('dependencies', []) if close else [])}
        if close and not task['order'] and not no_order:
            raise ValueError('this task has no work order recorded; close it with --order '
                             'work-orders/NNNNNN/order.md, or --no-order if it did not come from one')
        if close:
            missing = [item for item in task['evidence'] if not root.joinpath(*item.split('/')).exists()]
            if missing:
                raise ValueError('evidence named for this task does not exist in the desk: ' + ', '.join(missing)
                                 + '; write it first or name the files that hold the work; the task was not closed')
        if no_order:
            task['no_order'] = True
        if 'checkpoint' in previous and task['order'] == previous.get('order'):
            task['checkpoint'] = previous['checkpoint']
        if package is not None:
            task['package'] = package  # binding evidence recorded at admission
        elif 'package' in previous and task['order'] == previous.get('order'):
            task['package'] = previous['package']
        if close:
            data['closed_tasks'] = closed_tasks + [task]
            data['current_task'] = None
        else:
            data['current_task'] = task
        data['revision'] += 1
        write_json(root / RECORD, data, replace=True)
        return {'revision': data['revision'], 'current_task': data['current_task'],
                'closed_tasks': len(data['closed_tasks'])}


def file_hash(root: Path, relative: str) -> dict:
    parts = relative.split('/')
    if not valid_relative_parts(parts):
        raise ValueError('file outside reviewed hash scope')
    if parts == [RECORD] or (parts[0] == 'output' and len(parts) > 1) or (
            len(parts) > 2 and parts[0] == 'work-orders' and re.fullmatch(r'[0-9]{6,}', parts[1])):
        target = root.joinpath(*parts)
    else:
        raise ValueError('file outside reviewed hash scope')
    local_directory(target.parent)
    if not regular_file(target):
        raise ValueError('hash requires a regular workspace file')
    with target.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'path': relative, 'sha256': digest}


BOUNDARY_FILES = ('operator/OPERATOR.md', 'operator/SKILLS.md', 'operator/LESSONS.md')


def with_task_boundary(root, result):
    """Model-free task-boundary loader (Prompt 2): when a task is opened or changed on a desk
    that has the Operator files installed, the command's own output names them, so the reads
    happen at the boundary instead of depending on the Worker recalling a note at the end of
    its instructions. It grants nothing and changes no state."""
    files = [name for name in BOUNDARY_FILES if (root / name).is_file() and not (root / name).is_symlink()]
    if not files or not isinstance(result, dict) or not result.get('current_task'):
        return result
    return {**result, 'task_boundary': {
        'read_now': files,
        'note': ('Operator task boundary: read these with your file tools before working the task, '
                 'then load each procedure the menu says applies. This is a reminder, not a work order '
                 'or new authority.')}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='operator-selected existing desk root')
    actions = parser.add_subparsers(dest='action', required=True)
    init = actions.add_parser('init')
    init.add_argument('--objective', required=True)
    init.add_argument('--mode', choices=('rolling', 'finite'), required=True)
    actions.add_parser('status')
    from peer_inspection import ROLES, inspect_peer
    actions.add_parser('peer-status').add_argument('role', choices=ROLES)
    receipt = actions.add_parser('receipt')
    receipt.add_argument('role', choices=ROLES)
    receipt.add_argument('admission_id')
    task = actions.add_parser('task')
    task.add_argument('--id')
    task.add_argument('--order')
    task.add_argument('--state', choices=TASK_STATES)
    task.add_argument('--evidence', action='append', default=[])
    task.add_argument('--dependency', action='append', default=[])
    task.add_argument('--close', action='store_true')
    task.add_argument('--no-order', action='store_true', help='close a task that came from no work order')
    task.add_argument('--expect-revision', type=int,
                      help='refuse the transition unless the desk record is still at this revision')
    run = actions.add_parser('run')
    run.add_argument('--reason', required=True)
    run.add_argument('--session', help='enrolled native role session id setting run for authorized work')
    run.add_argument('--owner-input', help='reference to the owner input being carried out')
    worker_pause = actions.add_parser('pause')
    worker_pause.add_argument('--reason', required=True, help='what would let work resume')
    worker_pause.add_argument('--session', required=True, help='enrolled native Worker session id')
    save_checkpoint = actions.add_parser('checkpoint')
    save_checkpoint.add_argument('--id', required=True)
    save_checkpoint.add_argument('--next-step', required=True)
    save_checkpoint.add_argument('--session', required=True, help='enrolled native Worker session id')
    for name, text in (('park', 'set the waiting current task aside so a new order can be admitted'),
                       ('resume-parked', 'make a parked task the active task again')):
        command = actions.add_parser(name, help=text)
        command.add_argument('--id', required=True)
        command.add_argument('--session', required=True, help='enrolled native Worker session id')
        if name == 'resume-parked':
            command.add_argument('--expect-revision', type=int,
                                 help='refuse unless the desk record is still at this revision')
    actions.add_parser('stop').add_argument('--reason', required=True)
    actions.add_parser('hash').add_argument('path')
    args = parser.parse_args()
    try:
        root = local_directory(args.root.absolute())
        match args.action:
            case 'init': result = prepare(root, args.objective, args.mode)
            case 'status':
                result = load(root)
                timer = timer_state(result.get('run'))
                if timer['state'] != 'none':
                    result['run_timer'] = timer  # computed for display (phase, time left); not stored
            case 'peer-status': result = asyncio.run(inspect_peer(root, args.role))
            case 'receipt': result = asyncio.run(inspect_peer(root, args.role, args.admission_id))
            case 'task':
                if args.id:
                    result = set_task(root, args.id, args.order, args.state, args.evidence, args.dependency,
                                      args.close, args.no_order, args.expect_revision)
                    if not args.close:
                        result = with_task_boundary(root, result)
                else:
                    data = load(root)
                    result = {'revision': data['revision'], 'current_task': data['current_task'],
                              'parked_tasks': data.get('parked_tasks') or [],
                              'closed_tasks': len(data.get('closed_tasks') or [])}
            case 'stop': result = stop(root, args.reason)
            case 'pause': result = pause(root, args.reason, args.session)
            case 'checkpoint': result = checkpoint(root, args.id, args.next_step, args.session)
            case 'park': result = park(root, args.id, args.session)
            case 'resume-parked':
                result = with_task_boundary(root, resume_parked(root, args.id, args.session, args.expect_revision))
            case 'hash': result = file_hash(root, args.path)
            case 'run': result = resume(root, args.reason, args.session, args.owner_input)
        print(json.dumps(result))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
