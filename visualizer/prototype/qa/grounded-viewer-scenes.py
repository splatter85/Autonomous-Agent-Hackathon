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
async def run(out, chosen=()):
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
          if chosen and case not in chosen:continue
          key='office.'+case
          await page.evaluate("(id)=>visualizerStudio.run(id,{speed:2,room:'bright',sound:false,character:'pixel'})",key)
          selector='[data-office-showdown]' if 'office-showdown' in case else ('[data-copier-incident="active"]' if case=='copier-overrun' else '[data-ambient-encounter]')
          await page.wait_for_function("(sel)=>!!document.querySelector(sel)",arg=selector,timeout=12000)
          await page.screenshot(path=str(out/(case+'-entry.png')),clip=await page.locator('#workstation').bounding_box())
          # Sample the renderer clock rather than guessing a browser wall-clock delay.
          for label,mark in [('contact',.36),('action',.735 if case=='boss-nap' else .57),('exit',.87)]:
            await page.wait_for_function("(p)=>(pixelPreview.getLife().occurrence?.progress??0)>=p",arg=mark,timeout=25000)
            frame=await page.evaluate("""(sel)=>{const a=document.querySelector(sel),l=pixelPreview.getLife(),s=visualizerStudio.status(),r=pixelPreview.getSensory().renderedPose;return {phase:s.phase,progress:l.occurrence?.progress,attributes:Object.fromEntries([...a.attributes].map(x=>[x.name,x.value])),running:s.running,room:s.room,frame:l.grounded?.frame,worker:{view:r.view,tilt:r.tilt,left:r.leftGrip,right:r.rightGrip,eyes:r.gazeX,leftShoulder:r.leftShoulder,rightShoulder:r.rightShoulder},cast:[...document.querySelectorAll('[data-colleague]')].map(x=>x.dataset.colleague)}}""",selector)
            assert frame['running'],key
            if case=='copier-overrun' and label=='action':
              assert frame['frame']['workerTurn']>.95 and frame['worker']['view']=='left',('worker did not look',frame)
            rows.setdefault(key,{})[label]=frame
            await page.locator('#workstation').screenshot(path=str(out/(case+'-'+label+'.png')))
          # Natural end is important: Stop is not an acceptable substitute for an exit.
          await page.wait_for_function("!visualizerStudio.status().running",timeout=25000)
          assert not await page.locator(selector).count(),key+' retained scene'
          assert not (await page.evaluate('visualizerStudio.status().error')),key
          print(case,rows[key]['action']['phase'],flush=True)
          (out/'report.json').write_text(json.dumps({'scenes':rows,'errors':errors},indent=2))
        await browser.close()
        assert not errors,errors
    finally: server.shutdown()
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output',type=Path);parser.add_argument('--cases',nargs='*',choices=CASES);args=parser.parse_args();asyncio.run(run(args.output,args.cases))

