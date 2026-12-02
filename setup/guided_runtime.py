"""Report a usable Python GUI interpreter without a visible window."""
from pathlib import Path
import sys


def console_python():
    executable = Path(sys.executable)
    return executable.with_name('python.exe') if executable.name.lower() == 'pythonw.exe' else executable


def powershell_python():
    return "& '" + str(console_python()).replace("'", "''") + "'"


def main(console=False, require_gui=False):
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if sys.version_info < (3, 12) or sys.maxsize <= 2**32:
        return 1
    if console and not require_gui:
        print(console_python())
        return 0
    if not pythonw.is_file():
        return 1
    try:
        import tkinter
    except (ImportError, OSError):
        return 1
    try:
        interpreter = tkinter.Tcl()  # Initialize Tcl without displaying a window.
        if not interpreter.eval("info patchlevel"):
            return 1
        # Tcl-only installs can pass Tcl() while missing Tk's own runtime files.
        # Create, withdraw and destroy a root before entering an event loop.
        gui = tkinter.Tk()
        try:
            gui.withdraw()
            if not gui.tk.call("package", "present", "Tk"):
                return 1
        finally:
            gui.destroy()
    except (tkinter.TclError, OSError, RuntimeError):
        return 1
    print(console_python() if console else pythonw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(console=sys.argv[1:] in (["--console"], ["--guided-console"]),
                          require_gui=sys.argv[1:] == ["--guided-console"]))
