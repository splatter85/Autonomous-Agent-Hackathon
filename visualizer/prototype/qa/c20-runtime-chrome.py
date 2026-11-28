"""App entry-point regression probes in an isolated, visible installed Chrome."""
import argparse
import hashlib
import json
import os
import runpy
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ["PROGRAMFILES"]) / "Google/Chrome/Application/chrome.exe"
SCOPE = dict(source="c20-fixture", run="runtime", worker="w", queue="q")


def fingerprint():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ROOT.iterdir())
            if p.suffix in {".js", ".mjs", ".css", ".html", ".json"} and not p.name.endswith(".test.mjs")}


def cut(size=111):
    names = [f"item-{i:03}" for i in range(size)]
    return dict(version=2, scope=SCOPE, packets=[dict(kind="snapshot", seq=1, facts=dict(
        received=names, completed=[], reviews=["item-000"], director=True, continuity=False,
        assignmentOrigins=[dict(item="item-000", sender="Disposable author", source="Fixture mailbox")]))])


def click(page, selector):
    page.locator(selector).evaluate("el => el.click()")


def open_lab(page):
    page.locator("details").evaluate_all("nodes=>nodes.filter(n=>!n.classList.contains('work-item')).forEach(n=>n.open=true)")


def reset(page):
    click(page, "#reset-preview")
    assert page.evaluate("pixelPreview.getObservation()===null && !pixelPreview.getMotion().busy")


def load_cut(page, data):
    page.locator("#observation-file").set_input_files(
        {"name": "disposable.json", "mimeType": "application/json", "buffer": json.dumps(data).encode()})
    page.wait_for_function("pixelPreview.getObservation()?.cursor===1")


def event_facts(page):
    return page.evaluate("({state:pixelPreview.getState(),observation:pixelPreview.getObservation()})")


def materials(page, out, detail, kind, name):
    pattern = f"**/c18-environments/{name}.webp"
    uri = []
    def reject(route):
        uri.append(route.request.url)
        route.fulfill(status=404, body="Disposable missing material")
    open_lab(page)
    previous = "maple" if kind=="desk" else "copper"
    page.locator(f"#{kind}-style").select_option(previous)
    page.wait_for_function("([k,v])=>document.querySelector('#workstation').getAttribute('data-'+k)===v",arg=[kind,previous])
    page.route(pattern, reject)
    original = event_facts(page)
    picker = page.locator(f"#{kind}-style")
    picker.select_option(name)
    page.wait_for_function("!document.querySelector('#media-fallback').hidden", timeout=3500)
    detail.update(requests=uri, warning=page.locator("#media-fallback").inner_text(), selected=picker.input_value(),
                  retained=page.locator("#workstation").get_attribute("data-"+kind),previousWorking=previous)
    page.locator("#media-fallback").screenshot(path=out / f"{kind}-warning.png")
    assert uri and event_facts(page)==original
    page.unroute(pattern, reject)
    # Retry through the actual material selector even if the failed selection was rolled back.
    picker.select_option("original")
    picker.select_option(name)
    page.wait_for_timeout(350)
    detail.update(afterRetry=dict(warningVisible=page.locator("#media-fallback").is_visible(),
        selected=picker.input_value(), preservedFacts=event_facts(page)==original))
    assert detail["retained"]==detail["selected"]==previous, detail
    assert kind in detail["warning"].lower() or name in detail["warning"].lower(), detail
    assert detail["afterRetry"]==dict(warningVisible=False,selected=name,preservedFacts=True), detail


