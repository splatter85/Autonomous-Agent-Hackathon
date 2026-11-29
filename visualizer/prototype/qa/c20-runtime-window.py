"""Read native Windows bounds of an installed Chrome launched by the current test."""
import ctypes as C
import time
from ctypes import wintypes as W

def verify_window(browser, screen_left):
    user=C.WinDLL("user32",use_last_error=True)
    user.SetProcessDpiAwarenessContext(C.c_void_p(-4))
    user.MonitorFromWindow.restype=W.HMONITOR
    proc=browser.new_browser_cdp_session().send("SystemInfo.getProcessInfo")["processInfo"]
    owner=next(p["id"] for p in proc if p["type"]=="browser")
    class Monitor(C.Structure):
        _fields_=[("size",W.DWORD),("monitor",W.RECT),("work",W.RECT),("flags",W.DWORD)]
    def coords(rect):
        return [rect.left,rect.top,rect.right,rect.bottom]
    expected=-3840 if screen_left>=-2195 else -7680
    records=[]
    def observe(hwnd,ignored):
        pid=W.DWORD()
        user.GetWindowThreadProcessId(W.HWND(hwnd),C.byref(pid))
        if pid.value!=owner or not user.IsWindowVisible(W.HWND(hwnd)):return True
        rect=W.RECT()
        if not user.GetWindowRect(W.HWND(hwnd),C.byref(rect)) or rect.right-rect.left<400:return True
        m=Monitor();m.size=C.sizeof(m)
        if not user.GetMonitorInfoW(user.MonitorFromWindow(W.HWND(hwnd),2),C.byref(m)):return True
        work=m.work
        records.append(dict(pid=owner,hwnd=hwnd,rect=coords(rect),workArea=coords(work),visible=True,
            minimized=bool(user.IsIconic(W.HWND(hwnd))),allOnMonitor=work.left<=rect.left<rect.right<=work.right and work.top<=rect.top<rect.bottom<=work.bottom))
        return True
    callback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)(observe)
    for _ in range(30):
        records.clear();user.EnumWindows(callback,0)
        for row in records:
            if row["allOnMonitor"] and not row["minimized"] and row["workArea"][0]==expected:return row
        time.sleep(.1)
    raise RuntimeError(("Owned native Chrome window is outside the selected Splatter monitor",expected,records))
