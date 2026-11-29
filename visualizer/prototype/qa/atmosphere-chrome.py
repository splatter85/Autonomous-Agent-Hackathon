"""Controlled-clock Chrome qualification for daylight, window weather, and room events."""
import json, os, threading, hashlib
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence'/'polish-atmosphere'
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
})()"""
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT.parent)))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{http.server_port}/prototype/'
    errors=[];bad=[];checks=[];captures=[]
    receipt={'sourceHashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*') if p.suffix in ('.js','.mjs','.html','.css','.json')},'clock':'controlled 32 ms; not native audio latency','checks':checks,'pageErrors':errors,'failedResources':bad,'captures':captures}
    try:
        with sync_playwright() as pw:
            chrome=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
            browser=pw.chromium.launch(executable_path=str(chrome),headless=False,args=['--mute-audio'])
            page=browser.new_page(viewport={'width':1536,'height':1080})
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
            page.on('response',lambda res:bad.append([res.status,res.url]) if res.status>=400 else None)
            page.route('**/favicon.ico',lambda route:route.fulfill(status=204))
            page.add_init_script(CLOCK)
            page.goto(url,wait_until='networkidle')
            page.wait_for_function('!!window.pixelPreview',timeout=15000,polling=50)
            def click(sel):page.locator(sel).first.evaluate('(el)=>el.click()')
            def check(sel,val):page.locator(sel).evaluate('(el,v)=>{el.checked=v;el.dispatchEvent(new Event("change",{bubbles:true}));}',val)
            def select(sel,val):page.locator(sel).evaluate('(el,v)=>{el.value=v;el.dispatchEvent(new Event("change",{bubbles:true}));}',val)
            def adv(ms=128):page.evaluate('(ms)=>window.__advance(ms)',ms)
            def frame():return page.evaluate('pixelPreview.getAtmosphere()')
            def assert_check(label,ok,detail=None):
                assert ok,(label,detail)
                checks.append({'name':label,'detail':detail});print('PASS',label,flush=True)
            def capture(name):
                file=OUT/(name+'.jpg')
                if file.exists():
                    file=OUT/(name+'-repeat-'+str(len(captures))+'.jpg')
                page.locator('#workstation').screenshot(path=str(file),type='jpeg',quality=94)
                captures.append({'file':file.name,'sha256':hashlib.sha256(file.read_bytes()).hexdigest()})
            def select_room(room):
                click(f'[data-room="{room}"]')
                page.wait_for_function('(r)=>pixelPreview.getMotion().room===r',arg=room,timeout=15000,polling=50)
                adv()
            def reset():
                click('#reset-preview');adv()
            def event_preview(event,weather='clear',time='day'):
                select('#atmosphere-time',time);select('#atmosphere-weather',weather)
                adv(256)
                for _ in range(120):
                    if not page.locator('#preview-atmosphere-event').is_disabled():break
                    adv(256)
                else:raise AssertionError('quiet event slot unavailable: '+event)
                select('#atmosphere-event',event);click('#preview-atmosphere-event');adv(128)
                assert frame()['event'] and frame()['event']['id']==event,frame()
                duration={'balloon':15000,'birds':7500,'leaf':10000,'fireflies':14000,'satellite':14000,'meteor':5200,'butterfly':10000,'dragonfly':7500}[event]
                adv(int(duration*.42))
                f=frame()
                assert f['event'] and f['event']['id']==event,f
                capture('event-'+event)
                assert_check('room event '+event,True,{'room':f['room'],'progress':f['event']['progress']})
            check('#auto-rotate',False);check('#office-life',True)
            for room in ['bright','study','observatory','conservatory']:
                reset();select_room(room);select('#atmosphere-weather','clear')
                before=page.evaluate('pixelPreview.getState()')
                for value,label in [('dawn','Dawn'),('day','Afternoon'),('dusk','Golden hour'),('night','Night')]:
                    select('#atmosphere-time',value);adv(160)
                    f=frame()
                    assert_check(room+' '+value,f['light']['label']==label,f['light'])
                    assert page.locator('[data-atmosphere-layer="window"]').get_attribute('mask')=='url(#workshop-atmosphere-'+room+')'
                    if value=='dusk':
                        rays=page.locator('[data-atmosphere-layer="sunbeams"]')
                        assert rays.get_attribute('display')=='inline'
                        first=page.locator('[data-sun-dust]').first
                        x=first.get_attribute('cx');y=first.get_attribute('cy')
                        adv(256)
                        assert_check(room+' dust drifts',x!=first.get_attribute('cx') or y!=first.get_attribute('cy'))
                        assert page.locator('[data-atmosphere-layer="desk-reflection"]').get_attribute('display')=='inline'
                    if value=='night':assert page.locator('[data-atmosphere-layer="sunbeams"]').get_attribute('display')=='none'
                    capture(room+'-'+value)
                assert_check(room+' lighting leaves facts unchanged',page.evaluate('pixelPreview.getState()')==before)
            reset();select_room('bright');select('#atmosphere-time','day')
            assert_check('sound remains off by default',page.evaluate('!pixelPreview.sound.enabled && pixelPreview.sound.weatherState()===null'))
            click('#sound-toggle');page.wait_for_function('pixelPreview.sound.snapshot().context==="running"',polling=50,timeout=10000)
            for weather in ['cloudy','rain','snow','rainbow']:
                select('#atmosphere-weather',weather);adv(256)
                f=frame();assert_check('weather '+weather,f['weather']['kind']==weather,f['weather'])
                capture('weather-'+weather)
                if weather in ('cloudy','rain','snow'):
                    expected={'cloudy':'wind','rain':'rain','snow':'snow'}[weather]
                    assert_check('weather bed '+weather,page.evaluate('pixelPreview.sound.weatherState()?.kind')==expected)
                else:assert page.evaluate('pixelPreview.sound.weatherState()===null')
            select('#atmosphere-weather','storm');adv(4490);capture('weather-storm-lightning')
            adv(640)
            assert_check('one thunder cue',page.evaluate("pixelPreview.sound.trace().filter(c=>c.name==='weather-thunder'&&c.disposition==='played').length") == 1)
            click('#sound-toggle');adv()
            assert_check('mute stops weather',page.evaluate('pixelPreview.sound.weatherState()===null'))
            for room,events in [('bright',['balloon','birds']),('study',['leaf','fireflies']),('observatory',['satellite','meteor']),('conservatory',['butterfly','dragonfly'])]:
                for event in events:
                    reset();select_room(room)
                    event_preview(event,time='night' if event in ('fireflies','meteor') else 'day')
            reset();select_room('bright');event_preview('balloon')
            select('#atmosphere-weather','rain');select('#atmosphere-time','dusk')
            select('#outcome','dispatch');click('#play-cycle')
            adv(256)
            assert_check('new work cancels optional room event',not frame()['event'] and page.evaluate('pixelPreview.getMotion().busy'))
            assert_check('weather remains decorative during work',frame()['weather']['kind']=='rain')
            for _ in range(180):
                adv(512)
                if not page.evaluate('pixelPreview.getMotion().busy'):break
            else:raise AssertionError('dispatch failed to settle')
            assert_check('complete dispatch under atmospheric effects',page.evaluate("(()=>{const s=pixelPreview.getState();return s.phase==='idle'&&s.received.length===1&&s.completed.length===1&&s.delivered.length===1&&!Object.keys(pixelPreview.getMotion().held).length})()"))
            capture('settled-dispatch-with-weather')
            check('#reduced-motion',True);adv()
            assert_check('reduced motion clears atmosphere',frame() is None and page.locator('[data-atmosphere-layer="window"]').get_attribute('display')=='none')
            check('#reduced-motion',False);adv()
            check('#office-life',False);adv()
            assert_check('office-life toggle clears atmosphere',frame() is None)
            check('#office-life',True);adv()
            check('#atmosphere-enabled',False);adv()
            assert_check('independent atmosphere toggle clears effects',frame() is None)
            check('#atmosphere-enabled',True);adv()
            click('#load-example');page.wait_for_function('!!pixelPreview.getObservation()',polling=50,timeout=10000);adv()
            assert_check('saved observations remain static and silent',frame() is None and page.evaluate('pixelPreview.sound.weatherState()===null'))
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