def active_character(page, out, detail):
    pattern = "**/pixel-armless-body-with-head.jpeg"
    errors = []
    def reject(route):
        errors.append(route.request.url)
        route.fulfill(status=404,body="Disposable missing initial body")
    page.route(pattern, reject)
    page.reload(wait_until="networkidle")
    page.wait_for_function("!!window.pixelPreview")
    page.wait_for_function("!document.querySelector('#media-fallback').hidden", timeout=3500)
    detail.update(requests=errors,warning=page.locator("#media-fallback").inner_text())
    original = event_facts(page)
    if not page.locator("#auto-rotate").is_checked():click(page,"#auto-rotate")
    page.unroute(pattern,reject)
    page.locator("#character-toggle").press("Enter")
    current = page.locator('[data-character="pixel"]')
    detail["currentOptionVisible"] = current.is_visible()
    retry = page.get_by_role("button",name="Retry Pixel artwork",exact=False)
    detail["explicitRetryVisible"] = retry.count()>0 and retry.first.is_visible()
    page.screenshot(path=out/"active-cast-retry.png")
    page.locator("#media-fallback").screenshot(path=out/"active-cast-message.png")
    assert detail["currentOptionVisible"] or detail["explicitRetryVisible"], detail
    (current if detail["currentOptionVisible"] else retry.first).press("Enter")
    page.wait_for_function("document.querySelector('#media-fallback').hidden")
    assert event_facts(page)==original
    detail["recovered"] = page.evaluate("pixelPreview.getMotion().character")
    detail["automaticRetained"]=page.locator("#auto-rotate").is_checked()
    detail["focusAfterRetry"]=page.evaluate("document.activeElement.id")
    assert detail["recovered"]=="pixel" and detail["automaticRetained"] and detail["focusAfterRetry"]=="character-toggle",detail


def decode_race(page, out, detail):
    open_lab(page)
    names = ["nexus","atlas","aureus"]
    page.evaluate("""() => {
      const native=HTMLImageElement.prototype.decode;
      window.resumeOld=[];
      HTMLImageElement.prototype.decode=function(){
        if(this.src.endsWith('nexus-parts.png'))return new Promise((ok,bad)=>{
          window.resumeOld.push(()=>native.call(this).then(ok,bad));
        });
        return native.call(this);
      };
    }""")
    before = event_facts(page)
    for index,name in enumerate(names):
        click(page,f'[data-character="{name}"]')
        if index==0: page.wait_for_function("resumeOld.length>0")
    page.wait_for_function("pixelPreview.getMotion().character==='aureus'")
    page.evaluate("Promise.all(resumeOld.map(fn=>fn()))")
    page.wait_for_timeout(250)
    detail.update(character=page.evaluate("pixelPreview.getMotion().character"),
                  pending=page.evaluate("pixelPreview.getIdle().pendingCharacter"),
                  factsPreserved=event_facts(page)==before,automatic=page.locator("#auto-rotate").is_checked())
    assert detail==dict(character="aureus",pending=None,factsPreserved=True,automatic=False), detail


def responsive_ledger(page,out,detail):
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_function("document.querySelector('#reduced-motion').checked")
    load_cut(page,cut())
    row=page.locator('[data-work-id="work:item-000"]')
    summary=row.locator("summary")
    summary.press("Enter")
    assert row.evaluate("el=>el.open")
    assert "Disposable author" in row.inner_text()
    review=page.locator('[data-work-id="review:item-000"]')
    detail["widths"]=[]
    for width in (320,390,768,1440):
        page.set_viewport_size({"width":width,"height":850})
        page.wait_for_timeout(80)
        measures=page.evaluate("""() => {
          const list=document.querySelector('#work-list');
          return {inner:innerWidth,document:document.documentElement.scrollWidth,
             listHeight:list.clientHeight,listScroll:list.scrollHeight,expanded:!!document.querySelector('details.work-item[open]')};
        }""")
        detail["widths"].append(measures)
        if width==320: page.screenshot(path=out/"320-ledger.png")
    pane=page.locator("#work-list")
    pane.evaluate("el=>el.scrollTop=el.scrollHeight")
    page.locator("#work-next").press("Enter")
    detail["nextTop"]=pane.evaluate("el=>el.scrollTop")
    page.locator("#work-next").press("Enter")
    assert review.count()==1
    review.locator("summary").press("Enter")
    detail["reviewBorrowsSender"]="Disposable author" in review.inner_text()
    page.locator("#work-previous").press("Enter")
    page.locator("#work-previous").press("Enter")
    detail["rowOpenAfterPaging"]=row.evaluate("el=>el.open")
    assert all(m["document"]<=m["inner"] and 0<m["listHeight"]<=300 and m["listScroll"]>m["listHeight"] for m in detail["widths"]),detail
    assert detail["nextTop"]==0 and detail["rowOpenAfterPaging"] and not detail["reviewBorrowsSender"],detail


