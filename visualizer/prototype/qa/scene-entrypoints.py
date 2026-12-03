"""Check the SHIPPING Studio buttons and observed Viewer using a private, synthetic desk.
No real workspace, account, GPU, external URL or mutation. The optional output is a JSON receipt.
The browser owns the DOM, asset loading, event loop and HTTP poller. Only its RAF clock is
stepped in observed mode; this is functional coverage, never a wall-time benchmark.
Usage: python visualizer/prototype/qa/scene-entrypoints.py [--mode studio|sim|observed|all]
"""
import argparse
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SCOPE = dict(source="qa-desk", run="qa-run", worker="qa-worker", queue="qa-queue")
MARKERS = '[data-ambient-encounter],[data-copier-incident="active"],[data-office-showdown]'
CASES = {
    "window-cleaner": 1, "giant-window": 1, "boss-awards": 4, "oil-cooler": 4,
    "boss-nap": 1, "squeaky-tile": 1, "copier-overrun": 1, "office-showdown": 5,
}
def stamp(d):
    return d.isoformat(timespec="milliseconds").replace("+00:00", "Z")

class Feed:
    def __init__(self):
        self.seq = 0
        self.advance("stopped")
    def advance(self, phase, *, roles=False, review=False):
        self.seq += 1
        now = datetime.now(timezone.utc)
        facts = dict(activity=dict(phase=phase,item=None),workerQueue=dict(queueId="pending",pending=[]),
                     reviews=["qa-review"] if review else [], received=[], completed=[], delivered=[], dispatched=[])
        if roles: facts.update(director=False,continuity=False)
        self.packet = dict(profile="agent-visualizer.observation-publication.v1",
            provenance="producer", producer="qa-viewer", generatedAt=stamp(now),
            expiresAt=stamp(now + timedelta(minutes=4)), version=2, scope=SCOPE,
            recheckpoint=True, packets=[dict(kind="snapshot", seq=self.seq, facts=facts)])
    def events(self,*events):
        now=datetime.now(timezone.utc); packets=list(self.packet["packets"])
        for event in events:
            self.seq+=1
            packets.append(dict(kind="event",seq=self.seq,**event))
        self.packet={**self.packet,"generatedAt":stamp(now),"expiresAt":stamp(now+timedelta(minutes=4)),
                     "recheckpoint":False,"packets":packets}
    def config(self):
        return dict(enabled=True, version=2, scope=SCOPE, provenance="producer",
                    producer="qa-viewer", endpoint="/qa-publication.json")

class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript"}
    def log_message(self, *_): pass
    def do_GET(self):
        p = urlsplit(self.path).path
        data = {"/prototype/observation-source.json": self.server.fixture.config(),
                "/qa-publication.json": self.server.fixture.packet}.get(p)
        if data is None: return super().do_GET()
        payload = json.dumps(data).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length",str(len(payload)))
        self.end_headers(); self.wfile.write(payload)

def browser_studio(browser, origin):
    ctx = browser.new_context(viewport={"width": 1270, "height": 880})
    page = ctx.new_page()
    errors = []
    page.on("pageerror",lambda ex:errors.append(str(ex)))
    # No user profile. No access outside this synthetic HTTP origin.
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
    page.goto(origin+"/prototype/test-studio.html")
    page.wait_for_function("document.querySelector('#viewer').contentWindow.visualizerStudio?.status().ready")
    frame=page.locator("#viewer").element_handle().content_frame()
    page.locator('button[data-launch-pane="events"]').first.click()
    page.locator('#availability-filter').select_option('')
    report=[]
    for kind,count in CASES.items():
        for variant in range(count):
            key="office."+kind+(("-"+str(variant)) if count>1 else "")
            button=page.locator('button[data-event-id="'+key+'"]')
            button.click()
            frame.wait_for_function("""([id,k,sel])=>{
              const s=visualizerStudio.status(), g=pixelPreview.getLife().grounded;
              return s.running && s.activeId===id && g?.kind===k && g.frame
                && document.querySelectorAll(sel).length===1;
            }""",arg=[key,kind,MARKERS],timeout=15000)
            row=frame.evaluate("""()=>{const s=visualizerStudio.status(), l=pixelPreview.getLife();
              return {id:s.activeId,occurrence:l.occurrence.id,variant:l.occurrence.variant,
                generation:s.generation,phase:l.grounded.frame.phase ?? l.grounded.frame.stage};}""")
            assert row["variant"]==variant, row
            if report: assert row["generation"]>report[-1]["generation"],row
            report.append(row)
    # Switching active visualizations and then stopping never leaves old actors.
    page.locator("#stop").click()
    frame.wait_for_function("sel=>!visualizerStudio.status().running && !pixelPreview.getLife().grounded && !document.querySelector(sel)",arg=MARKERS)
    assert not errors, errors
    ctx.close()
    return {"through":"public Launch Grid -> event button -> iframe Viewer rig",
            "variantRuns":report,"replacementStopCleared":True,"consoleErrors":errors}

