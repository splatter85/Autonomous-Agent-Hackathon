# C16 recovery and decisions

C16 recovered the original C13 visualizer on top of the C15 planning and delivery history. The recovery merge `d04cb3dd3b67d2aa58ed3383a3601ffa04070852` preserves C15 `32346030bf893853f12664da96d03e129ca949c9` and C13 `50cc3a8f281e06c958e81cd330944593d553f878`. It retained the C15 shared board and campaign and matched all 26 affected C13 prototype blobs. The earlier failed qualification attempt has its own preserved evidence. [Assignment and recovery](c16-assignment.md) · [Checkpoint ledger](../../CHECKPOINTS.md)

## Maintained observation qualification

The reader ships disabled. Its fixed loopback GET pins the publisher, provenance and scope. It retains original evidence sequences and publication timestamps and fails closed for expiry, scope mismatch, rollback, conflicting facts and excess size. It keeps old facts last known after a failure and can recover quietly from a covering checkpoint. [Runtime interface](../RUNTIME_INTERFACE.md) · [Authored fixture](../fixtures/maintained-observation-fixture.json)

Windows Node passed 114 prototype tests, including seven maintained-reader transport tests. They cover disabled setup and fixed GET, retained contradictions and recovery, heartbeat/expiry, mismatch, request cancellation, stream bounds, and rollback. [Focused tests](../observation-feed.test.mjs)

The November 28 06:30:58 UTC Builder readback recorded Prompt 1 active with a Director recommendation awaiting an owner decision. The prior readback recorded a running monitor and 37 desk tests. No authorized sanitized cut or publisher appeared in the inspected sources. AV16 remains blocked for the normal Worker receiving trace, verified independent destination and permission to attach the maintained source. [Builder progress and exact handoff](c16-builder-handoff.md)

## Source-pinned engineering results

The C16 candidate at `b0caa9f07d642a0e497d8e2977127eaf84909b97` includes an independent automatic DJ and bounded workshop behaviors. The final visible AV18 rendered probe passed 24 workshop checks across the four rigs, two rooms, contact, pending work, Stop, reduced motion and background birthday behavior, with no browser errors. The AV19 Chrome 158 engineering probe used generated signals for autoplay handoff, beat/EQ and fallback, duck-to-zero, a 2.04 ms timing residual against a strict 20 ms gate and zero JavaScript errors. The checked-in music setup leaves track groups empty until the owner selects music.

The independent maintained fixture browser probe matched five candidate source blobs and observed three credentialless GETs, five pending submissions, a static observed work pose, stale neutral settling, quiet recovery and disposal stopping polling. This covers the fixture source and browser lifecycle. The actual receiving destination and producer still require AV16 evidence.

The Git preservation audit found 113 original media blobs and 20 setup files unchanged, recovered C13 in candidate ancestry and eight unrelated native board items unchanged. [Preservation audit](c16-recovery-git-audit.json)

Automated browser qualification uses installed Chrome in a visible isolated window with physical audio muted. The owner's audition uses the preview separately. Current-run evidence remains pinned to the tested candidate. Prior headless captures remain historical. [Qualification commands](../README.md#source-pinned-c16-browser-qualification)

## Remaining acceptance

AV11 and AV15 retain physical headphone/speaker listening and repeated-cue fatigue checks. AV17 retains Rick's owner acceptance. The visualizer's demo, maintained fixture and saved observations establish behavior only for their observed scope.

## Final engineering evidence for the frozen runtime

[Rendered workshop](../evidence/c16-recovery-rendered-b0caa9f-v3/) passed 24 of 24 with zero browser errors. Earlier attempts remain preserved. [Installed Chrome performance and contact](../evidence/c16-recovery-native-b0caa9f/) recorded 1,801 frames in 15 seconds, p95 8.4 ms and maximum 16.7 ms. Translating the rendered grip layer raised the contact residual from about 0.000013 to 9.94 CSS pixels. Restoring the layer returned it to about 0.000013 CSS pixels.

[Repeated lifecycle](../evidence/c16-recovery-stability-b0caa9f/) ran 32 cycles in approximately 25 seconds. The visible DOM held at 836 and the document count at one. Native nodes changed from 1,493 to 1,494, listeners fell from 104 to 27 and disposal closed the AudioContext and cleared decoration. [One simulated hour](../evidence/c16-recovery-lifecycle-b0caa9f/) covered 14,401 samples, 480 gates, at most 96 scene nodes and one birthday. [Heads](../evidence/c16-recovery-heads-b0caa9f/) covered 16 crossfades. [Playback repairs](../evidence/c16-recovery-repairs-b0caa9f/) covered four edge cases.

[Generated-input Web Audio](../evidence/c16-recovery-dj-headed-v2/dj.log) exercised beat/EQ handoff and fade fallback, bounded two-beat echo, tab ownership transfer and analyser silence at 69.66 ms. The independent beat-grid residual was 2.04 ms. [Composed app music](../evidence/c16-recovery-app-dj-b0caa9f/) reached ramp at 8.10 seconds, then returned to calm at 8.19 seconds after Stop. The shipped music groups are empty. Owner-selected listening and fatigue review remain open. [Maintained fixture](../evidence/c16-recovery-fixture-b0caa9f/receipt.json) verified five pinned inputs. Current, correlated working or reviewing activity selects the automatic settled pose. The collapsed Animation Lab also allows manual pose inspection. In the fixture, current work used a settled pose, wrong-producer input settled stale at rest and a higher valid cut recovered. Live choreography and receiving are unqualified.

All nine C14 defects have scoped repairs. The later mixed same-sequence snapshot/event ordering defect was independently reproduced, repaired and covered in both orders. The runtime candidate passed 113 tests at the pin. An additional test-only check verified valid JSON at the 2,000,000-byte limit and rejection at the first excess byte across streaming chunks. The subsequent Windows suite passed 114 of 114. [Independent review](c16-recovery-independent-review.md)

## Final 64-case matrix

[Matrix and raw case hashes](../evidence/c16-recovery-matrix-b0caa9f/run-manifest.json) · [Matrix results](../evidence/c16-recovery-matrix-b0caa9f/matrix.json). Visible, output-muted Chrome 158.0.8127.37 passed all 64 combinations of four robots, two rooms, four outcomes and two motion modes. The run sampled 112,169 native frames with zero case errors or findings. Independent readback verified all 64 raw case SHA-256 digests, unique configurations and per-case run metadata. The timing auditor recomputed 408 pairs, maximum absolute offset 25.0 ms and zero outside 80 ms. Manifest SHA-256: `b1c4065d53f6fbbf15912c8bb5a9314305763840dd8626becf790afebbc1c49b`. Source commit: `b0caa9f07d642a0e497d8e2977127eaf84909b97`. Visualizer tree: `1f601c1257381cd84e114d8469254daf07bc74be`.
