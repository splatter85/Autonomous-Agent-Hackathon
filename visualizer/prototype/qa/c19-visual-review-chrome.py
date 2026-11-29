"""C19 focused visual review using installed Chrome and an isolated profile."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ["PROGRAMFILES"]) / "Google/Chrome/Application/chrome.exe"
CLOCK = runpy.run_path(str(ROOT / "qa/c17-focused-chrome.py"))["CLOCK"]
CAST = (
    ("pixel", "observatory", "slate", "nickel"),
    ("nexus", "conservatory", "maple", "copper"),
    ("atlas", "bright", "original", "original"),
    ("aureus", "study", "original", "nickel"),
)
PHASES = (
    ("pickup", "Reaching for the edge"),
    ("read", "Lifting and reading"),
    ("write", "Writing with the nib"),
    ("review", "Carrying the sheet to review"),
    ("retrieve", "Retrieving the empty carrier"),
    ("lift", "Lifting the empty carrier"),
    ("roll", "Folding and rolling"),
    ("load", "Sliding the result"),
    ("outbound", "Carrying the closed capsule"),
    ("tube", "Capsule travelling inside"),
)
FOCUS = {"pickup", "write", "roll", "load", "outbound"}

def contact_sheet(images, target, columns=3, width=410):
    height = int(width * 0.565)
    sheet = Image.new("RGB", (width * columns, (height + 19) * ((len(images) + columns - 1) // columns)), "#141819")
    draw = ImageDraw.Draw(sheet)
    for index, (label, contents) in enumerate(images):
        tile = Image.open(io.BytesIO(contents)).convert("RGB")
        tile.thumbnail((width, height), Image.Resampling.LANCZOS)
        x, y = (index % columns) * width, (index // columns) * (height + 19)
        draw.text((x + 5, y + 2), label, fill="white")
        sheet.paste(tile, (x, y + 19))
    sheet.save(target, quality=91)

def sampled_animation(entries, target):
    frames, durations = [], []
    for index, (when, contents) in enumerate(entries):
        frame = Image.open(io.BytesIO(contents)).convert("RGB")
        w, h = frame.size
        frame = frame.crop((int(w * .33), 0, int(w * .73), int(h * .81)))
        frames.append(frame)
        durations.append(entries[index + 1][0] - when if index + 1 < len(entries) else 400)
    frames[0].save(target, save_all=True, append_images=frames[1:], duration=durations, loop=0, quality=87)

def run(args):
    args.out.mkdir(parents=True, exist_ok=True)
    evidence = {"clock": args.mode, "viewport": [1440, 990], "muted": True, "headed": True,
                "source": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "sha256": {x.name: hashlib.sha256(x.read_bytes()).hexdigest() for x in ROOT.iterdir()
                           if x.suffix in {".js", ".mjs", ".json", ".css", ".html"}},
                "pageErrors": [], "httpErrors": [], "cases": []}
    with tempfile.TemporaryDirectory(prefix="c19-visual-chrome-") as profile, sync_playwright() as p:
        video = {}
        if args.mode in {"real", "performance"}:
            video = {"record_video_dir": args.out / "video", "record_video_size": {"width": 1440, "height": 990}}
        ctx = p.chromium.launch_persistent_context(profile, executable_path=str(CHROME), headless=False,
            args=["--mute-audio"], viewport={"width": 1440, "height": 990}, device_scale_factor=1, **video)
        evidence["browser"] = ctx.browser.version if ctx.browser else str(CHROME)
        try:
            page = ctx.pages[0]
            page.bring_to_front()
            page.on("pageerror", lambda error: evidence["pageErrors"].append(str(error)))
            page.on("response", lambda response: evidence["httpErrors"].append(f"{response.status} {response.url}") if response.status >= 400 else None)
            page.route("**/favicon.ico", lambda route: route.fulfill(status=204))
            if args.mode == "idle":
                page.add_init_script(CLOCK)
            page.goto(args.url, wait_until="networkidle")
            page.wait_for_function("!!window.pixelPreview", polling=50)
            evidence["browser"] = page.evaluate("navigator.userAgent")
            stage = page.locator("#workstation")
            stage.scroll_into_view_if_needed()

            def click(selector):
                page.locator(selector).first.evaluate("el=>el.click()")

            def check(selector, value):
                page.locator(selector).evaluate("(el,v)=>{el.checked=v;el.dispatchEvent(new Event('change',{bubbles:true}));}", value)

            def select(selector, value):
                page.select_option(selector, value, force=True)

            def advance(ms):
                if args.mode == "idle":
                    page.evaluate("ms=>window.__advance(ms)", ms)
                else:
                    page.wait_for_timeout(ms)

            def get_motion():
                return page.evaluate("pixelPreview.getMotion()")

            def screenshot(name):
                contents = stage.screenshot(type="jpeg", quality=94)
                if name:
                    (args.out / f"{name}.jpg").write_bytes(contents)
                return contents

            def choose(character, room, desk, tube):
                click("#reset-preview")
                click(f'[data-character="{character}"]')
                page.wait_for_function("(id)=>pixelPreview.getMotion().character===id", arg=character, polling=50)
                click(f'[data-room="{room}"]')
                page.wait_for_function("(id)=>pixelPreview.getMotion().room===id", arg=room, polling=50)
                select("#desk-style", desk)
                select("#tube-style", tube)
                check("#auto-rotate", False)
                check("#office-life", False)
                check("#idle-motion", args.mode == "idle")
                check("#reduced-motion", False)
                advance(96)

            def run_cycle(case, outcome):
                select("#outcome", outcome)
                click("#play-cycle")
                start = time.monotonic()
                images = []
                for step in range(720):
                    advance(80 if args.mode == "real" else 96)
                    motion = get_motion()
                    for label, text in PHASES:
                        if text in motion["phase"] and label not in case["phases"]:
                            case["phases"][label] = round(time.monotonic() - start, 3) if args.mode == "real" else step * 96
                    if args.mode == "idle" and args.expect_repair and case["character"] == "atlas":
                        read_start = case["phases"].get("read")
                        if (read_start is not None and step * 96 >= read_start + 1632
                                and "Lifting and reading" in motion["phase"] and "atlasRead" not in case):
                            case["atlasRead"] = stage.evaluate("""el=>{
                                const lens=el.querySelector('[data-cast-part="moving-lens"]');
                                const p=new DOMPoint(572,361).matrixTransform(lens.getScreenCTM());
                                const paper=el.querySelector('[data-prop="active-paper"] [data-paper-shape="flat"]')
                                    .getBoundingClientRect();
                                return {optic:{x:p.x,y:p.y},paper:{left:paper.left,right:paper.right,
                                    top:paper.top,bottom:paper.bottom}};
                            }""")
                            screenshot("atlas-reading-clear")
                    if args.mode == "real":
                        for label, text in PHASES:
                            if text in motion["phase"] and label not in {key for key, _ in images}:
                                elapsed = time.monotonic() - start - case["phases"][label]
                                if elapsed >= 0.23:
                                    key = f"{case['character']}-{label}" if label in FOCUS else None
                                    images.append((label, screenshot(key)))
                    if not motion["busy"]:
                        break
                if args.mode == "idle" and args.expect_repair and case["character"] == "atlas":
                    reading = case["atlasRead"]
                    optic, paper = reading["optic"], reading["paper"]
                    assert paper["right"] < optic["x"] - 8 or paper["top"] > optic["y"] + 8, reading
                if images:
                    contact_sheet(images, args.out / f"{case['character']}-work-phases.jpg")
                state = page.evaluate("pixelPreview.getState()")
                case["counts"] = {key: len(state[key]) for key in ("received", "completed", "reviews", "dispatched", "delivered")}
                case["heldAfter"] = get_motion()["held"]
                case["settled"] = not get_motion()["busy"]
                print(case["character"], outcome, case["counts"], case["settled"], flush=True)
                assert case["settled"] and not case["heldAfter"], case

            def sample_acts(case):
                images = []
                support_frames = []
                start = 0
                for when in (8000, 8736, 9152, 10304, 12608, 16000, 16800, 22400, 32640, 33600,
                             34624, 34880, 35616, 37120, 38400, 40000):
                    advance(when - start)
                    start = when
                    idle = page.evaluate("pixelPreview.getIdle()")
                    phase = get_motion()["phase"]
                    key = {10304:"chin", 34880:"tap"}.get(when)
                    photo = screenshot(f"{case['character']}-{key}" if key else None)
                    images.append((f"{when / 1000:0.2f}s  {phase}", photo))
                    if args.expect_repair and case["character"] == "nexus" and when <= 16800:
                        support_frames.append((when, photo))
                    frame = {"ms": when, "idle": idle, "motion": get_motion()}
                    if args.expect_repair and case["character"] == "nexus":
                        frame["support"] = stage.evaluate("""el=>{
                            const api=window.pixelPreview, anchors=api.getAnchors();
                            const arm=el.querySelector('[data-cast="nexus"] [data-arm="right"]');
                            return {grip:anchors.rightGrip,tip:anchors.rightFingertip,neck:anchors.sceneNeck,
                                contact:api.getSensory().renderedPose.rightContact??null,
                                extension:Number(arm.dataset.linkExtension)};
                        }""")
                    case.setdefault("idle", []).append(frame)
                if args.expect_repair and case["character"] == "nexus":
                    by_time = {frame["ms"]: frame for frame in case["idle"]}
                    support = by_time[10304]["support"]
                    assert "Chin in hand" in by_time[10304]["motion"]["phase"], support
                    assert support["contact"] and support["tip"]["y"] < support["neck"]["y"] - 10, support
                    assert all(by_time[ms]["support"]["contact"] is None for ms in (22400, 40000)), by_time
                    assert all(by_time[ms]["support"]["extension"] <= 1.015
                               for ms in (8736, 9152, 10304, 12608, 16000, 16800)), by_time
                    sampled_animation(support_frames, args.out / "nexus-supported-idle.webp")
                contact_sheet(images, args.out / f"{case['character']}-idle-phases.jpg", columns=4, width=330)
                if case["character"] == "pixel":
                    advance(106880)  # next 112s identity cycle plus 34.88s
                    before = page.evaluate("pixelPreview.getState()")
                    case["beforeStop"] = page.evaluate("pixelPreview.getIdle()")
                    screenshot("pixel-pen-before-stop")
                    click("#stop-cycle")
                    advance(96)
                    screenshot("pixel-pen-after-stop")
                    settled = page.evaluate("pixelPreview.getIdle()")
                    case["afterStop"] = settled
                    case["stopPreservesFacts"] = before == page.evaluate("pixelPreview.getState()")
                    assert case["beforeStop"]["ownsPen"] and not settled["ownsPen"] and case["stopPreservesFacts"], case

            def sample_life(case):
                check("#office-life", True)
                images = []
                hat_frames = []
                life = [("hat", [1200, 2300, 2848, 3200, 3600, 4100, 4800, 5600, 6350, 7000, 8400]),
                        ("thumbs", [600, 1100, 1900, 3800])]
                if case["character"] == "pixel":
                    life += [("fireworks", [900, 1650, 2350, 3050, 3950, 5100]),
                             ("passer", [850, 1550, 2400, 8500]),
                             ("passer", [850, 1550, 2400, 8500]),
                             ("coffee", [1800, 4800, 7400, 14000, 24500]),
                             ("birthday", [4200, 6900, 10800, 30000, 33600, 45000])]
                if case["character"] == "aureus":
                    life += [("popper", [950, 1600, 1872, 2176, 3700]),
                             ("blower", [950, 1600, 1760, 2112, 3950])]
                for kind, offsets in life:
                    select("#life-kind", kind)
                    click("#preview-life")
                    current = 0
                    for when in offsets:
                        advance(when-current)
                        current = when
                        group = page.locator(f'[data-celebration="{kind}"]')
                        owner = group.get_attribute("data-hand-owned") if group.count() else None
                        tag = f"{kind} {when / 1000:g}s" + (f" {owner}" if owner else "")
                        key = f"{case['character']}-hat" if kind == "hat" and when == 4100 else None
                        photo = screenshot(key)
                        images.append((tag, photo))
                        if args.expect_repair and kind == "hat" and case["character"] in {"nexus", "aureus"}:
                            hat_frames.append((when, photo))
                        case.setdefault("life", []).append({"kind": kind, "ms": when, "owner": owner, "life": page.evaluate("pixelPreview.getLife()")})
                    advance(250)
                contact_sheet(images, args.out / f"{case['character']}-life-phases.jpg", columns=4, width=330)
                if args.expect_repair:
                    hats = {frame["ms"]: frame["owner"] for frame in case["life"] if frame["kind"] == "hat"}
                    worn = "right" if case["character"] == "pixel" else "head"
                    assert hats[2300] == "right" and hats[3600] == hats[4100] == worn and hats[5600] == "right", hats
                    assert hats[8400] is None, hats
                    if hat_frames:
                        sampled_animation(hat_frames, args.out / f"{case['character']}-hat.webp")
                    if case["character"] == "nexus":
                        select("#life-kind", "hat")
                        click("#preview-life")
                        advance(2304)
                        assert page.evaluate("!!pixelPreview.getSensory().renderedPose.rightContact")
                        screenshot("nexus-hat-before-stop")
                        click("#stop-cycle")
                        advance(96)
                        assert not stage.locator('[data-celebration="hat"]').count()
                        assert not page.evaluate("!!pixelPreview.getSensory().renderedPose.rightContact")
                        screenshot("nexus-hat-after-stop")
                        case["nativeHatStopClearsContact"] = True
                        fallback = page.evaluate("""async()=>{
                            const {createLivingWorkshop}=await import('./living-workshop.mjs');
                            const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
                            const layer=()=>{const g=document.createElementNS(svg.namespaceURI,'g');svg.append(g);return g;};
                            const scene={officeLayer:layer(),propsLayer:layer(),bodyLayer:layer()};
                            const life=createLivingWorkshop({scene,svg});
                            const context={enabled:true,fresh:true,handsFree:true,character:'nexus',
                                room:'bright',scope:'authored-qa-only',crown:{x:768,y:400},
                                resolveContact:(_side,target)=>({contact:target,error:target.angle===90?12:0})};
                            life.sample(0,context);life.preview('hat');life.sample(32,context);
                            const frame=life.sample(4132,context),prop=svg.querySelector('[data-celebration="hat"]');
                            const result={owner:prop?.getAttribute('data-hand-owned'),native:!!frame.pose.rightContact};
                            life.dispose();
                            return result;
                        }""")
                        assert fallback == {"owner": "right", "native": False}, fallback
                        case["unreachableNativeHatStaysHandheld"] = True

            def sample_work_interruption(case):
                click("#reset-preview")
                select("#outcome", "split")
                click("#play-cycle")
                for _ in range(140):
                    advance(96)
                    if "paper" in get_motion()["held"]:
                        break
                before = get_motion()
                assert "paper" in before["held"], before
                click("#pause-cycle")
                advance(1600)
                paused = get_motion()
                assert paused["paused"] and paused["props"] == before["props"], paused
                screenshot("pixel-work-paused")
                click("#pause-cycle")
                advance(224)
                resumed = get_motion()
                assert not resumed["paused"] and resumed["props"] != before["props"], resumed
                click("#stop-cycle")
                parked = get_motion()
                advance(320)
                assert not parked["busy"] and parked["held"] == resumed["held"], parked
                assert get_motion()["props"] == parked["props"], get_motion()
                click("#reset-preview")
                advance(96)
                assert not get_motion()["held"], get_motion()
                case["interruption"] = {"pauseFreezesPaper": True, "resumeMovesPaper": True,
                                        "stopFreezesHeldPaper": True, "resetClearsHeldPaper": True}

            def record_performance(case):
                check("#reduced-motion", True)
                run_cycle(case, "local")
                check("#reduced-motion", False)
                check("#idle-motion", True)
                start = time.monotonic()
                page.wait_for_function("!!pixelPreview.getSensory().renderedPose.rightContact",
                                       timeout=12000, polling=50)
                case["wallSecondsToSupport"] = round(time.monotonic()-start, 3)
                page.wait_for_function("!pixelPreview.getSensory().renderedPose.rightContact",
                                       timeout=12000, polling=50)
                case["wallSecondsToSupportExit"] = round(time.monotonic()-start, 3)
                check("#office-life", True)
                select("#life-kind", "hat")
                click("#preview-life")
                started = time.monotonic()
                page.wait_for_function("""document.querySelector(
                    '[data-celebration="hat"][data-hand-owned="head"]')""", timeout=5500, polling=50)
                case["wallSecondsToWornHat"] = round(time.monotonic()-started, 3)
                page.wait_for_function("""!document.querySelector('[data-celebration="hat"]')""",
                                       timeout=8000, polling=50)
                case["wallSecondsToHatCleanup"] = round(time.monotonic()-started, 3)
                advance(500)

            targets = args.character or (["nexus"] if args.mode == "performance" else [row[0] for row in CAST])
            for character, room, desk, tube in CAST:
                if character not in targets:
                    continue
                case = {"character": character, "room": room, "desk": desk, "tube": tube, "phases": {}}
                evidence["cases"].append(case)
                choose(character, room, desk, tube)
                if args.mode == "performance":
                    record_performance(case)
                    continue
                screenshot(f"{character}-seated")
                run_cycle(case, "split" if args.mode == "real" else "local")
                if args.mode == "idle":
                    sample_acts(case)
                    sample_life(case)
                    if character == "pixel":
                        sample_work_interruption(case)
            print("capture completed", args.mode, flush=True)
        finally:
            ctx.close()
            (args.out / "receipt.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    assert not evidence["pageErrors"] and not evidence["httpErrors"], evidence

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["real", "idle", "performance"], required=True)
    parser.add_argument("--url", default="http://127.0.0.1:55919/prototype/")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--character", nargs="+", choices=[row[0] for row in CAST])
    parser.add_argument("--expect-repair", action="store_true")
    options = parser.parse_args()
    if options.mode == "performance" and options.character not in (None, ["nexus"]):
        parser.error("The native-time performance recording is scoped to Sonny.")
    run(options)
