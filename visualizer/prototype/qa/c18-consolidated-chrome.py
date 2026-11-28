"""C18 focused combined rendered acceptance; intentionally not C20 qualification."""
import argparse, json, os, threading, hashlib, math, time
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
CHROME=Path(os.environ["PROGRAMFILES"])/"Google/Chrome/Application/chrome.exe"
CLOCK="""(() => {
let callbacks=new Map(),id=0,now=0;
requestAnimationFrame=fn=>{callbacks.set(++id,fn);return id};
cancelAnimationFrame=id=>callbacks.delete(id);
window.__advance=async ms=>{
for(let i=0;i<Math.ceil(ms/32);i++){
now+=32;let batch=[...callbacks];callbacks.clear();
for(let [id,fn] of batch)fn(now);
await Promise.resolve();await Promise.resolve();
if(i%16===0)await new Promise(r=>setTimeout(r,0));
}};
})();"""
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    source={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in ROOT.glob("*") if p.suffix in [".js",".mjs",".css",".html",".json"]}
    http=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT.parent)))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{http.server_port}/prototype/"
    errors=[];failed_resources=[];checks=[];captures=[];cycles=[];failure=None
    receipt={"headed":True,"muted":True,"browser":str(CHROME),"clock":"controlled 32 ms presentation frames; not physical audio latency",
        "sourceHashes":source,"checks":checks,"captures":captures,"cycles":cycles,"pageErrors":errors,"failedResources":failed_resources}
    def check(name,condition,detail=None):
        checks.append({"name":name,"passed":bool(condition),"detail":detail})
        if not condition: raise AssertionError(name+": "+str(detail))
        print("PASS",name,flush=True)
    try:
      with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=str(CHROME),headless=False,args=["--mute-audio"])
        context=browser.new_context(viewport={"width":1440,"height":1060},device_scale_factor=1,record_video_dir=out/"video",record_video_size={"width":1440,"height":1060})
        page=context.new_page()
        def wait(expression,**kwargs):return page.wait_for_function(expression,polling=50,**kwargs)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("response",lambda r:failed_resources.append({"url":r.url,"status":r.status}) if r.status>=400 else None)
        page.route("**/favicon.ico",lambda route:route.fulfill(status=204))
        page.add_init_script(CLOCK)
        page.goto(url,wait_until="networkidle")
        wait("!!window.pixelPreview")
        def adv(ms=96):page.evaluate("(ms)=>window.__advance(ms)",ms)
        def click(sel):page.locator(sel).first.evaluate("(el)=>el.click()")
        def setcheck(sel,value):page.locator(sel).evaluate("(el,v)=>{el.checked=v;el.dispatchEvent(new Event('change',{bubbles:true}));}",value)
        def select(sel,value):page.select_option(sel,value,force=True)
        def motion():return page.evaluate("pixelPreview.getMotion()")
        def state():return page.evaluate("pixelPreview.getState()")
        def screenshot(name):
            filename=name+".jpg";page.locator(".workspace").screenshot(path=out/filename,type="jpeg",quality=86)
            captures.append({"file":filename,"motion":motion(),"idle":page.evaluate("pixelPreview.getIdle()")})
        def choose(character,room):
            click("#reset-preview");click(f'[data-character="{character}"]')
            wait("(c)=>pixelPreview.getMotion().character===c",arg=character)
            click(f'[data-room="{room}"]')
            wait("(r)=>pixelPreview.getMotion().room===r",arg=room)
            setcheck("#auto-rotate",False);setcheck("#office-life",False);adv()
        def cycle(outcome,shot=None):
            select("#outcome",outcome);click("#play-cycle");seen=set();frames=0;maximum_error=0
            for _ in range(1400):
                adv(96);m=motion();frames+=3
                for name,held in m["held"].items():
                    anchors=page.evaluate("pixelPreview.getAnchors()")
                    grip=anchors.get(held["side"]+"Grip")
                    prop=m["props"].get(name)
                    if grip and prop:
                        angle=prop.get("rotation",0)*math.pi/180;point=held["point"];scale=prop.get("scale",1)
                        x=prop["x"]+scale*(point["x"]*math.cos(angle)-point["y"]*math.sin(angle))
                        y=prop["y"]+scale*(point["x"]*math.sin(angle)+point["y"]*math.cos(angle))
                        maximum_error=max(maximum_error,math.hypot(x-grip["x"],y-grip["y"]))
                for label,phase in [("read","Lifting and reading"),("write","Writing with the nib"),("send","Capsule travelling inside"),("review","Carrying the sheet to review")]:
                    if shot and label not in seen and phase in m["phase"]:
                        seen.add(label);screenshot(shot+"-"+label)
                if not m["busy"]:break
            result={"outcome":outcome,"motion":motion(),"state":state(),"sampledFrames":frames,"maximumGripError":maximum_error}
            cycles.append(result)
            check("cycle "+outcome+" reaches explicit idle",result["state"]["phase"]=="idle" and not result["motion"]["busy"],result["motion"]["phase"])
            check("cycle "+outcome+" releases held props",not result["motion"]["held"],result["motion"]["held"])
            check("cycle "+outcome+" holds contact",maximum_error<2.5,maximum_error)
            expected={"dispatch":(1,1,1,1,0),"local":(1,1,0,0,0),"review":(1,0,0,0,1),"split":(1,1,1,1,1)}[outcome]
            actual=tuple(len(result["state"].get(key,[])) for key in ("received","completed","dispatched","delivered","reviews"))
            check("cycle "+outcome+" preserves source counts",actual==expected,{"expected":expected,"actual":actual})
        check("starts with four compatible rooms",page.locator(".room-picker button[data-room]").count()==4)
        check("stable IDs display requested names",page.locator('[data-character="aureus"]').inner_text()=="C-3PO" and page.locator('[data-character="nexus"]').inner_text()=="Sonny")
        check("new idle requires explicit evidence",not page.evaluate("pixelPreview.getIdle().eligible"))
        check("normal DJ has one volume input",page.locator(".music-control input").count()==1 and page.locator(".music-control button").count()==0)
        click("#character-toggle");screenshot("circular-picker")
        check("picker current portrait is circular",page.locator("#character-toggle").evaluate("(el)=>getComputedStyle(el).borderRadius")=="50%")
        page.keyboard.press("Escape");check("picker closes on Escape",page.locator("#character-options").is_hidden())
        for i,character in enumerate(["pixel","nexus","atlas","aureus"]):
            for j,room in enumerate(["observatory","conservatory"]):
                choose(character,room);select("#desk-style",["original","slate","maple"][(i+j)%3]);select("#tube-style",["copper","nickel","original"][(i+2*j)%3])
                adv();screenshot(f"scene-{character}-{room}")
        for character,room,outcome in [("pixel","observatory","dispatch"),("nexus","conservatory","local"),("atlas","bright","review"),("aureus","study","split")]:
            choose(character,room);select("#desk-style","original");select("#tube-style","original");setcheck("#idle-motion",True);cycle(outcome,character)
            before=state();adv(10300);screenshot(character+"-chin")
            adv(24500);screenshot(character+"-pen")
            if character=="pixel":
                check("idle pen has a visual owner",page.evaluate("pixelPreview.getIdle().ownsPen"))
                click("#stop-cycle");adv(192)
                check("Stop returns the idle pen",not page.evaluate("pixelPreview.getIdle().ownsPen"))
                check("Stop leaves work facts intact",state()==before)
                setcheck("#idle-motion",True);adv(35000)
                setcheck("#reduced-motion",True);adv(96)
                check("reduced motion returns idle props",not page.evaluate("pixelPreview.getIdle().ownsPen"))
                setcheck("#reduced-motion",False)
            else:
                adv(76000);screenshot(character+"-wake")
            check("idle decoration preserves factual state "+character,state()==before)
        choose("pixel","observatory");setcheck("#long-work",True);select("#outcome","local");click("#play-cycle")
        for _ in range(300):
            adv(96)
            if not page.locator("#demo-intake").is_disabled():break
        check("extended work admits evidenced intake",not page.locator("#demo-intake").is_disabled())
        for i in range(4):
            click("#demo-intake")
            for _ in range(70):
                adv(96)
                if not page.locator("#demo-intake").is_disabled():break
        adv(6500)
        check("four pending assignments remain factual",len(state()["queued"])==4,len(state()["queued"]))
        check("large backlog increases presentation pace",page.evaluate("pixelPreview.getIdle().pressure")>.8,page.evaluate("pixelPreview.getIdle().pressure"))
        click('[data-character="nexus"]')
        check("manual choice queues while working",motion()["character"]=="pixel" and page.evaluate("pixelPreview.getIdle().pendingCharacter")=="nexus")
        click("#stop-cycle");before=state();adv(3000)
        check("Stop preserves factual backlog",state()==before)
        click("#reset-preview");wait("pixelPreview.getMotion().character==='nexus'")
        check("queued manual appearance applies safely",motion()["character"]=="nexus" and not motion()["held"])
        setcheck("#long-work",False);setcheck("#auto-rotate",True);select("#outcome","dispatch");click("#play-cycle")
        for _ in range(1000):
            adv(96)
            if not motion()["busy"]:break
        wait("pixelPreview.getMotion().character!=='nexus'")
        check("automatic rotation uses settled boundary",not motion()["busy"] and not motion()["held"])
        click("#reset-preview");click("#load-example");wait("!!pixelPreview.getObservation()");adv(150000)
        check("saved observations never trigger idle pen",not page.evaluate("pixelPreview.getIdle().ownsPen"))
        check("saved observations remain settled",not motion()["busy"])
        screenshot("saved-ledger")
        dimensions=page.locator("#work-list").evaluate("(el)=>({height:el.clientHeight,max:getComputedStyle(el).maxHeight,overflow:getComputedStyle(el).overflowY})")
        check("ledger has bounded scrolling",dimensions["height"]<=290 and dimensions["overflow"] in ["auto","scroll"],dimensions)
        if page.locator(".work-item").count():
            click(".work-item summary");check("ledger details expand",page.locator(".work-item").first.get_attribute("open") is not None)
            screenshot("expanded-ledger")
        page.set_viewport_size({"width":480,"height":900});screenshot("responsive-workshop")
        check("mobile layout stays within viewport",page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        check("no runtime page errors",not errors,errors);check("all requested resources load",not failed_resources,failed_resources)
        page.evaluate("pixelPreview.dispose()")
        check("dispose releases music ownership",not page.evaluate("pixelPreview.dj.getState().ownsPlayback"))
        context.close();browser.close()
    except Exception as exc:
        failure=repr(exc);receipt["failure"]=failure;print("FAILED",failure,flush=True)
    finally:
        http.shutdown()
        receipt["passed"]=failure is None and all(c["passed"] for c in checks)
        (out/"results.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    if failure:raise RuntimeError(failure)
    return receipt
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();result=run(args.out)
    print(json.dumps({"passed":result["passed"],"checks":len(result["checks"]),"captures":len(result["captures"]),"cycles":len(result["cycles"])}),flush=True)
