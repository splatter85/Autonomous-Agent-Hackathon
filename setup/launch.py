"""Launch Desk: one double click starts the desk and opens the Viewer in its own window.

  pythonw -B setup/launch.py --desk DESK [--compose-project NAME] [--permissions full|standard]
                             [--no-mailpit] [--port N]
  pythonw -B setup/launch.py --desk DESK --stop

Setup.cmd makes two shortcuts in the desk folder (and, with --desktop-shortcut only, on the Desktop):
"Launch Desk" and "Stop Desk" use a helper installed under DESK/.launch so the shortcuts survive a
checkout move, then run these commands with pythonw.

Start, in order; everything already running is reused, never doubled:
  0. refuses the machine's live receiving desk (by folder name or its Mailpit ports);
  1. Mailpit: the dedicated sandbox named by DESK/mail.json, portable or from an older Compose setup,
     which reuses a running one and refuses another desk's mailbox exactly as Setup does;
  2. the Hermes gateways (`hermes [-p PROFILE] gateway ensure`), as enroll.py does;
  3. the Viewer: tools/desk_view.py --serve on loopback port VIEWER_PORT with --mailpit from mail.json;
     one this launcher started for this desk (same pid and process start time) is reused;
  4. waits until the Viewer answers, then opens it in its own app window: Microsoft Edge with --app and a
     profile folder inside the desk (DESK/.viewer-window), so it has its own window and taskbar entry.
     Without Edge the default browser opens it, and a message says so;
  5. the desk itself: when the inbox watcher and monitor already run, nothing more is started; otherwise
     setup/start.py's own steps run (enrollment reused, read back, one watcher and one monitor). A desk that
     is working is not waited on: the Viewer shows it.
A second launcher while one is still starting does nothing but say so.

Closing the Viewer window stops nothing. Stop Desk (--stop) asks first, then signs the owner STOP with the
existing owner control (runtime/ethos/owner_controls.py sign-control --action stop); the monitor applies
it and the Viewer shows "Stopped by owner". Only a signed start releases it.

Setup records the environment the desk was made with (HERMES_HOME, ETHOS_OWNER_HOME, HERMES_GATEWAY_LOCK_DIR,
HERMES_BIN, AGENTWARE_COMPOSE_PROJECT, when set) in DESK/.launch/env.json; a double click, which has none of
them, applies them first. A launcher run from a wrapper that sets them records them the same way.

Progress, failures and step times ("time Mailpit: 2.1 s ok") go to DESK/.launch/launch.log; a failure also shows a short message box with the next
step, and a finished start shows "Desk ready" with the Run state and, when Run is off, the sign-start command.
No key or secret is written. Prose shows the Windows user folder as "~"; pasteable commands use
command_path (relative to the repository folder, the launcher's working folder, else the full path).
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
sys.path.insert(0, str(REPO / 'setup'))
from shown_path import command_path, shown_path  # noqa: E402
import desk_shortcut  # noqa: E402

DISPLAY_NAME = 'Launch Desk'  # the product name is not chosen yet: rename here only
STOP_NAME = 'Stop Desk'
ICON = REPO / 'tools' / 'desk-launch.ico'  # same picture as desk.ico (the Viewer favicon); see make_desk_icon.py
STOP_ICON = REPO / 'tools' / 'desk-stop.ico'
VIEWER_PORT = 8770  # fixed, so the window keeps one address; not desk_view's manual default 8765
LAUNCH_DIR = '.launch'  # DESK/.launch: launch.log, launch.lock, viewer.json
WINDOW_DIR = '.viewer-window'  # DESK/.viewer-window: the Viewer window's own Edge profile
VIEWER_WAIT = 30
LOG_LIMIT = 512 * 1024
DESK_MAILBOX = 'receiving-desk@agentware.local'
LIVE_DESK_NAMES = ('agentware-v15-receiving',)  # the live desk's folder name (matched by name, not by path)
LIVE_PORTS = (57394, 57395)  # the live desk's Mailpit SMTP and HTTP ports

MB_OK, MB_YESNO, MB_ICONERROR, MB_ICONQUESTION, MB_ICONINFO, MB_DEFBUTTON2 = 0x0, 0x4, 0x10, 0x20, 0x40, 0x100
IDOK, IDYES, IDNO = 1, 6, 7
LOCK_HELD = (13, 36)  # EACCES, EDEADLOCK: msvcrt.locking on a region another process holds
ENV_KEYS = ('HERMES_HOME', 'ETHOS_OWNER_HOME', 'HERMES_GATEWAY_LOCK_DIR', 'HERMES_BIN', 'AGENTWARE_COMPOSE_PROJECT')
STOP_WAIT = 15  # seconds Stop Desk waits for the monitor to apply the signed STOP


class LaunchError(Exception):
    def __init__(self, step, problem, action):
        super().__init__(problem)
        self.step, self.problem, self.action = step, problem, action


# --- plain words, no user folder ------------------------------------------------------------------

def scrub(text) -> str:
    """User-facing text: the user folder becomes "~" and any other C:/Users/NAME becomes C:/Users/<user>."""
    text = str(text)
    home = os.path.expanduser('~')
    if home and home != '~':
        for form in {home, home.replace('\\', '/'), home.replace('/', '\\')}:
            text = re.sub(re.escape(form), '~', text, flags=re.IGNORECASE)
    return re.sub(r'(?i)\b([a-z]:[\\/]+users[\\/]+)(?!public\b)[^\\/\s"\'<>]+', r'\1<user>', text)


class Log:
    """DESK/.launch/launch.log, appended, kept small; every line scrubbed."""

    def __init__(self, desk: Path):
        self.path = desk / LAUNCH_DIR / 'launch.log'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(OSError):
            if self.path.stat().st_size > LOG_LIMIT:
                self.path.unlink()

    def __call__(self, text):
        self.raw(scrub(text))

    def raw(self, text):
        """As written: setup/start.py's own output, whose prose already uses shown_path and whose pasteable
        commands use command_path (scrubbing would turn them into "~" paths no shell can run)."""
        stamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with open(self.path, 'a', encoding='utf-8', errors='replace') as handle:
            for line in str(text).splitlines() or ['']:
                handle.write(f'{stamp}  {line}\n')


def message(text, title=DISPLAY_NAME, flags=MB_OK | MB_ICONINFO, command=None) -> int:
    """A Windows message box: the text scrubbed, then `command` (a pasteable command) as it is. Returns the
    button pressed. When no box can be shown, it prints and answers a question with No (IDNO): nothing is
    ever confirmed without a press of Yes."""
    text = scrub(text) + (f'\n\n{command}' if command else '')
    try:
        import ctypes
        pressed = ctypes.windll.user32.MessageBoxW(None, text, title, flags | 0x10000)  # MB_SETFOREGROUND
        if pressed:
            return pressed
    except (ImportError, AttributeError, OSError):
        pass
    print(f'{title}: {text}', file=sys.stderr)
    return IDNO if flags & 0xF == MB_YESNO else IDOK


# --- the environment the desk was made with ------------------------------------------------------

def env_path(desk: Path) -> Path:
    return desk / LAUNCH_DIR / 'env.json'


def read_env(desk: Path) -> dict:
    try:
        found = json.loads(env_path(desk).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in found.items() if k in ENV_KEYS and isinstance(v, str) and v} if isinstance(found, dict) else {}


def record_env(desk: Path, environ=None) -> dict:
    """Write the set ENV_KEYS of `environ` (default: this process) to DESK/.launch/env.json."""
    environ = os.environ if environ is None else environ
    values = {k: environ[k] for k in ENV_KEYS if environ.get(k)}
    desk_shortcut.atomic(env_path(desk), (json.dumps(values, indent=2) + '\n').encode('utf-8'))
    return values


def apply_env(desk: Path, environ=None) -> list[str]:
    """Apply DESK/.launch/env.json: the desk's own record wins over whatever this process inherited.

    A double click inherits the Windows user environment, which may name another Hermes home (a machine-wide
    HERMES_HOME set for the owner's live Hermes); the desk's sessions live where the desk was made, so the
    record wins (seen on a real run: an inherited HERMES_HOME pointed a disposable desk's launch at the live
    home). The file is written by Setup, or once here when it is missing (a first launch from a wrapper); it is
    never rewritten from an inherited environment. Unrecorded managed keys are cleared. Returns changed keys."""
    environ = os.environ if environ is None else environ
    try:
        saved = json.loads(env_path(desk).read_text(encoding='utf-8'))
    except FileNotFoundError:
        if (desk / 'role-bindings.json').exists():
            raise LaunchError('Desk environment', 'this enrolled desk has lost its saved launch environment',
                              'verify the original Hermes and owner paths before repairing this desk') from None
        record_env(desk, environ)
        return []
    except (OSError, ValueError) as exc:
        raise LaunchError('Desk environment', 'the saved launch environment could not be read',
                          'repair the saved settings for this desk before proceeding') from exc
    if not isinstance(saved, dict) or any(key in ENV_KEYS and (not isinstance(value, str) or not value)
                                         for key, value in saved.items()):
        raise LaunchError('Desk environment', 'the saved launch environment is invalid',
                          'repair the saved settings for this desk before proceeding')
    applied = [key for key in ENV_KEYS if environ.get(key) != saved.get(key)]
    for key in applied:
        if key in saved:
            environ[key] = saved[key]
        else:
            environ.pop(key, None)
    return applied


# --- the Viewer and its window --------------------------------------------------------------------

def viewer_base(port: int) -> str:
    return f'http://127.0.0.1:{port}'


def viewer_url(port: int) -> str:
    return viewer_base(port) + '/prototype/'


def viewer_argv(desk: Path, port: int, mailpit: str | None, viewer: str | None = None,
                viewer_current: str | None = None) -> list[str]:
    import start
    selection = ['--viewer-current', str(viewer_current)] if viewer_current else (['--viewer', str(viewer)] if viewer else [])
    return ([start.console_python(), '-B', str(REPO / 'tools' / 'desk_view.py'), '--root', str(desk), '--serve',
             '--control', '--port', str(port)] + (['--mailpit', mailpit] if mailpit else [])
            + selection)


def primary_work_area():
    """Primary monitor's work area, excluding taskbar, in the window's coordinates."""
    try:
        from ctypes import WinDLL, byref
        from ctypes.wintypes import RECT
        area = RECT()
        if WinDLL('user32').SystemParametersInfoW(0x0030, 0, byref(area), 0):
            return area.left, area.top, area.right, area.bottom
    except (ImportError, OSError, AttributeError):
        pass
    return None


def centered_viewer_bounds(area):
    if area is None:
        return None
    left, top, right, bottom = area
    available_width, available_height = right-left, bottom-top
    if available_width < 100 or available_height < 100:
        return None
    maximum_width, maximum_height = ((1984, 1116) if available_width >= 2100 and available_height >= 1200
                                     else (1920, 1080))
    width = min(maximum_width, available_width-60)
    height = min(maximum_height, available_height-60)
    return left+(available_width-width)//2, top+(available_height-height)//2, width, height


def window_argv(edge: str, url: str, desk: Path) -> list[str]:
    args = [edge, f'--app={url}', f'--user-data-dir={desk / WINDOW_DIR}', '--no-first-run',
            '--no-default-browser-check', '--disable-extensions', '--disable-sync',
            '--disable-component-extensions-with-background-pages']
    bounds = centered_viewer_bounds(primary_work_area())
    if bounds:
        x,y,w,h = bounds
        args += [f'--window-position={x},{y}', f'--window-size={w},{h}']
    return args


def edge_candidates(env=None) -> list[str]:
    env = os.environ if env is None else env
    found = []
    for var in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA'):
        if env.get(var):
            found.append(str(Path(env[var]) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe'))
    return found


def find_edge(env=None, which=shutil.which, is_file=os.path.isfile) -> str | None:
    """msedge.exe on PATH, in the registry's App Paths, or in its usual install folders; None if absent."""
    hit = which('msedge')
    if hit:
        return hit
    try:
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            with contextlib.suppress(OSError):
                with winreg.OpenKey(hive, r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe') as key:
                    value = winreg.QueryValue(key, None)
                    if value and is_file(value):
                        return value
    except ImportError:
        pass
    return next((path for path in edge_candidates(env) if is_file(path)), None)


def open_window(url: str, desk: Path, edge_finder=find_edge, popen=subprocess.Popen, browser=webbrowser.open) -> str:
    """'edge' when the app launch was requested, 'browser' when the browser fallback was requested. Neither proves a window appeared."""
    edge = edge_finder()
    if edge:
        (desk / WINDOW_DIR).mkdir(parents=True, exist_ok=True)
        try:
            popen(window_argv(edge, url, desk), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                  stderr=subprocess.DEVNULL, close_fds=True)
            return 'edge'
        except OSError:
            pass
    browser(url)
    return 'browser'


def _get(url: str, timeout: float = 1.5):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    # A localhost identity check must never be satisfied by (or contact) another endpoint.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    return opener.open(url, timeout=timeout)


def viewer_answers(port: int) -> bool:
    """A desk view answers on this port (its own Server header on the static page)."""
    try:
        with _get(viewer_url(port) + 'index.html') as reply:
            return reply.status == 200 and (reply.headers.get('Server') or '').startswith('desk-view')
    except (OSError, ValueError):
        return False


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def process_started(pid) -> int | None:
    """The creation time (FILETIME ticks) of a running process, else None (exited, absent or unreadable).

    Stored beside the pid, it tells this launcher's Viewer apart from a later process that reuses the pid."""
    if type(pid) is not int or pid <= 0:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:  # STILL_ACTIVE
                return None
            created, ended, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
            if not kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(ended),
                                          ctypes.byref(kernel_time), ctypes.byref(user_time)):
                return None
            return (created.dwHighDateTime << 32) | created.dwLowDateTime
        finally:
            kernel.CloseHandle(handle)
    except (ImportError, AttributeError, OSError):
        return None


def record_path(desk: Path) -> Path:
    return desk / LAUNCH_DIR / 'viewer.json'


def read_record(desk: Path) -> dict:
    try:
        found = json.loads(record_path(desk).read_text(encoding='utf-8'))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def spawn_hidden(desk: Path, name: str, argv: list[str]) -> int:
    """setup/start.py's own hidden spawn (output in DESK/.start/NAME.log)."""
    import start
    return start.Start.spawn(SimpleNamespace(desk=desk), name, argv)


def fixed_viewer_manifest(root: str | None) -> dict | None:
    if root is None:
        return None
    manifest = Path(root) / 'viewer-release.json'
    try:
        package = REPO / 'contest-release.json'
        sealed = package.exists() and Path(root).resolve() == (REPO / 'visualizer').resolve()
        if not manifest.exists():
            if sealed:
                raise ValueError('sealed Viewer manifest is missing')
            return None
        from viewer_current import FixedViewer
        fixed = FixedViewer(Path(root))
        if sealed:
            if package.stat().st_size > 4_000_000:
                raise ValueError('contest manifest too large')
            expected = json.loads(package.read_bytes())
            if (expected.get('profile') != 'agentdesk.contest-release.v1'
                    or expected.get('sourceCommit') != fixed.commit
                    or expected.get('viewerManifestSha256') != fixed.digest):
                raise ValueError('package and Viewer release pins differ')
        fixed.audit()
        return {'commit': fixed.commit, 'sha256': fixed.digest}
    except (OSError, ValueError, AttributeError) as error:
        raise LaunchError('Viewer export', 'the fixed export manifest cannot be verified',
                          'select the original verified export; do not replace files in a running export') from error


def serving_fixed_pin(port: int, pin: dict) -> bool:
    """Prove what the responding server actually serves, not just what its old PID file said."""
    url = viewer_url(port) + 'index.html'
    try:
        with _get(url) as reply:
            if (reply.status != 200 or reply.geturl() != url
                    or not (reply.headers.get('Server') or '').startswith('desk-view')
                    or reply.headers.get('X-Workshop-Viewer-Commit') != pin['commit']):
                return False
            # FixedViewer inserts its manifest digest into the entry's first <base> element.
            match = re.search(rb'<base href="/viewer-runtime/[A-Za-z0-9_-]+/([a-f0-9]{64})/prototype/">',
                              reply.read(16384))
            return match is not None and match[1].decode('ascii') == pin['sha256']
    except (OSError, ValueError, KeyError):
        return False


def owns_viewer_listener(pid: int, port: int) -> bool:
    """Cross-check the launcher PID against the IPv4 loopback LISTEN socket; fail closed."""
    try:
        import ctypes
        from ctypes import wintypes
        import struct
        size = wintypes.ULONG()
        table = ctypes.WinDLL('iphlpapi').GetExtendedTcpTable
        # AF_INET, TCP_TABLE_OWNER_PID_LISTENER. Each MIB_TCPROW_OWNER_PID is six DWORDs.
        if table(None, ctypes.byref(size), False, socket.AF_INET, 3, 0) != 122:
            return False
        if not 4 <= size.value <= 16 * 1024 * 1024:
            return False
        data = ctypes.create_string_buffer(size.value)
        if table(data, ctypes.byref(size), False, socket.AF_INET, 3, 0):
            return False
        buf = data.raw
        n, = struct.unpack_from('<I', buf)
        if n > (len(buf)-4)//24:
            return False
        match = [owner for state,addr,encoded,_,_,owner in struct.iter_unpack('<6I', buf[4:4+24*n])
                 if state == 2 and addr == 0x0100007f and socket.ntohs(encoded & 65535) == port]
        return match == [pid]
    except (AttributeError, OSError, ValueError):
        return False


def checkout_matches_recorded_export(root: str, recorded: str, pin: dict) -> bool:
    """A source checkout has no release manifest. Prove its exact runtime closure against the sealed export."""
    from viewer_current import FixedViewer, read_bounded, require_plain
    try:
        folder, old = Path(root), Path(recorded)
        if folder.resolve() != (REPO / 'visualizer').resolve() or not old.is_absolute() or old.drive.startswith('\\\\'):
            return False
        require_plain(folder, directory=True)
        release = FixedViewer(old)
        if pin != {'commit': release.commit, 'sha256': release.digest}:
            return False
        _, manifest, digest = release.current()
        files = manifest['files']
        listed = read_bounded(folder / 'release-files.txt', 128000).decode().splitlines()
        if len(files) > 1024 or set(files) != {line.strip() for line in listed if line.strip() and not line.startswith('#')}:
            return False
        for name in files:
            release.asset(name, (folder, manifest, digest))
        return True
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return False


def serving_desk_identity(port: int, desk: Path) -> bool:
    """Match the listener's already-public opaque desk scope, not a copied local receipt."""
    from desk_view import SETUP_PATH, SOURCE, PRODUCER
    url = viewer_base(port) + SETUP_PATH
    try:
        info = desk.stat()
        identity = (f'{os.path.normcase(str(desk.resolve()))}|{info.st_dev}|{info.st_ino}|'
                    f'{getattr(info, "st_birthtime_ns", "")}')
        tag = hashlib.sha256(identity.encode()).hexdigest()[:24]
        with _get(url) as reply:
            if reply.status != 200 or reply.geturl() != url:
                return False
            raw = reply.read(4097)
            if len(raw) > 4096:
                return False
        data = json.loads(raw)
        scope = data['scope']
        run = scope.get('run')
        return (data.get('enabled') is True and data.get('producer') == PRODUCER
                and scope.get('source') == SOURCE and isinstance(run, str)
                and re.fullmatch(rf'hd-{tag}-g[0-9a-f]{{16}}', run) is not None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def expected_shared_pin(root: str) -> dict:
    from viewer_current import CurrentViewer
    try:
        _, manifest, digest = CurrentViewer(Path(root)).current()
        return {'commit': manifest['sourceCommit'], 'sha256': digest}
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise LaunchError('Viewer export', 'the shared Viewer release pointer cannot be verified',
                          'use the original verified releases folder without changing the running desk') from error


def ensure_viewer(desk: Path, port: int, mailpit: str | None, log, spawn=None, answers=viewer_answers,
                  free=port_free, started=process_started, wait=VIEWER_WAIT, sleep=time.sleep,
                  viewer: str | None = None, viewer_current: str | None = None, served_pin=serving_fixed_pin,
                  owns_listener=owns_viewer_listener, served_desk=serving_desk_identity) -> str:
    """Start/reuse only a verified PID, exact desk, and (when present) release pin."""
    if spawn is None:
        spawn = lambda name, argv: spawn_hidden(desk, name, argv)
    record = read_record(desk)
    old_pid, old_started, old_port = (record.get(k) for k in ('pid', 'started', 'port'))
    current_root = str(Path(viewer_current).resolve()) if viewer_current else None
    fixed_root = str(Path(viewer or REPO / 'visualizer').resolve()) if not current_root else None
    manifest_pin = fixed_viewer_manifest(fixed_root)
    fixed_pin_required = bool(viewer) or manifest_pin is not None
    active = (type(old_pid) is int and old_pid > 0 and type(old_started) is int and old_started > 0
              and started(old_pid) == old_started)
    preview = ('leave the running desk alone. To see THIS build without replacing it, open a '
               'terminal in this setup folder and run:\n'
               f'python tools/desk_view.py --serve --open-preview --port 0 --root "{desk}"\n'
               'If no window opens, open the printed localhost address followed by /prototype/. This extra Viewer '
               'is read-only. Ctrl+C in that terminal closes only the preview.')

    def wrong_release():
        return LaunchError('Viewer', 'the active Viewer uses a different or unverified release selection', preview)

    def verify_listener(pid, since, expect):
        if started(pid) != since or not owns_listener(pid, port):
            raise LaunchError('Viewer', f'port {port} answered, but its listener does not belong to this launch',
                              'leave the existing listener alone; do not close or control it. ' + preview)
        if expect and not served_pin(port, expect):
            raise wrong_release()
        if not served_desk(port, desk) or started(pid) != since or not owns_listener(pid, port):
            raise LaunchError('Viewer', 'the answering Viewer could not prove it serves this exact desk',
                              'leave the existing listener alone and check the desk path. ' + preview)

    if active and old_port != port:
        raise LaunchError('Viewer', f'this desk already has a Viewer process on recorded port {old_port}',
                          'keep the existing viewer port, or close only the verified Viewer before choosing a new one')
    if answers(port):
        if not active:
            raise LaunchError('Viewer', f'port {port} already serves a Viewer that this launcher did not start '
                              '(another desk, or one started by hand)', preview)
        recorded_root = record.get('viewer_current')
        fixed_mismatch = record.get('viewer') != fixed_root if 'viewer' in record else fixed_pin_required
        manifest_mismatch = record.get('viewer_manifest') != manifest_pin
        effective_pin = manifest_pin
        if (fixed_mismatch and recorded_root is None and current_root is None
                and isinstance(record.get('viewer'), str) and manifest_pin and not manifest_mismatch):
            # Same sealed content in two extraction folders is safe only after the serving proof below.
            fixed_mismatch = False
        elif (fixed_mismatch and not current_root and not recorded_root and manifest_pin is None
              and isinstance(record.get('viewer_manifest'), dict) and isinstance(record.get('viewer'), str)
              and checkout_matches_recorded_export(fixed_root, record['viewer'], record['viewer_manifest'])):
            fixed_mismatch = manifest_mismatch = False
            effective_pin = record['viewer_manifest']
        if recorded_root != current_root or fixed_mismatch or manifest_mismatch:
            raise wrong_release()
        if current_root:
            effective_pin = expected_shared_pin(current_root)
        verify_listener(old_pid, old_started, effective_pin)
        log(f'Verified Viewer already running on {viewer_base(port)} (pid {old_pid}); reused')
        return 'reused'
    if active:
        raise LaunchError('Viewer', 'this desk already has a Viewer process, but it has not answered yet',
                          'check .start/viewer.log; do not launch a second copy')
    if not free(port):
        raise LaunchError('Viewer', f'loopback port {port} is in use by another program', preview)
    effective_pin = expected_shared_pin(current_root) if current_root else manifest_pin
    pid = spawn('viewer', viewer_argv(desk, port, mailpit, viewer, current_root))
    since = started(pid)
    if since is None:
        raise LaunchError('Viewer', 'the Viewer exited as soon as it started or its process could not be verified',
                          'read .start/viewer.log in the desk folder')
    # Keep evidence even when bind/proof fails. A concurrent foreign server must not be opened.
    desk_shortcut.atomic(record_path(desk), json.dumps({'pid': pid, 'port': port, 'started': since, 'at': time.time(),
                                                       'viewer_current': current_root, 'viewer': fixed_root,
                                                       'viewer_manifest': manifest_pin}).encode('utf-8'))
    log(f'started Viewer process (pid {pid}) on {viewer_base(port)}; verifying its listener')
    deadline = time.monotonic() + wait
    while not answers(port):
        if started(pid) != since:
            raise LaunchError('Viewer', 'the Viewer exited as soon as it started',
                              'read .start/viewer.log in the desk folder')
        if time.monotonic() > deadline:
            raise LaunchError('Viewer', f'the Viewer did not answer on {viewer_base(port)} within {wait} s',
                              'read .start/viewer.log in the desk folder')
        sleep(0.5)
    verify_listener(pid, since, effective_pin)
    return 'started'


# --- Mailpit, gateways and the desk ---------------------------------------------------------------

def ensure_mailpit(desk: Path, args, log) -> str | None:
    """The desk's verified Mailpit URL for the Viewer (None without a mailbox)."""
    import desk_view
    import guided_mailpit
    import start
    url = start.read_mail(desk).get('mailpit_http')
    if not args.no_mailpit and (desk / guided_mailpit.PORTABLE_STATE).exists():
        try:
            ports = guided_mailpit.ensure_desk(desk)
        except guided_mailpit.MailpitError as err:
            raise LaunchError('Mailpit', str(err), 'reopen Start Agent Desk Setup.cmd to repair the mailbox') from None
        log(f'Portable Mailpit up: http {ports["http"]}, smtp {ports["smtp"]}')
        return f'http://{ports["http"]}'
    if args.no_mailpit or not url:
        log('no Mailpit for this desk (' + ('--no-mailpit' if args.no_mailpit else 'no mail.json') + ')')
        return None
    try:
        url = desk_view.check_mailpit(url)
    except ValueError:
        log(f'mail.json names {url!r}, which the Viewer does not accept; the Viewer runs without Mailpit')
        return None
    import bootstrap
    # Always through bootstrap.start_mailpit, also when Mailpit already answers: it reuses a running one without
    # recreating it, and it holds the same shared-mailbox guard Setup does (another desk's Mailpit is refused).
    # The ports mail.json names are pinned, so a Mailpit started again after a reboot keeps them.
    smtp, http = mail_ports(start.read_mail(desk))
    named = args.explicit_project or (desk / guided_mailpit.COMPOSE_STATE).is_file()
    project = (bootstrap.judge_compose_project(desk, legacy=args.compose_project)
               if named and not args.explicit_project else args.compose_project)
    try:
        ports = bootstrap.start_mailpit(smtp, http, project, desk, explicit_project=named)
    except bootstrap.SetupError as err:
        problem = err.problem
        if 'asked port' in problem:
            problem = (f'this desk\'s mail.json names SMTP {smtp} and HTTP {http}, but the Mailpit sandbox does not '
                       f'run on them: {problem}')
        raise LaunchError('Mailpit', problem, launcher_words(err.action)) from None
    except (OSError, subprocess.SubprocessError) as exc:
        raise LaunchError('Mailpit', f'Docker could not be asked to start Mailpit: {exc}',
                          f'start Docker Desktop, then double-click {DISPLAY_NAME} again') from None
    log(f'Mailpit (Compose project {project}) up: http {ports["http"]}, smtp {ports["smtp"]}')
    return url


def mail_ports(mail: dict) -> tuple[int | None, int | None]:
    """(SMTP port, HTTP port) that mail.json names; None for one it does not name."""
    smtp = mail.get('smtp_port') if type(mail.get('smtp_port')) is int else None
    found = re.search(r':(\d+)/?$', str(mail.get('mailpit_http') or ''))
    return smtp, int(found.group(1)) if found else None


def launcher_words(action: str) -> str:
    """Setup's next-step text, said for someone who started from the shortcut."""
    return (action.replace('run Setup.cmd again', f'double-click {DISPLAY_NAME} again')
            .replace('Setup.cmd again', f'{DISPLAY_NAME} again'))


def refuse_live_desk(desk: Path):
    """This launcher never runs against the machine's live receiving desk or its Mailpit ports."""
    import start
    mail = start.read_mail(desk)
    ports = {mail.get('smtp_port')}
    found = re.search(r':(\d+)/?$', str(mail.get('mailpit_http') or ''))
    if found:
        ports.add(int(found.group(1)))
    if desk.name.lower() in LIVE_DESK_NAMES or ports & set(LIVE_PORTS):
        raise LaunchError('Desk', 'this is the live receiving desk (by its folder name or its Mailpit ports), '
                          f'which {DISPLAY_NAME} does not start',
                          'use a disposable desk made by Setup.cmd --desk PATH (with its own Mailpit ports)')


def ensure_gateways(desk: Path, log, run=subprocess.run, hermes=None):
    hermes = hermes or os.environ.get('HERMES_BIN') or shutil.which('hermes') or 'hermes'
    from intake_identity import intake_profile
    try:
        profiles = ['default'] + ([intake_profile(desk)] if (desk / 'role-bindings.json').is_file() else [])
    except ValueError as exc:
        raise LaunchError('Hermes gateway', 'the Intake profile does not match this desk',
                          'reopen guided setup to inspect its role bindings; no gateway was started') from exc
    for profile in dict.fromkeys(profiles):
        argv = [hermes, '-p', profile, 'gateway', 'ensure', '--json']
        try:
            done = run(argv, capture_output=True, encoding='utf-8', errors='replace', timeout=240)
        except (OSError, subprocess.SubprocessError) as exc:
            raise LaunchError('Hermes gateway', f'hermes could not be run: {exc}',
                              'check that Hermes Agent is installed and on PATH, then double-click '
                              f'{DISPLAY_NAME} again') from None
        if done.returncode:
            raise LaunchError('Hermes gateway', f'`{subprocess.list2cmdline(argv[1:])}` did not finish',
                              f'open Hermes Desktop (or run `hermes gateway ensure`), then double-click {DISPLAY_NAME} '
                              'again')
        log(f'gateway ready for profile {profile}')


def desk_running(desk: Path) -> bool:
    """The inbox watcher and the monitor supervisor already hold their locks for this desk."""
    import inbox
    import monitor
    supervising, watching = monitor.process_owners(monitor.dir_state(desk))
    return bool(supervising and watching and inbox.watcher_state(desk)['live'])


def start_args(args):
    """setup/start.py's arguments from the shortcut's (Setup's own choices), enroll.py's defaults otherwise."""
    import bootstrap
    return bootstrap.start_args(argparse.Namespace(
        permissions=getattr(args, 'permissions', 'full'), provider=getattr(args, 'provider', None),
        model=getattr(args, 'model', None), reasoning=getattr(args, 'reasoning', None),
        role_plan=getattr(args, 'role_plan', None),
        timeout=getattr(args, 'timeout', None) or 900))


def launcher_start_class():
    import start

    class LauncherStart(start.Start):
        """setup/start.py's steps, except that a working desk is not waited on: the Viewer shows it."""

        async def skip_messages(self, rows, why):
            self.note(why)
            self.report['enrollment'] = 'skipped: ' + why
            return {}

    return LauncherStart


def start_desk(desk: Path, args, log, running=desk_running) -> str:
    """'reused' when the watcher and monitor already run, else 'started' through setup/start.py's steps."""
    if running(desk):
        log('inbox watcher and monitor already running; reused')
        return 'reused'
    import start
    rerun = f'double-click "{DISPLAY_NAME}" in the desk folder again'
    runner = launcher_start_class()(desk, start_args(args), rerun, out=getattr(log, 'raw', log))
    try:
        if getattr(args, 'recover', False):
            runner.recover_existing()
        else:
            runner.run_all()
    except start.StartError as err:
        raise LaunchError(err.step, err.problem, err.action) from None
    return 'started'


# --- one launcher at a time -----------------------------------------------------------------------

def acquire_lock(desk: Path):
    """An open, locked handle, or None while another launcher holds this desk's lock. Any other problem
    (an unwritable desk, a missing folder) is a LaunchError, not "already starting"."""
    path = desk / LAUNCH_DIR / 'launch.lock'
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, 'a+b')
    except OSError as exc:
        raise LaunchError('Start', f'the launch lock in the desk folder cannot be opened: {exc}',
                          'check that the desk folder exists and is writable, then double-click '
                          f'{DISPLAY_NAME} again') from None
    try:
        import msvcrt
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except ImportError:
        pass
    except OSError as exc:
        handle.close()
        if exc.errno in LOCK_HELD:
            return None
        raise LaunchError('Start', f'the launch lock in the desk folder cannot be taken: {exc}',
                          f'check the desk folder, then double-click {DISPLAY_NAME} again') from None
    return handle


def hide_consoles():
    """pythonw has no console; without this every `hermes` or `docker` call would flash one."""
    flag = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    if not flag or getattr(subprocess.Popen, '_desk_hidden', False):
        return
    original = subprocess.Popen.__init__

    def init(self, *args, **kwargs):
        kwargs['creationflags'] = kwargs.get('creationflags', 0) | flag
        original(self, *args, **kwargs)

    subprocess.Popen.__init__ = init
    subprocess.Popen._desk_hidden = True


# --- the two entries ------------------------------------------------------------------------------

@contextlib.contextmanager
def timed(log, name: str, rows: list | None = None):
    """Log how long one step took ("time NAME: 1.2 s ok"), also when it fails; append a row to `rows`."""
    began = time.monotonic()
    status = 'failed'
    try:
        yield
        status = 'ok'
    finally:
        seconds = round(time.monotonic() - began, 1)
        log(f'time {name}: {seconds:.1f} s {status}')
        if rows is not None:
            rows.append({'step': name, 'seconds': seconds, 'status': status})


def launch(desk: Path, args, log, opener=open_window, notify=message) -> int:
    lock = acquire_lock(desk)
    if lock is None:
        notify(f'{DISPLAY_NAME} is already starting this desk. The Viewer window opens when it is ready.\n\n'
               'Progress: .launch/launch.log in the desk folder.')
        return 0
    began = time.monotonic()
    try:
        log(f'{DISPLAY_NAME}: desk {shown_path(desk)}')
        refuse_live_desk(desk)
        if getattr(args, 'recover', False):
            import inbox
            import monitor
            import start
            try:
                start.recovery_setup(desk)
            except ValueError as exc:
                raise LaunchError('Recovery', str(exc), f'verify the existing setup with {DISPLAY_NAME} first') from None
            if ((desk / monitor.STATE_DIR / monitor.STOP).exists() or (desk / inbox.STOP_MARKER).exists()):
                log('Recovery left an explicit process stop in place.')
                return 0
            show_recovered = getattr(args, 'show_recovered_viewer', False)
            if show_recovered:
                fixed_viewer_manifest(args.viewer or str(REPO / 'visualizer'))
            with timed(log, 'Mailpit'):
                mailpit = ensure_mailpit(desk, args, log)
            with timed(log, 'Hermes gateways'):
                ensure_gateways(desk, log)
            with timed(log, 'Desk recovery'):
                log(f'desk {start_desk(desk, args, log)}')
            supervisor, _ = monitor.process_owners(desk / monitor.STATE_DIR)
            child = monitor.read_json(desk / monitor.STATE_DIR / monitor.CHILD, {})
            if not supervisor or not start.fresh_monitor_record(child):
                log('Desk recovery has not observed a live supervisor and a recent guarded monitor cycle.')
                return 1
            if not ready(desk, log, notify):
                return 1
            if show_recovered:
                ensure_viewer(desk, args.port, mailpit, log, viewer=args.viewer)
                opener(viewer_url(args.port), desk)
            return 0
        if not getattr(args, 'viewer_current', None):
            fixed_viewer_manifest(getattr(args, 'viewer', None) or str(REPO / 'visualizer'))
        with timed(log, 'Mailpit'):
            mailpit = ensure_mailpit(desk, args, log)
        with timed(log, 'Hermes gateways'):
            ensure_gateways(desk, log)
        with timed(log, 'Viewer'):
            ensure_viewer(desk, args.port, mailpit, log, viewer=getattr(args, 'viewer', None),
                          viewer_current=getattr(args, 'viewer_current', None))
            how = opener(viewer_url(args.port), desk)
        log(f'Viewer opened ({"its own Edge window" if how == "edge" else "default browser"})')
        if how != 'edge':
            notify('Microsoft Edge was not found, so the Viewer opened in your default browser instead '
                   f'({viewer_url(args.port)}).')
        with timed(log, 'Desk (watcher, monitor, start steps)'):
            state = start_desk(desk, args, log)
        log(f'desk {state}; done')
    finally:
        lock.close()  # before the closing box: an unanswered box must not block the next double click
    observed = ready(desk, log, notify, port=args.port)
    log(f'time launch total: {time.monotonic() - began:.1f} s')
    return 0 if observed else 1


def readiness(desk: Path, port: int | None = None) -> tuple[str | None, list[str]]:
    """(Run line, problems) as observed now, read only. Run line None: the Run state could not be read.
    With `port`, the Viewer must answer there too."""
    import inbox
    import monitor
    import objectives
    import sqlite3
    try:
        current = objectives.load(desk)
        run = current['run']
        if not isinstance(run, dict) or type(run.get('enabled')) is not bool or type(run.get('owner_hold')) is not bool:
            raise ValueError('unknown Run state')
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, ['the Run state could not be read']
    problems = []
    task = current.get('current_task')
    if run['owner_hold']:
        run_line = 'Run is OFF (stopped by owner; press Start work in the Viewer)'
    elif objectives.timer_expired_by_timer(run):
        run_line = 'Run is OFF (timer expired; press Start work in the Viewer)'
    elif objectives.timer_blocks_new_work(run):
        run_line = ('Run is finishing existing work (timer elapsed; no new orders)' if run['enabled'] else
                    'Run is OFF (timer elapsed; awaiting monitor expiry)')
    elif objectives.idle_pause(run):
        if task is None or (isinstance(task, dict) and task.get('state') == 'waiting'):
            run_line = 'resting between orders (new work resumes automatically)'
        else:
            run_line = 'Run is OFF (paused with an unfinished task; check the Worker)'
            problems.append('the current task is not in a confirmed waiting state')
    else:
        run_line = 'Run is ' + ('ON' if run['enabled'] else 'OFF (press Start work in the Viewer)')
    directory = desk / monitor.STATE_DIR  # read-only: readiness must not create a monitor directory
    try:
        supervising, watching = monitor.process_owners(directory)
        child = monitor.read_json(directory / monitor.CHILD, {})
        if (directory / monitor.STOP).exists():
            problems.append('monitor stop requested')
        elif not watching:
            problems.append('monitor not running' + (' (supervisor is starting or restarting it)' if supervising else ''))
        elif not monitor.guard_held(directory, monitor.WATCH_GUARD):
            problems.append('monitor presence is unverified (no active process guard)')
        elif not isinstance(child, dict) or child.get('state') != 'running' or child.get('guarded') is not True:
            problems.append('monitor has not recorded a guarded running cycle')
        elif not isinstance(child.get('owner_controls'), dict) or child['owner_controls'].get('ok') is not True:
            problems.append('monitor cannot verify owner controls')
        watcher = inbox.watcher_state(desk)
        if not watcher['live']:
            problems.append('inbox watcher not running')
        elif not inbox.lock_held(desk / inbox.WATCH_GUARD):
            problems.append('inbox watcher presence is unverified (no active process guard)')
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error, subprocess.SubprocessError):
        problems.append('monitor or inbox watcher status could not be verified')
    if port is not None and not viewer_answers(port):
        problems.append(f'the Viewer does not answer on {viewer_base(port)}')
    return run_line, problems


