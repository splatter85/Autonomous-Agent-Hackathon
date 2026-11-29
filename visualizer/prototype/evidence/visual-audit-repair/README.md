# Full-cast visual repair and Package B qualification evidence

**Scoped engineering PASS.** Final production: `84c62e1db61b2fe5ac478c86b396002331c5f73c`. Final executed QA: `8d626e5b4b24ef30c3f0ecf34d8cc70a1771f929` (one QA-only successor; runtime identical). Published comparison baseline: Package A `131a18320923a142a9b9e89d87d1c3b8784120ee`.

Published qualified result: `e2d21e97167e876658683902d081546bc05e6bf4`; [exact remote readback](publication.json).

[Complete closeout, exact source history and limits](../../work-notes/polish-b-closeout.md) · [Reconciled defect register](../../work-notes/visual-audit-review-20261128.md) · [Archive manifest](archive-manifest.json)

The three native GPT-6.2 Sol XHigh reviewers saved their findings and non-author verification in the [paper report](../../work-notes/visual-audit-review-paper-20261128.md), [capsule report](../../work-notes/visual-audit-review-capsule-20261128.md) and [personality report](../../work-notes/visual-audit-review-personality-20261128.md). Their reviewed-image counts overlap. They inspected actual pixels and separately used geometry/state receipts; this was independent, not blinded, review.

## Accepted results

| Evidence | Source and result |
| --- | --- |
| [Final unit log](logs/unit-final.txt) | 185/185 at production 84c62e1; no failures/skips. |
| [Full-cast audit](receipts/full-cast/audit.json) | 72 cases, 1,580 originals, 192.719 s, 344 scene/detail sheets, 29 comparisons at 302248f; all 12 work census/replays agree. Atlas tray routes superseded below. |
| [Final Atlas routes](receipts/atlas-work-final/audit.json) | Two 32 ms cases, 236 original images, 25.195 s at 84c62e1; strict depth agreement and correct direct/split facts. |
| [Desk regression](receipts/a-desk/receipt.json) | 26 checks,61 images; all four casts, complete hidden-prop lifecycles, accessible action, interruptions and journal. |
| [Corrected work regression](receipts/a-work-corrected/receipt.json) | Five routes, eight authored source gates, 19 images; both independent material and ownership contact errors below 0.000135 scene px, unchanged limit 0.05. |
| [Colleague sequences](receipts/b-colleague/receipt.json) | Four cast/room sequences, 28 stage images, work facts unchanged. |
| [Vehicle sequences](receipts/b-vehicles/receipt.json) | Eight cast/room sequences, 56 stage images; one rear object, cleanup and work priority. |
| [Disposal regression](receipts/vehicle-disposal/receipt.json) | Cart and cleaner, public-app/direct-renderer, active/retiring/repeated disposal, no stranded nodes. |
| [Controlled ceiling effect](receipts/ceiling/verification.json) | Eight effect/approval sequences, ten lifecycle cases, 113 images; actual-ray contact, one cue, delayed-frame behavior and cleanup. |
| [Native B audio](receipts/b-native/native-audio.json) | Eight expected cues scheduled (`played` trace disposition); three videos; scheduling gaps 2.2–17.0 ms. |
| [Native ceiling](receipts/ceiling-native-corrected/native-ceiling.json) | Allfour robot/room/material combinations, four videos/JPEGs; impact-vs-scheduled-plaster offset −5.5 to −1.6 ms. |
| [Performance raw](receipts/performance/performance.json) / [summary](receipts/performance/summary.json) | 40 samples; 4,560 native intervals/version; final median 16.7 ms, p95 18.2–18.6 ms, zero intervals >25 ms. |

The run chain is [initial qualification](receipts/qualification-run.json), [affected-work repair and continuation](receipts/qualification-resume.json), and [corrected native check plus isolated performance](receipts/qualification-final.json). The first two receipts intentionally end incomplete: the later runs resolve their named failures. All other passed steps are retained. No single incomplete receipt is relabeled as a successful complete run.

## Retained failures and source boundaries

The first freeze 302248f exposed a sustained Atlas review-seat arm silhouette defect. Its direct-review 0142–0144 and split 0284–0285 images are preserved; final 84c62e1 keeps the arm connected beside the shell in both routes. The original full-cast gallery is not overwritten.

