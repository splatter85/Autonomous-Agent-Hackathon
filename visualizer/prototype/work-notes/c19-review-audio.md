# C19 independent audio and automatic DJ review

Source 3109503b2f7d385e04c04e1cd95ecc6acc926701, verified on the clean Splatter main worktree. The isolated C19 worktree served the same source during these probes. Checked the C17/C18 handoffs, cue and music contracts, implementation, registered routes and asset provenance. This review uses synthetic signals and one authored maintained fixture.

## Findings

| Severity | Reproduction and evidence | Correction |
| --- | --- | --- |
| P2 | A DJ handoff planned 35 ms before the end of a legal four-second outgoing trim schedules a 40 ms fade at 4.055 s. The outgoing buffer has a fifth second of media. The fade reinstates its gain and replaces the original scheduled stop. Installed Chrome's offline graph measured a 0.2363 peak after the trim against exactly zero in the control. `automatic-dj-core.mjs:212–219`, `automatic-dj.mjs:239–245`. | If the look-ahead has reached the outgoing natural fade, leave the outgoing deck's end automation and stop intact. Schedule the next deck with a clean fade-in at or just after its planned end. Retain the existing bounded beat, phrase and normal fade paths. |
| P3 | Start a genuine Pixel idle hum with the Sound gesture and advance the presentation to its normal trigger. An accepted maintained fixture changed to working 5.0 ms after audio scheduling. The app removed idle eligibility and rendered a working frame while the decorative voice was still active. `app.js:455–468`, `sound.js:248–269`. | On loss of fresh idle at a maintained-source boundary, cancel the idle and office actions and fade out their decorative voices immediately. Keep essential effects and role signals independent. |
| P3 | Registered intake and outlet renders travel by path length. The effects use a single linear stereo ramp between endpoints, so their x equivalents differ by up to 80.12 and 106.99 scene pixels, respectively. This is a maximum normalized pan discrepancy of 0.104 and 0.139. The stereo direction and endpoints are correct. `scene-calibration.json`, `motion.js:48–50`, `app.js:364,388,583`, `sound.js:335–336`. | Schedule panner values at the route's cumulative length fractions using the registered cue duration and existing scene coordinates. Preserve the panner's coalescing and cancellation behavior. |

No P0 or P1 findings. [Installed Chrome results](../evidence/c19/audio/review-baseline.json) and [PCM and route measurements](../evidence/c19/audio/signal-and-pan.json). The [first attempt](../evidence/c19/audio/review-first-attempt.json) reproduced idle exit and used a short trim fixture whose sample window missed the handoff. The corrected reproduction uses a supported trim and preserves both receipts.

## Verified behavior and remaining gates

- All 23 focused sound, DJ and owner-setup Node regressions passed on native Node 26.13.0. Coverage includes deterministic distinct cue recipes, muting and cancellation, deduplication, category gain bounds, partial graph failure and retry, workload freshness, selection and fallback, ownership, permission, retirement and denied optional storage.
- All 25 Foley waveforms come from the original local synthesizer. Native 24 kHz PCM measured Continuity 9.30 dB quieter than Director across four matched variants. Contact cues use stable occurrence IDs and the panner uses scene x. Idle taps are tied to composed pen-tip contact. Wake and celebration paths emit at their initial event threshold and share the optional quiet budget. The fireworks have one audio accent for the three-burst scene.
- The DJ uses the supported volume control, separate owner setup, browser-local blobs with opaque IDs, a Web Lock, independent audio-clock scheduling and candidate-level backoff. The inspected runtime has no EUTONOS Music imports, private asset paths, provider integration or committed owner tracks. The manifest is empty. Git history records the independent DJ introduction at 606ebfa and the C18 extension at 60422e1.
- Visible Chrome 158.0.8127.37 ran in a dedicated automated profile with muted physical output. The fixture used a controlled presentation clock and a real audio clock. The post-trim peak comes from Chrome's offline graph. Actual tracks, musical preference, physical speaker latency, realism and listening fatigue require Rick's audition. Actual ETHOS source and full frozen-source C20 qualification remain separate.

