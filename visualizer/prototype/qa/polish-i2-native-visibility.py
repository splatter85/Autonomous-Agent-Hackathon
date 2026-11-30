"""Exercise an ordinary performance across real native tab visibility on Splatter."""
import array
import hashlib
import importlib.util
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
LEGACY = ROOT / "qa/c20-runtime-native-visibility.py"
spec = importlib.util.spec_from_file_location("native_visibility", LEGACY)
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)
OWNED = "[data-music-performance],[data-dance-slot],[data-dance-bell],[data-performance-effects],[data-performance-effects-front],[data-stage-fixture],[data-stage-beam],[data-stage-pool],[data-floor-fog]"
STATE = """(() => {
 const p=pixelPreview.getMusicPerformance(),d=pixelPreview.dj.getPerformancePlayback();
 return {hidden:document.hidden,visibility:document.visibilityState,ms:performance.now(),active:p.active,
 phase:p.phase,recipe:p.effects?.recipe,reason:p.reason,beat:p.scoreBeat,variation:p.variation,
 track:d?.trackId,deck:d?.deckId,clock:d&&{bpm:d.bpm,confidence:d.confidence,position:d.position},
 owned:document.querySelectorAll(%s).length,fixtures:document.querySelectorAll('[data-stage-fixture]').length};
})()""" % json.dumps(OWNED)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pcm():
    rate=12000
    data=array.array("h")
    for i in range(rate*54):
        t=i/rate
        period=60/117
        phase=20 if t<.173 else (t-.173)%period
        hat=phase-period/2
        value=.64*math.exp(-24*phase)*math.sin(2*math.pi*68*phase)+.043*math.sin(2*math.pi*220*t)
        if hat>0:
            value+=.06*math.exp(-44*hat)*math.sin(2*math.pi*1700*t)
        data.append(math.floor(32767*value+.5))
    stream=io.BytesIO()
    with wave.open(stream,"wb") as writer:
        writer.setparams((1,2,rate,0,"NONE","not compressed"))
        writer.writeframes(data.tobytes())
    return stream.getvalue()

