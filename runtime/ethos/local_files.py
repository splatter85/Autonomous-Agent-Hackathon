"""Local filesystem primitives for the staged ETHOS desk."""
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path


def is_redirected(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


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


def has_complete_order(path: Path) -> bool:
    if is_redirected(path.parent) or not regular_file(path):
        return False
    last = b''
    with path.open('rb') as stream:
        for last in stream:
            pass
    return last.rstrip(b'\r\n') == b'END OF ORDER'


@contextmanager
def serialized(root: Path, lock_name: str):
    """Take an OS-released SQLite write lock; state lives in the published files."""
    lock = root / lock_name
    if lock.exists() and not regular_file(lock) or is_redirected(lock):
        raise ValueError('unexpected lock path')
    db = sqlite3.connect(lock, timeout=15)
    try:
        db.execute('BEGIN IMMEDIATE')
        yield
        db.commit()
    finally:
        db.close()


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
            scratch.replace(path)
        finally:
            scratch.unlink(missing_ok=True)
