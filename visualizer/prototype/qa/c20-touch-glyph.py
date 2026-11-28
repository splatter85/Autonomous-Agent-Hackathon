"""Exercise the mobile-width cast picker and demo-ledger glyphs in headed Chrome."""
import argparse
from pathlib import Path
import hashlib
import json
import os
from urllib.parse import unquote
from playwright.sync_api import sync_playwright

cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument("out",type=Path)
cli.add_argument("--runtime",required=True)
args=cli.parse_args()
args.out.mkdir(parents=True,exist_ok=False)
result={"runtime":args.runtime,"headed":True,"physicalOutputMuted":True,"sourceHashes":{},"errors":[]}
base="http://127.0.0.1:56020/prototype/"
chrome=Path(os.environ["PROGRAMFILES"])/"Google/Chrome/Application/chrome.exe"
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=str(chrome),headless=False,args=["--mute-audio"])
 result["chrome"]=b.version
 try:
  c=b.new_context(has_touch=True,is_mobile=True,viewport={"width":390,"height":844},device_scale_factor=1,reduced_motion="reduce")
  page=c.new_page()
  page.on("pageerror",lambda e:result["errors"].append(str(e)))
  page.route("**/favicon.ico",lambda route:route.fulfill(status=204))
  page.goto(base,wait_until="networkidle")
  page.bring_to_front()
  page.wait_for_function("!!window.pixelPreview",polling=50)
  for name in ("app.js","living-workshop.mjs","index.html","styles.css"):
   response=page.request.get(base+name)
   received=response.body()
   assert response.ok and received==Path(name).read_bytes()
   result["sourceHashes"][name]=hashlib.sha256(received).hexdigest()
  page.evaluate("""() => {window.c20Taps=[];document.addEventListener('touchstart',e=>c20Taps.push({trusted:e.isTrusted,id:e.target.closest('button')?.id,cast:e.target.closest('button')?.dataset.character}),{passive:true});}""")
  page.locator("#character-toggle").tap(timeout=5000)
  assert page.locator("#character-toggle").get_attribute("aria-expanded")=="true"
  page.locator('button[data-character="atlas"]').tap(timeout=5000)
  page.wait_for_function("pixelPreview.getMotion().character==='atlas'",polling=50)
  assert page.locator("#character-toggle").get_attribute("aria-expanded")=="false"
  result["touch"]=page.evaluate("({events:c20Taps,maxTouchPoints:navigator.maxTouchPoints,displayed:document.querySelector('#character-name').textContent,visibility:document.visibilityState})")
  assert result["touch"]["visibility"]=="visible" and result["touch"]["maxTouchPoints"]>0
  assert any(row["trusted"] and row.get("id")=="character-toggle" for row in result["touch"]["events"])
  assert any(row["trusted"] and row.get("cast")=="atlas" for row in result["touch"]["events"])
  for expected in ("completed","review"):
   page.locator("#preview-demo").evaluate("e=>e.click()")
   page.wait_for_function("""status => {
       return !pixelPreview.getMotion().busy && !!document.querySelector('.work-item[data-status="'+status+'"]')
     }""",arg=expected,polling=50,timeout=15000)
  result["glyphs"]=page.locator('.work-item[data-status="completed"] .work-icon, .work-item[data-status="review"] .work-icon').evaluate_all("""icons=>icons.map(e=>({status:e.closest('.work-item').dataset.status,title:e.title,image:getComputedStyle(e).backgroundImage,visible:e.getBoundingClientRect().width>0}))""")
  glyphs={g["status"]:g for g in result["glyphs"]}
  assert glyphs["completed"]["title"]=="Completion recorded" and "4.6 4.8L19" in unquote(glyphs["completed"]["image"])
  assert glyphs["review"]["title"]=="Needs review" and "data:image/svg+xml" in glyphs["review"]["image"]
  assert glyphs["review"]["image"]!=glyphs["completed"]["image"] and all(g["visible"] for g in glyphs.values())
  assert not result["errors"]
  page.locator('#work-list').screenshot(path=args.out/"ledger.jpg",type="jpeg",quality=90,timeout=5000)
  result["passed"]=True
 except Exception as error:
  result["failure"]=repr(error)
  raise
 finally:
  b.close()
  (args.out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
