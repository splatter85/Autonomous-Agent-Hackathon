from pathlib import Path
import json,hashlib,datetime
from playwright.sync_api import sync_playwright
root=Path(r"C:\Users\splat\source\repos\autonomous-agent-hackathon-visualizer-c18-20261128")
out=root/"visualizer/prototype/evidence/c18-combined"
errors=[];bad=[]
with sync_playwright() as p:
 browser=p.chromium.connect_over_cdp("http://127.0.0.1:55819")
 page=next(page for context in browser.contexts for page in context.pages if page.url.startswith("http://127.0.0.1:55818/prototype"))
 page.on("pageerror",lambda error:errors.append(str(error)))
 page.on("response",lambda response:bad.append({"url":response.url,"status":response.status}) if response.status>=400 and not response.url.endswith("favicon.ico") else None)
 page.reload(wait_until="networkidle")
 page.wait_for_function("!!window.pixelPreview")
 page.bring_to_front()
 page.locator('.room-picker button[data-room="observatory"]').click()
 page.wait_for_function("pixelPreview.getMotion().room==='observatory'")
 page.select_option("#desk-style","slate")
 page.select_option("#tube-style","nickel")
 page.locator("#auto-rotate").evaluate("(el)=>{el.checked=false;el.dispatchEvent(new Event('change',{bubbles:true}));}")
 page.locator("#preview-demo").click()
 page.wait_for_function("pixelPreview.getMotion().busy===false && pixelPreview.getState().phase==='idle'",timeout=60000)
 state=page.evaluate("pixelPreview.getState()")
 assert len(state["received"])==len(state["completed"])==len(state["dispatched"])==len(state["delivered"])==1
 page.locator(".workspace").screenshot(path=out/"preview-delivery.jpg",type="jpeg",quality=90)
 receipt={"runtimeCommit":"8df30fd4bc0f9026de38c4f11eca343f0e066dfd","url":page.url,"browser":browser.version,"headless":False,"profile":"C:/Users/splat/AppData/Local/Temp/agent-visualizer-c18-preview-20261128","sourceBadge":page.locator("#source-mode").inner_text(),"motion":page.evaluate("pixelPreview.getMotion()"),"state":state,"sound":page.evaluate("pixelPreview.sound.snapshot()"),"music":page.evaluate("pixelPreview.dj.getState()"),"pageErrors":errors,"failedResources":bad,"visible":page.evaluate("document.visibilityState"),"appSha256":hashlib.sha256((root/"visualizer/prototype/app.js").read_bytes()).hexdigest(),"screenshot":"preview-delivery.jpg","recordedAt":datetime.datetime.now(datetime.timezone.utc).isoformat()}
 assert not errors and not bad and receipt["visible"]=="visible"
 (out/"preview-delivery.json").write_bytes(json.dumps(receipt,indent=2).encode("utf-8"))
 print(json.dumps({"url":receipt["url"],"browser":receipt["browser"],"visible":receipt["visible"],"outcome":"one real-time demonstration cycle completed; owner preview left open","errors":errors,"badResources":bad}),flush=True)
