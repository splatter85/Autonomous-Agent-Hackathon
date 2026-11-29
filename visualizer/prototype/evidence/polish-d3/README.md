# Package D — combined D1/D2 qualification and delivery

**Engineering PASS on Windows Splatter, November 29, 2026.** D2/P40 adds six physical status entries; D3 qualifies them with D1/P34. [Engineering closeout](../../work-notes/polish-d-closeout.md), [repaired defects](../../work-notes/polish-d2-defects.md), and [delivery readback](delivery.md).

## Exact sources and provenance

| Source | Pin |
| --- | --- |
| Published pickup | `8c11f762b26dd43974dfa32fdf498b1fee739c7d` |
| Frozen D production | **`900276b04b60e148d2acfbd8a57165160c999730`** |
| Immutable B/C performance comparator | `e1e17ee0df071a55c2392aa8092db85de3897df5` |
| Immutable D1 performance comparator | `e949f395d94d4e6e2480f21168985d2266be42d3` |
| Published qualified payload and native filing | Separate [publication](publication.json), [native/RAM](native-filing.json) and [delivery](delivery.md) receipts; later records do not change tested production. |

Repository `splatter85/Autonomous-Agent-Hackathon`; branch `work/agent-visualizer-polish-small-20261128`. Worktree `C:\Users\splat\source\repos\autonomous-agent-hackathon-visualizer-polish-20261128`. All new implementation, browser captures, native recording, integration and performance ran on this PC through Remote Desktop Commander. Three additional native GPT-6.2 Astra Ultra agents were available. Root retained exclusive Git/native integration ownership; helpers rotated from disjoint authoring into independent verification.

Some final input and controlled captures were made before the local production commit. Their original HEAD labels remain intact. Raw served bytes were subsequently compared against the Git blobs at `900276b`; those explicit binding receipts establish their source. No original receipt is relabeled as a different capture. [Input integrity](../polish-d2/qa/integrity.json), [controlled binding](visual/controlled-bound-source.json), [affordance binding](visual/affordances-bound-source.json), [current source/harness integrity](source-integrity.json), and [preservation](preservation.json).

## Evidence map

| Evidence | Executed and reviewed scope |
| --- | --- |
| [Unit log](unit-tests.txt) / [integration checks](integration-checks.json) | 213/213 passing tests; syntax checks; initial 151-file preservation. Eight new source-projection regressions. |
| [Projection review](../../work-notes/polish-d2-projection.md) / [receipt](../polish-d2/projection-review.json) | Source-specific selection; 27 comparisons with inherited All-work behavior; independent UI repair retests and actual-image review. |
| [Input/source review](../../work-notes/polish-d2-qa.md) / [final receipt](../polish-d2/qa/qualification.json) | Eleven browser groups, 20 results and eight original PNGs. All six physical indicators × mouse/Enter/trusted emulated touch × normal/manual Cinema: 36 distinct routes. |
| [Supplemental boundaries](../polish-d2/qa/input-boundaries.json) | Space, Tab, selector arrows, mobile-Cinema Enter, 320 × 740 and 667 × 375 geometry/overflow; actual 390 × 844 touch PNG. |
| [D1 lifecycle](../polish-d2/qa/d3-lifecycle-edges.json) / [D1 defects](../polish-d2/qa/d3-defect-regressions.json) | Six lifecycle/mobile and four original defect checks on final D source; deliberate failed-artwork 404 is expected. |
| [Rendered/native index](visual/README.md) | Nine sequences / 45 controlled originals, 16 boundary checks, 16 physical-affordance renders, four silent native films / 435 camera changes. |
| [Independent visual report](../../work-notes/polish-d3-visual.md) / [root image review](../../work-notes/polish-d-root-review.md) | Actual rendered framing, contact, contrast, realistic placement and text readability. Two non-authors inspected 20 calibrated native-video frames and 32 additional motion samples. |
| [Performance summary](performance/summary.json) / [raw](performance/performance.json) / [independent recalculation](../polish-d2/qa/performance-review.json) | 24 unrecorded paired ABBA windows, 10,104 intervals, 168.393 seconds; byte-matched immutable served resources. |

The curated input originals include [true mobile review](../polish-d2/qa/touch-review-panel.png), [keyboard focus](../polish-d2/qa/keyboard-focused-indicator.png), and [saved last-known role](../polish-d2/qa/saved-last-known-role.png). The complete eight-image input set remains in the archive. Visual sheets show [controlled A](visual/controlled-a.jpg), [controlled B](visual/controlled-b.jpg), [physical affordances](visual/affordance-contact.jpg) and [calibrated native motion](visual/native-geometry-contact.jpg). Additional motion sheets: [Pixel](visual/pixel-motion.jpg), [Sonny](visual/nexus-motion.jpg), [Atlas](visual/atlas-motion.jpg), [C-3PO](visual/aureus-motion.jpg).

