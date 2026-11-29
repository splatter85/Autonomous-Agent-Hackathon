"""Qualify initial autoplay policy and real single-owner generated-media recovery in raw installed Chrome."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import threading
import time
import traceback
from urllib.request import urlopen
from websockets.sync.client import connect

QA=Path(__file__).resolve().parent
HELP=runpy.run_path(str(QA/'c20-audio-qualification.py'))
RAW=runpy.run_path(str(QA/'c20-runtime-native-visibility.py'))
BASE=HELP['BASE']

def main(out,exclusive):
    out.mkdir(parents=True,exist_ok=False)
    fixture=HELP['synthetic_fixture']()
    body=fixture['html'].decode().replace('window.dj = createAutomaticDj(', """
window.bootActivation={active:navigator.userActivation.isActive,ever:navigator.userActivation.hasBeenActive};
window.realInputs=[];
document.addEventListener('input',e=>realInputs.push({event:e.type,trusted:e.isTrusted,active:navigator.userActivation.isActive,value:e.target.value}));
localStorage.setItem('operator-workshop.music-volume.v1','.45');
window.dj = createAutomaticDj(""")
    served={'/qa-player.html':('text/html',body.encode()),'/automatic-dj.config.json':('application/json',json.dumps(fixture['config']).encode())}
    served.update({name:('audio/wav',data) for name,data in fixture['audio'].items()})
    for name in ('automatic-dj.mjs','automatic-dj-core.mjs','c18-dj-library.mjs','c18-dj-prepare.mjs'):
        served['/'+name]=('text/javascript',subprocess.check_output(['git','show',BASE+':visualizer/prototype/'+name],cwd=QA))
    class Server(BaseHTTPRequestHandler):
        def do_GET(self):
            key=self.path.split('?')[0]
            if key not in served:
                self.send_error(404);return
            content_type,data=served[key]
            self.send_response(200);self.send_header('Content-Type',content_type)
            self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Server)
    th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
    url=f'http://127.0.0.1:{server.server_port}/qa-player.html'
    profile=Path(tempfile.mkdtemp(prefix='c20-audio-raw-'))
    left,width=(-4250,850) if exclusive else (-2743,280)
    flags=['--user-data-dir='+str(profile),'--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',
        '--no-first-run','--no-default-browser-check','--mute-audio','--new-window',f'--window-position={left},20',f'--window-size={width},600',
        '--autoplay-policy=document-user-activation-required','--disable-features=PreloadMediaEngagementData,MediaEngagementBypassAutoplayPolicies','about:blank']
    r={'source':BASE,'sourceHashes':HELP['verify_sources'](),'sampleSourceSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
       'rawCdpHelperSha256':hashlib.sha256((QA/'c20-runtime-native-visibility.py').read_bytes()).hexdigest(),
       'servedBytes':{key:hashlib.sha256(data).hexdigest() for key,(_,data) in served.items()},'testFlags':[f if not f.startswith('--user-data-dir') else '--user-data-dir=<temporary>' for f in flags],
       'muted':True,'headed':True,'exclusiveThirdDisplay':exclusive,'url':url,'passed':False}
    def write():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf8')
    def save(k,v):r[k]=v;write();print('measured',k,flush=True)
    def must(fn,timeout=10):
        result=RAW['until'](fn,timeout)
        if not result:raise AssertionError('Unmet raw CDP condition')
        return result
    proc=subprocess.Popen([str(HELP['CHROME']),*flags],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        marker=profile/'DevToolsActivePort'
        must(lambda:marker.exists() and len(marker.read_text().splitlines())>=2,12)
        port=int(marker.read_text().splitlines()[0])
        with urlopen(f'http://127.0.0.1:{port}/json/version') as f:version=json.load(f)
        r['chrome']=version['Browser']
        with connect(version['webSocketDebuggerUrl'],proxy=None,open_timeout=5,close_timeout=2) as ws:
            c=RAW['Cdp'](ws)
            def ev(s,js):
                obj=c.send('Runtime.evaluate',{'expression':js,'returnByValue':True,'awaitPromise':True,'userGesture':False},s)
                if 'exceptionDetails' in obj:raise RuntimeError(obj['exceptionDetails'])
                return obj['result'].get('value')
            def attached(t):return c.send('Target.attachToTarget',{'targetId':t,'flatten':True})['sessionId']
            activate=lambda t:c.send('Target.activateTarget',{'targetId':t})
            def press(t,s,key,code):
                activate(t)
                ev(s,"document.querySelector('input').focus()")
                evt={'key':key,'code':key,'windowsVirtualKeyCode':code,'nativeVirtualKeyCode':code}
                c.send('Input.dispatchKeyEvent',{'type':'rawKeyDown',**evt},s)
                c.send('Input.dispatchKeyEvent',{'type':'keyUp',**evt},s)
            targets=must(lambda:[t for t in c.send('Target.getTargets')['targetInfos'] if t['type']=='page' and t['url']=='about:blank'])
            tid=targets[0]['targetId'];ss=attached(tid)
            win=c.send('Browser.getWindowForTarget',{'targetId':tid})['windowId']
            c.send('Browser.setWindowBounds',{'windowId':win,'bounds':{'windowState':'normal'}})
            c.send('Browser.setWindowBounds',{'windowId':win,'bounds':{'left':left,'top':20,'width':width,'height':600}})
            save('nativeWindowBounds',c.send('Browser.getWindowBounds',{'windowId':win})['bounds'])
            c.send('Page.navigate',{'url':url.replace('qa-player.html','geometry-check')},ss)
            must(lambda:ev(ss,"location.pathname==='/geometry-check' && document.readyState==='complete'"))
            def read_display():
                return ev(ss,"({screenLeft:screen.availLeft,screenTop:screen.availTop,screenWidth:screen.availWidth,screenHeight:screen.availHeight,x:screenX,y:screenY,w:outerWidth,h:outerHeight,visibility:document.visibilityState})")
            for _ in range(8):
                display=read_display()
                if display['screenLeft']<-3000:
                    break
                c.send('Browser.setWindowBounds',{'windowId':win,'bounds':{'left':left,'top':20,'width':width,'height':600}})
                time.sleep(.25)
            save('verifiedNativeWindowBounds',c.send('Browser.getWindowBounds',{'windowId':win})['bounds'])
            display=read_display()
            save('display',display)
            assert display['screenLeft']<-3000 and display['visibility']=='visible'
            assert display['x']>=(-4390 if exclusive else -2760) and display['x']+display['w'] <= -2195+2,display
            assert display['y']>=display['screenTop'] and display['y']+display['h']<=display['screenTop']+display['screenHeight']+2
            c.send('Page.navigate',{'url':url},ss)
            must(lambda:ev(ss,"typeof window.dj==='object' && ['permission','playing'].includes(dj.getState().status)"),10)
            before=ev(ss,"({bootActivation,state:dj.getState(),now:{active:navigator.userActivation.isActive,ever:navigator.userActivation.hasBeenActive},inputs:realInputs,rms:rms()})")
            save('preGesture',before)
            assert not before['bootActivation']['ever'] and not before['now']['ever'] and not before['inputs']
            assert before['state']['status']=='permission' and before['state']['context']=='suspended' and before['rms']==0
            press(tid,ss,'ArrowRight',39)
            must(lambda:ev(ss,"dj.getState().status==='playing' && rms()>.009"))
            unlocked=ev(ss,"({inputs:realInputs,state:dj.getState(),rms:rms()})");save('afterTrustedKey',unlocked)
            assert unlocked['inputs'][0]['trusted'] and unlocked['inputs'][0]['active'] and unlocked['state']['volume']==.46
            other=c.send('Target.createTarget',{'url':'about:blank','background':True})['targetId']
            assert c.send('Browser.getWindowForTarget',{'targetId':other})['windowId']==win
            ss2=attached(other)
            c.send('Page.navigate',{'url':url+'?second'},ss2)
            activate(other)
            must(lambda:ev(ss2,"!!window.dj && document.visibilityState==='visible' && ['permission','other','playing'].includes(dj.getState().status)"))
            snapshot="({state:dj.getState(),rms:rms(),inputs:realInputs,focus:document.hasFocus(),visibility:document.visibilityState,active:navigator.userActivation.isActive,ever:navigator.userActivation.hasBeenActive})"
            save('secondBeforeInput',ev(ss2,snapshot))
            press(other,ss2,'ArrowRight',39)
            try:
                must(lambda:ev(ss2,"dj.getState().status==='other'"))
            finally:
                save('secondInputDiagnostics',{'owner':ev(ss,snapshot),'second':ev(ss2,snapshot),'locks':ev(ss2,'navigator.locks.query()')})
            waiting=ev(ss2,"({rms:rms(),state:dj.getState()})");save('waitingTab',waiting)
            assert waiting['rms']==0 and ev(ss,"dj.getState().ownsPlayback")
            ev(ss,'cut(1,1);mono=8500')
            must(lambda:ev(ss,"dj.getState().planned?.technique==='beat-eq'"),18)
            plan=ev(ss,"dj.getState().planned");save('beatPlan',plan)
            must(lambda:ev(ss,"musicContext.currentTime>"+str(plan['startsAt']+.15)),20)
            t=ev(ss,"musicContext.currentTime")
            press(tid,ss,'Home',36)
            must(lambda:ev(ss,"rms()<1e-7 && !dj.getState().ownsPlayback"))
            save('mutedOwner',ev(ss,"({rms:rms(),elapsedSeconds:musicContext.currentTime-"+str(t)+",state:dj.getState()})"))
            background=RAW['until'](lambda:ev(ss2,"dj.getState().status==='playing' && rms()>.009"),3)
            save('successorBeforeRefocus',{'detectedSignal':bool(background),'player':ev(ss2,snapshot),'locks':ev(ss2,'navigator.locks.query()')})
            activate(other)
            try:
                must(lambda:ev(ss2,"document.visibilityState==='visible' && dj.getState().status==='playing' && rms()>.009"),12)
            finally:
                save('successorVisibleDiagnostics',{'player':ev(ss2,snapshot),'locks':ev(ss2,'navigator.locks.query()')})
            save('successor',ev(ss2,"({rms:rms(),state:dj.getState()})"))
            ev(ss2,'cut(1,5);mono=8500;cut(2,5)')
            must(lambda:ev(ss2,"dj.getState().target==='ramp'"))
            ev(ss2,'cut(3,5);mono=40000;cut(4,5)')
            must(lambda:ev(ss2,"dj.getState().trackId==='high' && rms()>.009"),55)
            save('high',ev(ss2,"({state:dj.getState(),rms:rms(),audioTime:musicContext.currentTime,authoredWorkloadClock:mono})"))
            echo=ev(ss,'render()');dry=ev(ss,'render(false)');residuals=ev(ss,'render(false,true)')
            save('offlineBeatAndEcho',{'echo':echo,'dry':dry,'beatResidualMs':residuals})
            assert max(map(abs,residuals))<20 and abs(echo['credibleTail']-dry['credibleTail'])>.0001 and abs(echo['afterTail']-dry['afterTail'])<1e-6
            for name,s in [('outgoing',ss),('successor',ss2)]:
                ev(s,'dj.dispose()')
                must(lambda:ev(s,"musicContext.state==='closed' && !dj.getState().ownsPlayback"))
                save('disposed-'+name,ev(s,"({state:dj.getState(),contextState:musicContext.state})"))
            r['passed']=True
            c.send('Browser.close')
    except Exception:
        r['error']=traceback.format_exc();print(r['error'],flush=True)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        shutil.rmtree(profile,ignore_errors=True);server.shutdown();server.server_close()
        r['sourceStable']=r['sourceHashes']==HELP['verify_sources']()
        write()
    if not r['passed'] or not r['sourceStable']:raise SystemExit(1)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('--exclusive',action='store_true')
    a=p.parse_args();main(a.out,a.exclusive)
