# Viewer frame and audio regression

This is a quick way to catch the scene jump Rick saw while an email printed and the robot wrote, particularly on a short window. It runs the actual HTML, CSS, SVG, and sound code from an **extracted** Windows package, not a live desk. Independently verify the package SHA-256 first.

## Run the check

From the development checkout, with Node 22+ and an installed Chromium (Edge or Chrome normally auto-detected on Windows):

```powershell
node visualizer/prototype/qa/guided-viewer-soak.mjs PATH-TO-EXTRACTED-PACKAGE NEW-EVIDENCE-DIRECTORY
```

Optional third argument: the browser executable. The script uses a new Chromium profile and an ephemeral loopback server. It accepts only a disabled observation template, serves manifest-verified static GETs, and never launches an Agent Desk desk, harness, or mail transport. OS restrictions may require permission for loopback and an isolated browser process. Screenshots and the JSON receipt collect only synthetic demo data. The test refuses to put evidence into the package or a pre-existing directory.

## What this asserts

- At **1280×800**, **850×650**, and **480×650**, complete three ordinary simulated email cycles. Each visits printer and writing phases and receives, completes, and dispatches exactly once. An accelerated animation clock drives genuine rendering; it is not a native performance measurement.
- During motion, check the scene wrapper and SVG position/size, the SVG viewBox/matrix, page scroll, and horizontal overflow. Open Work during printing, close it while writing, and exercise the header toggle, Escape, and explicit Return separately. Heading focus and the opener's restored focus must still work. Compare the three screenshots for each width.
- Exercise a real work-sound graph four times. A synthetic tube cue must first reach a loopback Web Audio analyser. Reset the preview, reject a stale cue from the old epoch, and verify there are no active voices and no measurable stale output after the short release/analysis window. The DJ is deliberately muted for this isolated work-sound check.

## Evidence

The extracted preview of **09889a6** reproduced a 17 px vertical jump closing Work while writing at 1280×800. The SVG dimensions and viewBox stayed unchanged. The Work close handler scrolled the full SVG into view even though keyboard focus had been restored without scrolling. The scroll was removed on close, and the heading now takes focus without moving the page on open.

A scratch copy of that same package with only those focus changes passed nine print/write/dispatch cycles and four real Web Audio reset measurements in headless Edge on Windows. Nine screenshots show the stable frame; at narrow widths the Work overlay temporarily covers part of the scene. The scratch manifest records both the original and patched script hashes. This is not proof of the next distributed ZIP; rerun the check against the exact final package and keep that receipt.

This check does not certify the native app shell's initial size, monitor placement, system speaker routing, the live Hermes/Codex feed, or the soundtrack's behavior. Those require isolated runtime checks. See the [installation gates](GUIDED-SETUP-QUALIFICATION.md) and [Viewer feature coverage](GUIDED-VIEWER-FEATURES.md) for the respective scope.
