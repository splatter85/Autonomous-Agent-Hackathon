# Package D visual and performance review on Windows Splatter

## Independent critique before implementation

I inspected the registered workstation artwork, the source under `visualizer/prototype/scene.js`, and the D1 four-robot native geometry sheet at pickup `8c11f762b26dd43974dfa32fdf498b1fee739c7d`. The brass Completed counter and right dispatch mouth occupy different physical locations and describe different work facts. The left intake station, its pending label and the upstairs Received counter can communicate different quantities. A target on one must identify which records it opens. The right review tray already has its matching plaque. The two large upper inner boards go dark independently as Director and Continuity stop being active. Their idle state needs a low-key, identifiable physical surface with illumination still reserved for the source-backed activity.

The D1 work closeups crop the top rail in multiple rooms. Off-camera targets should disappear with their painted counterparts; a target clamped to the camera edge could cover a hand or window. Partially clipped targets and 44-pixel expanded mobile targets need geometric inspection, especially neighboring upper-rail buttons. A neutral engraved cue, hover/focus feedback, and the existing Work panel can make an otherwise quiet scene discoverable. Mouse-down through release should preserve the selected location during an interpolated crop. The panel should name the source and support return to the actual object, including Cinema and keyboard use.

## Qualification design

The D1 controller already has a controlled five-phase sequence and real-time recordings. D3 reuses its exact controlled fixtures on new production bytes and retains 45 original stage renders across nine sequences. A new native recorder adds a half-second settled tail and binds movie hashes, presentation traces and served resources to the chosen production commit. Each of the four native films supplies new decoded geometry phases and an additional eight-frame motion sheet. These silent Chromium captures exercise presentation on Splatter; no owner listening, physical touch-device timing or ETHOS feed measurement is inferred.

The native performance driver serves immutable B/C and D1 separately from Git. Each is paired with the same D revision, in baseline/current/current/baseline order per scenario. It measures a saved ledger with eight ordinary row toggles, running work, and a duck story after the wide opening interval. Each participant gets a fresh context with identical 1440 by 900 viewport, seed, settings and an ordinary animation clock. The capture and performance runs are separate. Eight current-only physical Completed visits with a return to the same target measure next-animation-callback input latency separately from cross-version timings. Native frame intervals and Chromium task/script cost are recorded; the sample does not estimate whole-machine utilization or long-run energy.

Input/source QA covers populated Completed, Dispatch, stale roles, touch, viewport and Cinema. My desktop visual sample adds resting, hover and keyboard-return focus for one target in each robot/room. Production integration, Git and campaign closeout belong to the lead.

## Runtime results

**Frozen runtime** `900276b04b60e148d2acfbd8a57165160c999730`. The controlled and affordance captures were taken on the working tree and then explicitly rebound to that Git commit. Both readbacks verified all 68 served paths and their exact working-file response hashes. [Controlled binding](../evidence/polish-d3/visual/controlled-bound-source.json) and [affordance binding](../evidence/polish-d3/visual/affordances-bound-source.json).

- Nine controlled sequences passed. I inspected all 45 rendered stages in [sheet A](../evidence/polish-d3/visual/controlled-a.jpg) and [sheet B](../evidence/polish-d3/visual/controlled-b.jpg). The Pixel nib, hands and single settled face remain together in ordinary and extended work. Sonny retains crown and wrist clearance in the study. Atlas keeps its low optic, both arm arches and held action visible. C-3PO retains supported elbows and the small window event against the conservatory. Fixed plaques crop with the camera.
- Sixteen resting, pre-hover, hover and keyboard-return stage captures cover one real destination in each robot/room. The engraving identifies inactive role boards without using the brighter active lighting. The outlet's Dispatch plaque sits on its base, distinct from Completed and clear of the mouth. After the opaque-hover repair, all four physically hovered surfaces retained 94.15–94.94% of their interior luminance variation. The mean absolute RGB change was 6.87–9.79 on the 0–255 scale. Keyboard return visibly outlined the original housing or tray. [Actual matched surfaces](../evidence/polish-d3/visual/affordance-contact.jpg) and [pixel measurements](../evidence/polish-d3/visual/hover-pixels.json).
- First native attempt retained under `native/native-01`. Pixel and Sonny completed; Atlas admitted its wrist before the first newly-installed trace callback sampled wide. The driver now requires an actual first wide sample before triggering each action. The frozen production source stayed unchanged.