def ready(desk: Path, log, notify=message, port: int | None = None) -> bool:
    """Log observed readiness and Run state without a box or changing any process or control."""
    run_line, problems = readiness(desk, port)
    if run_line is None:
        log('Desk not ready: the Run state could not be read; check the Viewer and .launch/launch.log')
        return False
    if problems:
        log('Desk not ready: ' + '; '.join(problems) + '. ' + run_line
            + f'. Check .start/*.log and double-click {DISPLAY_NAME} again.')
        return False
    log('Desk ready: ' + run_line)
    return True


def stop_applied(desk: Path, filename: str) -> bool:
    """The monitor applied this signed STOP and the desk is currently held."""
    import objectives
    import owner_controls
    try:
        ledger = owner_controls.read_ledger(desk, owner_controls.default_ledger_dir(desk))
        return bool(ledger and ledger.get('stopped')
                    and any(row.get('action') == 'stop' and row.get('file') == filename
                            and row.get('channel') == owner_controls.VISUALIZER_CHANNEL
                            and row.get('desk_id') == owner_controls.desk_id(desk)
                            for row in ledger['applied'])
                    and owner_controls.desk_held(objectives.load(desk)['run']))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def stop(desk: Path, log, ask=message, run=subprocess.run, applied=stop_applied, wait=STOP_WAIT,
         sleep=time.sleep) -> int:
    """Ask, then sign the owner STOP with the existing owner control. Nothing else is stopped."""
    import owner_controls
    answer = ask('Sign the owner STOP for this desk?\n\nThe roles stop working. The monitor and the Viewer keep '
                 'running so they can apply and show it. Work already admitted may still finish. Only a signed start releases it.',
                 STOP_NAME, MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2)  # Enter means No
    if answer != IDYES:
        log('Stop Desk: not confirmed; nothing changed')
        return 0
    home = Path(owner_controls.default_hermes_home()).absolute()
    import start
    argv = [start.console_python(), '-B', str(REPO / 'runtime' / 'ethos' / 'owner_controls.py'), '--root', str(desk),
            '--hermes-home', str(home), 'sign-control', '--action', 'stop']
    done = run(argv, capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    log('Stop Desk: owner_controls.py sign-control --action stop -> exit ' + str(done.returncode))
    if done.returncode:
        detail = ' '.join(((done.stderr or '') + ' ' + (done.stdout or '')).split())[-300:]
        log(detail)
        ask(f'STOP was not signed: {detail or "owner_controls.py failed"}\n\nNext: type stop in the Worker chat, '
            'or read .launch/launch.log in the desk folder.', STOP_NAME, MB_OK | MB_ICONERROR)
        return 1
    try:
        written = Path(json.loads(done.stdout)['written'])
        if (written.parent != desk / '.monitor' / owner_controls.CONTROLS_DIR
                or not re.fullmatch(r'[0-9]{1,20}\.json', written.name)):
            raise ValueError('unexpected control receipt')
    except (KeyError, TypeError, ValueError):
        log('Stop Desk: signing returned success but the exact receipt is unavailable')
        ask('STOP was requested, but its receipt could not be verified. Check the current owner hold before '
            'relying on it. See .launch/launch.log in the desk folder.', STOP_NAME, MB_OK | MB_ICONERROR)
        return 1
    deadline = time.monotonic() + wait
    while not applied(desk, written.name):
        if time.monotonic() > deadline:
            log(f'Stop Desk: STOP signed, but not applied after {wait} s')
            ask(f'STOP was signed, but the desk has not applied it after {wait} seconds. The monitor applies it, '
                'so the monitor may not be running.\n\nNext: type stop in the Worker chat now, then double-click '
                f'{DISPLAY_NAME} (it starts the monitor, which applies the signed STOP).', STOP_NAME,
                MB_OK | MB_ICONERROR)
            return 1
        sleep(1)
    log('Stop Desk: STOP applied')
    ask('STOP applied: the desk is held, and the Viewer shows "Stopped by owner". Only a signed start releases it.',
        STOP_NAME, MB_OK | MB_ICONINFO)
    return 0


def parse(argv=None):
    import bootstrap
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', required=True, help='the desk folder')
    ap.add_argument('--compose-project', default=None, help=f'Mailpit Compose project (default {bootstrap.PROJECT})')
    ap.add_argument('--permissions', choices=('full', 'standard'), default='full')
    ap.add_argument('--no-mailpit', action='store_true', help='no email sandbox for this desk')
    ap.add_argument('--port', type=int, default=VIEWER_PORT, help=f'Viewer loopback port (default {VIEWER_PORT})')
    viewers = ap.add_mutually_exclusive_group()
    viewers.add_argument('--viewer', help='viewer folder holding prototype/ (default: the repo visualizer/)')
    viewers.add_argument('--viewer-current', help='shared release root and current.json for normal viewing')
    ap.add_argument('--provider', default=None, help='model provider for a fresh enrollment (the Setup choice)')
    ap.add_argument('--model', default=None, help='model for a fresh enrollment (the Setup choice)')
    ap.add_argument('--reasoning', default=None,
                    help='reasoning effort of a fresh enrollment for the Director, Continuity and Intake (the Setup '
                         "choice); the Worker uses enroll.py's --worker-reasoning (default medium)")
    ap.add_argument('--role-plan', type=Path, help='verified saved per-role Hermes model and reasoning plan')
    ap.add_argument('--timeout', type=float, default=None, help='seconds start.py waits (the Setup choice, default 900)')
    action = ap.add_mutually_exclusive_group()
    action.add_argument('--stop', action='store_true', help=f'{STOP_NAME}: ask, then sign the owner STOP')
    action.add_argument('--recover', action='store_true',
                        help='restart an already-qualified desk without opening the Viewer or starting a Run')
    ap.add_argument('--show-recovered-viewer', action='store_true',
                    help='after qualified recovery only, open the verified packaged Viewer')
    args = ap.parse_args(argv)
    if args.show_recovered_viewer and (not args.recover or args.stop or args.viewer_current):
        ap.error('--show-recovered-viewer requires --recover and one pinned local Viewer, not Stop or shared current')
    if not 1024 <= args.port <= 65535:
        ap.error('--port must be between 1024 and 65535')
    if args.timeout is not None and not (args.timeout > 0 and args.timeout != float('inf')):
        ap.error('--timeout must be a positive number of seconds')
    args.explicit_project = bool(args.compose_project)
    args.compose_project = args.compose_project or os.environ.get('AGENTWARE_COMPOSE_PROJECT') or bootstrap.PROJECT
    return args


def main(argv=None) -> int:
    for name in ('stdout', 'stderr'):  # pythonw has neither; nothing may fail for want of a console
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    try:
        args = parse(argv)
    except SystemExit as exc:
        if exc.code:
            message('The shortcut has arguments this launcher does not understand.\n\nNext: run Setup.cmd again to '
                    'remake the shortcuts.', flags=MB_OK | MB_ICONERROR)
        return int(exc.code or 0)
    desk = Path(args.desk).resolve()
    def notify(text, title=DISPLAY_NAME, flags=MB_OK | MB_ICONINFO, command=None):
        if not args.recover:
            return message(text, title, flags, command)
        print(f'{title}: {text}', file=sys.stderr)

    if not desk.is_dir():
        notify(f'The desk folder {shown_path(desk)} does not exist.\n\nNext: run Setup.cmd (or Setup.cmd --start) '
                'first; it makes the desk and this shortcut.', flags=MB_OK | MB_ICONERROR)
        return 1
    log = None
    try:
        os.chdir(REPO)  # the shortcut's working folder; pasteable commands are relative to it
        log = Log(desk)
        applied = apply_env(desk)
        if applied:
            log('environment from .launch/env.json: ' + ', '.join(applied))
        if not args.explicit_project:  # the recorded AGENTWARE_COMPOSE_PROJECT counts, as it does for Setup
            import bootstrap
            args.compose_project = os.environ.get('AGENTWARE_COMPOSE_PROJECT') or bootstrap.PROJECT
        hide_consoles()
        if args.stop:
            return stop(desk, log)
        return launch(desk, args, log, notify=notify) if args.recover else launch(desk, args, log)
    except LaunchError as err:
        if log is None:
            notify(f'{DISPLAY_NAME} stopped at "{err.step}": {err.problem}\n\nNext: {err.action}',
                    flags=MB_OK | MB_ICONERROR)
            return 1
        log(f'FAILED at step "{err.step}": {err.problem}\nNext: {err.action}')
        notify(f'{DISPLAY_NAME} stopped at "{err.step}": {err.problem}\n\nNext: {err.action}\n\n'
                'Details: .launch/launch.log in the desk folder.', flags=MB_OK | MB_ICONERROR)
        return 1
    except Exception as exc:  # noqa: BLE001 - a double click has no console: always leave a log line and a box
        if log is None:  # the log itself could not be written
            notify(f'{DISPLAY_NAME} could not write its log in the desk folder: {type(exc).__name__}: {exc}\n\n'
                    'Next: check that the desk folder is writable, then double-click it again.',
                    flags=MB_OK | MB_ICONERROR)
            return 1
        log(f'FAILED: {type(exc).__name__}: {exc}')
        notify(f'{DISPLAY_NAME} stopped: {type(exc).__name__}: {exc}\n\nNext: check the Hermes and mailbox '
                f'status, then double-click {DISPLAY_NAME} again. Details: .launch/launch.log in the desk '
                'folder.', flags=MB_OK | MB_ICONERROR)
        return 1


# --- shortcuts (Setup.cmd makes them) -------------------------------------------------------------

def pythonw() -> str:
    found = Path(sys.executable).with_name('pythonw.exe')
    return str(found if found.is_file() else Path(sys.executable))


def desktop_folder() -> Path | None:
    """The user's Desktop as Windows reports it (also when it is redirected)."""
    try:
        import ctypes
        from ctypes import wintypes
        buffer = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buffer) == 0:  # CSIDL_DESKTOPDIRECTORY
            return Path(buffer.value)
    except (ImportError, AttributeError, OSError):
        pass
    return None