def late_import(page,out,detail):
    load_cut(page,cut(5))
    original=event_facts(page)
    open_lab(page)
    page.locator("#observation-json").fill('{"version":')
    click(page,"#load-observations")
    detail["invalidStatus"]=page.locator("#source-status").inner_text()
    assert "Could not import" in detail["invalidStatus"] and event_facts(page)==original
    page.evaluate("""() => {
      const fetchOriginal=window.fetch;
      window.fetch=(...args)=>String(args[0]).includes('observations-example.json')
        ? new Promise(ok=>{window.finishExample=()=>ok(new Response(JSON.stringify(window.lateExample)))})
        : fetchOriginal(...args);
    }""")
    page.evaluate("v=>window.lateExample=v",cut(10))
    click(page,"#load-example")
    page.wait_for_function("typeof finishExample==='function'")
    reset(page)
    page.evaluate("finishExample()")
    page.wait_for_timeout(80)
    detail.update(afterReset=event_facts(page),source=page.locator("#source-status").inner_text())
    assert detail["afterReset"]["observation"] is None and detail["afterReset"]["state"]["received"]==[],detail


def genuine_lifecycle(page,out,detail):
    open_lab(page)
    page.evaluate("""() => {
      window.realLifecycle=[];
      for (const type of ['visibilitychange','freeze','resume']) document.addEventListener(type,e=>{
        realLifecycle.push({type:e.type,hidden:document.hidden,trusted:e.isTrusted});
      });
    }""")
    before=event_facts(page)
    page.locator("#character-toggle").press("Enter")
    cdp=page.context.new_cdp_session(page)
    # Playwright keeps its inspected target focused by default. Restore Chrome's normal visibility handling.
    cdp.send("Emulation.setFocusEmulationEnabled",{"enabled":False})
    target=cdp.send("Target.getTargetInfo")["targetInfo"]["targetId"]
    control=page.context.browser.new_browser_cdp_session()
    window=control.send("Browser.getWindowForTarget",{"targetId":target})
    handle=window["windowId"]
    try:
        control.send("Browser.setWindowBounds",{"windowId":handle,"bounds":{"windowState":"minimized"}})
        time.sleep(.6)
        detail["minimizedBounds"]=control.send("Browser.getWindowBounds",{"windowId":handle})["bounds"]
    finally:
        control.send("Browser.setWindowBounds",{"windowId":handle,"bounds":{"windowState":"normal"}})
        page.bring_to_front()
    time.sleep(.3)
    detail["windowEvents"]=page.evaluate("realLifecycle.slice()")
    # Ask Chrome to freeze/resume this target. No DOM properties or events are synthesized.
    cdp.send("Page.setWebLifecycleState",{"state":"frozen"})
    time.sleep(.25)
    cdp.send("Page.setWebLifecycleState",{"state":"active"})
    page.wait_for_function("realLifecycle.some(e=>e.type==='resume')",polling=50,timeout=3000)
    detail["events"]=page.evaluate("realLifecycle")
    page.wait_for_function("!document.hidden",polling=50,timeout=3000)
    assert all(any(x["type"]==kind and x["trusted"] for x in detail["events"]) for kind in ("freeze","resume")),detail
    page.keyboard.press("Escape")
    assert any(x["type"]=="visibilitychange" and x["hidden"] and x["trusted"] for x in detail["events"]),detail
    assert any(x["type"]=="visibilitychange" and not x["hidden"] and x["trusted"] for x in detail["events"]),detail
    assert event_facts(page)==before
    detail["focus"]=page.evaluate("document.activeElement.id")
    assert detail["focus"]=="character-toggle"


