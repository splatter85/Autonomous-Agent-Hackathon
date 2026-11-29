"""Focused C19 runtime boundaries in an isolated, muted, headed Chrome."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ["PROGRAMFILES"]) / "Google/Chrome/Application/chrome.exe"
CLOCK = """(() => {
  let callbacks = new Map(), id = 0, now = 0;
  window.requestAnimationFrame = fn => { callbacks.set(++id, fn); return id; };
  window.cancelAnimationFrame = id => callbacks.delete(id);
  window.advanceUntil = async (budget, predicate) => {
    for (let i = 0; i < Math.ceil(budget / 32); i++) {
      if (predicate?.()) return true;
      now += 32;
      const batch = [...callbacks]; callbacks.clear();
      for (const [,fn] of batch) fn(now);
      for (let j = 0; j < 4; j++) await Promise.resolve();
      if (i % 16 === 0) await new Promise(resolve => setTimeout(resolve, 0));
    }
    return !predicate || Boolean(predicate());
  };
})();"""


def synthetic_cut():
    items = [f"item-{index:03}" for index in range(111)]
    return {
        "version": 2,
        "scope": {"source": "c19-runtime", "run": "r", "worker": "w", "queue": "q"},
        "packets": [{"kind": "snapshot", "seq": 1, "facts": {
            "received": items, "completed": [], "reviews": []
        }}]
    }


def run(url, out, verify):
    out.mkdir(parents=True, exist_ok=True)
    files = ["app.js", "index.html", "styles.css", "work-list.js", "observations.js", "living-workshop.mjs"]
    result = {"url": url, "headed": True, "muteAudio": True, "clock": "controlled 32 ms presentation frames",
              "sourceHashes": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files},
              "pageErrors": [], "failedResources": []}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=str(CHROME), headless=False, args=["--mute-audio"])
            result["chrome"] = browser.version
            context = browser.new_context(viewport={"width": 1360, "height": 950})
            page = context.new_page()
            page.on("pageerror", lambda error: result["pageErrors"].append(str(error)))
            page.on("response", lambda response: result["failedResources"].append({
                "url": response.url, "status": response.status
            }) if response.status >= 400 else None)
            page.route("**/favicon.ico", lambda route: route.fulfill(status=204))
            page.add_init_script(CLOCK)

            def load():
                page.goto(url, wait_until="networkidle")
                page.wait_for_function("!!window.pixelPreview", polling=50)
                assert page.evaluate("!document.hidden")

            def advance(milliseconds, expression=None):
                predicate = "null" if expression is None else "() => " + expression
                assert page.evaluate(f"budget => advanceUntil(budget, {predicate})", milliseconds), expression

            def click(selector):
                page.locator(selector).evaluate("el => el.click()")

            load()
            picker = page.locator("#character-toggle")
            picker.press("Enter")
            page.keyboard.press("ArrowRight")
            selected = page.evaluate("document.activeElement.dataset.character")
            page.keyboard.press("Enter")
            page.wait_for_function("id => pixelPreview.getMotion().character === id", arg=selected, polling=50)
            result["keyboardPicker"] = {
                "selected": selected, "focusAfterCommit": page.evaluate("document.activeElement.id || document.activeElement.tagName"),
                "expanded": picker.get_attribute("aria-expanded")
            }

            load()
            page.evaluate("""() => {
              const decode = HTMLImageElement.prototype.decode;
              HTMLImageElement.prototype.decode = function() {
                if (this.src.endsWith('/nexus-parts.png') && !window.didReleaseDecode) {
                  return new Promise((resolve, reject) => {
                    window.releaseDecode = () => {
                      window.didReleaseDecode = true;
                      decode.call(this).then(resolve, reject);
                    };
                  });
                }
                return decode.call(this);
              };
            }""")
            picker.press("Enter")
            page.locator('[data-character="nexus"]').click()
            page.wait_for_function("Boolean(window.releaseDecode)", polling=50)
            set_hidden = """hidden => {
              Object.defineProperty(document, 'hidden', {configurable:true, value:hidden});
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
            page.evaluate(set_hidden, True)
            page.evaluate("releaseDecode()")
            page.wait_for_function("!pixelPreview.getIdle().appearanceLoading", polling=50)
            page.evaluate(set_hidden, False)
            result["visibilityInput"] = "controlled document.hidden and visibilitychange"
            advance(300)
            page.wait_for_function("!pixelPreview.getIdle().appearanceLoading", polling=50)
            result["pendingAfterVisibilityReturn"] = page.evaluate("""({
              character:pixelPreview.getMotion().character,
              pending:pixelPreview.getIdle().pendingCharacter,
              status:document.querySelector('#character-status').textContent
            })""")

            load()
            page.locator("#observation-file").set_input_files({"name": "fixture.json", "mimeType": "application/json",
                "buffer": json.dumps(synthetic_cut()).encode()})
            page.wait_for_function("pixelPreview.getObservation()?.received === 111", polling=50)
            first = page.locator('[data-work-id="work:item-000"]')
            first.locator("summary").press("Enter")
            pane = page.locator("#work-list")
            pane.evaluate("el => { el.scrollTop = el.scrollHeight; }")
            before = pane.evaluate("el => el.scrollTop")
            page.locator("#work-next").click()
            after = pane.evaluate("el => ({scrollTop:el.scrollTop, first:el.firstElementChild.dataset.workId})")
            page.locator("#work-previous").click()
            result["ledgerPage"] = {"scrollTopBefore": before, "nextPage": after, "expansionRetained": first.evaluate("el => el.open")}

            load()
            if not page.locator("#office-life").is_checked():
                click("#office-life")
            page.locator("#life-kind").evaluate("el => { el.value = 'thumbs'; }")
            click("#preview-life")
            advance(1500, "pixelPreview.getSensory().renderedPose.rightGripAmount >= .95")
            before = page.evaluate("({base:pixelPreview.getPose().rightGrip, rendered:pixelPreview.getSensory().renderedPose.rightGrip, state:pixelPreview.getState()})")
            capture_prefix = "verification-" if verify else ""
            page.locator(".workspace").screenshot(path=out / f"{capture_prefix}approval-before-stop.png")
            click("#stop-cycle")
            advance(500)
            after = page.evaluate("({base:pixelPreview.getPose().rightGrip, rendered:pixelPreview.getSensory().renderedPose.rightGrip, state:pixelPreview.getState(), foreground:pixelPreview.getLife().foreground})")
            page.locator(".workspace").screenshot(path=out / f"{capture_prefix}approval-after-stop.png")
            result["stopDecoration"] = {"before": {key: before[key] for key in ("base", "rendered")},
                "after": {key: after[key] for key in ("base", "rendered", "foreground")},
                "workFactsPreserved": before["state"] == after["state"]}

            load()
            page.locator("#outcome").evaluate("el => { el.value = 'local'; }")
            click("#play-cycle")
            advance(20000, "Boolean(pixelPreview.getMotion().held.pen)")
            test_pen = """() => {
              const motion = pixelPreview.getMotion();
              return {held:motion.held.pen, prop:motion.props.pen};
            }"""
            before_pause = page.evaluate(test_pen)
            click("#pause-cycle")
            advance(350)
            paused = page.evaluate(test_pen)
            click("#pause-cycle")
            advance(150)
            before_stop = page.evaluate(test_pen)
            before_state = page.evaluate("pixelPreview.getState()")
            click("#stop-cycle")
            advance(450)
            result["primaryPauseAndStop"] = {
                "pausePreservedPen": before_pause == paused,
                "stopPreservedPen": before_stop == page.evaluate(test_pen),
                "stopPreservedFacts": before_state == page.evaluate("pixelPreview.getState()")
            }

            load()
            click("#reduced-motion")
            page.locator("#outcome").evaluate("el => { el.value = 'split'; }")
            click("#play-cycle")
            advance(20000, "pixelPreview.getMotion().phase.startsWith('Returning the pen') && "
                "!pixelPreview.getMotion().held.pen && pixelPreview.getState().phase === 'working'")
            click("#demo-director")
            advance(20000, "!pixelPreview.getMotion().busy")
            events = page.evaluate("""pixelPreview.trace().filter(
                x => x.kind === 'event' && (x.event.role === 'director' || x.event.type === 'dispatch')
            ).map(x => ({ms:x.animationMs, label:x.event.label, active:x.event.active}))""")
            result["directorOverlap"] = events
            result["splitOutcome"] = page.evaluate("""() => {
              const state = pixelPreview.getState();
              return {
                received:state.received.length, completed:state.completed.length,
                dispatched:state.dispatched.length, delivered:state.delivered.length,
                reviews:state.reviews.length, director:state.director
              };
            }""")
            browser.close()
    finally:
        (out / ("verification.json" if verify else "baseline-chrome.json")).write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if verify:
        assert result["keyboardPicker"]["focusAfterCommit"] == "character-toggle", result["keyboardPicker"]
        assert result["keyboardPicker"]["expanded"] == "false", result["keyboardPicker"]
        assert result["pendingAfterVisibilityReturn"]["character"] == "nexus", result["pendingAfterVisibilityReturn"]
        assert result["pendingAfterVisibilityReturn"]["pending"] is None, result["pendingAfterVisibilityReturn"]
        assert result["ledgerPage"]["nextPage"] == {"first": "work:item-050", "scrollTop": 0}, result["ledgerPage"]
        assert result["ledgerPage"]["expansionRetained"], result["ledgerPage"]
        assert result["stopDecoration"]["after"]["rendered"] == "open", result["stopDecoration"]
        assert result["stopDecoration"]["workFactsPreserved"], result["stopDecoration"]
        assert all(result["primaryPauseAndStop"].values()), result["primaryPauseAndStop"]
        review_at = next(e["ms"] for e in events if "separate review note" in e["label"])
        dispatch_at = next(e["ms"] for e in events if "outbound dispatch" in e["label"])
        endings = [e for e in events if e.get("active") is False]
        assert len(endings) == 1 and review_at < dispatch_at < endings[0]["ms"], events
        assert result["splitOutcome"] == {
            "received": 1, "completed": 1, "dispatched": 1, "delivered": 1, "reviews": 1, "director": False
        }, result["splitOutcome"]
    assert not result["pageErrors"], result["pageErrors"]
    assert not result["failedResources"], result["failedResources"]
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:55919/prototype/")
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "c19" / "runtime")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    run(args.url, args.out, args.verify)
