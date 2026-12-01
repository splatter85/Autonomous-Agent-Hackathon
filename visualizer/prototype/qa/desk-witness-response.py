"""Check the optional colleagues' and Bell's reactions via the actual Studio UI.
Synthetic Studio only. Does not change or test any real-world physical mechanism.
Usage: python desk-witness-response.py NEW_OUTPUT_FOLDER"""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright
import sys,json
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript','.js':'text/javascript'}
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(Path(__file__).resolve().parents[2])))
Thread(target=http.serve_forever,daemon=True).start()
errors=[];runs=[]
try:
  with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--mute-audio'])
    page=browser.new_page(viewport={'width':1440,'height':900})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(f'http://127.0.0.1:{http.server_port}/prototype/index.html?studio=1')
    page.wait_for_function('window.visualizerStudio?.status().ready')
    for i in range(5):
      page.evaluate("""async()=>{window.officeProbe={witness:[],bell:[]};await visualizerStudio.run('office.desk-pop',{sound:false,speed:2});const g=visualizerStudio.status().generation;
        function next(t){if(g!==visualizerStudio.status().generation)return;
         const actors=[...document.querySelectorAll('[data-desk-pop-witness],[data-startled-visitor]')];
         if(actors.length)officeProbe.witness.push({t,actors:actors.map(a=>({who:a.dataset.colleague,transform:a.getAttribute('transform')}))});
         const b=document.querySelector('[data-bell-line]');if(b?.getAttribute('visibility')==='visible'&&officeProbe.bell.at(-1)!==b.dataset.bellLine)officeProbe.bell.push(b.dataset.bellLine);
         if(visualizerStudio.status().running)requestAnimationFrame(next);}
        requestAnimationFrame(next)}""")
      page.wait_for_function("pixelPreview.getLife().lastDeskPop",timeout=15000)
      if i in [1,2]: page.locator('#workstation').screenshot(path=str(out/(f'witness-{i}.png')))
      try:
        page.wait_for_function("document.querySelector('[data-bell-line]')?.getAttribute('visibility')==='visible'",timeout=4500)
        page.locator('#workstation').screenshot(path=str(out/(f'bell-{i}.png')))
      except Exception: pass
      page.wait_for_function("!visualizerStudio.status().running",timeout=25000)
      record=page.evaluate("officeProbe"); assert not page.locator('[data-bell-line],[data-desk-pop-witness],[data-startled-visitor]').count()
      runs.append(record); print(i,len(record['witness']),record['bell'],flush=True)
    browser.close()
  visits=[x for r in runs for x in r['bell']]
  assert len(set(visits))==4 and len(visits)==4,(visits,errors)
  assert any(len(f['actors'])==2 for r in runs for f in r['witness'])
  assert not errors,errors
  (out/'report.json').write_text(json.dumps({'runs':runs,'errors':errors}))
finally:http.shutdown()
