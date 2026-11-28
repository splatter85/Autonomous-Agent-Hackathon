"""Observe trusted visibility and sound lifecycle in a disposable unmanaged Chrome window."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import traceback
from pathlib import Path
from urllib.request import urlopen
from websockets.sync.client import connect

ROOT=Path(__file__).resolve().parents[1]
CHROME=Path(os.environ["PROGRAMFILES"])/"Google/Chrome/Application/chrome.exe"

class Cdp:
    def __init__(self,websocket):
        self.ws=websocket
        self.serial=0
    def send(self,method,params=None,session=None):
        self.serial+=1
        packet={"method":method,"params":params or {},"id":self.serial}
        if session:packet["sessionId"]=session
        self.ws.send(json.dumps(packet))
        while True:
            msg=json.loads(self.ws.recv(timeout=12))
            if msg.get("id")!=self.serial:continue
            if "error" in msg:raise RuntimeError(msg["error"])
            return msg["result"]
    def evaluate(self,session,expr):
        result=self.send("Runtime.evaluate",{"expression":expr,"returnByValue":True,"awaitPromise":True},session)
        if "exceptionDetails" in result:raise RuntimeError(result["exceptionDetails"])
        return result["result"].get("value")

def until(fn,seconds=6):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        answer=fn()
        if answer:return answer
        time.sleep(.05)
    return None

def run(args):
    args.out.mkdir(parents=True,exist_ok=False)
    profile=Path(tempfile.mkdtemp(prefix="c20-visibility-fixture-"))
    flags=["--user-data-dir="+str(profile),"--remote-debugging-port=0","--remote-debugging-address=127.0.0.1",
           "--no-first-run","--no-default-browser-check","--mute-audio","--new-window",args.url]
    apphash=hashlib.sha256((ROOT/"app.js").read_bytes()).hexdigest()
    r={"method":"Disposable installed Chrome with no automation launch defaults. Raw DevTools protocol.",
       "url":args.url,"appSha256":apphash,"headless":False,"physicalOutputMuted":True,
       "commandFlags":[v if not v.startswith("--user-data-dir") else "--user-data-dir=<new temporary profile>" for v in flags]}
    proc=subprocess.Popen([str(CHROME),*flags],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        marker=profile/"DevToolsActivePort"
        assert until(lambda:marker.exists() and len(marker.read_text().splitlines())>=2,12),"Missing isolated Chrome debug endpoint"
        port=int(marker.read_text().splitlines()[0])
        with urlopen(f"http://127.0.0.1:{port}/json/version",timeout=3) as f:version=json.load(f)
        r["chrome"]=version["Browser"]
        with connect(version["webSocketDebuggerUrl"],proxy=None,open_timeout=4,close_timeout=2) as ws:
            c=Cdp(ws)
            try:
                pages=lambda:[v for v in c.send("Target.getTargets")["targetInfos"] if v["type"]=="page" and v["url"]==args.url]
                targets=until(pages)
                assert targets and len(targets)==1,targets
                tid=targets[0]["targetId"]
                session=c.send("Target.attachToTarget",{"targetId":tid,"flatten":True})["sessionId"]
                ev=lambda text:c.evaluate(session,text)
                assert until(lambda:ev("!!window.pixelPreview"))
                c.send("Target.activateTarget",{"targetId":tid})
                win=lambda target:c.send("Browser.getWindowForTarget",{"targetId":target})["windowId"]
                firstwin=win(tid)
                secondary=c.send("Target.createTarget",{"url":"about:blank","newWindow":False,"background":True})["targetId"]
                assert win(secondary)==firstwin,"The disposable pages did not share one native Window"
                c.send("Target.activateTarget",{"targetId":tid})
                assert until(lambda:ev("document.visibilityState==='visible'"))
                # Enter on the actual focused toggle generates a browser keyboard action.
                ev("document.querySelector('#sound-toggle').focus()")
                c.send("Input.dispatchKeyEvent",{"type":"keyDown","key":"Enter","code":"Enter","text":"\r","windowsVirtualKeyCode":13},session)
                c.send("Input.dispatchKeyEvent",{"type":"keyUp","key":"Enter","code":"Enter","windowsVirtualKeyCode":13},session)
                r["keyboardAudioState"]=ev("pixelPreview.sound.snapshot()")
                if not until(lambda:ev("pixelPreview.sound.snapshot().context==='running'"),.25):
                    def pointer_toggle():
                        point=ev("(()=>{const b=document.querySelector('#sound-toggle');b.scrollIntoView({block:'center'});const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()")
                        for kind in ("mousePressed","mouseReleased"):
                            c.send("Input.dispatchMouseEvent",{"type":kind,"button":"left","clickCount":1,**point},session)
                    if ev("pixelPreview.sound.snapshot().enabled"):pointer_toggle()
                    pointer_toggle()
                r["audioActivation"]=ev("pixelPreview.sound.snapshot()")
                assert until(lambda:ev("pixelPreview.sound.snapshot().context==='running'"),2),r["audioActivation"]
                # Only fetch/decode completion is controlled. Tab visibility and lifecycle are native.
                if args.deferred_cast:
                    ev("""(() => {
                       const d=HTMLImageElement.prototype.decode;
                       window.c20Deferred=[];window.c20Release=false;
                       HTMLImageElement.prototype.decode=function(){
                         if(this.src.endsWith('nexus-parts.png') && !window.c20Release)
                           return new Promise((ok,bad)=>c20Deferred.push(()=>d.call(this).then(ok,bad)));
                         return d.call(this);
                       };
                       document.querySelector('[data-character="nexus"]').click();
                    })()""")
                    assert until(lambda:ev("c20Deferred.length>0")),"Sonny decode did not defer"
                r["before"]=ev("""(() => {
                  window.visibilityLog=[];
                  const sound=pixelPreview.sound,options=id=>({id,epoch:sound.snapshot().epoch});
                  document.addEventListener('visibilitychange',e=>{
                    const captured=sound.snapshot();
                    const newVoice=document.hidden?sound.cue('roll',options('hidden-once')):null;
                    visibilityLog.push({name:e.type,trusted:e.isTrusted,hidden:document.hidden,
                      visibility:document.visibilityState,captured,newVoice,ms:performance.now()});
                  });
                  window.addEventListener('pagehide',e=>sessionStorage.setItem('c20-native-pagehide',JSON.stringify({
                    trusted:e.isTrusted,persisted:e.persisted,sound:sound.snapshot(),ownsMusic:pixelPreview.dj.getState().ownsPlayback})));
                  const played=sound.cue('roll',options('before-hide'));
                  return {played,sound:sound.snapshot(),state:pixelPreview.getState()};
                })()""")
                assert r["before"]["played"] and r["before"]["sound"]["active"]>0
                c.send("Target.activateTarget",{"targetId":secondary})
                hidden=until(lambda:ev("document.hidden && visibilityLog.some(e=>e.hidden)"),2)
                r["backgroundObserved"]=bool(hidden)
                r["sameWindow"]=True
                if not hidden:
                    c.send("Browser.setWindowBounds",{"windowId":firstwin,"bounds":{"windowState":"minimized"}})
                    try:r["minimizeHiddenObserved"]=bool(until(lambda:ev("document.hidden && visibilityLog.some(e=>e.hidden)"),2))
                    finally:c.send("Browser.setWindowBounds",{"windowId":firstwin,"bounds":{"windowState":"normal"}})
                if hidden or r.get("minimizeHiddenObserved"):
                    if args.deferred_cast:
                        ev("c20Release=true;c20Deferred.forEach(release=>release())")
                        assert until(lambda:ev("!pixelPreview.getIdle().appearanceLoading"))
                        r["hiddenSelection"]=ev("({current:pixelPreview.getMotion().character,pending:pixelPreview.getIdle().pendingCharacter})")
                        assert r["hiddenSelection"]=={"current":"pixel","pending":"nexus"},r["hiddenSelection"]
                    startHidden=time.monotonic()
                    time.sleep(2.6)
                    r["hiddenDwell"]={"wallSeconds":time.monotonic()-startHidden,
                                     "sample":ev("({hidden:document.hidden,sound:pixelPreview.sound.snapshot(),state:pixelPreview.getState()})")}
                    sample=r["hiddenDwell"]["sample"]
                    assert sample["hidden"] and sample["sound"]["active"]==0 and sample["state"]==r["before"]["state"],sample
                c.send("Target.activateTarget",{"targetId":tid})
                until(lambda:ev("visibilityLog.some(e=>!e.hidden && e.trusted)"),2)
                if args.deferred_cast:
                    assert until(lambda:ev("pixelPreview.getMotion().character==='nexus' && !pixelPreview.getIdle().pendingCharacter"))
                    r["restoredSelection"]=ev("pixelPreview.getMotion().character")
                r["events"]=ev("visibilityLog")
                r["after"]=ev("""({sound:pixelPreview.sound.snapshot(),state:pixelPreview.getState(),
                  replay:pixelPreview.sound.cue('roll',{id:'hidden-once',epoch:pixelPreview.sound.snapshot().epoch})})""")
                # This native navigation also exercises the application's independent pagehide listener.
                c.send("Page.navigate",{"url":args.url+"?c20-lifecycle=return"},session)
                assert until(lambda:ev("location.search.includes('c20-lifecycle') && !!window.pixelPreview"))
                r["pagehide"]=ev("JSON.parse(sessionStorage.getItem('c20-native-pagehide'))")
                hidden_events=[e for e in r["events"] if e["hidden"] and e["trusted"]]
                visible_events=[e for e in r["events"] if not e["hidden"] and e["trusted"]]
                assert hidden_events and visible_events,r
                assert hidden_events[0]["captured"]["active"]==0 and hidden_events[0]["captured"]["hidden"],hidden_events
                assert hidden_events[0]["newVoice"] is False and r["after"]["replay"] is False,r
                assert not r["after"]["sound"]["hidden"] and r["after"]["state"]==r["before"]["state"],r["after"]
                assert r["pagehide"] and r["pagehide"]["trusted"] and r["pagehide"]["sound"]["active"]==0 and not r["pagehide"]["ownsMusic"],r["pagehide"]
                r["passed"]=True
            finally:
                try:c.send("Browser.close")
                except Exception:pass
    except Exception:r.update(passed=False,error=traceback.format_exc())
    finally:
        try:proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            proc.terminate();proc.wait(timeout=4)
        r["isolatedProcessExited"]=proc.poll() is not None
        # Remove only this harness's disposable profile after its Chrome process exits.
        shutil.rmtree(profile,ignore_errors=True)
        r["sourceUnchanged"]=apphash==hashlib.sha256((ROOT/"app.js").read_bytes()).hexdigest()
        r["commit"]=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        r["cinematicRigSha256"]=hashlib.sha256((ROOT/"cinematic-rig.js").read_bytes()).hexdigest() if (ROOT/"cinematic-rig.js").exists() else None
        (args.out/"receipt.json").write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:r.get(k) for k in ("passed","sameWindow","backgroundObserved","minimizeHiddenObserved","pagehide","error")}),flush=True)
    return r.get("passed",False) and r["sourceUnchanged"]

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:56020/prototype/")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--deferred-cast",action="store_true")
    raise SystemExit(0 if run(parser.parse_args()) else 1)
