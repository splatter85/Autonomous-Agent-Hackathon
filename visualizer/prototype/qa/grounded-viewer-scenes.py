"""Exercise the production Studio API (real Viewer rig, no external/desk calls).
Usage: python .../grounded-viewer-scenes.py NEW_OUTPUT_PATH
Dependencies: playwright, Chromium. Screenshots and ledger stay outside the repo."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import argparse, asyncio, json
from playwright.async_api import async_playwright

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript','.js':'text/javascript'}
CASES={
 'boss-nap':('typing-on-keyboard',), 'copier-overrun':(), 'window-cleaner':(), 'giant-window':(),
 'boss-awards-0':(), 'boss-awards-1':(), 'boss-awards-2':(), 'boss-awards-3':(),
 'oil-cooler-0':(), 'oil-cooler-1':(), 'oil-cooler-2':(), 'oil-cooler-3':(), 'squeaky-tile':(),
 **{'office-showdown-'+str(i):('Tug of war',) for i in range(5)}
}
async def run(out):
    root=Path(__file__).resolve().parents[2]; out.mkdir(parents=True,exist_ok=False)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(root)))
    Thread(target=server.serve_forever,daemon=True).start()
    origin='http://127.0.0.1:'+str(server.server_port); rows={}; errors=[]
    try:
      async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True,args=['--mute-audio'])
        # One isolated page at a time so background-tab RAF throttling cannot mask scene stalls.
        page=await browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
        page.on('pageerror',lambda e:errors.append(str(e)))
        await page.goto(origin+'/prototype/index.html?studio=1')
        await page.wait_for_function('window.visualizerStudio?.status().ready && window.pixelPreview',timeout=35000)
        for case,phase in CASES.items():
          key='office.'+case
          await page.evaluate("(id)=>visualizerStudio.run(id,{speed:2,room:'bright',sound:false,character:'pixel'})",key)
          selector='[data-office-showdown]' if 'office-showdown' in case else ('[data-copier-incident="active"]' if case=='copier-overrun' else '[data-ambient-encounter]')
          await page.wait_for_function("(sel)=>!!document.querySelector(sel)",arg=selector,timeout=12000)
          await page.screenshot(path=str(out/(case+'-entry.png')),clip=await page.locator('#workstation').bounding_box())
          if phase: await page.wait_for_function("(s)=>visualizerStudio.status().phase===s",arg=phase[0],timeout=22000)
          else: await page.wait_for_timeout(2550 if case!='copier-overrun' else 4000)
          rows[key]=await page.evaluate("""(sel)=>{const a=document.querySelector(sel);const s=visualizerStudio.status();return {phase:s.phase,attributes:Object.fromEntries([...a.attributes].map(x=>[x.name,x.value])),running:s.running,room:s.room,photo:[...document.querySelectorAll('#workstation image')].filter(e=>e.getAttribute('href')?.includes('photoreal')).length,cast:[...document.querySelectorAll('[data-colleague]')].map(x=>x.dataset.colleague)}}""",selector)
          assert rows[key]['running'],key
          await page.locator('#workstation').screenshot(path=str(out/(case+'-action.png')))
          # Natural end is important: Stop is not an acceptable substitute for an exit.
          await page.wait_for_function("!visualizerStudio.status().running",timeout=25000)
          assert not await page.locator(selector).count(),key+' retained scene'
          assert not (await page.evaluate('visualizerStudio.status().error')),key
          print(case,rows[key]['phase'],flush=True)
          (out/'report.json').write_text(json.dumps({'scenes':rows,'errors':errors},indent=2))
        await browser.close()
        assert not errors,errors
    finally: server.shutdown()
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output',type=Path);args=parser.parse_args();asyncio.run(run(args.output))

