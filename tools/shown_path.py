"""Console-only path display: never show the Windows user profile on screen.

shown_path(path, root=None) returns the path relative to root (the desk), else relative to the
current directory, else with the user profile prefix replaced by "~", else unchanged. Display only:
never use the result as data (CSV columns, JSON fields and file contents keep their real paths).
"""
import os
from pathlib import Path


def _under(path: Path, base) -> str | None:
    try:
        base = Path(os.path.abspath(base))
        rel = path.relative_to(base)
    except (ValueError, OSError):
        return None
    return rel.as_posix() or '.'


def shown_path(path, root=None) -> str:
    try:
        full = Path(os.path.abspath(path))
    except (OSError, ValueError, TypeError):
        return str(path)
    for base in (root, os.getcwd()):
        if base is None:
            continue
        rel = _under(full, base)
        if rel is not None:
            return rel
    home = os.path.expanduser('~')
    if home and home != '~':
        rel = _under(full, home)
        if rel is not None:
            return '~' if rel == '.' else '~/' + rel
    return full.as_posix()