def launcher_arguments(desk: Path, compose_project=None, permissions='full', no_mailpit=False, provider=None,
                       model=None, reasoning=None, timeout=None, viewer=None, viewer_current=None,
                       port=None, role_plan=None) -> list[str]:
    """The Launch Desk arguments: Setup's own choices, so a start from the shortcut matches Setup's."""
    extra = ['--compose-project', compose_project] if compose_project else []
    extra += ['--permissions', permissions] if permissions != 'full' else []
    extra += ['--no-mailpit'] if no_mailpit else []
    for flag, value in (('--provider', provider), ('--model', model), ('--reasoning', reasoning)):
        extra += [flag, value] if value else []
    extra += ['--role-plan', str(role_plan)] if role_plan else []
    extra += ['--timeout', f'{timeout:g}'] if timeout and timeout != 900 else []
    if viewer and viewer_current:
        raise ValueError('Choose one Viewer release selection.')
    extra += ['--viewer', str(viewer)] if viewer else []
    extra += ['--viewer-current', str(viewer_current)] if viewer_current else []
    extra += ['--port', str(port)] if port is not None and port != VIEWER_PORT else []
    return ['-B', str(REPO / 'setup' / 'launch.py'), '--desk', str(desk), *extra]


def shortcut_plan(desk: Path, desktop: bool = False, desktop_dir=desktop_folder, **launch_args) -> list[dict]:
    """Launch Desk and Stop Desk in the desk folder; on the Desktop only when asked (desktop=True)."""
    folders = [desk]
    if desktop:
        found = desktop_dir()
        if found is None:
            raise OSError('Windows did not report a Desktop folder')
        folders.append(Path(found))
    stable = desk / LAUNCH_DIR
    args = ['-I', '-B', str(stable / desk_shortcut.DISPATCH)]
    plan = []
    for folder in folders:
        for name, extra, about, icon in ((DISPLAY_NAME, [], 'Launch the desk and open the Viewer', ICON),
                                         (STOP_NAME, ['--stop'], 'Sign the owner STOP for this desk', STOP_ICON)):
            plan.append({'path': str(folder / f'{name}.lnk'), 'target': pythonw(),
                         'arguments': subprocess.list2cmdline(args + extra), 'cwd': str(stable),
                         'icon': f'{stable / icon.name},0', 'description': about})
    return plan