## Performance interpretation

Splatter Chromium 147.0.7727.15, 1440 × 900, matching cast/seed and fresh contexts. Each of three workloads uses baseline/current/current/baseline against B/C and then D1. The existing-ledger toggles are programmatic; the work window covers its opening six seconds; the armed duck/camera window lasts nine seconds. Recording and timing were separate.

All groups show about 60.002–60.003 FPS, p95 16.7–16.8 ms, maximum 16.8 ms, zero intervals above 25 ms. Duck/camera task cost increased by 0.382 ms/interval over B/C and 0.184 over D1. B/C has no closeup; D1 and D each contain the camera visit. The [closeout table](../../work-notes/polish-d-closeout.md#same-machine-performance) records all six paired task/script costs. Script is included within task time.

Eight current physical opens plus eight returns took 12.1–14.9 ms from trusted click capture to the next animation callback, conventional median 14.05 ms. This is not compositor or physical-device latency. All opens/returns reached their expected heading/fixture, and saved observations were preserved.

FPS uses sampled intervals divided by first-to-last duration, percentiles use nearest rank, and pooled task/script costs are interval-weighted. CDP costs include action setup around the rAF window. Independent arithmetic starts from retained per-run costs; raw pre/post CDP counters were not retained. Two runs per version per scenario do not establish statistical significance, long-run stability, whole-machine utilization, energy or subjective fatigue.

## Full original archives

| Windows archive | Contents |
| --- | --- |
| `C:\Users\splat\agent-visualizer-visual-audits\polish-d2-20261129` | Input originals, failed/superseded attempts, final `qa-combined-01` and `qa-input-boundaries-01`, exact per-run harness bytes. |
| `C:\Users\splat\agent-visualizer-visual-audits\polish-d3-20261129\qa-regressions-01` | Unchanged D1 lifecycle/defect driver originals on D production. |
| `C:\Users\splat\agent-visualizer-visual-audits\polish-d2-d3-20261129` | Controlled/affordance originals, native films, timings and integration evidence. |

[Combined original manifest](archive-manifest.json) inventories input/regression and the visual/native/performance folders. The media author's [93-file / 40,592,447-byte manifest](visual/archive-manifest.json) is also retained. Integration scripts and native write requests/readbacks live in the separate `integration` archive directory and are intentionally not mixed into the immutable media manifest.

Final films are under `native\native-02`: `pixel-work.webm`, `nexus-duck-squeak.webm`, `atlas-wrist-check.webm`, `aureus-window.webm`. They are 1440 × 900 VP8 and contain 3,048 decoded frames. Original duration/hash/trace receipts are in [native.json](visual/native.json) and [verification](visual/native-verification.json). The first native attempt is retained. Calibration uses actual encoded presentation timestamps and registered geometry; supplementary strip labels are requested seek times.

## Reproduce without overwriting evidence

Use a fresh output directory for every invocation. From `visualizer/prototype` in PowerShell:

```powershell
$env:PLAYWRIGHT_MODULE="$env:APPDATA\Python\Python314\site-packages\playwright\driver\package"
npm test
node qa/polish-d2-browser.mjs C:\Users\splat\agent-visualizer-visual-audits\NEW-D2-OUTPUT
```

The [visual/performance report](../../work-notes/polish-d3-visual.md#reproduction) provides exact controlled, bind, native-video, decoder and performance commands for `900276b`. Reuse the preserved D1 drivers for combined regressions; retained harness hashes identify the precise original execution bytes. Do not rerun A/B/C qualification or compare historical Mac measurements directly with these Windows timings.

## Qualification boundaries

All four confirmed product findings are repaired and independently retested. Evidence-only camera-phase, mobile screenshot and native trace-order corrections preserve their original attempts. No status, source fact, role, command or discovery is created by opening a physical indicator.

Touch is trusted Chromium emulation; physical hardware and spoken screen-reader behavior were not auditioned. BFCache coverage dispatches lifecycle handlers, not actual cache traversal. Visual scrutiny covers actual sampled renders and decoded frames; there is no uninterrupted human playback or audio-listening claim. The artificial 83–85 CSS-pixel painted-stage model has up to 2.13 pixels of outer touch-padding overlap; centers stay accessible, and the issue was not reproduced at tested usable viewports. The Work selector remains available for cropped/constrained fixtures.

Actual ETHOS producer/destination qualification, owner visual/listening/fatigue acceptance and C21/main integration remain separate. The native parent stays active with unknown overall effort. A/B/C/D1 and the concurrent Builder are preserved.
