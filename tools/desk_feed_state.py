"""Small durable coordination for the Viewer's disposable work feeder.

Lives beside the desk. An epoch records each Stop; Start acknowledges that exact
Stop without erasing it. A batch from an older epoch can never resume sending.
"""
import json
import re
import time
import uuid
from pathlib import Path

BATCH_NAME = re.compile(r'batch-[A-Za-z0-9_-]+')
TERMINAL = ('finished', 'stopped', 'failed')


class StateError(ValueError):
    pass


def root(desk: Path) -> Path:
    desk = Path(desk).resolve()
    if not desk.name or desk.parent == desk:
        raise StateError('the desk has no parent folder for work batches')
    return desk.parent / (desk.name + '-work')


def read(path: Path, missing=None):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return missing
    except (OSError, ValueError) as exc:
        raise StateError(f'{path.name} cannot be read ({type(exc).__name__})') from None
    if not isinstance(value, dict):
        raise StateError(f'{path.name} must contain an object')
    return value


def write(path: Path, value: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    try:
        temporary.write_text(json.dumps(value, sort_keys=True) + '\n', encoding='utf-8')
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def epoch(desk: Path) -> str:
    row = read(root(desk) / 'stop.json')
    if row is None:
        return ''
    value = row.get('epoch')
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{32}', value):
        raise StateError('the feeder Stop epoch cannot be read')
    return value


def stopped(desk: Path) -> bool:
    current = epoch(desk)
    row = read(root(desk) / 'start.json')
    if row is None:
        return bool(current)
    value = row.get('epoch')
    if not isinstance(value, str) or (value and not re.fullmatch(r'[0-9a-f]{32}', value)):
        raise StateError('the feeder Start acknowledgment cannot be read')
    return value != current


def request_stop(desk: Path) -> str:
    value = uuid.uuid4().hex
    write(root(desk) / 'stop.json', {'epoch': value, 'at': time.time()})
    return value


def acknowledge_start(desk: Path, observed_epoch: str):
    # A newer STOP remains unmatched even if it arrives during the signed start.
    write(root(desk) / 'start.json', {'epoch': observed_epoch, 'at': time.time()})


def active(desk: Path):
    row = read(root(desk) / 'active.json')
    if row is None:
        return None
    if (not isinstance(row.get('batch'), str) or not BATCH_NAME.fullmatch(row['batch'])
            or type(row.get('count')) is not int or row['count'] < 1
            or not isinstance(row.get('epoch'), str)
            or (row['epoch'] and not re.fullmatch(r'[0-9a-f]{32}', row['epoch']))):
        raise StateError('the active work batch record cannot be read')
    folder = root(desk) / row['batch']
    if folder.resolve().parent != root(desk).resolve():
        raise StateError('the active work batch points outside the work folder')
    return dict(row, folder=folder)


def publish(desk: Path, folder: Path, count: int, admitted_epoch: str):
    if folder.resolve().parent != root(desk).resolve() or not BATCH_NAME.fullmatch(folder.name):
        raise StateError('the batch is outside this desk work folder')
    write(root(desk) / 'active.json', {'batch': folder.name, 'count': count,
                                     'epoch': admitted_epoch, 'created': time.time()})


def status(folder: Path, state: str, **fields):
    write(folder / 'status.json', {'state': state, 'at': time.time(), **fields})


def cancelled(desk: Path, admitted_epoch: str) -> str | None:
    try:
        if epoch(desk) != admitted_epoch or stopped(desk):
            return 'the Viewer stopped this work batch; it will not resume after Start'
    except StateError as exc:
        return str(exc)
    return None


def run_blocked(run: dict) -> str | None:
    import objectives
    if not isinstance(run, dict) or run.get('owner_hold') is not False:
        return 'the desk STOP flag is set or unknown'
    if objectives.timer_blocks_new_work(run) or objectives.timer_expired_by_timer(run):
        return 'the desk run timer has ended; Start work before sending another batch'
    if run.get('enabled') is not True and not objectives.idle_pause(run):
        return 'Run is off; Start work before sending another batch'
    return None


def workload(desk: Path) -> tuple[int, int]:
    """(pending actionable items, released items), using canonical queue and admission checks.

    The pending set joins inbox and approved Worker orders by item ID, so Intake
    moving an item does not make the backlog disappear or count it twice.
    Waiting/parked tasks and confirmed archived admission holds release capacity
    without changing their source records or the Worker's admission rules.
    """
    import objectives
    from local_files import is_redirected, publication
    from desk_view import complete_order, order_number
    desk = Path(desk).resolve()
    data = objectives.load(desk)

    def ids(name):
        folder = desk / name
        if not folder.is_dir() or folder.is_symlink() or folder.resolve().parent != desk:
            raise StateError(f'the {name} queue cannot be read')
        result = set()
        for entry in folder.iterdir():
            if re.fullmatch(r'[0-9]+', entry.name):
                if entry.is_symlink() or not entry.is_dir():
                    raise StateError(f'the {name} queue has an unreadable item')
                result.add(entry.name)
        return result

    closed = {number for task in data.get('closed_tasks', [])
              if isinstance(task, dict) and (number := order_number(task.get('order')))}
    parked = {number for task in data.get('parked_tasks', [])
              if isinstance(task, dict) and (number := order_number(task.get('order')))}
    inbox_items = ids('inbox')
    waiting = set(inbox_items)
    for number in ids('work-orders'):
        disposition = complete_order(desk, number)
        if disposition == 'unreadable':
            raise StateError('a Worker order cannot be read; waiting before sending more work')
        if disposition == 'yes':
            waiting.add(number)
    task = data.get('current_task')
    current = order_number(task.get('order')) if isinstance(task, dict) else None
    if current:
        if task.get('state') == 'open':
            waiting.add(current)
        elif task.get('state') == 'waiting':
            parked.add(current)
    terminal = closed | ids('no-work')
    held = set()
    originals = desk / 'originals'
    candidates = waiting - terminal - parked - inbox_items - {current}
    for number in candidates:
        archive = originals / number
        if (is_redirected(originals) or is_redirected(archive)
                or originals.exists() and (not originals.is_dir() or originals.resolve().parent != desk)):
            raise StateError('the archived order source cannot be verified; waiting before sending more work')
        if not archive.exists():
            continue  # an unpublished order still reserves capacity; unarchived is not a release
        if not archive.is_dir() or archive.resolve().parent != originals.resolve():
            raise StateError('the archived order source cannot be verified; waiting before sending more work')
        try:
            hold, _ = publication.admission_hold(desk, number)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            raise StateError('an archived order cannot be qualified; waiting before sending more work') from None
        if hold is None:
            continue
        # Match the monitor's explicit admission holds, only after confirming this archive exists.
        if hold == publication.HOLD_UNARCHIVED or not isinstance(hold, str) or not hold.startswith(('held:', 'unbound')):
            raise StateError('an archived order cannot be qualified; waiting before sending more work')
        held.add(number)
    return len(waiting - terminal - parked - held), len(terminal | parked | held)
