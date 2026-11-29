"""Local filesystem primitives for the staged ETHOS desk."""
import json
import os
import sqlite3
import re
import stat
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path


def _load_publication():
    """The publication rules live with the Intake plugin, which is copied alone into its profile;
    the checkout's spool, monitor and objectives load that one file so they share its rules."""
    import importlib.util
    import sys
    name = 'ethos_intake_publication'
    if name not in sys.modules:
        source = Path(__file__).resolve().parent / 'plugins' / 'ethos-intake-scope' / 'publication.py'
        spec = importlib.util.spec_from_file_location(name, source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[name] = module
    return sys.modules[name]


publication = _load_publication()
has_complete_order = publication.has_complete_order
order_predates_capture = publication.order_predates_capture
order_header = publication.order_header


def is_redirected(path: Path) -> bool:
    if path.is_symlink():
        return True
    junction = getattr(path, 'is_junction', None)
    if junction:
        return junction()
    # Path.is_junction is Python 3.12+. The Hermes host that loads the role-scope plugin (and through
    # it owner_controls) runs 3.11, so read the reparse-point flag directly there.
    try:
        return bool(getattr(path.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return False


def local_directory(path: Path, *, create: bool = False) -> Path:
    if any(is_redirected(part) for part in (path, *path.parents)):
        raise ValueError(f'redirected workspace path: {path.name}')
    if create:
        path.mkdir(exist_ok=True, parents=True)
    if not path.is_dir():
        raise ValueError(f'not a workspace directory: {path.name}')
    return path


def regular_file(path: Path) -> bool:
    return not is_redirected(path) and path.is_file()


@contextmanager
def serialized(root: Path, lock_name: str, timeout: float = 15):
    """Take an OS-released SQLite write lock; state lives in the published files."""
    lock = root / lock_name
    if lock.exists() and not regular_file(lock) or is_redirected(lock):
        raise ValueError('unexpected lock path')
    db = sqlite3.connect(lock, timeout=timeout)
    try:
        db.execute('BEGIN IMMEDIATE')
        yield
        db.commit()
    finally:
        db.close()


class LockBusy(RuntimeError):
    pass


@contextmanager
def process_lock(path: Path):
    """Hold an OS-released lock for a process's lifetime; LockBusy if another process holds it."""
    if is_redirected(path) or (path.exists() and not regular_file(path)):
        raise ValueError('unexpected lock path')
    db = sqlite3.connect(path, timeout=0)
    try:
        try:
            db.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise LockBusy(path.name) from exc
            raise
        yield
    finally:
        db.close()


def lock_held(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        with process_lock(path):
            return False
    except LockBusy:
        return True


ORDER_PATH = re.compile(r'work-orders/([0-9]{6,})/order\.md')


def canonical_order(value, root: Path | None = None):
    """The one recorded spelling of a work-order path, or the value unchanged if it is not one."""
    if not isinstance(value, str):
        return value
    text = value.strip().replace('\\', '/')
    if root is not None:
        base = str(root).replace('\\', '/').rstrip('/') + '/'
        if os.path.normcase(text[:len(base)]) == os.path.normcase(base):
            text = text[len(base):]
    while text.startswith('./'):
        text = text[2:]
    if re.fullmatch(r'[0-9]{6,}', text):
        return f'work-orders/{text}/order.md'
    match = ORDER_PATH.fullmatch(text)
    return f'work-orders/{match.group(1)}/order.md' if match else value


REPLACE_TRIES, REPLACE_PAUSE = 6, 0.25


def replace_file(scratch: Path, path: Path) -> None:
    """Windows refuses a replace while another process has the target open: retry briefly."""
    for attempt in range(REPLACE_TRIES):
        try:
            scratch.replace(path)
            return
        except PermissionError:
            if attempt == REPLACE_TRIES - 1:
                raise
            time.sleep(REPLACE_PAUSE * (attempt + 1))


def write_json(path: Path, value: dict, *, replace: bool = False):
    data = (json.dumps(value, ensure_ascii=True, indent=2) + '\n').encode('utf-8')
    if not replace:
        with path.open('xb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.objectives-', delete=False) as stream:
        scratch = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            replace_file(scratch, path)
        finally:
            scratch.unlink(missing_ok=True)