def concurrent_controls(page,out,detail):
    open_lab(page)
    click(page,"#long-work")
    page.locator("#outcome").select_option("split")
    click(page,"#play-cycle")
    def advance(ms,predicate="null"):
        assert page.evaluate("(n)=>advanceUntil(n,"+predicate+")",ms),predicate
    advance(30000,"()=>pixelPreview.getState().phase==='working'")
    # Burst clicks originate before any animation advances.
    page.evaluate("""()=>{for(let i=0;i<20;i++)for(const id of ['demo-intake','demo-director','demo-continuity'])
      document.getElementById(id).click();}""")
    click(page,"#pause-cycle")
    before=page.evaluate("({m:pixelPreview.getMotion(),s:pixelPreview.getState()})")
    assert before["s"]["director"] and before["s"]["continuity"]
    advance(8000)
    assert page.evaluate("({m:pixelPreview.getMotion(),s:pixelPreview.getState()})")==before
    click(page,"#pause-cycle")
    advance(5500,"()=>pixelPreview.getState().queued.length===1")
    after=page.evaluate("pixelPreview.getState()")
    assert len(after["received"])==2 and len(after["queued"])==1 and len(after["completed"])==0,after
    role_events=page.evaluate("pixelPreview.trace().filter(x=>x.kind==='event'&&x.event.type==='role').map(x=>x.event)")
    for role in ("director","continuity"):
        assert len([e for e in role_events if e["role"]==role and e["active"]])==1,role_events
    click(page,'[data-character="nexus"]')
    assert page.evaluate("pixelPreview.getIdle().pendingCharacter==='nexus'")
    click(page,"#stop-cycle")
    stopped=event_facts(page)
    advance(17000)
    assert event_facts(page)==stopped
    assert not stopped["state"]["director"] and not stopped["state"]["continuity"]
    reset(page)
    page.wait_for_function("pixelPreview.getMotion().character==='nexus'",polling=50)
    advance(800)
    details=page.evaluate("({state:pixelPreview.getState(),motion:pixelPreview.getMotion(),pending:pixelPreview.getIdle().pendingCharacter})")
    assert details["state"]["received"]==[] and not details["motion"]["held"] and details["pending"] is None
    detail.update(pausePreservedPrimaryMotion=True,presentedPausedMs=8000,duplicateClicks=20,
        queueWhileWorking=after["queued"],received=after["received"],roleEvents=role_events,
        noPostStopChangesMs=17000,manualChoiceAfterReset=details["motion"]["character"])


def split_stationery(page,out,detail):
    page.set_viewport_size({"width":1600,"height":1000})
    open_lab(page)
    click(page,'[data-room="conservatory"]')
    page.locator("#desk-style").select_option("maple")
    page.wait_for_function("document.querySelector('#workstation').dataset.room==='conservatory' && document.querySelector('#workstation').dataset.desk==='maple'",polling=50)
    click(page,'[data-character="aureus"]')
    page.wait_for_function("pixelPreview.getMotion().character==='aureus'",polling=50)
    page.locator("#outcome").select_option("split")
    detail["interruptions"]=[]
    page.evaluate("""()=>{window.noteView=()=>{
      const svg=document.querySelector('#workstation'),n=svg.querySelector('[data-prop="review-note"]');
      const m=pixelPreview.getMotion(),p=m.props.note,s=pixelPreview.getState();
      const screenToStage=svg.getScreenCTM().inverse();
      const at=new DOMPoint(0,0).matrixTransform(n.getScreenCTM()).matrixTransform(screenToStage);
      return {phase:m.phase,held:m.held.note?.side||null,visible:n.getAttribute('display')!=='none',
        position:[p.x,p.y],paintedPosition:[at.x,at.y],parent:n.parentElement.getAttribute('data-layer'),
        result:m.props.paper,received:s.received,completed:s.completed,reviews:s.reviews,dispatched:s.dispatched};
    }}""")
    def go(predicate):
        assert page.evaluate("(n)=>advanceUntil(n,()=>"+predicate+")",50000),predicate
    for cast,stage in (("aureus","writing"),("aureus","held"),("pixel","held"),("nexus","held"),("atlas","held")):
        click(page,f'[data-character="{cast}"]')
        page.wait_for_function("n=>pixelPreview.getMotion().character===n",arg=cast,polling=50)
        click(page,"#play-cycle")
        start=page.evaluate("noteView()")
        assert start["visible"] and start["position"]==[995,569] and not start["held"] and not start["received"],start
        go("pixelPreview.getMotion().phase.startsWith('Writing with')")
        writing=page.evaluate("noteView()")
        assert writing["position"]==start["position"] and not writing["held"] and writing["visible"],writing
        assert all(abs(a-b)<.1 for a,b in zip(writing["paintedPosition"],[995,569])),writing
        assert [writing["result"]["x"],writing["result"]["y"]]==[716,630],writing
        if stage=="writing":
            page.locator("#workstation").screenshot(path=out/"aureus-stationery-writing.png")
        if stage=="held":
            go("pixelPreview.getMotion().phase==='Taking the sheet by its rear edge'")
            before=page.evaluate("noteView()")
            assert before["visible"] and before["position"]==[995,569] and not before["held"],before
            go("pixelPreview.getMotion().held.note?.side==='right'")
            attached=page.evaluate("noteView()")
            assert all(abs(a-b)<=4 for a,b in zip(attached["paintedPosition"],[995,569])),attached
            assert len(attached["completed"])==1 and attached["reviews"]==[] and attached["dispatched"]==[],attached
            page.locator("#workstation").screenshot(path=out/f"{cast}-stationery-pickup.png")
        click(page,"#stop-cycle")
        stopped=page.evaluate("noteView()")
        assert page.evaluate("advanceUntil(5000,null)")
        after=page.evaluate("noteView()")
        assert stopped==after and after["visible"] and after["held"]==("right" if stage=="held" else None),after
        reset(page)
        clear=page.evaluate("noteView()")
        assert not clear["visible"] and not any(clear[k] for k in ("held","received","completed","reviews","dispatched")),clear
        detail["interruptions"].append(dict(cast=cast,stage=stage,start=start,writing=writing,stopped=stopped,afterReset=clear,
          beforePickup=before if stage=="held" else None,atPickup=attached if stage=="held" else None,postStopMs=5000))
    page.locator("#outcome").select_option("local")
    click(page,"#play-cycle")
    detail["localStationeryVisible"]=page.evaluate("noteView().visible")
    assert not detail["localStationeryVisible"]


