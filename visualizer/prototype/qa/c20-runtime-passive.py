"""Observe the automatic office schedule at native speed, beside visible archived-video replay."""
import argparse,json,runpy,subprocess,time
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent;B=runpy.run_path(str(HERE/'c20-visual-chrome.py'))
def main(dest,url,seconds,screen_left=-1950):
    dest.mkdir(parents=True,exist_ok=False)
    out={'source':subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE,text=True).strip(),'mode':'native automatic office, no life previews','samples':[],'changes':[],'pictures':[],'errors':[]}
    with sync_playwright() as d:
        browser=d.chromium.launch(executable_path=str(B['CHROME']),headless=False,args=['--mute-audio',f'--window-position={screen_left},20','--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows'])
        try:
            p=browser.new_page(no_viewport=True)
            cdp=p.context.new_cdp_session(p);wid=cdp.send('Browser.getWindowForTarget')['windowId']
            cdp.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':screen_left,'top':20,'width':900,'height':605}})
            p.on('pageerror',lambda e:out['errors'].append(str(e)));p.route('**/favicon.ico',lambda r:r.fulfill(status=204))
            p.goto(url,wait_until='networkidle');p.wait_for_function('!!window.pixelPreview');out['chrome']=browser.version
            for control in ['#auto-rotate','#office-life','#idle-motion']:B['flag'](p,control,False)
            B['click'](p,'[data-character="pixel"]');B['flag'](p,'#reduced-motion',True);B['choose'](p,'#outcome','local');B['click'](p,'#play-cycle')
            p.wait_for_function('!pixelPreview.getMotion().busy',timeout=40000)
            B['flag'](p,'#reduced-motion',False);B['flag'](p,'#idle-motion',True);B['flag'](p,'#office-life',True)
            stage=p.locator('#workstation');stage.evaluate('s=>s.scrollIntoView({block:"center",behavior:"instant"})')
            cdp.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':screen_left,'top':20,'width':900,'height':605}})
            p.wait_for_timeout(150)
            out['bounds']=cdp.send('Browser.getWindowForTarget')['bounds']
            out['nativeWindow']=runpy.run_path(str(Path(__file__).with_name('c20-runtime-window.py')))['verify_window'](browser,screen_left)
            out['initialFacts']=p.evaluate('pixelPreview.getState()')
            p.evaluate('window.c20InitialFacts=JSON.stringify(pixelPreview.getState())')
            start=time.monotonic();previous=object();onset=0;middle=False
            while time.monotonic()-start<seconds:
                r=p.evaluate("""()=>{const a=pixelPreview,l=a.getLife();return {factsUnchanged:JSON.stringify(a.getState())===c20InitialFacts,t:performance.now(),office:l.background,foreground:l.foreground,phase:a.getMotion().phase,visible:document.visibilityState,screen:[screenX,screenY],
                  actors:[...document.querySelectorAll('[data-office-extra]')].map(e=>e.dataset.officeExtra),officeProps:[...document.querySelectorAll('[data-office-prop]')].map(e=>e.dataset.officeProp)}}""")
                r['elapsed']=round(time.monotonic()-start,3);out['samples'].append(r)
                changed=r['office']!=previous
                if changed:out['changes'].append(r.copy());previous=r['office'];onset=r['elapsed'];middle=False
                if changed or r['office'] and not middle and r['elapsed']-onset>3:
                    name=f"passive-{r['elapsed']:07.2f}-{r['office'] or 'clear'}.jpg";stage.screenshot(path=dest/name,type='jpeg',quality=90);out['pictures'].append(name)
                    if not changed:middle=True
                p.wait_for_timeout(450)
            out['finalFacts']=p.evaluate('pixelPreview.getState()');out['factEquality']=out['initialFacts']==out['finalFacts']
            if not out['factEquality'] or any(r['visible']!='visible' or not r['factsUnchanged'] for r in out['samples']):raise RuntimeError('Passive observation facts/visibility changed')
        finally:
            browser.close();(dest/'receipt.json').write_text(json.dumps(out,indent=1),encoding='utf8')
    print([(r['elapsed'],r['office']) for r in out['changes']],flush=True)
if __name__=='__main__':
    q=argparse.ArgumentParser();q.add_argument('out',type=Path);q.add_argument('--seconds',type=int,default=140);q.add_argument('--screen-left',type=int,default=-1950);q.add_argument('--url',default='http://127.0.0.1:56020/prototype/');a=q.parse_args();main(a.out,a.url,a.seconds,a.screen_left)