def main():
    out=Path(sys.argv[1]);pin=sys.argv[2]
    out.mkdir(parents=True,exist_ok=False)
    assert len(pin)==40
    report={"pin":pin,"driverSha256":sha(Path(__file__).read_bytes()),"nativeHelperSha256":sha(LEGACY.read_bytes()),
            "randomSource":"Math.random returns 0.17, identical to session.mjs pageFor with randomSequence false","physicalOutputMuted":True,"headed":True,"browserMethod":"Disposable installed Chrome, raw CDP, native same-window tab activation. No emulated lifecycle.",
            "checks":[], "errors":[], "sources":{},"passed":False}
    config={"version":1,"tracks":[{"id":"band","label":"Private measured PCM","src":"music/i2-band.wav"}],
            "groups":{v:["band"] for v in ["calm","ramp","high"]},
            "boy-band":{"tracks":["band"],"during":["calm","ramp","high"]}}
    wavebytes=pcm()
    report["audioSha256"]=sha(wavebytes)
    fixtures={"/prototype/automatic-dj.config.json":("application/json",json.dumps(config).encode()),
              "/prototype/observation-source.json":("application/json",b'{"enabled":false}'),
              "/prototype/music/i2-band.wav":("audio/wav",wavebytes)}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            name=unquote(urlsplit(self.path).path)
            if name in fixtures:
                mime,data=fixtures[name]
            else:
                name+="index.html" if name.endswith("/") else ""
                file=(ROOT.parent/name.lstrip("/")).resolve()
                if not file.is_relative_to(ROOT.parent) or not file.is_file():
                    self.send_error(404);return
                data=file.read_bytes()
                report["sources"][file.relative_to(REPO).as_posix()]=sha(data)
                mime={".html":"text/html",".js":"text/javascript",".mjs":"text/javascript",".json":"application/json",
                      ".css":"text/css",".svg":"image/svg+xml",".webp":"image/webp",".png":"image/png",".jpg":"image/jpeg"}.get(file.suffix,"application/octet-stream")
            self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)));self.end_headers()
            try:self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    profile=Path(tempfile.mkdtemp(prefix="i2-private-native-tab-"))
    flags=["--user-data-dir="+str(profile),"--remote-debugging-address=127.0.0.1","--remote-debugging-port=0",
           "--no-first-run","--no-default-browser-check","--mute-audio","--new-window","about:blank"]
    proc=subprocess.Popen([str(native.CHROME),*flags],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        marker=profile/"DevToolsActivePort"
        assert native.until(lambda:marker.exists() and len(marker.read_text().splitlines())>=2,12)
        with urlopen("http://127.0.0.1:"+marker.read_text().splitlines()[0]+"/json/version") as f:version=json.load(f)
        report["browser"]=version["Browser"]
        with connect(version["webSocketDebuggerUrl"],proxy=None,open_timeout=4,close_timeout=2) as ws:
            c=native.Cdp(ws)
            tid=next(t["targetId"] for t in c.send("Target.getTargets")["targetInfos"] if t["type"]=="page" and t["url"]=="about:blank")
            sid=c.send("Target.attachToTarget",{"targetId":tid,"flatten":True})["sessionId"]
            ev=lambda js:c.evaluate(sid,js)
            c.send("Page.enable",{},sid)
            c.send("Page.addScriptToEvaluateOnNewDocument",{"source":"Math.random=()=>.17;"},sid)
            c.send("Page.navigate",{"url":f"http://127.0.0.1:{server.server_port}/prototype/"},sid)
            assert native.until(lambda:ev("!!window.pixelPreview"),12)
            wid=c.send("Browser.getWindowForTarget",{"targetId":tid})["windowId"]
            secondary=c.send("Target.createTarget",{"url":"about:blank","newWindow":False,"background":True})["targetId"]
            assert c.send("Browser.getWindowForTarget",{"targetId":secondary})["windowId"]==wid
            c.send("Target.activateTarget",{"targetId":tid})
            assert native.until(lambda:ev("!document.hidden"),3)
            ev("""for(const [id,v] of [['auto-rotate',false],['idle-motion',false],['atmosphere-enabled',false],['office-life',true]]){
              const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));}
              document.querySelector('#music-volume').focus();true""")
            for kind in ["keyDown","keyUp"]:
                c.send("Input.dispatchKeyEvent",{"type":kind,"key":"End","code":"End","windowsVirtualKeyCode":35},sid)
            def observed():
                row=ev(STATE)
                return row if row["active"] and row["phase"]=="phrase" and row.get("fixtures",0)>0 else None
            before=native.until(observed,50)
            assert before,("No actual illuminated ordinary score",ev(STATE))
            assert before["clock"]["confidence"]>=.72 and before["owned"]>0
            report["checks"].append({"label":"Visible seeded 117 BPM ordinary score",**before})
            ev("window.i2VisibleLog=[];document.addEventListener('visibilitychange',e=>i2VisibleLog.push({trusted:e.isTrusted,..."+STATE+"}));true")
            c.send("Target.activateTarget",{"targetId":secondary})
            observed_hidden=native.until(lambda:ev("document.hidden && i2VisibleLog.some(e=>e.hidden && e.trusted)"),2)
            report["tabSwitchObserved"]=bool(observed_hidden)
            if not observed_hidden:
                c.send("Browser.setWindowBounds",{"windowId":wid,"bounds":{"windowState":"minimized"}})
                try:observed_hidden=native.until(lambda:ev("document.hidden && i2VisibleLog.some(e=>e.hidden && e.trusted)"),2)
                finally:c.send("Browser.setWindowBounds",{"windowId":wid,"bounds":{"windowState":"normal"}})
            assert observed_hidden,("No trusted native hidden event",ev("i2VisibleLog"),ev(STATE))
            c.send("Target.activateTarget",{"targetId":tid})
            assert native.until(lambda:ev("!document.hidden && i2VisibleLog.some(e=>!e.hidden && e.trusted)"),4)
            log=ev("i2VisibleLog")
            report["visibility"]=log
            assert [(v["visibility"],v["trusted"]) for v in log]==[("hidden",True),("visible",True)],log
            assert not log[0]["active"] and log[0]["owned"]==0,log
            time.sleep(.75)
            after=ev(STATE)
            assert not after["hidden"] and not after["active"] and after["owned"]==0,after
            report["checks"].append({"label":"Restored without replay",**after})
        for file,value in report["sources"].items():
            raw=subprocess.check_output(["git","show",pin+":"+file],cwd=REPO)
            assert value==sha(raw),file
        report["passed"]=True
    except Exception:
        report["errors"].append(traceback.format_exc());raise
    finally:
        server.shutdown();server.server_close()
        proc.terminate()
        try:proc.wait(4)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
        shutil.rmtree(profile,ignore_errors=True)
        (out/"receipt.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8",newline="\n")
        print("Trusted visibility",report["passed"],len(report["sources"]),report["errors"][-1:] or "clear")

if __name__=="__main__":
    main()