The second native run and calibration passed on all four robots. Pixel wrote with one settled face at 34.80 s, Sonny held the small yellow duck at 26.80 s, Atlas brought the wrist toward its optic at 22.80 s, and C-3PO kept the conservatory in view at 24.48 s. All four push and return sequences were visible in the encoded video. I inspected the calibrated 20-frame sheet and four additional eight-frame motion strips. The small window event stays subtle against foliage at sheet scale. Both independent non-authors also inspected the native-derived samples. The 435 camera/geometry changes matched the root SVG viewBox. The four 1440 by 900 VP8 recordings contain 3,048 decoded frames and last 37.24, 30.44, 26.08 and 28.16 s. Holds measured 1.50×, 1.44×, 1.55× and 1.23×. [Calibrated native frames](../evidence/polish-d3/visual/native-geometry-contact.jpg), [decoded geometry](../evidence/polish-d3/visual/decoded-geometry.json), and [media verification](../evidence/polish-d3/visual/native-verification.json).

### Paired native performance

Splatter, Chromium 147.0.7727.15, 1440 by 900 CSS pixels, device scale 1. Each scenario had four fresh-context runs in ABBA order against B/C `e1e17ee0df071a55c2392aa8092db85de3897df5`, then another four against D1 `e949f395d94d4e6e2480f21168985d2266be42d3`. The ledger and work windows were six seconds, the duck window nine. All 24 unrecorded samples finished. The 10,104 native frame intervals stayed around 60.002–60.003 FPS with p95 of 16.7–16.8 ms, maximum 16.8 ms and zero intervals over 25 ms.

| Baseline and workload | Baseline task → D (ms/interval) | Baseline script → D (ms/interval) | Cropped samples, baseline → D |
| --- | --- | --- | --- |
| B/C, saved ledger | 0.695 → 0.693 | 0.182 → 0.196 | 0 → 0 |
| B/C, opening work | 1.477 → 1.614 | 0.480 → 0.527 | 0 → 0 |
| B/C, duck | 1.246 → 1.628 | 0.411 → 0.457 | 0 → 490 |
| D1, saved ledger | 0.703 → 0.720 | 0.203 → 0.212 | 0 → 0 |
| D1, opening work | 1.578 → 1.577 | 0.533 → 0.533 | 0 → 0 |
| D1, duck | 1.515 → 1.699 | 0.439 → 0.460 | 490 → 490 |

The largest measured cost increase over B/C was 0.382 ms of Chromium task time per interval in the camera/duck workload. D1 and D both rendered the camera visit; D's measured increase there was 0.184 ms task and 0.021 ms script. No pacing regression was detected in these windows. The timing includes the measured action setup in the Chromium task/script numerators. It describes these short headless-browser workloads. Whole-machine CPU, GPU timing, energy and long-run performance require other measurements.

Eight trusted Completed clicks and eight returns on the current build took 12.1–14.9 ms from the capture listener to the next rAF callback. All eight opens focused the Work heading, and all eight returns focused the physical Completed plate. Recorded saved observations matched before and after. This is a current-only callback-latency measurement. [Raw gaps and CDP receipts](../evidence/polish-d3/performance/performance.json), [paired summary](../evidence/polish-d3/performance/summary.json).

### Reproduction

Use PowerShell from `visualizer/prototype` on Splatter. Select fresh output directories under `C:\Users\splat\agent-visualizer-visual-audits\polish-d2-d3-20261129` to preserve previous captures. Every final recording and comparison requires the production source commit. The original controlled/affordance captures used the `working` argument; their later source binding verified all bytes against that commit. `--bind` also supplies the controlled reference used by the decoder.

```powershell
$env:PLAYWRIGHT_MODULE="$env:APPDATA\Python\Python314\site-packages\playwright\driver\package"
$pin='900276b04b60e148d2acfbd8a57165160c999730'
node qa/polish-d3-visual.mjs --controlled $controlled $pin
node qa/polish-d3-visual.mjs --bind $controlled $pin
node qa/polish-d3-visual.mjs --affordances $affordances $pin
node qa/polish-d3-visual.mjs --bind $affordances $pin
node qa/polish-d3-native.mjs --video $native $pin
$decoder='C:\Users\splat\agent-visualizer-visual-audits\polish-d1-20261129\native-02\decode-scales.py'
node qa/polish-d3-visual.mjs --decode $native $pin $controlled $decoder
node qa/polish-d3-native.mjs --perf $performance $pin
```

The retained archive includes initial attempts. The [full visual/native/performance manifest](../evidence/polish-d3/visual/archive-manifest.json) covers all 93 files and 40,592,447 bytes under the three owned archive folders. Input QA and integration evidence have their own records.
