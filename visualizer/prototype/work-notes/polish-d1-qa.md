# P34 focused browser qualification on Splatter

All D1 runs used headless Chromium 147.0.7727.15 on Windows Splatter and the existing isolated contest worktree. The B/C comparison uses Git object e1e17ee0df071a55c2392aa8092db85de3897df5. The test server hashes every response it serves from the current worktree or the baseline Git object. The working HEAD during render qualification was 86ce15839b5a65197b5c40c91cbc29bc4671a652. The subsequent publication receipt identifies the commit containing those exact current production bytes.

The local artifact root is C:\Users\splat\agent-visualizer-visual-audits\polish-d1-20261129. Run folders and original failures were preserved individually.

## Rendered evidence

| Robot and room | Witnessed work | Character or environmental story |
| --- | --- | --- |
| Pixel, bright studio | Settled writing in normal and extended work | Duck squeak |
| Sonny, teal study | Settled writing | Keepsake held for inspection |
| Atlas, observatory | Settled writing | Wrist check |
| C-3PO, conservatory | Settled writing | Authored window event |

The repaired run in **controlled-02/browser.json** passed all nine sequences and retained 45 original stage images. Each sequence includes exact wide, moving in, held, moving out and exact wide again. Each image has its capture state, actual SVG viewBox and SHA-256. Contact sheets sequences-a.jpg and sequences-b.jpg contain all 45 images. The two holds sheets show the eight standard work and story compositions at a larger scale.

I inspected the captured wide and intermediate frames and the settled compositions. In each work shot the face or optic, both hands, writing instrument and assignment remain together. The Pixel duck is small in the held fingers. Sonny's narrow hand remains legible against the study. Both Atlas elbow arches stay in frame. C-3PO's room event keeps both upper count housings and the figure visible. The small moving event is subtle against conservatory foliage. These are fixed compositions with no follow pan.

**controlled-01** passed the initial mechanical assertions but independent image review found dual translucent eye rows on Pixel as its face changed from thinking to writing. **pixel-blend-01** compared 59 controlled frames each from D1 on, D1 off and the immutable B/C baseline, plus 30 original images. At 33,952 ms the front and writing weights matched at approximately 0.555 and 0.445 in all three. The initial camera held the enlarged view during this inherited blend. The revised camera enters only after the nib first lands, uses a 650 ms push, 550 ms hold and 650 ms return, and finishes before the next thinking transition. In the repaired normal and extended Pixel routes, all 49 visibly magnified samples per route showed one settled face. Every shot frame had rendered ink and the writing phase. Desk and window timing remains 850/2,200/1,050 ms, subject to an earlier release when its witness ends.

## Ownership, accessibility and lifecycle

**controlled-02** also passed 16 checks. A separately requested wrist was suppressed during the 55-second wide cooldown. A fresh wrist initiated after cooldown earned its own shot. A held desk prop stayed under a real mouse press and keyboard activation. Each activation occurred once. Preference-off survived reload. OS reduced motion, hidden, Pause, Stop, new work and saved-source import reset the active presentation. Manual Cinema remained independently keyboard-operable. On a maintained, explicitly labeled local fixture, an accepted review and a malformed replacement each restored exact wide at 63,456 ms before the next presentation tick. The demonstration reducer was unchanged.

**edges-01/edges.json** adds six cases. At 390 by 844 CSS pixels, Chromium reported a coarse pointer and emitted trusted touch down/up/click to the physical 44 by 44 px button. Its center differed from the transformed prop position by 0.010 px. The OS reduced-motion preference held even with the local checkbox cleared. Resizing, disposal, a synthetic blur and synthetic persisted pagehide/pageshow restored exact wide. The latter exercises the BFCache lifecycle handlers directly. No test in this run connected to live ETHOS.

## Independent defect regressions

