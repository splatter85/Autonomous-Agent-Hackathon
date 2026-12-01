"""Windows-only, owned Edge app shell for disconnected Agent Desk surfaces."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from uuid import UUID

APP_IDS = {"sim": "AgentDesk.Standalone.Sim", "studio": "AgentDesk.Standalone.AnimationStudio"}
PAGES = {"sim": "/prototype/index.html", "studio": "/prototype/test-studio.html"}
PTR = C.c_void_p
GUID = C.c_ubyte * 16


class AppShellError(RuntimeError):
    pass


def early_exit(code):
    return AppShellError(f"Microsoft Edge exited (code {code}) before its private SIM/Studio window opened. "
                         "No regular browser fallback was opened.")


def find_edge():
    if os.name != "nt":
        return None
    import winreg
    choices = []
    key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, key) as handle:
                choices.append(winreg.QueryValue(handle, None))
        except OSError:
            pass
    choices.extend(str(Path(os.environ[k])/"Microsoft/Edge/Application/msedge.exe")
                   for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if os.environ.get(k))
    choices.append(shutil.which("msedge.exe"))
    for raw in choices:
        if isinstance(raw, str):
            path = Path(os.path.expandvars(raw.strip('"')))
            if path.is_absolute() and path.name.casefold() == "msedge.exe" and path.is_file():
                return str(path)
    return None


def window_args(exe, url, profile, mode, area=None):
    p = urlsplit(url)
    query_ok = p.query == "" or (mode == "sim" and p.query == "sim=1")
    fragment_ok = not p.fragment or re.fullmatch(r"agentdesk-volume-v1=[0-9a-f]{48}\.(100|[0-9]{1,2})", p.fragment)
    if (p.scheme != "http" or p.hostname != "127.0.0.1" or not p.port or p.netloc != f"127.0.0.1:{p.port}"
            or mode not in PAGES or p.path != PAGES[mode] or not query_ok or not fragment_ok or not profile.is_absolute()):
        raise AppShellError("An exact local SIM or Studio URL and private profile are required.")
    # Edge's compatibility relaunch can exit before a window opens and lose this
    # owned process relationship. Keep the private app in its original process.
    command = [exe, f"--app={url}", f"--user-data-dir={profile}", "--edge-skip-compat-layer-relaunch",
               "--no-first-run", "--no-default-browser-check",
               "--disable-sync", "--disable-extensions", "--disable-background-mode",
               "--disable-component-extensions-with-background-pages", "--disable-features=msImplicitSignin"]
    if area:
        l, t, r, b = area
        w, h = r-l, b-t
        if min(w, h) >= 160:
            mw, mh = (1984,1116) if w >= 2100 and h >= 1200 else (1920,1080)
            width, height = min(mw, w-60), min(mh, h-60)
            command += [f"--window-position={l+(w-width)//2},{t+(h-height)//2}", f"--window-size={width},{height}"]
    return command


class BasicLimit(C.Structure):
    _fields_ = [("perProcessTime", C.c_int64), ("perJobTime", C.c_int64), ("flags", W.DWORD),
                ("min", C.c_size_t), ("max", C.c_size_t), ("active", W.DWORD),
                ("affinity", C.c_size_t), ("priority", W.DWORD), ("scheduling", W.DWORD)]


class JobLimit(C.Structure):
    _fields_ = [("basic", BasicLimit), ("io", C.c_uint64 * 6), ("memory", C.c_size_t * 4)]


class PropertyKey(C.Structure):
    _fields_ = [("fmtid", GUID), ("pid", W.DWORD)]


class PropVariant(C.Structure):
    _fields_ = [("vt", W.WORD), ("reserved", W.WORD * 3), ("storage", PTR * 2)]


def native(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = result, args
    return fn


class ModeLease:
    """Coalesce launches per interactive Windows session and mode, not per release."""
    def __init__(self, mode, *, namespace="MeticulateLabs.AgentDesk.Preview.v1"):
        if mode not in APP_IDS:
            raise AppShellError("Unknown standalone Agent Desk mode.")
        self.prefix = rf"Local\{namespace}.{mode}"
        self.mutex = self.event = None
        self.owned = False

    def __enter__(self):
        k = C.WinDLL("kernel32", use_last_error=True)
        create_mutex = native(k, "CreateMutexW", W.HANDLE, PTR, W.BOOL, W.LPCWSTR)
        create_event = native(k, "CreateEventW", W.HANDLE, PTR, W.BOOL, W.BOOL, W.LPCWSTR)
        self.wait = native(k, "WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
        self.release = native(k, "ReleaseMutex", W.BOOL, W.HANDLE)
        self.signal = native(k, "SetEvent", W.BOOL, W.HANDLE)
        self.close = native(k, "CloseHandle", W.BOOL, W.HANDLE)
        try:
            self.event = create_event(None, False, False, self.prefix + ".focus")
            self.mutex = create_mutex(None, False, self.prefix + ".instance")
            if not self.event or not self.mutex:
                raise AppShellError("Could not check for an existing Agent Desk window.")
            outcome = self.wait(self.mutex, 0)
            if outcome not in (0, 0x80, 0x102):
                raise AppShellError("Could not claim ownership of the standalone window.")
            self.owned = outcome in (0, 0x80)  # Normal or crashed previous owner.
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def request_focus(self):
        if not self.signal(self.event):
            raise AppShellError("Agent Desk already has a window; choose it from the taskbar.")

    def take_focus_request(self):
        return self.wait(self.event, 0) == 0

    def __exit__(self, *_):
        if self.mutex:
            if self.owned:
                self.release(self.mutex)
            self.close(self.mutex)
        if self.event:
            self.close(self.event)
        self.mutex = self.event = None
        self.owned = False


class Windows:
    def __init__(self):
        self.user = u = C.WinDLL("user32", use_last_error=True)
        k = C.WinDLL("kernel32", use_last_error=True)
        self.window_pid = native(u, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
        self.visible = native(u, "IsWindowVisible", W.BOOL, W.HWND)
        self.owner = native(u, "GetWindow", W.HWND, W.HWND, W.UINT)
        self.cls = native(u, "GetClassNameW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
        self.title = native(u, "GetWindowTextW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
        self.load = native(u, "LoadImageW", W.HANDLE, W.HINSTANCE, W.LPCWSTR, W.UINT, C.c_int, C.c_int, W.UINT)
        self.destroy = native(u, "DestroyIcon", W.BOOL, W.HICON)
        self.send = native(u, "SendMessageTimeoutW", C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM,
                           W.UINT, W.UINT, C.POINTER(C.c_size_t))
        self.create_job = native(k, "CreateJobObjectW", W.HANDLE, PTR, W.LPCWSTR)
        self.job_limits = native(k, "SetInformationJobObject", W.BOOL, W.HANDLE, C.c_int, PTR, W.DWORD)
        self.assign_job = native(k, "AssignProcessToJobObject", W.BOOL, W.HANDLE, W.HANDLE)
        self.close_job = native(k, "CloseHandle", W.BOOL, W.HANDLE)
        self.icons = []

    def area(self):
        rect = W.RECT()
        ask = native(self.user, "SystemParametersInfoW", W.BOOL, W.UINT, W.UINT, PTR, W.UINT)
        return (rect.left, rect.top, rect.right, rect.bottom) if ask(0x30, 0, C.byref(rect), 0) else None

    def job(self):
        job = self.create_job(None, None)
        if job:
            info = JobLimit()
            info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if self.job_limits(job, 9, C.byref(info), C.sizeof(info)):
                return job
            self.close_job(job)
        raise AppShellError("Could not isolate this Windows app process group.")

    def assign(self, job, process):
        # The still-owned subprocess handle avoids opening a numeric PID that could be reused.
        return bool(self.assign_job(job, int(process._handle)))

    def matches(self, hwnd, pid, title):
        actual = W.DWORD()
        if (not self.window_pid(hwnd, C.byref(actual)) or actual.value != pid or
                not self.visible(hwnd) or self.owner(hwnd, 4)):  # GW_OWNER; exclude dialogs
            return False
        cls, text = C.create_unicode_buffer(64), C.create_unicode_buffer(512)
        self.cls(hwnd, cls, len(cls))
        self.title(hwnd, text, len(text))
        return cls.value == "Chrome_WidgetWin_1" and text.value.casefold().startswith(title.casefold())

    def find(self, pid, title):
        callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        enum = native(self.user, "EnumWindows", W.BOOL, callback, W.LPARAM)
        found = []

        @callback
        def visit(hwnd, _):
            if self.matches(hwnd, pid, title):
                found.append(hwnd)
            return True

        return found[0] if enum(visit, 0) and len(found) == 1 else None


    def properties(self, hwnd, pid, title, mode, icon, rerun, *, clear=False):
        # https://learn.microsoft.com/windows/win32/api/shellapi/nf-shellapi-shgetpropertystoreforwindow
        # Set relaunch/icon before ID; setting the ID refreshes that window's taskbar entry.
        shell, shlwapi, ole = (C.WinDLL(name) for name in ("shell32", "shlwapi", "ole32"))
        get = native(shell, "SHGetPropertyStoreForWindow", C.c_long, W.HWND, PTR, C.POINTER(PTR))
        dup = native(shlwapi, "SHStrDupW", C.c_long, W.LPCWSTR, C.POINTER(PTR))
        free = native(ole, "PropVariantClear", C.c_long, PTR)
        com_init = native(ole, "CoInitializeEx", C.c_long, PTR, W.DWORD)
        com_end = native(ole, "CoUninitialize", None)
        if not self.matches(hwnd, pid, title):
            return False
        com = com_init(None, 2)
        if com < 0 and (com & 0xffffffff) != 0x80010106:  # other COM apartment already initialized
            return False
        try:
            iid = GUID.from_buffer_copy(UUID("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99").bytes_le)
            store = PTR()
            if get(hwnd, C.byref(iid), C.byref(store)) < 0 or not store:
                return False
            methods = C.cast(store, C.POINTER(C.POINTER(PTR))).contents
            release = C.WINFUNCTYPE(C.c_ulong, PTR)(methods[2])
            set_value = C.WINFUNCTYPE(C.c_long, PTR, PTR, PTR)(methods[6])
            group = GUID.from_buffer_copy(UUID("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3").bytes_le)
            try:
                result = True
                for field, value in ((2, rerun), (3, f"{icon},0"), (5, APP_IDS[mode])):
                    if not self.matches(hwnd, pid, title):
                        return False
                    key, variant = PropertyKey(group, field), PropVariant()
                    if not clear:
                        address = PTR()
                        if dup(value, C.byref(address)) < 0 or not address:
                            result = False
                            continue
                        # InitPropVariantFromString is an inline SDK helper, not
                        # a DLL export. SHStrDupW allocates with CoTaskMemAlloc.
                        variant.vt, variant.storage[0] = 31, address.value  # VT_LPWSTR
                    try:
                        result = set_value(store, C.byref(key), C.byref(variant)) >= 0 and result
                    finally:
                        free(C.byref(variant))
                return result
            finally:
                release(store)
        finally:
            if com >= 0:
                com_end()

    def brand(self, hwnd, pid, title, mode, icon, rerun):
        for which, size in ((0, 16), (1, 32)):
            if not self.matches(hwnd, pid, title):
                return False
            hicon = self.load(None, str(icon), 1, size, size, 0x0010)  # IMAGE_ICON, LR_LOADFROMFILE
            if not hicon:
                return False
            self.icons.append(hicon)
            if not self.send(hwnd, 0x80, which, hicon, 0x2, 500, C.byref(C.c_size_t())):  # WM_SETICON
                return False
        return self.properties(hwnd, pid, title, mode, icon, rerun)

    def activate(self, hwnd, pid, title):
        if not self.matches(hwnd, pid, title):
            return False
        iconic = native(self.user, "IsIconic", W.BOOL, W.HWND)
        restore = native(self.user, "ShowWindowAsync", W.BOOL, W.HWND, C.c_int)
        focus = native(self.user, "SetForegroundWindow", W.BOOL, W.HWND)
        flash = native(self.user, "FlashWindow", W.BOOL, W.HWND, W.BOOL)
        if iconic(hwnd):
            restore(hwnd, 9)  # SW_RESTORE
        if not focus(hwnd):  # Respect the Windows foreground activation policy.
            flash(hwnd, True)
        return True

    def release_icons(self):
        for handle in self.icons:
            self.destroy(handle)
        self.icons.clear()


class OwnedApp:
    def __init__(self, exe, url, mode, icon, title, rerun, api, *, popen=subprocess.Popen, clock=time.monotonic):
        self.api, self.mode, self.icon, self.title, self.rerun = api, mode, icon, title, rerun
        self.clock, self.deadline = clock, clock()+20
        self.profile = tempfile.TemporaryDirectory(prefix=f"agent-desk-{mode}-", ignore_cleanup_errors=True)
        self.job = self.process = self.hwnd = None
        self.closed = False
        try:
            self.job = api.job()
            self.process = popen(window_args(exe, url, Path(self.profile.name), mode, api.area()),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 shell=False, close_fds=True)
            exit_code = self.process.poll()
            if exit_code is not None:
                raise early_exit(exit_code)
            if not api.assign(self.job, self.process):
                exit_code = self.process.poll()
                if exit_code is not None:
                    raise early_exit(exit_code)
                raise AppShellError("Could not isolate the new Edge app process. No normal browser fallback was opened.")
        except BaseException:
            self.close()
            raise

    @property
    def ready(self):
        return self.hwnd is not None

    def tick(self):
        exit_code = self.process.poll()
        if exit_code is not None:
            if self.ready:
                return False
            raise early_exit(exit_code)
        if self.ready:
            return self.api.matches(self.hwnd, self.process.pid, self.title)
        hwnd = self.api.find(self.process.pid, self.title)
        if hwnd:
            self.hwnd = hwnd
            if not self.api.brand(hwnd, self.process.pid, self.title, self.mode, self.icon, self.rerun):
                raise AppShellError("Windows could not apply the briefcase to the new app window.")
        elif self.clock() >= self.deadline:
            raise AppShellError("The expected Edge app window did not appear. No ordinary browser fallback was opened.")
        return True

    def activate(self):
        return bool(self.hwnd and self.api.activate(self.hwnd, self.process.pid, self.title))

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.hwnd and self.process.poll() is None:
                self.api.properties(self.hwnd, self.process.pid, self.title, self.mode, self.icon, self.rerun, clear=True)
        finally:
            try:
                if self.job:
                    self.api.close_job(self.job)  # Includes app-owned audio and renderer subprocesses.
                if self.process and self.process.poll() is None:
                    try:
                        self.process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        self.process.terminate()  # method on original owned handle, not a name/PID sweep
                        self.process.wait(timeout=3)
            finally:
                self.api.release_icons()
                self.profile.cleanup()


def launch_app(url, mode, icon, title, *, rerun, edge_finder=find_edge, api_factory=Windows):
    edge = edge_finder()
    if not edge:
        raise AppShellError("Microsoft Edge was not found. Restore Edge to open this app; no ordinary browser will be used.")
    if not title or len(title) > 240:
        raise AppShellError("The exact Viewer app title could not be identified.")
    try:
        return OwnedApp(edge, url, mode, icon, title, rerun, api_factory())
    except OSError as exc:
        raise AppShellError("The private Edge app window could not start. No ordinary browser fallback was opened.") from exc


def relaunch_command(launcher, viewer, demo):
    exe = Path(sys.executable)
    sibling = exe.with_name("pythonw.exe")
    if sibling.is_file():
        exe = sibling
    return subprocess.list2cmdline([str(exe), "-I", "-B", str(launcher), "--viewer", str(viewer),
                                    *(["--demo"] if demo else [])])
