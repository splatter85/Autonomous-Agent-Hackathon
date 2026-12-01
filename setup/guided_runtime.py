"""Report the path to a usable Python GUI process; never open a window."""
from pathlib import Path
import sys


def main():
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if sys.version_info < (3, 12) or sys.maxsize <= 2**32 or not pythonw.is_file():
        return 1
    try:
        import tkinter
    except (ImportError, OSError):
        return 1
    try:
        interpreter = tkinter.Tcl()  # Initialize Tcl without displaying a window.
        if not interpreter.eval("info patchlevel"):
            return 1
    except (tkinter.TclError, OSError, RuntimeError):
        return 1
    print(pythonw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