def backlog_pace_rotation(page,out,detail):
    detail["arms"]=[]
    for additions in (0,4):
        page.reload(wait_until="networkidle")
        page.wait_for_function("!!window.pixelPreview",polling=50)
        open_lab(page)
        for selector in ("#office-life","#working-personality"):
            if page.locator(selector).is_checked():click(page,selector)
        if not page.locator("#auto-rotate").is_checked():click(page,"#auto-rotate")
        click(page,"#long-work")
        page.locator("#outcome").select_option("local")
        page.evaluate("""() => {
          window.c20Ink=[];
          window.c20Probe=()=>{
            const path=document.querySelector('[data-stroke-id]');
            if(!path)return;
            const id=path.getAttribute('data-stroke-id');
            if(!/^nib-[567]-/.test(id))return;
            const tail=path.getAttribute('d').slice(-22), last=c20Ink.at(-1);
            if(!last||last.id!==id){
              c20Ink.push({id,firstTail:tail,lastTail:tail,ms:pixelPreview.getSensory().animationTime});
            }else last.lastTail=tail;
          };
        }""")
        def advance(ms,predicate):
            expression="(n)=>advanceUntil(n,()=>{c20Probe();return "+predicate+"})"
            assert page.evaluate(expression,ms),predicate
        click(page,"#play-cycle")
        advance(30000,"pixelPreview.getState().phase==='working'")
        for n in range(additions):
            click(page,"#demo-intake")
            advance(5000,f"pixelPreview.getState().queued.length==={n+1} && !document.querySelector('#demo-intake').disabled")
        if additions:
            click(page,'[data-character="nexus"]')
            assert page.evaluate("pixelPreview.getIdle().pendingCharacter==='nexus' && pixelPreview.getMotion().character==='pixel'")
            assert not page.locator("#auto-rotate").is_checked()
        advance(110000,"c20Ink.some(x=>x.id==='nib-6-1-1')")
        assert page.evaluate("pixelPreview.getMotion().character==='pixel' && pixelPreview.getMotion().busy")
        page.locator("#workstation").screenshot(path=out/f"actual-ink-{additions}-queued.png")
        active=page.evaluate("({queued:pixelPreview.getState().queued,pressure:pixelPreview.getIdle().pressure,held:pixelPreview.getMotion().held})")
        advance(80000,"!pixelPreview.getMotion().busy")
        expected="pixelPreview.getMotion().character==='nexus'" if additions else "pixelPreview.getMotion().character!=='pixel'"
        page.wait_for_function(expected,polling=50)
        final=page.evaluate("""()=>({ink:c20Ink,character:pixelPreview.getMotion().character,
          busy:pixelPreview.getMotion().busy,held:pixelPreview.getMotion().held,state:pixelPreview.getState(),
          automatic:document.querySelector('#auto-rotate').checked,
          switches:pixelPreview.trace().filter(x=>x.kind==='appearance'&&x.character),
          finalEvent:pixelPreview.trace().filter(x=>x.kind==='event').at(-1)})""")
        s=final["state"]
        assert [len(s[k]) for k in ("received","queued","completed","dispatched","delivered","reviews")]==[1+additions,additions,1,0,0,0],s
        assert s["phase"]=="idle" and not final["busy"] and not final["held"]
        assert final["automatic"]==(additions==0) and len(final["switches"])==1
        assert final["switches"][0]["automatic"]==(additions==0)
        assert final["switches"][0]["animationMs"]>=final["finalEvent"]["animationMs"]
        stamps={v["id"]:v for v in final["ink"]}
        spans=[]
        for pass_id in (5,6,7):
            for row in range(3):
                ids=[f"nib-{pass_id}-{row}-{i}" for i in range(4)]
                for id_ in ids:
                    assert stamps[id_]["firstTail"]!=stamps[id_]["lastTail"],stamps[id_]
                spans.append(stamps[ids[-1]]["ms"]-stamps[ids[0]]["ms"])
        arm=dict(pending=additions,lateRowSpanMs=spans,medianRowSpanMs=sorted(spans)[4],actualInk=final["ink"],
                 active=active,characterAfterIdle=final["character"],automatic=final["automatic"],
                 switches=final["switches"],lastFact=final["finalEvent"],finalFacts={k:s[k] for k in ("received","queued","completed","dispatched","delivered","reviews")})
        detail["arms"].append(arm)
    slow,fast=detail["arms"]
    detail["loadedToEmptyStrokeTime"]=fast["medianRowSpanMs"]/slow["medianRowSpanMs"]
    assert fast["active"]["pressure"]>.8 and slow["active"]["pressure"]==0
    assert all(a<=b*.91 for a,b in zip(fast["lateRowSpanMs"],slow["lateRowSpanMs"])),detail["loadedToEmptyStrokeTime"]