def browser_sim(browser, origin):
    ctx=browser.new_context(viewport={"width":1280,"height":900})
    ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
    page=ctx.new_page();errors=[]
    page.on("pageerror",lambda ex:errors.append(str(ex)))
    page.goto(origin+"/prototype/index.html?sim=1")
    page.wait_for_function("window.pixelPreview && !pixelPreview.getIdle().appearanceLoading")
    before=page.evaluate("()=>[pixelPreview.getState().queued.length,pixelPreview.getDiscoveries().discovered]")
    page.locator("#show-scene").click()
    page.get_by_text("Preview an office scene",exact=True).click()
    for kind in CASES:
        page.locator("#life-kind").select_option(kind)
        page.locator("#preview-life").click()
        page.wait_for_function("""([k,sel])=>pixelPreview.getLife().grounded?.kind===k
           && document.querySelectorAll(sel).length===1""",arg=[kind,MARKERS],timeout=7000)
    # Unlike the rapid replacement cases above, wait for this last one to retire naturally.
    page.wait_for_function("sel=>!pixelPreview.getLife().grounded && !document.querySelector(sel)",arg=MARKERS,timeout=30000)
    assert page.evaluate("()=>[pixelPreview.getState().queued.length,pixelPreview.getDiscoveries().discovered]")==before
    assert not errors,errors
    ctx.close()
    return {"through":"Sim -> Scene -> Preview an office scene -> Preview decoration",
            "scenes":list(CASES),"lastSceneRetiredNaturally":True,"discoveryAndQueueUnchanged":True}

