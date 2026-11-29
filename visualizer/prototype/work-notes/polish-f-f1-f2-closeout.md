# Package F - F1/F2 engineering closeout

Windows Splatter, November 29, 2026. Scope: owner-approved F1 inventory and F2 modular test studio.
Package F remains active; F3-F6 are planned for a new instance. No background colleague art has been changed yet.
Read the [specification](polish-f-specification.md), [inventory](polish-f-event-inventory.md),
[independent review](../evidence/polish-f/review/README.md) and [continuation handoff](polish-f-handoff.md).

## Delivered

The source-bound registry has 227 entries across nine modules: work, receiving, worker, office,
outdoors, environment, audio, camera and pose. There are 200 directly playable/configurable cases
and 27 honest reference entries for coupled phases, continuous effects and source-dependent behavior.
This is an inventory count, not a claim that there are 227 standalone animation clips.

test-studio.html provides module/search filters, one-click case buttons, phase and source details,
character/room/independent equipment choices, sound and motion settings, Replay, Pause/Resume,
Stop/Reset and 0.5x/1x/2x visual playback. Audio cues retain natural timing and report a triggered cue.
Repeat, scrubbing, solo/zoom inspection and batch capture remain F3 rather than simulated controls.

One same-origin child runs the canonical index.html with an explicit studio query. It reuses existing
scene/artwork/rig/motion/sound/camera modules; no second renderer or animation loop, and no independent
viewer fork. The parent polls the child status every 250 ms.
Before startup, studio mode disables source connection, sandbox control, DJ initialization, persistent
appearance settings and persistent discovery writes. The normal viewer continues its established startup.
Changing a case cleans the prior scene. Hidden pages stop rehearsal, and late asynchronous choices
cannot revive an old case. Stop/Reset clear held props, atmosphere, active voices and looping ambience.
Forced worker cuts borrow the canonical idle owner and return its pen through the existing ownership path.

## Qualification

- All 265 Node tests pass: the existing 252 plus 13 registry/performer checks.
- The final Windows Chromium 147.0.7727.15 UI run exercises all 200 direct case buttons and 27 reference entries.
- Twelve deferred assertions verify all seven camera subjects, four work interventions and the real held-pen adjustment.
- Canonical source/config/storage/IndexedDB/lock isolation is observed from before initial navigation.
  The ordinary viewer supplies a positive control for its unchanged source startup.
- Native-time pause/resume, measured 0.5x/1x/2x courier progress, hidden pen/wake/colleague cleanup,
  muted/reduced-motion paths, source/artifact error recovery and zero residual audio loops pass.
- Two reviewers inspect actual 1440x900 desktop and 390x844 mobile captures. No final browser errors.
- All 79 actually served files were hashed through the final review. The app.js SHA-256 is
  48374e451a22c6eb2fb64060ebcf33377a845fd092037d2199a9abc8bc496203.

The 200-case pass is control/dispatch coverage, not full contact-and-gait requalification of every
existing animation. F6 owns the expanded art matrix and matched Windows performance comparison.
The existing E release and its measured baseline remain available. No new audio listening claim.

## Independent repairs

1. The writing-camera case initially visited receiving and consumed the cooldown. Studio camera cases
   now admit only their requested canonical subject; the actual landed-pen shot was independently observed.
2. Hiding a page canceled module owners while the studio could keep reporting a run. Hide/pagehide now
   stops the synthetic run before normal cleanup; pen, wake and colleague cases were rechecked.
3. Canonical idle ambience restarted after Stop. Studio decorative admission is now bounded to an active
   selected case; actual WebAudio loop counts are zero after Stop and Reset, including after rain.
4. Direct audio no longer pretends that visual speed or pause changes a completed/native-time cue.
5. Startup errors fail visibly and immediately; context selection round-trips actual applied room/equipment;
   OS reduced-motion restrictions on camera visits are reported accurately.

The original failed evidence remains separate from qualified evidence. Helpers reviewed other authors'
actual source and rendered results. All three requested GPT-6.2 Astra Ultra helpers were available.
Root alone owns native and Git integration.

## Distribution and continuation

Six studio runtime paths are added to the canonical release allowlist. Tests, private metadata and evidence
are excluded. The release/export and native/Git receipts are recorded in evidence/polish-f/delivery.md.
No existing Hermes/Codex release directory, adapter or live desk is changed.

F4 will create three original supporting colleagues: distinct head/eye and body silhouettes, coherent
materials and light, readable wrist/hand/prop attachment, planted gait or wheels, and simpler hands than
the main Worker. Actual full-stage and crop review in bright and dark rooms precedes acceptance.
AV16 and owner visual/listening/fatigue gates remain separate. Deadline: November 30, 2026, noon CST.
