"""Focused browser smoke on the isolated polish worktree (no sandbox jobs)."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright
import threading, os, json
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT.parent)))
threading.Thread(target=http.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{http.server_port}/prototype/'
errors=[]
try:
    with sync_playwright() as p:
        chrome=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
        browser=p.chromium.launch(executable_path=str(chrome),headless=True,args=['--mute-audio'])
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url,wait_until='networkidle')
        page.wait_for_function('!!window.pixelPreview',timeout=15000)
        assert page.locator('#sandbox-toggle').is_disabled()
        page.locator('#cinema-toggle').click()
        assert page.locator('main').evaluate("(el)=>el.classList.contains('workshop-cinema')")
        page.keyboard.press('Escape')
        assert not page.locator('main').evaluate("(el)=>el.classList.contains('workshop-cinema')")
        page.locator('[data-room="study"]').click()
        page.wait_for_function("pixelPreview.getMotion().room==='study'")
        page.reload(wait_until='networkidle')
        page.wait_for_function("!!window.pixelPreview && pixelPreview.getMotion().room==='study'")
        page.locator('#preview-demo').click()
        page.wait_for_function("document.querySelector('[data-polish=\"tube-guide\"]').getAttribute('display')==='inline'",timeout=10000)
        page.wait_for_function("pixelPreview.getState().received.length===1",timeout=20000)
        assert not errors,errors
        browser.close()
        print(json.dumps({'status':'passed','checks':['startup','disabled sandbox','cinema and Escape','room persistence','anticipatory tube light','receipt'],'errors':errors}),flush=True)
finally:
    http.shutdown()
