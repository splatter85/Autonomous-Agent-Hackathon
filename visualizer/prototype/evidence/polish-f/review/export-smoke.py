"""Verify a cold immutable viewer export against its source pin and run two canonical studio controls."""
import argparse
import hashlib
import json
import mimetypes
import socket
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urlsplit
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("repo", type=Path)
parser.add_argument("export", type=Path)
parser.add_argument("pin")
parser.add_argument("output", type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
manifest_bytes = (args.export / "viewer-release.json").read_bytes()
m = json.loads(manifest_bytes)
sha = lambda data: hashlib.sha256(data).hexdigest()
def git(*parts):
    return subprocess.check_output(["git", "-C", str(args.repo), *parts])
gitfiles = git("ls-tree","-r","-z",args.pin+":visualizer").split(b"\0")
blobs = {}
for line in filter(None,gitfiles):
    attrs,name=line.split(b"\t",1)
    blobs[name.decode()] = attrs.split()[2].decode()
assert m["sourceCommit"] == args.pin == m["exporterSourceCommit"]
assert m["releaseListSha256"] == sha(git("show",args.pin+":visualizer/release-files.txt"))
assert m["exporterSha256"] == sha(git("show",args.pin+":visualizer/export_viewer.py"))
assert m["exporterGitBlob"] == blobs["export_viewer.py"]
disk = {path.relative_to(args.export).as_posix() for path in args.export.rglob("*") if path.is_file()}
assert disk == set(m["files"]) | {"viewer-release.json"}
assert not any(path.is_symlink() for path in args.export.rglob("*"))
total = 0
for name,meta in m["files"].items():
    data = (args.export / name).read_bytes()
    assert meta["bytes"] == len(data) and meta["sha256"] == sha(data), name
    actualblob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    assert actualblob == meta["gitBlob"] == blobs[name], name
    total += len(data)
assert len(m["files"]) == 85 and total == 13443533
seen,problems,shots=[],[],[]
class Viewer(BaseHTTPRequestHandler):
    def log_message(self,*parts):
        pass
    def do_GET(self):
        name=unquote(urlsplit(self.path).path).removeprefix("/")
        if name=="favicon.ico":
            self.send_response(204); self.end_headers(); return
        seen.append(name)
        if name not in m["files"]:
            problems.append("Missing "+name); self.send_error(404); return
        body=(args.export/name).read_bytes()
        assert sha(body)==m["files"][name]["sha256"]
        mime="text/javascript" if name.endswith((".mjs",".js")) else mimetypes.guess_type(name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.end_headers(); self.wfile.write(body)
server=ThreadingHTTPServer(("127.0.0.1",0),Viewer)
thread=Thread(target=server.serve_forever,daemon=True); thread.start()
origin="http://127.0.0.1:"+str(server.server_port)
receipt={"host":socket.gethostname(),"sourceCommit":args.pin,"manifestSha256":sha(manifest_bytes),
         "verifiedFiles":len(m["files"]),"verifiedBytes":total,"errors":problems,"captures":shots,"passed":False}
try:
    with sync_playwright() as p:
        browser=p.chromium.launch()
        context=browser.new_context(viewport={"width":1440,"height":900},reduced_motion="no-preference")
        def guard(route):
            url=route.request.url
            if not url.startswith(origin+"/") or url.endswith(("observation-source.json","automatic-dj.config.json")):
                problems.append("Prohibited request "+url); route.abort(); return
            route.continue_()
        context.route("**/*",guard)
        page=context.new_page()
        page.on("pageerror",lambda error:problems.append(str(error)))
        page.on("requestfailed",lambda req:problems.append("Failed "+req.url))
        page.goto(origin+"/prototype/test-studio.html",wait_until="networkidle")
        page.wait_for_function("() => !document.querySelector('#context').disabled")
        frame=page.locator("#viewer").element_handle().content_frame()
        assert frame is not None and frame.url.endswith("/prototype/index.html?studio=1")
        receipt["browser"]=browser.version
        receipt["playButtons"]=page.locator("#catalog-list button[data-event-id]").count()
        assert receipt["playButtons"]==200
        def play(key):
            page.locator('[data-event-id="'+key+'"]').click()
            frame.wait_for_function("id => visualizerStudio.status().activeId === id",arg=key)
            page.wait_for_function("() => !document.querySelector('#transport').disabled")
            assert frame.evaluate("() => visualizerStudio.status().error") is None
        def capture(name):
            image=frame.locator("#workstation").screenshot(path=str(args.output/name),type="jpeg",quality=92)
            shots.append({"file":name,"sha256":sha(image)})
        play("receiving.bolt-normal")
        frame.wait_for_function("() => pixelPreview.getReceiving().active?.phase==='contact'")
        page.locator("#pause").click()
        r=frame.evaluate("() => pixelPreview.getReceiving().active")
        assert r["route"]=="desk-drop" and r["courier"]=="bolt" and r["variant"]=="normal"
        assert r["frame"]["contact"] and r["frame"]["paper"]["visible"]
        receipt["courier"]={"route":r["route"],"courier":r["courier"],"variant":r["variant"],"phase":r["phase"],
                            "progress":r["progress"],"paperVisible":r["frame"]["paper"]["visible"],"contact":r["frame"]["contact"]}
        capture("courier-contact.jpg")
        play("worker.idle-pen")
        frame.wait_for_function("() => pixelPreview.getIdle().ownsPen")
        page.locator("#pause").click()
        assert frame.evaluate("() => pixelPreview.getIdle().ownsPen && visualizerStudio.status().paused")
        receipt["idlePen"]=frame.evaluate("() => ({phase:visualizerStudio.status().phase,ownsPen:pixelPreview.getIdle().ownsPen,receiving:pixelPreview.getReceiving().active})")
        assert receipt["idlePen"]["receiving"] is None
        capture("idle-pen.jpg")
        page.locator("#stop").click()
        frame.wait_for_function("() => !pixelPreview.getIdle().ownsPen && !visualizerStudio.status().running")
        assert frame.evaluate("() => visualizerStudio.status().source==='synthetic-only' && pixelPreview.getObservation()===null")
        receipt["cleanup"]=True
        context.close(); browser.close()
    assert not problems,problems
    receipt["passed"]=True
finally:
    server.shutdown(); server.server_close(); thread.join()
    receipt["servedPaths"]=sorted(set(seen))
    receipt["servedCount"]=len(set(seen))
    (args.output/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8",newline="\n")
print(json.dumps({key:receipt[key] for key in ["passed","sourceCommit","verifiedFiles","verifiedBytes","servedCount","errors","courier","idlePen"]}))
