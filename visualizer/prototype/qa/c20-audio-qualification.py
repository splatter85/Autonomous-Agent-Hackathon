"""C20 installed-Chrome qualification of effects, automatic music and generated fixtures."""
import argparse
import base64
import hashlib
import json
import os
import runpy
import subprocess
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'qa'
BASE = os.environ.get('C20_AUDIO_SOURCE', 'bdc87a2440fb0f05f5d13a0d3911d62a938601dd')
assert len(BASE)==40 and set(BASE)<=set('0123456789abcdef'), 'Expected an exact Git commit'
URL = os.environ.get('C20_AUDIO_URL', 'http://127.0.0.1:56020/prototype/')
CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'
os.environ['C19_AUDIO_URL'] = URL
C18 = runpy.run_path(str(QA/'c18-audio-chrome.py'))
C19 = runpy.run_path(str(QA/'c19-audio-review-chrome.py'))
SETUP = runpy.run_path(str(QA/'c18-ledger-dj-chrome.py'))
FILES = ('app.js','index.html','scene-calibration.json','sound.js','c18-idle.mjs','living-workshop.mjs',
         'motion.js','personality.js','cast-rig.js','cinematic-rig.js','automatic-dj-core.mjs','automatic-dj.mjs','automatic-dj.config.json',
         'c18-dj-library.mjs','c18-dj-prepare.mjs','c18-dj-setup.mjs','music-setup.html','observation-feed.mjs')
HELPERS = ['c18-audio-chrome.py','c16-recovery-fixture-chrome.py','c19-audio-review-chrome.py',
           'c18-ledger-dj-chrome.py','c18-dj-feed-chrome.py','automatic-dj-browser.py',
           'c20-audio-graph.mjs','c20-audio-qualification.py']

