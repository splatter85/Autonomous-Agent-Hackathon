# Reusable animation capture and visual review

Package H extends the existing [visual-audit.mjs](../visual-audit.mjs) entry point and [visual-audit-sheets.py](../visual-audit-sheets.py). The original command path remains available. New audit options select the source-derived Studio inventory and ordinary-viewer companions; they do not replace production choreography.

## Run on Windows Splatter

Run from `visualizer/prototype`. Select the already installed Playwright module with `PLAYWRIGHT_MODULE`; no runtime dependency is added to the viewer. Python with Pillow builds contact sheets. Native recording extraction additionally needs the existing FFmpeg on PATH, or `FFMPEG_PATH`.

```powershell
$env:PLAYWRIGHT_MODULE='C:\Users\splat\OneDrive\Desktop\Apps\Home Hub\node_modules\.pnpm\playwright-core@1.64.0\node_modules\playwright-core'
node qa/visual-audit.mjs C:\audit\inventory --full --inventory-only
node qa/visual-audit.mjs C:\audit\one --event=office.popper --cast=pixel --room=bright --motion
node qa/visual-audit.mjs C:\audit\atlas --cast=atlas --category=worker,pose,work
node qa/visual-audit.mjs C:\audit\office --category=office,receiving
node qa/visual-audit.mjs C:\audit\shots --event=office.desk-pop --cast=pixel,atlas --takes=0,1,2 --motion
node qa/visual-audit.mjs C:\audit\waiting --event=combined.source-waiting
node qa/visual-audit.mjs C:\audit\combined --category=combined
node qa/visual-audit.mjs C:\audit\complete --full --motion
```

Each output directory must be new or empty. The broad capture can take many minutes and create thousands of full-resolution images. Use a persistent audit archive outside the repository for the originals; commit compact review selections and digest indexes. Failures retain their captures and receipts for diagnosis.

| Option | Meaning |
| --- | --- |
| --event=ID,... | Direct Studio event or public combined companion ID. Coupled reference IDs resolve to their documented direct/ordinary route. |
| --category=NAME,... | Work, receiving, worker, office, outdoors, environment, audio, camera, pose or combined. Audio-only rows are inventory/regression scope rather than visual performances. |
| --modules=NAME,... | Alias for category. |
| --cast=pixel,nexus,atlas,aureus | Internal rig IDs. Nexus is Sonny; Aureus is C-3PO. |
| --room=bright,study,observatory,conservatory | Explicit room selection. An authored outdoor/room case with an incompatible override is skipped with the reason; it is never mislabeled. |
| --takes=0,1,2 | Occurrence variants. Integers 0 through 9. Each take runs its prior occurrences in the same page before capture so the real runtime chooses its variation. |
| --motion | Actual native requestAnimationFrame WebM, then decoded review frames and sheets. A representative native film uses canonical take 0 and seed .17, separately labeled from requested controlled variations. |
| --full | A representative four-cast plan for core work, idle and entertainment, plus every direct visual family and ordinary combined/music companions. This is not an exhaustive Cartesian product. |
| --inventory-only | Source-backed inventory and plan, with no browser rendering or visual approval. |

Use `--headed` to launch a visible browser. `--motion-only` records and decodes native video without the separate exact-step screenshot pass. For dance, `--seed=0.17 --takes=0,2` passes the explicit score keys `audit:0.17:0` and `audit:0.17:2` to the same public Studio action in either mode. The take indexes a deterministic score here. Unseeded native capture retains the historical first occurrence. The film receipt identifies mode, applied score options, take and seed. Production playback uses its own score selection.

Without the new audit flags, the existing legacy visual-audit arguments continue through their original implementation.

## Files and responsibilities

| Module | Responsibility |
| --- | --- |
| [catalog.mjs](catalog.mjs) | Extends the production Studio registry; defines authored eligibility, coverage routes, phase windows, deterministic takes and targeted closeups. |
| [capture.mjs](capture.mjs) | Opens the existing Studio runtime; follows one continuous rendered occurrence; captures observed phase/ownership boundaries, recipe landmarks, recovery and public Stop; records native films. |
| [run.mjs](run.mjs) | Selection, provenance, orchestration, ordinary/music companions, errors and complete-run receipt. Completion is written only after formatting succeeds. |
| [motion-sheets.py](motion-sheets.py) | Decodes real WebM pixels with FFmpeg and labels video elapsed time. |
| [summarize.py](summarize.py) | Verifies direct served payloads against a selected Git runtime and pins all archived evidence with a SHA-256 manifest. It retains execution and visual-review status separately. |
| [visual-audit-sheets.py](../visual-audit-sheets.py) | Labeled full-scene sheets, full-resolution contact crops and detail sheets for both old and H receipts. |
| [polish-a-review-browser.mjs](../polish-a-review-browser.mjs) | Existing private loopback/browser fixture. Optional exact stepping and random sequences preserve legacy defaults. |
| [polish-h-session-review.mjs](../polish-h-session-review.mjs) | Ordinary work/idle/source/camera/prop/vehicle/pressure combinations; extended seeded sessions and a separate native film. |
| [polish-h-entertainment-workload.mjs](../polish-h-entertainment-workload.mjs) | Real audio-deck energy transitions and native cast bass response. |
| [polish-g-wardrobe-review.mjs](../polish-g-wardrobe-review.mjs) | Existing physical Country dressing and busy-hand crossover check. |

