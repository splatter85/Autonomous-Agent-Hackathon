"""Exercise the old C18 pulse/pressure regression through its updated native folders."""
import hashlib
import importlib.util
import json
import threading
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright

out=Path(__file__).resolve().parent
driver=out.parents[2]/"qa"/"c18-ledger-dj-chrome.py"
spec=importlib.util.spec_from_file_location("c18_folder_fixture",driver)
support=importlib.util.module_from_spec(spec)
spec.loader.exec_module(support)
report={"errors":[],"driverSha256":hashlib.sha256(driver.read_bytes()).hexdigest(),"muted":True,"headless":True}
with ThreadingHTTPServer(("127.0.0.1",0),partial(support.Quiet,directory=str(support.ROOT.parent))) as http:
    threading.Thread(target=http.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,args=["--mute-audio"])
            try:
                page=browser.new_page(viewport={"width":1350,"height":920})
                page.on("pageerror",lambda err: report["errors"].append(str(err)))
                page.route("**/favicon.ico",lambda route:route.fulfill(status=204))
                url=f"http://127.0.0.1:{http.server_port}/prototype/"
                config=support.select_music(page,url)
                report["tracks"]=len(config["tracks"])
                report["bpms"]=[track["timing"]["bpm"] for track in config["tracks"]]
                report["bytesAfterFixtureFoldersClosed"]=page.evaluate("""async tracks=>{
                  const lib=await import('./c18-dj-library.mjs');
                  return Promise.all(tracks.map(async t=>{
                    try{const b=await lib.readLocalDjBytes(t,new AbortController().signal);return {id:t.id,bytes:b.length};}
                    catch(e){return {id:t.id,error:e.name,message:e.message};}
                  }));}""",config["tracks"])
                if not all("bytes" in row for row in report["bytesAfterFixtureFoldersClosed"]):
                    raise AssertionError(report["bytesAfterFixtureFoldersClosed"])
                try:
                    report["playback"]=support.play_music(page,url,config)
                except Exception as error:
                    report["failure"]=str(error)
                    report["stateAfterFailure"]=page.evaluate("() => ({dj:pixelPreview.dj.getState(),slider:document.getElementById('music-volume').value,focus:document.activeElement.id,status:document.getElementById('music-status').textContent,poses:pixelPreview.getMotion().phase})")
                    raise
                assert not report["errors"]
                report["complete"]=True
            finally:
                browser.close()
    finally:
        http.shutdown()
        (out/"g3-c18-pulse.json").write_text(json.dumps(report,indent=2),encoding="utf8")