def utc():
    return datetime.now(timezone.utc).isoformat()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_sources():
    paths=list(FILES)+['qa/'+name for name in HELPERS]
    hashes={name:sha((ROOT/name).read_bytes()) for name in paths}
    for name in FILES:
        assert sha(urlopen(URL+name,timeout=10).read())==hashes[name], 'Served bytes differ: '+name
    overlay=json.loads(os.environ.get('C20_AUDIO_CALIBRATION_HASHES','{}'))
    assert set(overlay) <= {'app.js','living-workshop.mjs'}
    for name,pin in overlay.items():
        assert hashes[name]==pin, 'Unexpected provisional calibration bytes: '+name
    subprocess.run(['git','diff','--exit-code',BASE,'--',*(name for name in FILES if name not in overlay)],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    return hashes

def clean_page(browser, errors):
    page=browser.new_page(viewport={'width':1440,'height':960},reduced_motion='no-preference')
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    return page

def unlock(page):
    page.locator('#sound-toggle').focus()
    page.keyboard.press('Enter')
    page.wait_for_function("pixelPreview.sound.snapshot().context==='running'",polling=50)

def ready(page):
    page.add_init_script(C18['CLOCK'])
    page.goto(URL,wait_until='domcontentloaded')
    page.wait_for_function('!!window.pixelPreview',polling=50)
    page.evaluate('advance(2)')
    unlock(page)

def effects(browser, out, errors, save):
    page=clean_page(browser,errors)
    try:
        a=C18['exercise'](page,URL,out)
        assert max(c['row']['scheduledMs']-c['row']['visualMs'] for c in a['contacts'])<=80
        save('penTap',a)
    finally: page.close()
    page=clean_page(browser,errors)
    try:
        a=C19['observed_idle_exit'](page)
        assert a['decorativeVoiceCancelled']
        save('maintainedIdleExit',a)
        trim=C19['trimmed_late_handoff'](page)
        assert trim['trimmedAudioRemainedSilent']
        save('lateTrim',trim)
    finally: page.close()
    page=clean_page(browser,errors)
    try:
        a=C19['intake_panning'](page)
        assert a['matches']
        save('intakePannerAutomation',a)
    finally: page.close()

def foley(browser,out,errors,save):
    page=clean_page(browser,errors)
    try:
        ready(page)
        a=page.evaluate("import('./qa/c20-audio-graph.mjs').then(m=>m.captureEffects())")
        media=base64.b64decode(a.pop('base64'),validate=True)
        (out/'effects-stereo.webm').write_bytes(media)
        save('stereoGraph',{**a,'recording':'effects-stereo.webm','bytes':len(media),'sha256':sha(media)})
        wakes=page.evaluate("import('./qa/c20-audio-graph.mjs').then(m=>m.wakeCases())")
        save('wakeComponentAndGraph',wakes)
    finally: page.close()

def life(browser,out,errors,save):
    for kind in ('thumbs','hat','popper','blower','fireworks','desk-pop'):
        page=clean_page(browser,errors)
        try:
            ready(page)
            page.evaluate("""() => {document.querySelector('#reduced-motion').checked=false;
              document.querySelector('#office-life').checked=true;
              document.querySelector('.office-preview').open=true;}""")
            save('life-'+kind,page.evaluate("k=>import('./qa/c20-audio-graph.mjs').then(m=>m.decorations(k))",kind))
        finally: page.close()

def sonny_hat(browser,out,errors,save):
    page=clean_page(browser,errors)
    try:
        page.goto(URL,wait_until="domcontentloaded")
        page.wait_for_function("!!window.pixelPreview")
        page.locator('[data-character="nexus"]').evaluate('e=>e.click()')
        page.wait_for_function("pixelPreview.getMotion().character==='nexus'")
        unlock(page)
        page.evaluate("""() => {
          document.querySelector('.office-preview').open=true;
          document.querySelector('#office-life').checked=true;
          document.querySelector('#life-kind').value='hat';
          window.hatFacts=pixelPreview.getState();
          window.hatSamples=[];
          function sample(){
            const h=document.querySelector('[data-celebration=hat]');
            const row=pixelPreview.sound.trace().filter(r=>r.name==='hat').at(-1);
            hatSamples.push({at:performance.now(),owner:h?.dataset.handOwned??null,played:row?.id??null,
              soundAt:row?.scheduledMs??null,active:pixelPreview.sound.snapshot().active});
            window.hatRaf=requestAnimationFrame(sample);
          }
          sample();
          document.querySelector('#preview-life').click();
        }""")
        page.wait_for_function("hatSamples.some(r=>r.owner==='head' && r.played)",polling=10)
        page.locator('#stop-cycle').evaluate('e=>{if(e.disabled)throw Error("Stop unavailable");e.click()}')
        page.wait_for_timeout(350)
        data=page.evaluate("""() => {
          cancelAnimationFrame(hatRaf);
          const firstHead=hatSamples.find(r=>r.owner==='head');
          const firstSound=hatSamples.find(r=>r.played);
          const rows=pixelPreview.sound.trace().filter(r=>r.name==='hat');
          return {firstHead,firstSound,priorHand:hatSamples.some(r=>r.owner==='right' && !r.played),
            sameFacts:JSON.stringify(hatFacts)===JSON.stringify(pixelPreview.getState()),rows,
            after:{sound:pixelPreview.sound.snapshot(),hat:!!document.querySelector('[data-celebration=hat]'),
              nativeContact:!!pixelPreview.getSensory().renderedPose.rightContact},sampleCount:hatSamples.length};
        }""")
        save('sonnyHatNativeStop',data)
        assert data['priorHand'] and data['sameFacts'] and data['firstSound']['played']==data['firstHead']['played']
        assert abs(data['firstHead']['at']-data['firstSound']['soundAt'])<=80
        assert not data['after']['sound']['active'] and not data['after']['hat'] and not data['after']['nativeContact']
    finally: page.close()


def pixel_printer(browser,out,errors,save):
    for outcome in ("dispatch","review","split"):
        p=clean_page(browser,errors)
        try:
            p.goto(URL,wait_until="domcontentloaded")
            p.wait_for_function("window.pixelPreview?.getMotion().character==='pixel'")
            unlock(p)
            p.evaluate("""kind=>{
              const paper=document.querySelector('[data-prop=active-paper]');
              const select=document.querySelector('#outcome');
              select.value=kind;
              select.dispatchEvent(new Event('change',{bubbles:true}));
              window.paperProbe={frames:[],longFrames:[],visible:document.visibilityState};
              if(PerformanceObserver.supportedEntryTypes.includes('long-animation-frame')){
                const po=new PerformanceObserver(list=>paperProbe.longFrames.push(...list.getEntries().map(x=>[x.startTime,x.duration])));
                po.observe({type:'long-animation-frame',buffered:false});
              }
              const visible=()=>paper.getAttribute('display')!=='none'&&getComputedStyle(paper).display!=='none';
              const status=()=>({at:performance.now(),transform:paper.getAttribute('transform'),
                bounds:paper.getBoundingClientRect().toJSON(),parent:paper.parentNode?.getAttribute('data-layer')});
              const obs=new MutationObserver(()=>{
                if(!paperProbe.firstDOM&&visible()){paperProbe.firstDOM=status();obs.disconnect();}
              });
              obs.observe(paper,{attributes:true});
              function frame(stamp){
                const seen=visible();
                const at=performance.now();
                paperProbe.frames.push([stamp,at,seen]);
                if(seen&&!paperProbe.firstRAF)paperProbe.firstRAF=status();
                if(paperProbe.firstRAF&&at-paperProbe.firstRAF.at>200)return;
                requestAnimationFrame(frame);
              }
              requestAnimationFrame(frame);
              document.querySelector('#play-cycle').click();
            }""",outcome)
            p.wait_for_function("paperProbe.firstRAF && performance.now()-paperProbe.firstRAF.at>250",timeout=12000,polling=20)
            row=p.evaluate("""()=>{
              const trace=pixelPreview.sound.trace().filter(e=>e.name==='printer');
              const at=trace[0].visualMs,near=paperProbe.frames.filter(r=>Math.abs(r[1]-at)<300);
              const gaps=near.slice(1).map((r,i)=>r[1]-near[i][1]);
              return {trace,firstDOM:paperProbe.firstDOM,firstRAF:paperProbe.firstRAF,visibility:paperProbe.visible,
                nearRAF:near,maxLocalRafGapMs:Math.max(...gaps),longFrames:paperProbe.longFrames,
                domMinusScheduledMs:paperProbe.firstDOM.at-trace[0].scheduledMs,
                firstRAFMinusScheduledMs:paperProbe.firstRAF.at-trace[0].scheduledMs};
            }""")
            save("nativePixelPrinter-"+outcome,row)
            assert row['visibility']=='visible' and len(row['trace'])==1 and row['trace'][0]['disposition']=='played'
            assert row['firstRAF']['bounds']['width']>0 and row['firstRAF']['bounds']['height']>0
            assert abs(row['firstRAFMinusScheduledMs'])<=80
            p.locator('#stop-cycle').evaluate('e=>e.click()')
        finally: p.close()


def setup(browser,out,errors,save):
    page=clean_page(browser,errors)
    try:
        config=SETUP['select_music'](page,URL)
        result=SETUP['play_music'](page,URL,config)
        ui=page.locator('.music-control').evaluate("""e=>({inputs:[...e.querySelectorAll('input,button,select')].map(x=>[x.id,x.type]),
            setupLinks:[...document.querySelectorAll('a[href$="music-setup.html"]')].map(a=>({href:a.getAttribute('href'),details:!!a.closest('details')}))})""")
        assert ui['inputs']==[['music-volume','range']] and len(ui['setupLinks'])==1
        save('ownerSetup',{'trackCount':len(config['tracks']),'groups':config['groups'],'timing':[t['timing'] for t in config['tracks']],
            'invalidReplacementPreservedPrevious':True,'ui':ui,**result})
    finally: page.close()

def synthetic_fixture():
    # Reuse only the generated input and offline analyser definitions from the historical probe.
    # Stop before its top-level server or browser launcher. All launch and routing are explicit below.
    path=QA/'automatic-dj-browser.py'
    source,marker,_=path.read_text(encoding='utf8').partition("\nserver = ThreadingHTTPServer(")
    assert marker and 'chromium.launch' not in source
    scope={'__file__':str(path)}
    exec(compile(source,str(path),'exec'),scope)
    return scope

def dj_context(browser,fixture,errors,soak=False):
    context=browser.new_context(no_viewport=soak)
    config=json.loads(json.dumps(fixture['config']))
    html=fixture['html'].decode()
    failed=[]
    if soak:
        # All three are owner-authorized test identifiers. No local music is opened.
        tracks=config['tracks'][:2]
        for t in tracks:
            t.pop('timing',None)
            t['trim']={'in':0,'out':12}
        config={'version':1,'groups':{'calm':['unreadable','corrupt','calm','ramp'],'ramp':[],'high':[]},
                'tracks':[{'id':'unreadable','src':'music/unreadable.wav','label':'missing fixture'},{'id':'corrupt','src':'music/corrupt.wav','label':'invalid authored WAV'}]+tracks}
        html=html.replace('now:()=>mono','random:()=>0,now:()=>performance.now()')
        assert 'random:()=>0,now:()=>performance.now()' in html
        context.add_init_script("""Object.defineProperty(window,'indexedDB',{get(){throw new DOMException('Optional storage denied','SecurityError')}});""")
    marker='window.dj = createAutomaticDj('
    assert html.count(marker)==1
    # Seed only our generated same-origin player, immediately before its real controller reads volume.
    html=html.replace(marker,"localStorage.setItem('operator-workshop.music-volume.v1','.45');"+marker)
    def serve(route):
        name=urlsplit(route.request.url).path
        if name.endswith('/qa-dj-player.html'):
            route.fulfill(content_type='text/html',body=html)
        elif name.endswith('/automatic-dj.config.json'):
            route.fulfill(json=config)
        elif '/music/' in name:
            key=name[name.index('/music/'):]
            if key=='/music/corrupt.wav' and soak:
                failed.append({'path':key,'utc':utc(),'httpStatus':200,'content':'invalid WAV bytes'})
                route.fulfill(content_type='audio/wav',body=b'RIFF-authored-invalid-WAVE')
            elif key in fixture['audio']:
                route.fulfill(content_type='audio/wav',body=fixture['audio'][key])
            else:
                failed.append({'path':key,'utc':utc()})
                route.fulfill(status=404,body='authored missing fixture')
        else: route.continue_()
    context.route('**/*',serve)
    context.on('page',lambda p:p.on('pageerror',lambda e:errors.append(str(e))))
    return context,failed

def dispose(p):
    result=p.evaluate("""async()=>{const old=window.musicContext;dj.dispose();
      if(old){for(let i=0;i<30&&old.state!=='closed';i++)await new Promise(r=>setTimeout(r,5));}
      return {after:dj.getState(),oldContext:old?.state??null};}""")
    assert not result['after']['ownsPlayback'] and not result['after']['planned'] and result['after']['context']=='none'
    assert result['oldContext'] in (None,'closed')
    return result

def wait_permission(page,save,label):
    page.wait_for_function('!!window.dj',timeout=8000)
    try:
        page.wait_for_function("dj.getState().status==='permission'",timeout=6000)
    finally:
        data=page.evaluate("""()=>({url:location.href,secure:isSecureContext,locks:!!navigator.locks,
          activation:{hasBeenActive:navigator.userActivation.hasBeenActive,isActive:navigator.userActivation.isActive},
          stored:localStorage.getItem('operator-workshop.music-volume.v1'),state:dj.getState(),
          reports:reports.slice(-12),visibility:document.visibilityState})""")
        save(label,data)


def lifecycle(browser,out,errors,save):
    context,_=dj_context(browser,synthetic_fixture(),errors)
    try:
        first=context.new_page()
        first.goto(URL+'qa-dj-player.html')
        wait_permission(first,save,'ownerPermission')
        denied=first.evaluate('dj.getState()')
        first.locator('input').press('ArrowRight')
        first.wait_for_function("dj.getState().status==='playing' && rms()>.018")
        before=first.evaluate('({state:dj.getState(),rms:rms()})')
        assert before['state']['volume']==.46
        second=context.new_page()
        second.goto(URL+'qa-dj-player.html')
        second.locator('input').press('ArrowRight')
        second.wait_for_function("dj.getState().status==='other'")
        waiting=second.evaluate('rms()')
        assert waiting==0 and first.evaluate('dj.getState().ownsPlayback')
        first.evaluate("cut(1,1);mono=8500")
        first.wait_for_function("dj.getState().planned?.technique==='beat-eq'",timeout=15000)
        plan=first.evaluate('dj.getState().planned')
        first.wait_for_function("musicContext.currentTime>dj.getState().planned.startsAt+.2",timeout=17000)
        t=first.evaluate('musicContext.currentTime')
        first.locator('input').press('Home')
        first.wait_for_function('rms()<1e-7',polling=10)
        zero=first.evaluate('({rms:rms(),t:musicContext.currentTime})')
        assert zero['t']-t<.25
        first.wait_for_function('!dj.getState().ownsPlayback')
        second.wait_for_function("dj.getState().status==='playing' && rms()>.018")
        contrast=second.evaluate('rms()')
        # Advance only the authored workload clock. The deck and graph remain on native audio time.
        second.evaluate('cut(1,5);mono=8500;cut(2,5)')
        second.wait_for_function("dj.getState().target==='ramp'")
        second.evaluate('cut(3,5);mono=40000;cut(4,5)')
        second.wait_for_function("dj.getState().target==='high'")
        second.wait_for_function("dj.getState().trackId==='high' && rms()>.009",timeout=50000)
        save('highWorkloadPlayback',second.evaluate('({state:dj.getState(),rms:rms(),audioTime:musicContext.currentTime,workloadClock:mono})'))
        echo=first.evaluate('render()')
        dry=first.evaluate('render(false)')
        residuals=first.evaluate('render(false,true)')
        assert max(map(abs,residuals))<20 and echo['plan']['technique']=='beat-eq-echo'
        assert abs(echo['credibleTail']-dry['credibleTail'])>.0001 and abs(echo['afterTail']-dry['afterTail'])<1e-6
        assert .05<echo['peak']<.8 and echo['peakStep']<.05 and echo['overlap']>.02
        save('djLifecycle',{'autoplay':denied,'firstOwner':before,'waitingRms':waiting,'plan':plan,
            'zeroRms':zero['rms'],'zeroElapsedSeconds':zero['t']-t,'successorRms':contrast,
            'beatResidualMs':residuals,'echo':echo,'dry':dry,'disposed':[dispose(first),dispose(second)]})
    finally: context.close()
 
def maintained(browser,out,errors,save):
    producer=runpy.run_path(str(QA/'c16-recovery-fixture-chrome.py'))
    page=clean_page(browser,errors)
    endpoint='/qa-c20-pressure.json'
    cut=[producer['publication'](20,ttl=13)]
    polls=[]
    def respond(route):
        polls.append(utc())
        route.fulfill(json=cut[0])
    page.route('**/observation-source.json',lambda r:r.fulfill(json={'enabled':True,'endpoint':endpoint,
        'provenance':'fixture','producer':'c16-browser-fixture','version':2,'scope':producer['SCOPE']}))
    page.route('**'+endpoint,respond)
    state='pixelPreview.dj.getState()'
    try:
        page.goto(URL)
        page.wait_for_function("window.pixelPreview && "+state+".mode==='replay' && "+state+".pressureReason==='workload'")
        fresh=page.evaluate(state)
        page.wait_for_function(state+".target==='ramp'",timeout=14500)
        ramp=page.evaluate(state)
        assert page.evaluate('pixelPreview.getObservation().workload.pending')==5
        page.wait_for_function("document.querySelector('#source-mode').textContent.includes('Last known') && "+state+".mode===null",timeout=9000)
        stale=page.evaluate(state)
        page.wait_for_function(state+".target==='calm'",timeout=11000)
        calm=page.evaluate(state)
        cut[0]=producer['publication'](21,phase='idle',ttl=15)
        facts=cut[0]['packets'][0]['facts']
        facts['activity']={'phase':'idle'}
        facts['workerQueue']['pending']=[]
        page.wait_for_function(state+".mode==='replay' && "+state+".pressureReason==='idle'",timeout=8000)
        recovered=page.evaluate(state)
        assert recovered['volume']==0 and len(polls)>=4
        save('maintainedPressure',dict(fresh=fresh,ramp=ramp,stale=stale,calm=calm,recovered=recovered,polls=polls))
    finally: page.close()

def soak(browser,out,errors,save):
    context,failed=dj_context(browser,synthetic_fixture(),errors,soak=True)
    try:
        p=context.new_page()
        control=browser.new_browser_cdp_session()
        tab=context.new_cdp_session(p)
        target=tab.send('Target.getTargetInfo')['targetInfo']['targetId']
        wid=control.send('Browser.getWindowForTarget',{'targetId':target})['windowId']
        control.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'windowState':'normal'}})
        control.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':-4250,'top':20,'width':850,'height':600}})
        bounds=control.send('Browser.getWindowBounds',{'windowId':wid})['bounds']
        assert bounds['windowState']=='normal',bounds
        p.goto(URL+'qa-dj-player.html')
        screen=p.evaluate('() => ({left:screen.availLeft,top:screen.availTop,width:screen.availWidth,height:screen.availHeight,x:screenX,y:screenY,outerWidth,outerHeight,visible:document.visibilityState})')
        save('soakDisplay',{'cdpBounds':bounds,'actual':screen})
        assert screen['left'] < -3000 and screen['left'] <= screen['x'] and screen['x']+screen['outerWidth'] <= screen['left']+screen['width']+10,screen
        p.wait_for_function("window.dj && dj.getState().volume>0 && !['loading','invalid','unavailable'].includes(dj.getState().status)",timeout=8000)
        save('soakBeforeGesture',p.evaluate("({state:dj.getState(),stored:localStorage.getItem('operator-workshop.music-volume.v1'),activated:navigator.userActivation.hasBeenActive})"))
        p.locator('input').press('ArrowRight')
        p.wait_for_function("dj.getState().status==='playing' && rms()>.004")
        assert {f['path'] for f in failed} >= {'/music/unreadable.wav','/music/corrupt.wav'},failed
        assert p.evaluate("() => {try { void window.indexedDB; return false } catch(e) {return e.name==='SecurityError'}}")
        p.evaluate("""async () => {
          const mod=new Blob([`class Meter extends AudioWorkletProcessor {
            constructor() {
              super();
              this.stats={quanta:0,frames:0,missingQuanta:0,silentQuanta:0,peak:0,minRms:1,firstFrame:null,lastFrame:null};
              this.port.onmessage=()=>this.port.postMessage(this.stats);
            }
            process(inputs) {
              const ch=inputs[0]?.[0],s=this.stats;
              s.quanta++;
              if(!ch?.length){s.missingQuanta++;return true;}
              if(s.firstFrame===null)s.firstFrame=currentFrame;
              s.lastFrame=currentFrame+ch.length;
              let sum=0;
              for(const value of ch){sum+=value*value;s.peak=Math.max(s.peak,Math.abs(value));}
              const rms=Math.sqrt(sum/ch.length);
              s.minRms=Math.min(s.minRms,rms);
              if(rms<1e-7)s.silentQuanta++;
              s.frames+=ch.length;
              return true;
            }
          } registerProcessor('c20-continuity',Meter);`],{type:'text/javascript'});
          const url=URL.createObjectURL(mod);
          try{await musicContext.audioWorklet.addModule(url);}finally{URL.revokeObjectURL(url);}
          const meter=new AudioWorkletNode(musicContext,'c20-continuity');
          const sink=musicContext.createGain();
          sink.gain.value=0;
          analyser.connect(meter).connect(sink).connect(musicContext.destination);
          window.readContinuity=()=>new Promise(resolve=>{
            meter.port.onmessage=e=>resolve(e.data);
            meter.port.postMessage('snapshot');
          });
          window.observations=[];
          window.sampleTimer=setInterval(()=>{
            const state=dj.getState();
            observations.push({t:musicContext.currentTime,at:performance.now(),rms:rms(),track:state.trackId,
              status:state.status,owns:state.ownsPlayback,visibility:document.visibilityState,
              method:state.planned?.technique??null});
          },250);
        }""")
        start=time.monotonic()
        seconds=int(os.environ.get('C20_AUDIO_SOAK_SECONDS','600'))
        assert seconds>=15
        while (remaining:=seconds-(time.monotonic()-start))>0:
            p.wait_for_timeout(min(30,remaining)*1000)
            progress=p.evaluate("({samples:observations.length,t:musicContext.currentTime,state:dj.getState()})")
            print('soak',int(time.monotonic()-start),progress,flush=True)
        rows=p.evaluate('clearInterval(sampleTimer);observations')
        continuity=p.evaluate('readContinuity()')
        ids=list(dict.fromkeys(r['track'] for r in rows))
        boundaries=sum(a['track']!=b['track'] for a,b in zip(rows,rows[1:]))
        peak=max(r['rms'] for r in rows)
        quiet=sum(r['rms']<1e-7 for r in rows)
        audio_elapsed=rows[-1]['t']-rows[0]['t']
        gaps=[(b['at']-a['at']) for a,b in zip(rows,rows[1:])]
        now=time.monotonic()-start
        result={'requestedSeconds':seconds,'elapsedWallSeconds':now,'audioSeconds':audio_elapsed,
            'audioSampleRate':p.evaluate('musicContext.sampleRate'),'samples':len(rows),'windowBounds':bounds,
            'sampleIntervalMs':250,'postMasterContinuous':continuity,'largestSamplingGapMs':max(gaps),'maxRms':peak,'silentSamples':quiet,
            'visibleSamples':sum(r['visibility']=='visible' for r in rows),
            'naturalBoundaries':boundaries,'tracks':ids,'techniques':sorted({r['method'] for r in rows if r['method']}),
            'failedCandidateRequests':failed,'optionalIndexedDbDenied':True,'disposed':dispose(p)}
        (out/'soak-samples.json').write_text(json.dumps(rows,separators=(',',':'))+'\n',encoding='utf8')
        save('soak',result)
        assert continuity['frames'] >= 44100*seconds*.96 and continuity['silentQuanta']==0 and continuity['missingQuanta']<=1
        assert continuity['lastFrame']-continuity['firstFrame']==continuity['frames'] and 0 < continuity['peak'] < 1
        assert audio_elapsed>=seconds*.96 and len(rows)>=seconds*3 and quiet==0 and peak>.01
        assert all(r['owns'] and r['status']=='playing' and r['visibility']=='visible' for r in rows) and 'fade' in result['techniques']
        assert set(ids)=={'calm','ramp'} and boundaries>=max(1,seconds//15)
    finally: context.close()

def transport(browser,out,errors,save):
    context=browser.new_context(viewport={'width':1440,'height':960})
    page=context.new_page()
    page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        ready(page)
        page.evaluate("""() => {
          const s=pixelPreview.sound;
          window.emitFx=(id)=>s.cue('roll',{id,epoch:s.snapshot().epoch});
          window.events=[];
          document.addEventListener('visibilitychange',e=>events.push({hidden:document.hidden,trusted:e.isTrusted}));
          document.querySelector('#play-cycle').click();
        }""")
        paused=page.evaluate("""() => {
          const s=pixelPreview.sound;
          const played=emitFx('before-pause');
          document.querySelector('#pause-cycle').click();
          const silenced=s.snapshot();
          const held=emitFx('during-pause');
          document.querySelector('#pause-cycle').click();
          return {played,silenced,held,replay:emitFx('during-pause')};
        }""")
        assert paused['played'] and paused['silenced']['paused'] and paused['silenced']['active']==0 and not paused['held'] and not paused['replay']
        stopped=page.evaluate("""()=>{const s=pixelPreview.sound,epoch=s.snapshot().epoch;
          const played=emitFx('before-stop');document.querySelector('#stop-cycle').click();
          return {played,epoch,after:s.snapshot(),old:s.cue('paper',{id:'stale',epoch})};}""")
        assert stopped['played'] and stopped['after']['active']==0 and not stopped['old']
        assert page.evaluate("emitFx('before-mute')")
        page.locator('#sound-toggle').press('Enter')
        muted=page.evaluate("({snapshot:pixelPreview.sound.snapshot(),during:emitFx('during-mute')})")
        assert not muted['snapshot']['enabled'] and not muted['snapshot']['active'] and not muted['during']
        unlock(page)
        assert not page.evaluate("emitFx('during-mute')")
        retired=page.evaluate("""async() => {
          const s=pixelPreview.sound,cap=s.createCaptureStream(),track=cap.stream.getAudioTracks()[0];
          const played=emitFx('before-dispose'),before={track:track.readyState,snapshot:s.snapshot()};
          pixelPreview.dispose();
          return {played,before,after:track.readyState,snapshot:s.snapshot(),retry:await s.setEnabled(true)};
        }""")
        assert retired['played'] and retired['before']['track']=='live' and retired['before']['snapshot']['active']>0
        assert retired['after']=='ended' and not retired['snapshot']['active'] and retired['snapshot']['context']=='unopened' and not retired['retry']
        save('effectsTransport',dict(paused=paused,stopped=stopped,muted=muted,retired=retired))
    finally: context.close()

GROUPS={f.__name__:f for f in (effects,foley,life,sonny_hat,pixel_printer,transport,setup,lifecycle,maintained,soak)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--groups',nargs='+',required=True,choices=GROUPS)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    report={'utcStart':utc(),'sourceBase':BASE,'checkoutAtStart':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'installedChrome':str(CHROME),'headed':True,'physicalOutputMuted':True,'temporaryProfile':True,
            'fixture':'Loopback authored data and algorithmically generated music only','groups':args.groups,
            'calibrationOverrides':json.loads(os.environ.get('C20_AUDIO_CALIBRATION_HASHES','{}')),
            'sourceHashes':verify_sources(),'results':{},'failedGroups':{},'pageErrors':[]}
    def write():
        (args.out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    def save(name,data):
        report['results'][name]=data
        write()
        print('measured',name,flush=True)
    try:
        with sync_playwright() as pw:
            flags=['--mute-audio']
            if all(g in ('lifecycle','soak') for g in args.groups):flags+=['--window-position=-4250,20','--window-size=850,600']
            browser=pw.chromium.launch(executable_path=str(CHROME),headless=False,args=flags,
                ignore_default_args=['--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows'])
            try:
                report['chromeVersion']=browser.version
                for group in args.groups:
                    print('starting',group,utc(),flush=True)
                    try: GROUPS[group](browser,args.out,report['pageErrors'],save)
                    except Exception:
                        report['failedGroups'][group]=traceback.format_exc()
                        print(report['failedGroups'][group],flush=True)
                        write()
            finally: browser.close()
    finally:
        report['utcEnd']=utc()
        report['sourceStable']=verify_sources()==report['sourceHashes']
        write()
    if report['failedGroups'] or report['pageErrors'] or not report['sourceStable']:
        raise SystemExit(1)

if __name__=='__main__': main()