Reproduce with `node --test sound.test.mjs automatic-dj.test.mjs c18-dj.test.mjs` and `python -X utf8 qa/c19-audio-review-chrome.py` from the prototype directory while the C19 loopback preview is running. [Focused browser probe](../qa/c19-audio-review-chrome.py).

## Non-author cross-checks

- Read the runtime changes to `app.js`, `observations.js` and `work-list.js`. A split review refreshes Director occurrence ownership, so the former earlier consultation timeout cannot end the newer indicator. Stop clears decorative life before freezing an active primary work pose and transfers the composed pen angle before clearing offsets. Visible and history-restored callbacks retry queued character selection. The synchronous loading flag serializes those callbacks. The maintained callback compares the prior fresh idle state with the newly accepted cut, then cancels only optional voices through the existing fade.
- Re-ran the repaired authored observation probe and 45 focused observations, work-list and maintained-feed tests. The changed queue order is rejected at its original watermark. A reported completed activity with no corresponding result appears qualified and displays no completion check. The feed tests also cover stop/restart and late-response rejection.
- Inspected the [Sonny chin support](../evidence/c19/visual/repair-calibration/nexus-chin.jpg), [Sonny crown close-up](../evidence/c19/visual/repair-calibration/nexus-crown-crop.jpg) and [Sonny sequence](../evidence/c19/visual/repair-calibration/nexus-life-phases.jpg). The fingers contact the jaw, the hat meets the crown, and the sampled carry, wear, retrieve and teardown stages remain legible. The [Atlas placement](../evidence/c19/visual/repair-calibration/atlas-hat.jpg) and [Atlas sequence](../evidence/c19/visual/repair-calibration/atlas-life-phases.jpg) show the hat seating on the shell with the blue optic unobscured. These are sampled calibration stills at the source and file hashes in their [capture receipt](../evidence/c19/visual/repair-calibration/receipt.json). They leave continuous transitions and owner visual acceptance to their respective checks.

## Repair verification

C19 candidate `553296fb34b8d8a57b7b8bff8295b37a9b578755` passed both focused browser probes with stable input hashes and zero page errors. Chrome 158.0.8127.37 was visible in an isolated automated profile with physical output muted.

- The DJ leaves the natural end fade and original trim stop intact when a late overlap is impractical. The successor starts independently. The original 0.2363 post-trim sample peak fell to exactly zero. The independent normal beat/EQ and bounded echo paths still passed.
- The accepted working fixture cleared the active idle voice in the same source callback, 5.1 ms after the synth scheduled it. That difference measures the deliberately timed source handoff. The existing cancellation envelope remains 12 ms.
- The primary intake scheduled all seven geometric waypoints, with exact agreement between the registered distance fractions and the native panner values/times. Both intake paths and the outlet use the same travel-route contract. The targeted Node regressions failed on the baseline and passed after repair. The complete focused audio/DJ/setup subset passed 25 of 25. [Targeted Chrome receipt](../evidence/c19/audio/review-repaired.json)
- A fresh configured playback fixture reported permission blocked, then a keyboard volume gesture recovered output at 46%. The waiting same-origin tab measured exactly zero RMS before takeover and 0.03244 afterward. The first owner's graph reached exactly zero RMS 81.27 ms after initiating the mid-fade volume-to-zero interaction. The beat/EQ overlap used rate 0.975610, with maximum measured beat residual 2.041 ms. The optional echo converged with the dry control by two beats beyond the overlap. Both disposal checks cleared ownership, the plan and owned context. [DJ lifecycle receipt](../evidence/c19/audio/dj-lifecycle.json)

The installed-browser checks used generated fixtures. Subjective realism, owner-selected music, sound fatigue and physical speaker timing remain open.

To rerun, open the C19 loopback preview and run these commands from the prototype directory.

```powershell
$env:C19_AUDIO_EXPECT_REPAIRED = '1'
$env:C19_AUDIO_RECEIPT = 'review-repaired.json'
python -B -X utf8 qa/c19-audio-review-chrome.py
python -B -X utf8 qa/c19-audio-dj-lifecycle.py
```
