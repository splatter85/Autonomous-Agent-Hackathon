"""Repeated actual application cycles on Chrome's native presentation clock."""
import argparse
import hashlib
import json
import os
import subprocess
import time
import traceback
from datetime import datetime,timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
CHROME=Path(os.environ["PROGRAMFILES"])/"Google/Chrome/Application/chrome.exe"
OUTCOMES={"dispatch":[1,1,1,1,0],"local":[1,1,0,0,0],"review":[1,0,0,0,1],"split":[1,1,1,1,1]}
MONITOR="""() => {
  const raf=window.requestAnimationFrame.bind(window),cancel=window.cancelAnimationFrame.bind(window);
  const pending=new Set();
  const s=window.fixtureStats={frames:0,scheduled:0,maxPending:0,lastFrame:0,gaps:[],hidden:0,
                              contexts:[],longTasks:0,longestTask:0,longTaskEntries:[]};
  window.requestAnimationFrame=fn=>{
    let id=raf(t=>{
      pending.delete(id);
      if(t!==s.lastFrame){
        if(s.lastFrame && s.gaps.length<2048)s.gaps.push(t-s.lastFrame);
        if(s.cadence){
          const q=s.cadence,visible=!document.hidden;
          const cycle=visible && q.mode==='normalWorking' && q.play.disabled;
          if(cycle && q.lastCycle!==null){
            const gap=t-q.lastCycle;q.cycleGaps.push(gap);
            if(gap>=100)q.cycleStalls.push({fromMs:q.lastCycle,toMs:t,gapMs:gap,phase:q.stage.dataset.motion});
          }
          q.lastCycle=cycle?t:null;
          const active=visible&&(q.mode==='baseline'||q.phaseNode.dataset.phase==='working');
          if(active && q.last!==null){
            const gap=t-q.last;q.gaps.push(gap);
            if(gap>=100)q.stalls.push({fromMs:q.last,toMs:t,gapMs:gap,phase:q.stage.dataset.motion});
          }
          if(!visible)q.hiddenFrames++;
          q.last=active?t:null;
        }
        s.lastFrame=t;s.frames++;
      }
      if(document.hidden)s.hidden++;
      fn(t);
    });
    pending.add(id);s.scheduled++;s.maxPending=Math.max(s.maxPending,pending.size);return id;
  };
  window.cancelAnimationFrame=id=>{pending.delete(id);cancel(id)};
  s.pending=()=>pending.size;
  const Native=window.AudioContext;
  window.AudioContext=class extends Native{constructor(...args){super(...args);s.contexts.push(new WeakRef(this));}};
  new PerformanceObserver(list=>{for(const v of list.getEntries()){
    s.longTasks++;s.longestTask=Math.max(s.longestTask,v.duration);
    if(v.duration>=100){s.longTaskEntries.push({startMs:v.startTime,durationMs:v.duration});if(s.longTaskEntries.length>120)s.longTaskEntries.shift();}
  }}).observe({type:'longtask',buffered:true});
}"""

def hashes():
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ROOT.iterdir())
            if p.suffix in {".js",".mjs",".html",".json",".css"} and ".test." not in p.name}

def click(page, selector):
    page.locator(selector).evaluate("e=>e.click()")

def wait(page, expression, timeout=12000):
    page.wait_for_function(expression,polling=100,timeout=timeout)