def run(args):
    args.out.mkdir(parents=True,exist_ok=False)
    before=fingerprint()
    report=dict(url=args.url,headed=True,muted=True,executable=str(CHROME),sourceHashes=before,checks=[],errors=[])
    cases=dict(desk=lambda p,o,d:materials(p,o,d,"desk","slate"),tube=lambda p,o,d:materials(p,o,d,"tube","nickel"),
               active_character=active_character,decode_race=decode_race,responsive_ledger=responsive_ledger,
               late_import=late_import,genuine_lifecycle=genuine_lifecycle,concurrent_controls=concurrent_controls,
               backlog_pace_rotation=backlog_pace_rotation,split_stationery=split_stationery)
    selected=args.only.split(",") if args.only else list(cases)
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=str(CHROME),headless=False,args=["--mute-audio"])
        try:
            report["chrome"]=browser.version
            for name in selected:
                c=browser.new_context(viewport=dict(width=1360,height=925))
                p=c.new_page()
                if name in ("concurrent_controls","backlog_pace_rotation","split_stationery"):
                    p.add_init_script(runpy.run_path(str(ROOT/"qa/c19-runtime-chrome.py"))["CLOCK"])
                row=dict(name=name,details={},pageErrors=[],failedHTTP=[])
                p.on("pageerror",lambda error:row["pageErrors"].append(str(error)))
                p.on("response",lambda response:row["failedHTTP"].append([response.status,response.url]) if response.status>=400 else None)
                p.route("**/favicon.ico",lambda r:r.fulfill(status=204))
                try:
                    p.goto(args.url,wait_until="networkidle")
                    p.wait_for_function("!!window.pixelPreview")
                    assert p.evaluate("!document.hidden && !navigator.userAgent.includes('HeadlessChrome')")
                    cases[name](p,args.out,row["details"])
                    expected={"desk":"slate.webp","tube":"nickel.webp","active_character":"pixel-armless-body-with-head.jpeg"}.get(name)
                    assert all(expected and url.endswith(expected) and code==404 for code,url in row["failedHTTP"]),row["failedHTTP"]
                    assert not row["pageErrors"],row["pageErrors"]
                    row["passed"]=True
                except Exception:
                    row.update(passed=False,error=traceback.format_exc())
                finally:
                    c.close()
                report["checks"].append(row)
                print(name,row["passed"],flush=True)
                (args.out/"receipt.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        finally:
            browser.close()
    report.update(sourceUnchanged=before==fingerprint(),passed=all(c["passed"] for c in report["checks"]))
    (args.out/"receipt.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report["passed"] and report["sourceUnchanged"]

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:56020/prototype/")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--only",help="Comma-separated case names for affected reruns")
    raise SystemExit(0 if run(parser.parse_args()) else 1)
