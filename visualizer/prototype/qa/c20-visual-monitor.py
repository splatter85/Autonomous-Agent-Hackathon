"""Place the test browser's own visible HWND wholly inside the requested physical display."""
import ctypes as C,runpy
from ctypes import wintypes as W
from pathlib import Path
def place(browser,screen_left):
    api=C.WinDLL('user32',use_last_error=True);api.SetProcessDpiAwarenessContext(C.c_void_p(-4))
    pid=next(x['id'] for x in browser.new_browser_cdp_session().send('SystemInfo.getProcessInfo')['processInfo'] if x['type']=='browser')
    hwnds=[]
    def test(h,_):
        actual=W.DWORD();api.GetWindowThreadProcessId(W.HWND(h),C.byref(actual))
        if actual.value==pid and api.IsWindowVisible(W.HWND(h)):
            r=W.RECT();api.GetWindowRect(W.HWND(h),C.byref(r))
            if r.right-r.left>400 and r.bottom-r.top>300:hwnds.append(h)
        return True
    cb=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)(test);api.EnumWindows(cb,0)
    assert len(hwnds)==1,(pid,hwnds)
    left=-7420 if screen_left<-2195 else -3600
    assert api.SetWindowPos(W.HWND(hwnds[0]),W.HWND(0),left,36,1450,930,0x14),C.get_last_error()
    return runpy.run_path(str(Path(__file__).with_name('c20-runtime-window.py')))['verify_window'](browser,screen_left)
