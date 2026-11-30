# Independent seated Worker render review

The four production rigs alternate their actual shoulder bearings in the Studio idle and writing rehearsals. Every writing sample with a requested lift or lowered rest passed both the pen-down check and an SVG point-in-fill test of the nib against the painted face of the sheet. Groove-on and groove-off renders followed the same source observation, work phase, wrist, grip, hand and prop trajectories.

## Visible movement

Values are native CSS pixels at a 1536 × 1000 viewport and device scale 1. Shoulder peaks give the left and right socket rise above the common groove rest. Elbow displacement compares the active-side elbow with its position in the simultaneous control frame. Each movement clip contains 24 native-size frames at 20 fps.

| Cast | Idle shoulder L / R | Idle elbow | Writing shoulder L / R | Writing elbow | Rendered sequences |
| --- | ---: | ---: | ---: | ---: | --- |
| Pixel | 5.94 / 5.94 | 6.43 | 1.14 / 1.72 | 8.44 | [Idle](pixel-idle-sequence.mp4) · [Writing](pixel-working-sequence.mp4) |
| Nexus | 4.45 / 4.45 | 17.08 | 1.29 / 1.29 | 8.05 | [Idle](nexus-idle-sequence.mp4) · [Writing](nexus-working-sequence.mp4) |
| Atlas | 4.45 / 4.45 | 3.80 | 1.29 / 1.29 | 1.30 | [Idle](atlas-idle-sequence.mp4) · [Writing](atlas-working-sequence.mp4) |
| Aureus | 5.44 / 5.44 | 6.13 | 1.58 / 1.58 | 6.99 | [Idle](aureus-idle-sequence.mp4) · [Writing](aureus-working-sequence.mp4) |

In sampled frames, Pixel's white shoulder caps trade height above fixed hands. Nexus's long upper arms fold at the elbows as the sockets take turns rising. Atlas carries the smaller gesture through its narrow links and Aureus through its wider bronze arm segments. During the writing sequence the nib traces the form, and the supporting hand stays in the position prescribed by the work pose.

Nexus starts with both arms almost straight. The entrance lowers the two bearings into a bent-arm rest over 350 ms. Alternating shoulders rise from that rest with both original link lengths preserved. The full idle clip shows admission and release of the pose. The writing transition clip covers approach, physical contact, groove and pen return. At pen return, the larger bounded change was an 8.11 px elbow displacement relative to the control across one 50 ms sample as the ordinary reach resumed. All 49 sampled active frames in that clip had a down nib on the sheet. [Nexus idle transition](nexus-idle-transition.mp4) · [Nexus writing transition](nexus-working-transition.mp4)

## Reproduction and numerical checks

Run `node qa/polish-i-worker-review.mjs` from `visualizer/prototype` with Playwright and FFmpeg available. It opens matched Chromium pages and drives the normal public Studio rehearsals with a deterministic frame clock. The control page uses the same rig, inverse kinematics, work, prop and rendering code. Its seated groove sampler returns a zero request. The fixture compares the hand screen matrices coefficient by coefficient and measures wrist, grip, link and prop differences in the composed SVG. The 32 stills use the naming pattern `<cast>-<mode>-<side>-<groove|control>.png`. The reviewer inspected temporal frame sequences and crest frames for each mode and cast.

The final run passed in Chromium 147.0.7727.15. All 88 recorded served-file SHA-256 values matched the worktree after the H head integration. The maximum wrist/grip displacement was 0.000044 px, rigid-link length error 0.000069 px, and hand matrix coefficient difference 0.000064. The pen and painted paper matrix coefficients differed by at most 0.000086. These are floating-point transform differences. Every cast had both shoulder peaks measured in each mode. The frozen Pixel head hash began `964e3ef8`. [Machine-readable receipt](worker-geometry.json) · [Review harness](../../../qa/polish-i-worker-review.mjs)

## Integrated H source readback

Rerunning the 8 geometry cases and both complete Nexus capture spans against I candidate `6e092292566f4979b50868fbe3393018cbc964a9`, which includes H `4695b2e`, reproduced every sampled joint, prop and transition row exactly. The new run records the 88 served-file hashes. Nineteen of 42 media files were byte-identical, and the largest mean absolute RGB difference across the others was 1.60 on a 0–255 scale. All earlier numerical contact and articulation measurements hold for that revision. [Raw H-integrated geometry](geometry-6e09229.json) · [Independent media and source comparison](released-readback.json)