PS_SHORTCUTS = ('$shell = New-Object -ComObject WScript.Shell; '
                '$ErrorActionPreference="Stop"; $items=ConvertFrom-Json -InputObject $env:DESK_SHORTCUTS; '
                'foreach ($i in $items) { if (Test-Path -LiteralPath $i.path) { '
                '$f=Get-Item -LiteralPath $i.path; if ($f.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Redirected shortcut; not changed" }; '
                '$old=$shell.CreateShortcut($i.path); if ($old.WorkingDirectory -ne $i.cwd -or $old.TargetPath -ne $i.target -or $old.Arguments -cne $i.arguments) '
                '{ throw ("A different shortcut already exists: "+$f.Name+". Rename it before trying again.") } } }; '
                'foreach ($i in $items) { '
                '$s = $shell.CreateShortcut($i.path); $s.TargetPath = $i.target; $s.Arguments = $i.arguments; '
                '$s.WorkingDirectory = $i.cwd; $s.IconLocation = $i.icon; $s.Description = $i.description; $s.Save() }')


def make_shortcuts(desk: Path, desktop: bool = False, run=subprocess.run, desktop_dir=desktop_folder,
                   **launch_args) -> list[str]:
    """Write the .lnk files with WScript.Shell through PowerShell. Returns their paths."""
    plan = shortcut_plan(desk, desktop, desktop_dir, **launch_args)
    options = launcher_arguments(desk, **launch_args)[4:]
    desk_shortcut.install(desk, REPO, options, [ICON, STOP_ICON])
    env = dict(os.environ, DESK_SHORTCUTS=json.dumps(plan))
    done = run(['powershell', '-NoProfile', '-NonInteractive', '-Command', PS_SHORTCUTS], env=env,
               capture_output=True, text=True, timeout=60)
    if done.returncode:
        raise OSError('PowerShell could not write the shortcuts: ' + ' '.join((done.stderr or '').split())[-200:])
    missing = [Path(item['path']).name for item in plan if not Path(item['path']).is_file()]
    if missing:
        raise OSError('PowerShell reported success, but these shortcuts are missing: ' + ', '.join(missing))
    return [item['path'] for item in plan]


if __name__ == '__main__':
    sys.exit(main())
