"""Leave a dedicated, visible C20 demo on Splatter for owner review."""
import hashlib
import json
import os
import socket
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = os.environ["C20_RUNTIME_COMMIT"]
URL = "http://127.0.0.1:56020/prototype/"
PORT = 56021
DEBUG = f"http://127.0.0.1:{PORT}"
SOURCES = ("app.js", "index.html", "sound.js", "motion.js", "scene-calibration.json",
           "cinematic-rig.js", "cast-rig.js", "grips.js", "scene.js", "pixel-rig.js",
           "automatic-dj.mjs", "automatic-dj-core.mjs", "automatic-dj.config.json",
           "living-workshop.mjs", "observation-source.json")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    chrome = Path(os.environ["PROGRAMFILES"]) / "Google/Chrome/Application/chrome.exe"
    head = git("rev-parse", "HEAD")
    assert not git("diff", "--name-only", CANDIDATE, "--", *SOURCES)
    hashes = {}
    for name in SOURCES:
        data = (ROOT / name).read_bytes()
        with urlopen(URL + name, timeout=5) as response:
            assert response.read() == data, name
        hashes[name] = sha(data)
    config = json.loads((ROOT / "automatic-dj.config.json").read_text())
    assert not config["tracks"] and not any(config["groups"].values())
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", PORT))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = ROOT / "evidence/c20/integration/owner-preview" / stamp
    out.mkdir(parents=True, exist_ok=False)
    profile = tempfile.mkdtemp(prefix="agent-visualizer-c20-owner-")
    command = [str(chrome), f"--user-data-dir={profile}", f"--remote-debugging-port={PORT}",
               "--no-first-run", "--no-default-browser-check", "--start-maximized", "about:blank"]
    proc = subprocess.Popen(command, creationflags=subprocess.DETACHED_PROCESS |
                            subprocess.CREATE_NEW_PROCESS_GROUP, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errors, failed, optional = [], [], []
    for _ in range(100):
        try:
            with urlopen(DEBUG + "/json/version", timeout=1) as response:
                json.load(response)
            break
        except OSError:
            if proc.poll() is not None:
                raise RuntimeError("Dedicated Chrome exited before connection")
            time.sleep(.1)
    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(DEBUG)
        page = browser.contexts[0].pages[0]
        page.on("pageerror", lambda error: errors.append(str(error)))
        def console(msg):
            if msg.type == "error":
                target = optional if msg.location.get("url", "").endswith("/favicon.ico") else errors
                target.append({"url": msg.location.get("url"), "text": msg.text})

        page.on("console", console)
        page.on("response", lambda res: (optional if res.url.endswith("/favicon.ico") else failed).append([res.status, res.url]) if res.status >= 400 else None)
        page.on("requestfailed", lambda req: failed.append([req.failure, req.url]))
        page.goto(URL, wait_until="networkidle")
        page.wait_for_function("!!window.pixelPreview")
        page.bring_to_front()
        page.locator("#preview-demo").click()
        page.wait_for_function("!pixelPreview.getMotion().busy && pixelPreview.getState().phase==='idle' && pixelPreview.getState().delivered.length===1", timeout=90000)
        state = page.evaluate("pixelPreview.getState()")
        assert all(len(state[k]) == 1 for k in ("received", "completed", "dispatched", "delivered"))
        sound = page.evaluate("pixelPreview.sound.snapshot()")
        music = page.evaluate("pixelPreview.dj.getState()")
        assert not sound["enabled"] and sound["context"] == "unopened"
        assert music["volume"] == 0 and music["status"] == "unavailable" and not music["ownsPlayback"]
        badge = page.locator("#source-mode").inner_text()
        assert "demonstration" in badge.lower() and "no live connection" in badge.lower()
        review = browser.contexts[0].new_page()
        review.on("pageerror", lambda error: errors.append(str(error)))
        review.on("response", lambda res: failed.append([res.status, res.url]) if res.status >= 400 else None)
        index_url = URL + "evidence/c20/index.html"
        review.goto(index_url, wait_until="networkidle")
        assert CANDIDATE in review.locator("body").inner_text()
        review.locator('a[href="robots/aureus.html"]').click()
        review.wait_for_selector("video")
        assert review.locator("video").count() == 4
        assert "34af3b3a7b8e615583bcd548f8a0f8774aa4a3cc" in review.locator("body").inner_text()
        assert "a61fc64e13aa12c3a1a85e660ff3d617aae1cc92" in review.locator("body").inner_text()
        review.screenshot(path=out / "evidence-index.jpg", type="jpeg", quality=90)
        review.goto(index_url, wait_until="networkidle")
        page.bring_to_front()
        photo = out / "preview.jpg"
        page.screenshot(path=photo, type="jpeg", quality=92)
        visibility = page.evaluate("document.visibilityState")
        receipt = dict(runtimeCommit=CANDIDATE, checkoutCommit=head, sourceHashes=hashes,
                       harnessSha256=sha(Path(__file__).read_bytes()), url=page.url,
                       browser=browser.version, pid=proc.pid, profile=profile, port=PORT,
                       command=command, visible=visibility, headless=False, sourceBadge=badge,
                       state=state, motion=page.evaluate("pixelPreview.getMotion()"), sound=sound,
                       music=music, screenshot=photo.name, screenshotSha256=sha(photo.read_bytes()),
                       pageErrors=errors, failedResources=failed, optionalFavicon=optional)
    with urlopen(DEBUG + "/json/list", timeout=5) as response:
        receipt["openAfterDisconnect"] = any(target.get("url") == URL for target in json.load(response))
    receipt["recordedAt"] = datetime.now(timezone.utc).isoformat()
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    assert visibility == "visible" and receipt["openAfterDisconnect"] and not errors and not failed, receipt
    print(out, flush=True)


if __name__ == "__main__":
    main()
