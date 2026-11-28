# AV15 — actual browser audiovisual qualification

The final standalone candidate was exercised on Splatter with Windows Chrome **158.0.8127.37** and Node **26.13.0** on November 27, 2026 America/Chicago (November 28 UTC). Production source was unchanged during the final run. The repaired production commit is `bc664735e0617cd958cca44c563e0edf0537ecf7`; the separately versioned QA additions and per-file source hashes are recorded with the evidence commit and `source-manifest.json`.

## Measured result

| Check | Actual result |
| --- | --- |
| Four robots × two rooms × four outcomes × two motion preferences | 64/64 unique cases passed |
| Actual browser frames across matrix | 19,172 |
| Maximum projected hand/prop contact error | 1.6078e−13 scene pixels |
| Independent visual-frame/audio marker comparisons | 408; all within 80 ms; largest absolute difference 44.0 ms |
| Cue-family coverage and reduced-motion suppression | No coverage findings; no decorative sound played in reduced motion |
| Interruption, overlap, source and failure groups | 8/8 passed |
| Atlas writing during queued intake | 18 paired ink-growth frames; independent optic travel; zero grip error; maximum ink/nib error 0.005955 pixels |
| Actual audiovisual capture | 364 VP8 frames at 864 × 640; 48 kHz stereo Opus; 34.44 seconds decoded audio |
| Recorded audio level | Sample peak 0.44780; RMS 0.03529; independent FFmpeg −22.5 LUFS integrated and −7.0 dB true peak |
| Human listening, speaker latency and subjective fatigue | Not verified |

Matrix timing compares an independently sampled visible phase/contact with the production audio scheduling clock. The 408 comparisons cover six instrumented cue families: intake, printer, roll, nib, pen and outlet. Pairing uses the nearest same-family visible marker; the nib marker is a changed-ink frame. Other cue families have coverage and recorded-signal checks, rather than this frame-timing metric. The 80 ms result does not measure operating-system or physical loudspeaker latency. The tiny numerical contact residuals express consistency of the registered 2D rig, not accuracy of unseen 3D anatomy.

## Reviewable files

- [matrix.json](matrix.json) and `cases/*.json`: all 64 raw case receipts, observed phases, contact measurements, final facts, audio dispositions and independent marker timings. Code hashes are recorded separately in `source-manifest.json`.
- [cue-audit.json](cue-audit.json): separate reread of cue-family coverage, normal/reduced behavior, and all timing pairs.
- [edges.json](edges.json): all eight interruption/failure groups, including real browser hidden/visible events and the paired Atlas optic/ink measurements.
- [atlas-study-split.webm](atlas-study-split.webm): actual Chrome compositor frames recorded together with the production post-master stereo graph. SHA-256 `da2da4020112e740f81de5867fd7ccc93f0895f7a6d36dde7d10de994bced8ad`.
- [recording.json](recording.json): capture method, media hash, browser-decoded audio measurements, event/cue traces and 17 in-clip synchronization pairs. No compositor error or cue timing finding was reported.
- [atlas-study-split-decoded.jpg](atlas-study-split-decoded.jpg): nine frames independently decoded by FFmpeg from that exact WebM, rather than reconstructed from SVG.
- `atlas-study-*.jpg`, `atlas-nib-intake-gaze.jpg`, `atlas-long-work-overlap.jpg` and `aureus-bright-*.jpg`: actual Chrome screenshots of writing, handling, gaze overlap and seated/reclined support.
- [../av11-audio/manifest.json](../av11-audio/manifest.json) and [browser-audition.webm](../av11-audio/browser-audition.webm): source/author/recipe/transform hashes and a real 65-trial recording of all 14 cue families, four variants and all cast voices. No third-party sound was acquired.
- [../awareness-av12-av13/measurements.json](../awareness-av12-av13/measurements.json) and [gaze-comparison.png](../awareness-av12-av13/gaze-comparison.png): deterministic actual-rig renders of 20 cast/head-view pairs; every eye comparison changed visibly and both grip poses remained exact.

The screen recordings use a real browser compositor stream copied into a recording canvas, muxed with the actual Web Audio output. They are not a physical monitor/microphone recording and do not establish what a listener heard. The separate deterministic images and state sweeps are labeled as such.

## Initial findings retained

The earlier candidate is preserved under [../av15-initial/](../av15-initial/). Its 64 functional cases passed, but **74 of 408** timing comparisons exceeded 80 ms, with a worst absolute difference of 128.1 ms. Intake, printer and roll hooks ran before the first draw. The repaired hooks now execute with visible movement. A separate source-boundary review found that a queued demonstration sheet survived an unknown saved import; both logical and rendered queued paper are now cleared.

The first capture driver also stopped because the MIME string included a comma before the data URL payload; the first visibility test attempted to return a Window object through CDP. Both harness defects were repaired. The initial recording was therefore not falsely presented as an available WebM. Initial raw matrix/edge/still receipts and their source manifest remain intact beside the repaired results.

## Independent review and open gate

Three native GPT-6.2 Astra Ultra helpers authored disjoint pieces and rotated into independent review. Review of the audio engine caught incomplete graph recovery after a partial allocation failure. Render review caught invisible angled Nexus/Aureus eye patches. The final source passed 62 focused tests; non-authors inspected the stored decoded Atlas sequence, the same-frame intake/writing evidence and Aureus support. They also verified unchanged C9 art and role contracts. [Awareness review](../../work-notes/awareness-av12-av13.md), [cinematic review](../../work-notes/cinematic-av14.md), [sound receipt](../../work-notes/sound-av11.md).

An attempted audio input to the conversation runtime was explicitly unsupported. The helpers and coordinator could inspect signal, stereo placement and timing, but could not hear the selected sounds. **AV11 and AV15 remain active until actual listening checks sound quality, the moderate Director signal, quiet repeated Continuity and long-work fatigue.** Original synthesis eliminates third-party sample acquisition/licensing uncertainty; it does not replace listening. Owner visual acceptance remains separate from model review.

No actual ETHOS producer is connected. These runs are explicitly authored demonstrations and saved-source tests. AV16 remains the actual-source integration stage; AV17 remains integrated regression, repair and owner acceptance.

## Reproduce without overwriting the receipt

From `visualizer/prototype`, with Node 22+ and installed Chrome:

```sh
npm test
node qa/av15-browser.mjs --jobs 4 --out evidence/av15-new-run
node qa/av15-audit.mjs evidence/av15-new-run
```

The driver accepts `--chrome <executable>` or `CHROME_PATH`. `--only matrix`, `--only record` and `--only edges` select a bounded pass. It creates an isolated temporary browser profile and binds its static server to loopback. It does not operate a running Hermes or ETHOS process. Use a new evidence directory for another run so this record and the initial failed run remain reproducible and distinct.
