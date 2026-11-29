"""Controlled-clock actual Chrome checks of the four mechanical polish proposals."""
import json, os, threading, hashlib
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence'/'polish-mechanical'
CLOCK="""(() => {
let pending=new Map(),id=0,now=0;
requestAnimationFrame=fn=>{pending.set(++id,fn);return id};
cancelAnimationFrame=id=>pending.delete(id);
window.__advance=async ms=>{
 for(let i=0;i<Math.ceil(ms/32);i++){
  now+=32;const batch=[...pending];pending.clear();
  for(const [id,fn] of batch)fn(now);
  await Promise.resolve();await Promise.resolve();
  if(i%16===0)await new Promise(r=>setTimeout(r,0));
 }
};
window.__go=async (which,previous=0)=>{
 for(let i=0;i<140;i++){
  await window.__advance(96);
  const p=window.pixelPreview,m=p.getMotion();
  const marks=[...document.querySelectorAll('[data-prop="active-paper"] [data-document-stamp],[data-prop="review-note"] [data-document-stamp]')];
  const count=marks.filter(el=>el.getAttribute('data-document-stamp')!=='none').length;
  if(which==='stamp'&&count>previous)return 'stamp';
  if(which==='outlet'&&m.props.capsule?.visible&&!m.held.capsule&&m.props.capsule.x>1230&&m.props.capsule.y<400)return 'outlet';
  if(which==='pressure'&&m.props.incoming?.visible&&m.props.incoming.y>245&&m.props.incoming.y<355)return 'pressure';
  if(!m.busy)return 'settled';
 }
 return 'continue';
};
})()"""
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT.parent)))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{http.server_port}/prototype/'
    errors=[];bad=[];cases=[];captures=[]
    receipt={'sourceHashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*') if p.suffix in ('.js','.mjs','.html','.css','.json')},'clock':'controlled 32 ms; not native audio latency','cases':cases,'pageErrors':errors,'failedResources':bad,'captures':captures}
    try:
        with sync_playwright() as pw:
            chrome=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
            browser=pw.chromium.launch(executable_path=str(chrome),headless=False,args=['--mute-audio'])
            page=browser.new_page(viewport={'width':1440,'height':1000})
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('response',lambda res:bad.append([res.status,res.url]) if res.status>=400 else None)
            page.route('**/favicon.ico',lambda route:route.fulfill(status=204))
            page.add_init_script(CLOCK)
            page.goto(url,wait_until='networkidle')
            page.wait_for_function('!!window.pixelPreview',timeout=15000)
            page.locator('#sound-toggle').click()
            def click(sel):page.locator(sel).first.evaluate('(el)=>el.click()')
            def check(sel,val):page.locator(sel).evaluate('(el,v)=>{el.checked=v;el.dispatchEvent(new Event("change",{bubbles:true}));}',val)
            def go(which,previous=0):
                for _ in range(15):
                    result=page.evaluate('([kind,n])=>window.__go(kind,n)',[which,previous])
                    if result!='continue':return result
                raise AssertionError('cycle did not settle')
            def capture(name):
                file=OUT/(name+'.jpg')
                page.locator('#workstation').screenshot(path=str(file),type='jpeg',quality=92)
                captures.append({'file':file.name,'sha256':hashlib.sha256(file.read_bytes()).hexdigest()})
            for cast in ['pixel','nexus','atlas','aureus']:
                click('#reset-preview')
                click(f'[data-character="{cast}"]')
                page.wait_for_function('(c)=>pixelPreview.getMotion().character===c',arg=cast,timeout=15000,polling=50)
                check('#auto-rotate',False);check('#office-life',False);check('#working-personality',False)
                for outcome in ['dispatch','review','local','split']:
                    click('#reset-preview')
                    check('#reduced-motion',False)
                    page.locator('#outcome').evaluate('(el,v)=>el.value=v',outcome)
                    click('#play-cycle')
                    if cast=='pixel' and outcome=='dispatch':
                        assert go('pressure')=='pressure'
                        capture('pixel-intake-pressure')
                    expected=2 if outcome=='split' else 1
                    for index in range(expected):
                        result=go('stamp',index)
                        if result!='stamp':
                            break
                        capture(f'{cast}-{outcome}-stamp-{index+1}')
                        # Move the physical stamp off the impression before taking the next capture.
                        page.evaluate('window.__advance(700)')
                    if cast=='pixel' and outcome=='dispatch':
                        assert go('outlet')=='outlet'
                        capture('pixel-outbound-pressure')
                    if go('settle')!='settled':raise AssertionError('did not settle')
                    data=page.evaluate("""()=>{const p=pixelPreview;const ep=p.sound.snapshot().epoch;
                    return {state:p.getState(),motion:p.getMotion(),events:p.trace().filter(e=>e.epoch===ep&&(e.kind==='stamp.contact'||e.kind==='stamp.skipped')),
                    cues:p.sound.trace().filter(e=>e.epoch===ep&&['stamp-thunk','valve-hiss','latch-click','nib'].includes(e.name))};}""")
                    contacts=[e for e in data['events'] if e['kind']=='stamp.contact']
                    st=data['state'];m=data['motion']
                    result={'cast':cast,'outcome':outcome,'contacts':contacts,'skipped':[e for e in data['events'] if e['kind']=='stamp.skipped'],
                    'received':len(st['received']),'completed':len(st['completed']),'reviews':len(st['reviews']),'dispatched':len(st['dispatched']),'delivered':len(st['delivered']),
                    'stampParked':m['props'].get('stamp'),'held':m['held'],'phase':st['phase'],'motionPhase':m['phase'],'cues':data['cues']}
                    cases.append(result)
                    print(cast,outcome,'stamp contacts',len(contacts),'skipped',result['skipped'],'phase',st['phase'],flush=True)
                    assert st['phase']=='idle' and not m['held'],result
                    assert len(st['received'])==1
                    assert len(st['completed'])==(0 if outcome=='review' else 1)
                    assert len(st['reviews'])==(1 if outcome in ('review','split') else 0)
                    assert len(st['delivered'])==(1 if outcome in ('dispatch','split') else 0)
                    assert m['props']['stamp']['x']==870 and m['props']['stamp']['y']==578
                    assert len(contacts)==expected,result
                    assert len([c for c in data['cues'] if c['name']=='stamp-thunk'])==expected
                    assert len([c for c in data['cues'] if c['name']=='valve-hiss' and c['disposition']=='played'])==(2 if outcome in ('dispatch','split') else 1)
                    if outcome in ('review','split'):
                        assert page.locator('[data-prop="review-stack"] [data-document-stamp="review"]').count()==1
            click('#reset-preview');check('#reduced-motion',True)
            page.locator('#outcome').evaluate('(el)=>el.value="dispatch"');click('#play-cycle')
            assert go('settle')=='settled'
            assert page.evaluate("pixelPreview.getState().delivered.length") == 1
            receipt['reducedMotion']='passed dispatch'
            # Stop with the stamp held before contact, then reset: no unearned mark.
            click('#reset-preview');check('#reduced-motion',False)
            page.locator('#outcome').evaluate('(el)=>el.value="dispatch"');click('#play-cycle')
            for _ in range(800):
                page.evaluate('window.__advance(96)')
                if page.evaluate("!!pixelPreview.getMotion().held.stamp"):break
            else:raise AssertionError('stamp pickup not reached')
            click('#stop-cycle')
            assert page.evaluate("!!pixelPreview.getMotion().held.stamp")
            assert page.locator('[data-prop="active-paper"] [data-document-stamp="done"]').count()==0
            click('#reset-preview')
            assert page.evaluate("!Object.keys(pixelPreview.getMotion().held).length && pixelPreview.getMotion().props.stamp.x===870")
            receipt['interruption']='passed Stop while stamp held and Reset'
            assert not errors and not bad,(errors,bad)
            browser.close()
            receipt['result']='passed'
    except Exception as exc:
        receipt['result']='failed';receipt['failure']=str(exc)
        raise
    finally:
        (OUT/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
        http.shutdown()
if __name__=='__main__':main()

