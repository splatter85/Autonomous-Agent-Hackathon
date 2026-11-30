"""Plain desk paths and the completion check shared by roles and the collector."""

import os
from pathlib import Path
import stat


_DEVICES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {
    prefix + digit for prefix in ("COM", "LPT") for digit in "123456789¹²³"
}


def item_number(value):
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
        raise ValueError("item number must contain ASCII digits only")
    return value


def reserved_calendar_path(parts):
    """The calendar area can change only through an authorized booking operation."""
    return len(parts) >= 2 and tuple(part.casefold() for part in parts[:2]) == ("output", "calendar")


def safe_path(root, parts, *, directory=False):
    """Check a plain path inside broker-owned directories."""
    for part in parts:
        if (not part or part.endswith((" ", "."))
                or any(ord(char) < 32 or char in '<>:"/\\|?*' for char in part)
                or part.split(".", 1)[0].rstrip().upper() in _DEVICES):
            raise ValueError("invalid Windows path component")
    root = Path(root).absolute()
    current = Path(root.anchor)
    root_parts = root.parts[1:]
    components = (*root_parts, *parts)
    for index, part in enumerate(components):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        attributes = getattr(info, "st_file_attributes", 0)
        if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("links and reparse points are not allowed")
        if index < len(components) - 1 or directory:
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("path component is not a directory")
        elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("path must be a regular file with one name")
        if os.name == "nt" and index >= len(root_parts):
            if current.resolve(strict=True).name.casefold() != part.casefold():
                raise ValueError("alternate filesystem names are not allowed")
    return current


def parse_order_decision(content):
    lines = content.splitlines()
    if lines and lines[0] in ("Work requested: yes", "Work requested: no") and lines[-1] == "END OF ORDER":
        return lines[0]
    return None


def order_decision(runtime, number):
    parts = ("work-orders", item_number(number), "order.md")
    try:
        path = safe_path(runtime, parts)
        return parse_order_decision(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # An unusable marker must never commit an order or archive an original.
        return None
