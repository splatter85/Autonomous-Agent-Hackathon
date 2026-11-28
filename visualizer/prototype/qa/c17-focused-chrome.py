"""C17 focused rendered checks (not the AV15 qualification matrix)."""
import argparse, json, os, threading, hashlib
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
CHROME=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
CLOCK="""(() => {
let callbacks=new Map(), id=0, now=0;
requestAnimationFrame=fn=>{callbacks.set(++id,fn);return id};
cancelAnimationFrame=id=>callbacks.delete(id);
window.__advance=async ms=>{
for(let i=0;i<Math.ceil(ms/32);i++){
now+=32;let batch=[...callbacks];callbacks.clear();
for(let [id,f] of batch) f(now);
await Promise.resolve();await Promise.resolve();
if(i%16===0) await new Promise(r=>setTimeout(r,0));
}
};
})();"""
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
def run(out, chars, rooms, outcome="split"):
    out.mkdir(parents=True,exist_ok=True)
    http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT.parent)))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{http.server_port}/prototype/'
    errors=[]; records=[]
    try:
      with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=str(CHROME),headless=False,args=['--mute-audio'])
        page=browser.new_page(viewport={'width':1440,'height':1050},device_scale_factor=1)
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.route('**/favicon.ico',lambda r:r.fulfill(status=204))
        page.add_init_script(CLOCK)
        page.goto(url,wait_until='networkidle')
        page.wait_for_function('!!window.pixelPreview')
        def adv(ms=96): page.evaluate('(ms)=>window.__advance(ms)',ms)
        def click(s): page.locator(s).evaluate('(e)=>e.click()')
        def shot(prefix,phase):
            filename=f'{prefix}-{phase}.jpg'
            page.locator('.stage-column').screenshot(path=out/filename,type='jpeg',quality=92)
            records.append({'file':filename,'phase':phase,'motion':page.evaluate('pixelPreview.getMotion()')})
        for character in chars:
          for room in rooms:
            click('#reset-preview')
            click(f'[data-character="{character}"]')
            page.wait_for_function('(c)=>pixelPreview.getMotion().character===c',arg=character,polling=50)
            click(f'[data-room="{room}"]')
            page.wait_for_function('(r)=>pixelPreview.getMotion().room===r',arg=room,polling=50)
            page.evaluate("document.getElementById('idle-motion').checked=false;document.getElementById('long-work').checked=false;document.getElementById('outcome').value='"+outcome+"'")
            prefix=f'{character}-{room}'
            adv();shot(prefix,'rest')
            click('#play-cycle')
            phases=set()
            for i in range(700):
                adv(96)
                m=page.evaluate('pixelPreview.getMotion()')
                phase=m['phase']
                checks=[('intake','The intake prints',True),
                        ('pickup','Reaching for the edge',True),
                        ('retrieve','Retrieving the empty carrier',True),
                        ('lift','Lifting the empty carrier',True),
                        ('reading','Lifting and reading',True),
                        ('writing','Writing with the nib',True),
                        ('review','Carrying the sheet to review',True),
                        ('rolling','Folding and rolling',True),
                        ('loading','Sliding the result',True),
                        ('outbound','Carrying the closed capsule',True),
                        ('tube','Capsule travelling inside',True)]
                for name,match,condition in checks:
                    if name not in phases and match in phase and condition:
                        phases.add(name);adv(320);shot(prefix,name)
                m=page.evaluate('pixelPreview.getMotion()')
                if not m['busy']: break
                for name,hold in m.get('held',{}).items():
                    point=hold['point']; prop=m['props'][name]
                    import math
                    a=math.radians(prop['rotation'])
                    x=prop['x']+prop['scale']*(point['x']*math.cos(a)-point['y']*math.sin(a))
                    y=prop['y']+prop['scale']*(point['x']*math.sin(a)+point['y']*math.cos(a))
                    anchor=page.evaluate('pixelPreview.getAnchors()')[hold['side']+'Grip']
                    assert math.hypot(x-anchor['x'],y-anchor['y']) < .001,(character,phase,name)
            state=page.evaluate('pixelPreview.getState()')
            counts=[len(state[k]) for k in ('received','completed','dispatched','delivered','reviews')]
            records.append({'case':prefix,'counts':counts,'phases':sorted(phases),'busy':page.evaluate('pixelPreview.getMotion().busy')})
            print(prefix,counts,sorted(phases),flush=True)
            expected={'split':[1,1,1,1,1],'dispatch':[1,1,1,1,0],'review':[1,0,0,0,1],'local':[1,1,0,0,0]}[outcome]
            assert counts==expected,(state,page.evaluate('pixelPreview.getMotion()'))
            required={'intake','pickup'}
            if outcome in ('split','dispatch'): required |= {'retrieve','lift','rolling','loading','outbound','tube'}
            assert required <= phases,phases
            assert not page.evaluate('pixelPreview.getMotion().busy')
            shot(prefix,'end')
        browser.close()
    finally:
      http.shutdown()
      (out/'receipt.json').write_text(json.dumps({'headed':True,'muted':True,'errors':errors,'records':records},indent=2),encoding='utf8')
    assert not errors,errors

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--chars',nargs='+',default=['pixel','nexus','atlas','aureus'])
    ap.add_argument('--rooms',nargs='+',default=['bright','study'])
    ap.add_argument('--outcome',choices=['split','dispatch','review','local'],default='split')
    a=ap.parse_args()
    run(a.out,a.chars,a.rooms,a.outcome)