The source catalog currently has 234 entries: 153 direct visual controls, 54 direct synthesized audio cues and 27 coupled/source-owned references. The ten additional public `combined.*` selectors identify ordinary-viewer workflows, not ten new production animations. [The human inventory](../../work-notes/polish-h-animation-inventory.md) describes the compound stages, variants and limitations.

## What the captures establish

Controlled captures advance the actual production composition forward. They record target and observed occurrence time, the current phase, held owners, grips transformed through the rendered SVG camera, wardrobe, source facts and cleanup. Exact stepping is opt-in, so earlier QA that relies on rounded ticks is unchanged.

The frame set includes anticipation, movement and relevant contact/peak/recovery landmarks, plus observed ownership transitions. A generic label such as “Contact / central action” is a sampling landmark; a human must verify whether it depicts the contact under discussion. A finite 320-frame safety budget fails visibly rather than silently discarding later phases.

Each case retains:

- Full-resolution original PNGs and their SHA-256 values.
- Full-resolution `details/` crops and labeled scene/detail contact sheets.
- `receipt.json` with actual rendered room, cast, occurrence take, seed, trace, source mode and post-Stop owner/node checks.
- `reviewStatus: UNREVIEWED` until a separately attributed human/agent inspection establishes acceptance.

The top-level `audit.json` records selected and skipped cases, errors, exact harness hashes, served payload hashes, Git history identity and working-tree status. A Git HEAD alone does not identify uncommitted rendered bytes. `completed: true` establishes that selected execution and artifact formatting completed; it is not visual signoff. An intentional formatter-failure probe in H verifies that missing formatting tools leave this value false.

Native films use wall time and browser-recorded WebM, with settled/truncated flags and a 46-second upper bound. The decoder samples four frames per second by default and retains full PNGs. Video labels include page preparation time; they are not substituted for exact choreography timestamps. Use a denser extraction rate, up to 12 fps, or a dedicated high-cadence probe for fast contacts such as flash/recoil or short face transitions.

## Ordinary and source-owned behavior

Public selectors are `combined.source-interruption`, `combined.source-waiting`, `combined.rotation`, `combined.prop-interaction`, `combined.work-interruption`, `combined.vehicle-retire`, `combined.workload-pace`, `combined.atmosphere-off`, `combined.camera-interruption` and `combined.music`. Related ordinary checks are executed together and report their exact cases. Source-only selections use the smaller authored-fixture companion.

Source fixtures retain their own provenance. They prove receipt coalescing, quiet waiting, loss/reconnect recovery and work transitions under an authored input. They do not qualify the guarded producer-only waiting glance, a live adapter, AV16 freshness, or contest-desk semantics.

Music checks use actual running browser audio decks and authored workload publications. They cover Calm/Ramp/High transitions, mute/hidden ownership, cast response and Country dressing. The generated fixtures do not establish beat-aligned EQ/echo quality or physical listening acceptance. Room and weather audio beds remain explicitly inventoried with their separate existing sound checks.

## Scope and reproducibility

Authored room/cast exclusions remain visible: C-3PO has no expression-swap or chin-rest performance, and Atlas has no independent tilting head. Automatic day/weather controls initially capture their opening; complete-cycle timing is covered by the extended ordinary sessions and dedicated weather-seam review.

The default full plan exercises one occurrence per selected direct case. Add takes for occurrence-dependent variants; H separately inspected all three desk-pop variants and all three paper-inspection styles. Static machine/pipe choices do not claim every active equipment combination. Previous qualified E equipment evidence remains source-qualified and separate.

Deterministic controlled playback, realistic seeded natural selection, and native wall-clock observation answer different questions. The H report identifies which was used. Keep performance measurement separate from accelerated screenshot capture, and require an independent non-author to inspect the actual images and films for significant repairs.