# Manually step RAF callbacks only within this private tab, preserving native HTTP
# and wall-time timers. No direct calls to any app renderer, Director or handler.
CLOCK = """
(()=>{let t=0,next=0,callbacks=new Map();
const raf=(f)=>{callbacks.set(++next,f);return next};
window.requestAnimationFrame=raf;window.cancelAnimationFrame=(i)=>callbacks.delete(i);
window.qaFrames=(n,until)=>{for(let k=0;k<n;k++){const batch=callbacks;callbacks=new Map();t+=50;
for(const cb of batch.values())cb(t);if(until?.())break;}return t;};
let seed=218923;Math.random=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296;};})();
"""
def observed(browser,origin,feed):
    ctx=browser.new_context(viewport={"width": 1280,"height":900})
    ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
    ctx.add_init_script(CLOCK)
    page=ctx.new_page();errors=[]
    page.on("pageerror",lambda ex:errors.append(str(ex)))
    page.goto(origin+"/prototype/index.html")
    page.wait_for_function("window.pixelPreview && pixelPreview.getObservation()?.phase==='stopped' && !pixelPreview.getIdle().appearanceLoading",polling=100)
    def step(block, predicate):
        return page.evaluate("""([n,p])=>{const f=p==='grounded'?()=>!!pixelPreview.getLife().grounded?.frame:null;
          qaFrames(n,f);let l=pixelPreview.getLife();
          return {kind:l.grounded?.kind??null,occurrence:l.occurrence?.id??null,phase:l.grounded?.frame?.phase??null,at:pixelPreview.getSensory().animationTime,
            nodes:document.querySelectorAll(%s).length};}"""%json.dumps(MARKERS),[block,predicate])
    saved_counts=page.evaluate("()=>{const o=pixelPreview.getObservation();return [o.received,o.completed,o.reviewCount]}")
    def find_grounded():
        for _ in range(100):
            snap=step(100,"grounded")
            if snap["nodes"]==1 and snap["kind"]: return snap
        raise AssertionError(("ordinary quiet desk never painted a grounded office scene",snap))
    def advance_check(phase, **kwargs):
        feed.advance(phase,**kwargs)
        page.wait_for_function("n=>pixelPreview.getObservation()?.cursor===n",arg=feed.seq,polling=60)
    def clear_now(old, note, frames=1):
        snap=step(frames,None)
        assert snap["nodes"]==0 and snap["kind"] is None,(note,old,snap)
    # Match Hermes: silence about Director/Continuity, not an invented 'inactive' status.
    initial=page.evaluate("()=>pixelPreview.getObservation().quality")
    assert initial["director"]=="unavailable" and initial["continuity"]=="unavailable",initial
    active=find_grounded()
    # A review appearing while the Worker remains otherwise idle must take priority.
    advance_check("stopped",review=True)
    clear_now(active,"new outstanding review")
    clear_now(active,"must not schedule around ongoing review",1000)
    advance_check("idle",roles=True)
    second=find_grounded()
    assert second["occurrence"]!=active["occurrence"], ("replayed interrupted show",active,second)
    # The final view says quiet again; the intermediate role activation still invalidates old actors.
    feed.events(dict(type="role",role="director",active=True),dict(type="role",role="director",active=False))
    page.wait_for_function("n=>pixelPreview.getObservation()?.cursor===n",arg=feed.seq,polling=60)
    clear_now(second,"same publication contained active Director")
    third=find_grounded()
    assert third["occurrence"]!=second["occurrence"],("replayed interrupted show",second,third)
    feed.advance("stopped.owner")
    page.wait_for_function("pixelPreview.getObservation()?.phase==='stopped.owner'",polling=50)
    stopped=step(1,None)
    assert stopped["nodes"]==0 and stopped["kind"] is None, stopped
    for _ in range(12):
        stopped=step(100,None)
        assert stopped["nodes"]==0 and stopped["kind"] is None, stopped
    assert page.evaluate("()=>{const o=pixelPreview.getObservation();return [o.received,o.completed,o.reviewCount]}")==saved_counts
    assert not errors,errors
    ctx.close()
    return {"through":"actual read-only Viewer + synthetic HTTP publisher",
            "ordinaryRest":active,"newReviewInterrupted":True,"roleInBatchInterrupted":True,"resumedWithoutReplay":True,"ownerStop":stopped,"workCountsUnchanged":saved_counts,"consoleErrors":errors}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--mode",choices=["observed","studio","sim","all"],default="all")
    ap.add_argument("--receipt",type=Path);args=ap.parse_args()
    srv=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(ROOT)))
    srv.fixture=Feed();thread=Thread(target=srv.serve_forever,daemon=True);thread.start()
    try:
        origin="http://127.0.0.1:"+str(srv.server_port)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,args=["--disable-gpu","--mute-audio"])
            result={}
            if args.mode in ("studio","all"): result["studio"]=browser_studio(browser,origin)
            if args.mode in ("sim","all"): result["sim"]=browser_sim(browser,origin)
            if args.mode in ("observed","all"): result["observed"]=observed(browser,origin,srv.fixture)
            browser.close()
        text=json.dumps(result,indent=2)
        if args.receipt: args.receipt.write_text(text+"\n",encoding="utf-8")
        print(text)
    finally:
        srv.shutdown();srv.server_close();thread.join()
if __name__=="__main__": main()
