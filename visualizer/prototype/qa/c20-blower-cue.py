"""Check blower cue coherence and cancellation in native, visibly headed Chrome."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("out",type=Path)
parser.add_argument("--url",default="http://127.0.0.1:56020/prototype/")
parser.add_argument("--pin",required=True)
parser.add_argument("--module",type=Path,help="Intercept the blower module only while qualifying an uncommitted patch")
args=parser.parse_args()
args.out.mkdir(parents=True,exist_ok=False)
digest=lambda data:hashlib.sha256(data).hexdigest()
chrome=Path(os.environ["PROGRAMFILES"])/"Google/Chrome/Application/chrome.exe"
patch=args.module.read_bytes() if args.module else None
if patch:assert digest(patch)==args.pin
result={"moduleSHA256":args.pin,"harnessSHA256":digest(Path(__file__).read_bytes()),"headless":False,
        "physicalAudioMuted":True,"scope":"native normal-clock app timing and DOM changes","cases":[]}
save=lambda: (args.out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
observer="""() => {
 const stage=document.querySelector('#workstation');
 window.c20Pump={firstMovement:null,changes:[],initialFacts:pixelPreview.getState()};
 const update=()=>{
   const blower=stage.querySelector('[data-celebration=blower]');
   const shift=blower?.querySelector('[data-pump-press]')?.getAttribute('transform')??null;
   if(shift && shift!=='translate(0 0)' && c20Pump.firstMovement===null)
    c20Pump.firstMovement=performance.now();
   if(c20Pump.changes.at(-1)?.shift!==shift)
    c20Pump.changes.push({shift,at:performance.now(),owner:blower?.getAttribute('data-hand-owned')??null});
 };
 new MutationObserver(update).observe(stage,{attributes:true,subtree:true,childList:true,attributeFilter:['transform']});
}"""
snapshot="""() => ({
    trace:pixelPreview.sound.trace().filter(r=>r.name==='blower'),
    sound:pixelPreview.sound.snapshot(), foreground:pixelPreview.getLife().foreground,
    prop:!!document.querySelector('[data-celebration=blower]'),
    facts:pixelPreview.getState(), motion:pixelPreview.getMotion(),
    visibility:document.visibilityState, pump:c20Pump,
})"""
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=str(chrome),headless=False,args=["--mute-audio"])
    result["chrome"]=browser.version
    try:
        for scenario in ("normal","reduced_from_start","reduced_during","stop_during"):
            context=browser.new_context(viewport={"width":1280,"height":850},
                                        reduced_motion="reduce" if scenario=="reduced_from_start" else "no-preference")
            case={"name":scenario,"errors":[],"httpErrors":[]}
            result["cases"].append(case)
            try:
                page=context.new_page()
                if patch:
                    page.route("**/living-workshop.mjs",lambda route:route.fulfill(body=patch,content_type="text/javascript"))
                page.route("**/favicon.ico",lambda route:route.fulfill(status=204))
                page.on("pageerror",lambda error:case["errors"].append(str(error)))
                page.on("response",lambda response:case["httpErrors"].append(response.url) if response.status>=400 else None)
                page.goto(args.url,wait_until="networkidle")
                page.bring_to_front()
                page.wait_for_function("!!window.pixelPreview?.sound",polling=50)
                if patch:
                    assert digest(patch)==args.pin
                else:
                    response=page.request.get(args.url+"living-workshop.mjs")
                    assert response.ok and digest(response.body())==args.pin
                def flag(selector, value):
                    page.locator(selector).evaluate("(e,v)=>{if(e.checked!==v){e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));}}",value)
                flag("#auto-rotate",False)
                flag("#idle-motion",False)
                page.locator("#sound-toggle").click()
                page.wait_for_function("pixelPreview.sound.snapshot().context==='running'",polling=35)
                flag("#office-life",True)
                page.locator("#life-kind").evaluate("e=>{e.value='blower';e.dispatchEvent(new Event('change',{bubbles:true}));}")
                page.evaluate(observer)
                assert not page.locator("#preview-life").is_disabled()
                page.locator("#preview-life").evaluate("e=>e.click()")
                if scenario=="reduced_from_start":
                    page.wait_for_timeout(1400)
                else:
                    page.wait_for_function("c20Pump.firstMovement!==null && pixelPreview.sound.trace().some(r=>r.name==='blower'&&r.disposition==='played')",polling=20,timeout=4000)
                    case["during"]=page.evaluate(snapshot)
                    if scenario=="reduced_during":flag("#reduced-motion",True)
                    elif scenario=="stop_during":
                        assert not page.locator("#stop-cycle").is_disabled()
                        page.locator("#stop-cycle").evaluate("e=>e.click()")
                    if scenario=="normal":
                        page.wait_for_function("!pixelPreview.getLife().foreground && !document.querySelector('[data-celebration=blower]')",polling=35,timeout=5000)
                    else:page.wait_for_timeout(160)
                after=page.evaluate(snapshot)
                case["after"]=after
                assert after["visibility"]=="visible" and not case["errors"] and not case["httpErrors"]
                assert not after["foreground"] and not after["prop"] and after["sound"]["active"]==0
                assert after["facts"]==after["pump"]["initialFacts"]
                if scenario=="reduced_from_start":
                    assert after["pump"]["firstMovement"] is None and not after["trace"]
                else:
                    during=case["during"]
                    assert during["prop"] and during["foreground"]=="blower" and during["sound"]["active"]>=1
                    assert len(after["trace"])==1 and after["trace"][0]["disposition"]=="played"
                    assert abs(after["pump"]["firstMovement"]-after["trace"][0]["scheduledMs"])<=80
                case["passed"]=True
                print(scenario, "PASS", flush=True)
            except Exception as error:
                case["failure"]=repr(error)
                raise
            finally:
                context.close()
                save()
    finally:
        browser.close()