def inspect(page, cdp, seconds):
    cdp.send("HeapProfiler.collectGarbage")
    counts=cdp.send("Memory.getDOMCounters")
    perf={m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    snapshot=page.evaluate("""() => {
      const s=fixtureStats, api=pixelPreview;
      const gaps=s.gaps.splice(0).sort((a,b)=>a-b);
      return {frames:s.frames,pending:s.pending(),maxPending:s.maxPending,hiddenFrames:s.hidden,
        gapMedian:gaps[Math.floor(gaps.length*.5)]??null,gapP95:gaps[Math.floor(gaps.length*.95)]??null,
        longTasks:s.longTasks,longestTask:s.longestTask,visible:!document.hidden,
        contexts:s.contexts.map(ref=>ref.deref()?.state??'released'),trace:api.trace().length,
        nodes:document.querySelectorAll('*').length, animationMs:api.getSensory().animationTime,
        owners:{sound:api.sound.snapshot().active,dj:api.dj.getState().ownsPlayback}};
    }""")
    return dict(seconds=round(seconds,2),heapBytes=perf.get("JSHeapUsedSize"),
                documents=counts["documents"],retainedDOMNodes=counts["nodes"],jsEventListeners=counts["jsEventListeners"],**snapshot)

def start_cadence(page,mode):
    page.evaluate("mode=>fixtureStats.cadence={mode,phaseNode:document.querySelector('#activity-dot'),stage:document.querySelector('#workstation'),started:performance.now(),gaps:[],stalls:[],last:null,hiddenFrames:0,play:document.querySelector('#play-cycle'),lastCycle:null,cycleGaps:[],cycleStalls:[]}",mode)

def end_cadence(page):
    return page.evaluate("()=>{const x=fixtureStats.cadence;fixtureStats.cadence=null;return {gaps:x.gaps,stalls:x.stalls,cycleGaps:x.cycleGaps,cycleStalls:x.cycleStalls,hiddenFrames:x.hiddenFrames,longTasks:fixtureStats.longTaskEntries.filter(v=>v.startMs+v.durationMs>=x.started)}}")

def cadence_summary(gaps):
    ordered=sorted(gaps)
    def percentile(p):
        return round(ordered[round((len(ordered)-1)*p)],3) if ordered else None
    return dict(intervals=len(ordered),p50Ms=percentile(.5),p95Ms=percentile(.95),p99Ms=percentile(.99),
                maxMs=percentile(1),atLeast100Ms=sum(n>=100 for n in ordered),atLeast200Ms=sum(n>=200 for n in ordered))

def fixed_baseline(p):
    click(p,"#reset-preview")
    click(p,'button[data-character="pixel"]')
    wait(p,"pixelPreview.getMotion().character==='pixel' && !pixelPreview.getIdle().appearanceLoading")
    click(p,'button[data-room="bright"]')
    wait(p,"pixelPreview.getMotion().room==='bright'")
    wait(p,"!pixelPreview.getMotion().busy && !pixelPreview.getIdle().pendingCharacter")
    p.wait_for_timeout(200)

def run(args):
    args.out.mkdir(parents=True,exist_ok=False)
    receipt=args.out/"receipt.json"
    initial=hashes()
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    r={"startedUTC":datetime.now(timezone.utc).isoformat(),"commit":commit,"secondsRequested":args.seconds,"clock":"native rAF and wall time; no playback acceleration",
       "executable":str(CHROME),"headed":True,"muted":True,"runtimeHashes":initial,"checks":[],"rounds":[],
       "snapshots":[],"pageErrors":[],"httpErrors":[]}
    def save():receipt.write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8")
    start=time.monotonic()
    try:
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(executable_path=str(CHROME),headless=False,args=["--mute-audio","--window-position=-1950,20","--window-size=900,605"])
            try:
                r["chrome"]=browser.version
                context=browser.new_context(no_viewport=True,reduced_motion="reduce")
                page=context.new_page()
                page.add_init_script("("+MONITOR+")()")
                page.route("**/favicon.ico",lambda route:route.fulfill(status=204))
                page.on("pageerror",lambda error:r["pageErrors"].append(str(error)))
                page.on("response",lambda response:r["httpErrors"].append([response.status,response.url]) if response.status>=400 else None)
                page.goto(args.url,wait_until="networkidle");wait(page,"!!window.pixelPreview")
                assert page.evaluate("!document.hidden && !navigator.userAgent.includes('HeadlessChrome')")
                click(page,"#sound-toggle");wait(page,"pixelPreview.sound.snapshot().context==='running'")
                cdp=context.new_cdp_session(page);cdp.send("Performance.enable")
                control=browser.new_browser_cdp_session()
                tid=cdp.send("Target.getTargetInfo")["targetInfo"]["targetId"]
                handle=control.send("Browser.getWindowForTarget",{"targetId":tid})["windowId"]
                control.send("Browser.setWindowBounds",{"windowId":handle,"bounds":{"left":-1950,"top":20,"width":900,"height":605}})
                r["windowBounds"]=control.send("Browser.getWindowBounds",{"windowId":handle})["bounds"]
                assert page.evaluate("!document.hidden && screen.availWidth>0")
                screenByWindow="({availLeft:screen.availLeft,availTop:screen.availTop,availWidth:screen.availWidth,availHeight:screen.availHeight,actualLeft:screenX,actualTop:screenY,outerWidth,outerHeight})"
                screen=page.evaluate(screenByWindow)
                def visible_width(s):
                    return min(s["actualLeft"]+s["outerWidth"],s["availLeft"]+s["availWidth"])-max(s["actualLeft"],s["availLeft"])
                if visible_width(screen)<screen["outerWidth"]-3 or screen["availLeft"]>=0:
                    control.send("Browser.setWindowBounds",{"windowId":handle,"bounds":{"left":-2100,"top":15,"width":870,"height":590}})
                    page.wait_for_timeout(150)
                    screen=page.evaluate(screenByWindow)
                assert visible_width(screen)>=screen["outerWidth"]-3 and screen["availLeft"]<0,screen
                r["screen"]=screen
                r["windowBounds"]=control.send("Browser.getWindowBounds",{"windowId":handle})["bounds"]
                # Idle reference samples bookend the cast/material warm-up; no capture or geometry probe during cadence.
                r["cadenceBaseline"]={}
                start_cadence(page,"baseline");page.wait_for_timeout(1300)
                cold=end_cadence(page);r["cadenceBaseline"]["beforeCastWarmup"]=cadence_summary(cold["gaps"])
                all_normal_gaps=[];quiet_gaps=[];later_gaps=[]
                all_cycle_gaps=[];quiet_cycle_gaps=[];later_cycle_gaps=[]
                casts=["nexus","atlas","aureus","pixel"];rooms=["study","observatory","conservatory","bright"]
                for cast,room in zip(casts,rooms):
                    click(page,f'button[data-character="{cast}"]');wait(page,f"pixelPreview.getMotion().character==='{cast}'")
                    click(page,f'button[data-room="{room}"]');wait(page,f"pixelPreview.getMotion().room==='{room}'")
                fixed_baseline(page)
                start_cadence(page,"baseline");page.wait_for_timeout(1300)
                warm_frames=end_cadence(page);r["cadenceBaseline"]["afterCastWarmup"]=cadence_summary(warm_frames["gaps"])
                start=time.monotonic()
                warm=inspect(page,cdp,0);r["snapshots"].append(warm);save()
                index=0
                cumulative=[0]*5
                r["preReset"]=[]
                while time.monotonic()-start<args.seconds or index<8:
                    cast,room,outcome=casts[index%4],rooms[index%4],list(OUTCOMES)[index%4]
                    reduced=(index//4)%2==1
                    page.emulate_media(reduced_motion="reduce" if reduced else "no-preference")
                    page.wait_for_function("v=>document.querySelector('#reduced-motion').checked===v",arg=reduced,polling=50)
                    click(page,f'button[data-character="{cast}"]');wait(page,f"pixelPreview.getMotion().character==='{cast}'")
                    click(page,f'button[data-room="{room}"]');wait(page,f"pixelPreview.getMotion().room==='{room}'")
                    page.locator("#outcome").evaluate("(e,value)=>e.value=value",outcome)
                    if not reduced:start_cadence(page,"normalWorking")
                    click(page,"#play-cycle");wait(page,"pixelPreview.getMotion().busy")
                    # Two real UI toggles in one event turn catch dangling paused state after rapid reversal.
                    page.evaluate("()=>{const b=document.querySelector('#pause-cycle');b.click();b.click()}")
                    assert not page.evaluate("pixelPreview.getMotion().paused")
                    wait(page,"!document.querySelector('#play-cycle').disabled",timeout=85000)
                    cadence=None;cycle_cadence=None
                    if not reduced:
                        sample=end_cadence(page)
                        assert sample["hiddenFrames"]==0,sample["hiddenFrames"]
                        assert sample["cycleGaps"],(outcome,"missing full visible cycle")
                        all_cycle_gaps.extend(sample["cycleGaps"])
                        (quiet_cycle_gaps if index<2 else later_cycle_gaps).extend(sample["cycleGaps"])
                        r["firstTwoIsolatedNormalFullCycle"]=cadence_summary(quiet_cycle_gaps)
                        r["subsequentNormalFullCycle"]=cadence_summary(later_cycle_gaps)
                        r["allNormalFullCycle"]=cadence_summary(all_cycle_gaps)
                        cycle_cadence=cadence_summary(sample["cycleGaps"])
                        cycle_cadence["stallIntervals"]=sample["cycleStalls"]
                        assert bool(sample["gaps"])==(outcome!="review"),(outcome,sample)
                        all_normal_gaps.extend(sample["gaps"])
                        (quiet_gaps if index<2 else later_gaps).extend(sample["gaps"])
                        r["firstTwoIsolatedNormalWorking"]=cadence_summary(quiet_gaps)
                        r["subsequentNormalWorking"]=cadence_summary(later_gaps)
                        cadence=cadence_summary(sample["gaps"])
                        cadence["stallIntervals"]=sample["stalls"]
                        cadence["longTasksAtLeast100Ms"]=sample["longTasks"]
                        r["normalWorkingCadence"]=cadence_summary(all_normal_gaps)
                    final=page.evaluate("""()=>{const s=pixelPreview.getState();return {
                      counts:['received','completed','dispatched','delivered','reviews'].map(k=>s[k].length),
                      director:s.director,continuity:s.continuity,phase:s.phase,held:pixelPreview.getMotion().held,
                      seen:s.seen.length,unique:new Set(s.seen).size};}""")
                    cumulative=[a+b for a,b in zip(cumulative,OUTCOMES[outcome])]
                    assert final["counts"]==cumulative and final["phase"]=="idle" and final["held"]=={},final
                    assert not final["director"] and not final["continuity"] and final["seen"]==final["unique"],final
                    ledger=page.locator('#work-list [data-work-id^="work:"]').count()
                    assert ledger==cumulative[0],(ledger,cumulative)
                    r["rounds"].append(dict(index=index+1,cast=cast,room=room,outcome=outcome,reducedMotion=reduced,
                                           utc=datetime.now(timezone.utc).isoformat(),normalWorkingCadence=cadence,normalFullCycleCadence=cycle_cadence,ledgerJobs=ledger,seconds=round(time.monotonic()-start,1),result=final))
                    if (index+1)%8==0 or (index+1>=8 and time.monotonic()-start>=args.seconds):
                        r["preReset"].append(inspect(page,cdp,time.monotonic()-start))
                        fixed_baseline(page)
                        cumulative=[0]*5
                        row=inspect(page,cdp,time.monotonic()-start)
                        r["snapshots"].append(row)
                        assert row["visible"] and row["pending"]<=3 and row["trace"]<=5000,row
                        assert row["jsEventListeners"]<=warm["jsEventListeners"]+12,(warm,row)
                        assert row["nodes"]<=warm["nodes"]+10,(warm,row)
                        assert row["contexts"]==["running"],row
                    index+=1;save();print("soak",index,r["rounds"][-1]["seconds"],flush=True)
                # A clean cut with idle callbacks remaining must drain completely after explicit teardown.
                page.evaluate("pixelPreview.dispose();pixelPreview.dispose()")
                page.wait_for_timeout(900)
                post=inspect(page,cdp,time.monotonic()-start)
                page.wait_for_timeout(500)
                after=inspect(page,cdp,time.monotonic()-start)
                r["disposal"]={"after900ms":post,"after1400ms":after}
                assert after["pending"]==0 and after["frames"]==post["frames"],(post,after)
                assert after["animationMs"]==post["animationMs"] and after["owners"]=={"sound":False,"dj":False},after
                assert all(c in ["closed","released"] for c in after["contexts"]),after
                assert after["jsEventListeners"]<warm["jsEventListeners"],(warm,after)
                heaps=[s["heapBytes"] for s in r["snapshots"]]
                r["heap"]={"postGCMinimum":min(heaps),"postGCMaximum":max(heaps),"lastMinusWarm":heaps[-1]-heaps[0]}
                assert heaps[-1]<=heaps[0]+16_000_000,r["heap"]
                assert not r["pageErrors"] and not r["httpErrors"],(r["pageErrors"],r["httpErrors"])
                context.close()
            finally:browser.close()
        r["passed"]=True
    except Exception:
        r.update(passed=False,error=traceback.format_exc())
    finally:
        r.update(wallSeconds=round(time.monotonic()-start,2),sourceUnchanged=hashes()==initial);save()
    return r["passed"] and r["sourceUnchanged"]

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:56020/prototype/")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--seconds",type=int,default=720)
    raise SystemExit(0 if run(parser.parse_args()) else 1)
