# F3 studio inspection and capture

Open **Inspection and capture** below the synthetic workstation preview. Choose a view to inspect the worker, feeder, passer/copier area or birthday gathering. Solo shows that view’s subject layers against a neutral dark field. Production camera restores the current canonical camera composition. Stop and Reset also restore it.

Choose an animation and a named phase to run its original choreography from the beginning. A selected-animation batch continues forward through its three phases in one run. Supporting cast covers four scenes. Pen and feeder covers two. Batches use the selected room, worker, equipment and visual speed with sound off. Cancel, Stop, Reset or hiding the page ends a capture in progress. Completed frames stay in the tray until cleared. Ordinary work sequences also support a manually paused current-frame capture. Silent finite runs with registered phases support Repeat. Audio cues and continuous environment effects have no automatic repeat.

| Animation | Capture offsets in milliseconds |
| --- | --- |
| Walking or rolling colleague | 1500 approach, 3400 greeting, 4450 Worker reply |
| Copier coffee | 4800 contact, 7700 first sip, 12700 second sip |
| Birthday | 7600 cake arrival, 10800 raising banner, 15800 gathering |
| Bolt ordinary delivery | 3000 carry, 4920 feeder contact, 5500 roller release |
| Idle pen | 1400 reach/grip, 3200 tap, 6100 lower |

The child uses the existing rendering loop. Timed capture caps the final forward time increment and freezes after the owning renderer draws the target. The studio saves a 1536 × 865 PNG of the actual canonical SVG, with its image assets, masks, layer order and selected inspection composition. Each frame’s JSON records the case, presentation clock, observed phase, room, character, equipment, crop and property ownership. Current-frame captures carry their observed phase and elapsed time. The contact sheet, frame details and individual PNG files are available as downloads.

## Windows verification

The [author browser receipt](../evidence/polish-f/inspection/receipt.json) records Chromium 147.0.7727.15, source hashes and four native-size live/captured pixel comparisons. Across the bright Bolt contact, Bolt solo, study coffee sip and coffee solo views, mean maximum RGB-channel error ranged from 0.008 to 0.281 on a 0–255 scale. The greatest share of pixels differing by more than 24 in any channel was 0.016%. The browser retained the same Bolt generation from courier contact into roller ownership. The idle pen batch retained its generation across all three phases. Mobile batch, cancel, sheet/JSON download and horizontal fit checks passed. The author inspected the [desktop capture controls](../evidence/polish-f/inspection/desktop-capture.jpg) and [narrow capture controls](../evidence/polish-f/inspection/narrow-capture.jpg).

The [independent render recheck](../evidence/polish-f/colleagues/f3-inspector/recheck/review.json) compared all 18 bookmarks against native frames. The [independent transport checks](../evidence/polish-f/music/f3-independent/README.md) cover stopped/loading rejection, the settled pose path, real-time paper/pen ownership, cancellation and repeated playback. Review led to three repairs. The live solo view and exported PNG now share the same neutral backdrop. The studio rejects still captures of cleared, loading and audio-only scenes. Manually paused work now reads the current canonical motion phase for both status and exported metadata, including when a work tween rendered later in the same native frame. The final phase-readback change has runtime SHA-256 `b31a56ca73bfe0088d224dec3541b500258c2b33942797c6d0769f116f8439f1`. The author pixel receipt pins the earlier raster qualification separately.

Run `node --test test-studio-inspector.test.mjs` from `visualizer/prototype` for the three clock and recipe tests. Run `node qa/polish-f-inspection-check.mjs NEW_EMPTY_DIRECTORY` there with the established Windows Playwright driver in `PLAYWRIGHT_MODULE` for the native browser comparison. The report pins the F3 source and pre-F4 art. AV16 producer semantics and owner visual/listening/fatigue acceptance retain their separate gates.