The [initial work receipt](receipts/a-work/receipt.json) failed because the older QA transformed an already bend-compensated ownership point through the paper face a second time. QA 229cbf8 independently projects the unbent material registration and the separate root-space ownership point, retaining both <0.05 limits. The repaired run passes.

The [initial native ceiling receipt](receipts/ceiling-native/native-ceiling.json) completed Pixel only. Its scripted setup dispatched a rotation change after initiating Nexus selection, canceling the pending appearance request as a setup side effect. QA 8d626e5 moves setup before cast selection; the full readiness, material, audio, facts and cleanup assertions remain. The [original log](logs/ceiling-native.txt) and corrected four-cast run are both retained.

The full-cast/desk/controlled-ceiling evidence at 302248f remains applicable outside the narrowly changed Atlas review-route code. Final Atlas captures and all five work routes cover the production follow-up. Exact served-byte hashes are in each receipt. The initial integrity manifest verifies 220 source hashes and 1,766 original image hashes; final independent reports verify the subsequent pinned runs. Files without capture-time hashes receive archive hashes without claiming that a capture-time hash was recorded.

## Selected rendered evidence

Images are actual Chromium captures. Comparison sheets contain labeled crops or resized originals; their parents and transformations are recorded in the archive manifest.

### Atlas tray linkage

![Atlas tray before and after](images/atlas-tray-before-after.jpg)

The left column preserves the frozen shell-occlusion defect. The right column shows the final direct and split release poses. Complete final per-frame data is under `receipts/atlas-work-final/`; selected held, released and rest originals are under `images/atlas/`.

### Ceiling fallout in four rooms

![Four robots with ceiling fallout](images/ceiling-four-casts.jpg)

`images/ceiling/` includes shot, hit, falling chips and restored rest for each robot. The effect uses five chips and four dust puffs, existing clocks/Director/cancellation, one composed original sound, and no lasting clutter.

[Atlas tabletop before/after](images/atlas-tabletop-detail.png) · [C-3PO approval details](images/c3po-approval-detail.png)

## Native motion clips

| Sequence | Video |
| --- | --- |
| Passing colleague | [passer-native.webm](video/passer-native.webm) |
| Cleaner | [cleaner-native.webm](video/cleaner-native.webm) |
| Delivery cart | [delivery-cart-native.webm](video/delivery-cart-native.webm) |
| Pixel ceiling effect | [pixel-desk-pop-native.webm](video/pixel-desk-pop-native.webm) |
| Sonny ceiling effect | [nexus-desk-pop-native.webm](video/nexus-desk-pop-native.webm) |
| Atlas ceiling effect | [atlas-desk-pop-native.webm](video/atlas-desk-pop-native.webm) |
| C-3PO ceiling effect | [aureus-desk-pop-native.webm](video/aureus-desk-pop-native.webm) |

Host audio was muted. The videos establish native motion; the Web Audio receipts establish scheduled playback. Encoded video audio, speaker/device latency and human listening are not claimed.

## Reusing the capture program

From `visualizer/prototype`, with an installed Playwright package resolvable by Node (or supplied through `PLAYWRIGHT_MODULE`):

```sh
node qa/visual-audit.mjs /absolute/evidence-path --quick --strict-depth
python3 qa/visual-audit-sheets.py /absolute/evidence-path
python3 qa/visual-audit-review.py /absolute/evidence-path
```

A bounded follow-up can use `--cast=atlas --action=work-split,work-review --step=32 --strict-depth`. The script rejects unknown actions, checks expected case counts, captures actual phase/ownership/depth changes, saves source/image hashes, and marks incomplete runs. The generated gallery helps reviewers inspect scenes and close-ups; it does not decide visual correctness.

Complete large raw galleries remain on the Mac at `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-qualified-repairs/` and the preserved original `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-full-cast/`. This repo archive includes complete JSON receipts/logs, selected pictures and seven native clips. Earlier campaign assets and evidence are unchanged.

## Limits

Fixed framing hides floor/brush/wheel contact and the offscreen dock. Existing Atlas carrier retrieval can briefly overlap the lower optic; its continuity/ownership remain verified but the projected silhouette is a documented polish limit. The proposed opposite-arm redesign is still unimplemented. Actual ETHOS-source qualification, human visual/music/listening acceptance and final main integration remain separate. The benchmark is two sound-off runs per condition on one Mac; it is not CPU percentage or a long-run leak guarantee.