The durable driver in **defects-01/reported-defects.json** passed four further checks. A trusted mouse pressed the exposed Sonny keepsake artwork outside the 44 px HTML button in Cinema, held its projection through focus transfer to the SVG, then activated it once. Matched control, Director and Continuity runs established the same pen-work opportunity. The two roles kept their respective overlaps wide. On active Pixel art loss, a real local 404 and native SVG error restored wide before any presentation tick. A later wrist played with the camera wide while artwork was missing. Ordinary Retry restored the next duck closeup and preserved work and discovery state. The deliberate artwork request is the single expected 404 in this suite.

## Native recordings and timings

**native-02/native.json** contains four silent, 1440 by 900 VP8 WebMs with independently hashed source traces. Pixel work logged 82 camera changes over its 37.00 s recording. Sonny duck logged 118 in 29.92 s, Atlas wrist 118 in 25.60 s, and C-3PO window 117 in 27.76 s. These 435 samples identify changing camera state and geometry under the browser's ordinary requestAnimationFrame clock. The retained native-01 folder contains two completed recordings made before the repair and an interrupted capture.

The first derived **native-02/native-contact.jpg** had incorrect phase labels. Its assumed clock alignment put several wide labels on visibly tight frames. Use **native-02/native-geometry-contact.jpg** and **native-02/decoded-geometry.json** for native phase evidence. The archived decode-scales.py fits 201 possible crops against stationary peripheral room pixels in each actual video and selects full-resolution frames using their encoded frame timestamps. It measures the wide view, the rising scale, the center of the hold, the falling scale and the restored wide view. All four holds reached their calibrated magnification, with Pixel at 1.50×, Sonny at 1.44×, Atlas at 1.55× and C-3PO at 1.23×. Two independent reviewers inspected the corrected 20-frame sheet and verified that ordering. Controlled image timestamps remain tied to the browser presentation clock.

**perf-01/perf.json** contains four sequential unrecorded native samples on the same PC. Each fresh page ran the same Pixel duck sequence after the 20-second opening interval. Run order was B/C, D1, D1, B/C. Each sample contained 541 intervals over approximately 9.016 seconds, 2,164 intervals total. Every run measured approximately 60.002 FPS, with p95 between 16.7 and 16.8 ms, maximum 16.8 ms and zero intervals above 25 ms. Mean Chromium task cost rose from 1.153 to 1.382 ms/frame, a 0.229 ms/frame increase. Mean script cost rose from 0.371 to 0.397 ms/frame, a 0.026 ms/frame increase. Each D1 run rendered 245 visibly cropped frame samples. These are short samples of one event on one computer. The broader D3 performance run remains separate.

Final verification matched all 67 distinct served current resources and all four QA harness hashes in the five successful run receipts to the final working files. All four WebM hashes also matched. The final geometry sheet SHA-256 is 4b1cd4940ef9d0326e11d91d9fc5524a1d1989d6b0e7f5c2e7bcf457befc51d7. The original mislabeled sheet is retained separately in the same folder.

## Reproduction

Run from visualizer/prototype in PowerShell. Set PLAYWRIGHT_MODULE in that shell to the already installed Python Playwright driver package and pass a fresh output directory to each command. Browser and native drivers use the established source-pinning test server.

~~~powershell
$env:PLAYWRIGHT_MODULE="$env:APPDATA\Python\Python314\site-packages\playwright\driver\package"
node qa/polish-d1-browser.mjs $controlledOutput
node qa/polish-d1-browser.mjs $lifecycleOutput --edges
node qa/polish-d1-edges.mjs $regressionOutput
node qa/polish-d1-native.mjs $recordingOutput --video
node qa/polish-d1-native.mjs $performanceOutput --perf
~~~

The final controlled-render SHA-256 values include app.js 61adc0c1e52e3e42230f06cc3c3dd14ad06b024b0d19a263e85c330b671d7e78, presentation-camera.mjs fdad4ed7e36b722dd6b3734ccd994bbb154c64a8a549f7d1e8b760b8cfc099f3 and presentation-shots.mjs 8f4963b3482c908d48e0721ad3e0c150d0e19467b98db4edf59c180d2a533005. The JSON receipts retain the remaining served files and harness hashes.
