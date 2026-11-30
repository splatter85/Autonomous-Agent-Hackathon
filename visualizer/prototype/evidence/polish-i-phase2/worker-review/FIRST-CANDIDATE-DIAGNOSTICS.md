# First candidate diagnostics

Reviewed on Splatter against `c650284f8bcd4a5bea91a20a3c8b6c4f8ea769dc`. The findings below stopped acceptance of this candidate.

## Stage contact in three room paintings

The filmstrip below uses the same viewport crop at the original pixel size from each native recording, x140–679 and y414–669, PTS 7.800 s / decoded frame 195. Bright/Pixel is above Study/Nexus and Conservatory/Aureus. The same seeded roller Spool performs each solo. In Bright its wheel sits against wall paneling, in Study on the dark window molding and in Conservatory against the wall below a window. The foreground copier occludes part of the left pocket. The radial shadow and the step between the patterned wall and horizontal surface provide independent visual registration. The near edges of the desk also hide parts of the rear contact plane.

![Focal performer and the three painted floor lines](c650284-solo-floor-diagnostic.jpg)

The painted wheel-to-actor-anchor measurement was exactly zero in all three captures. The stage anchor itself lay above the visible floor, so that measurement failed to detect the defect. The full-size crops establish the blocked location. One separate row-major inspection of Pixel frames 200–299 retained every intervening frame; the body and both arms articulate while the same floor error persists. The two other rows in the composite establish the single compared moment. The source films remain archived.

| Film | Natural frames | PTS range (s) | Source WebM SHA-256 |
| --- | ---: | --- | --- |
| Pixel / Bright | 550 | 0–21.96 | f1cb04908408b0d384c2e4f84c3d9f576af26144e89b4e0d47ae6e334d31fafb |
| Nexus / Study | 554 | 0–22.12 | b2499389e2274bc2a2399f41fa1f09c1f0b5a7c6824844293ed470cbe4dadd5c |
| Aureus / Conservatory | 552 | 0–22.04 | 967db07bf141975094acb45bc73d27c93e5f865717f5d669c24e3280b63d9a30 |

Independent frame-195 crop SHA-256 `9b88a58e85e30b7ae36aa72a0147a5fc4a091e8e2cbdaa3e426d06788e3148f3`. The corrected cast and light/fog floor need fresh recordings to establish placement in the paintings.

## First ordinary writing witness

Real decoded track `worker-answer-pulse`, deck `deck-1`, measured tempo 116.999927 BPM, confidence 0.985435, ordinary `worker-answer` score. The driver exited at relative score beat 10.5663. The previous four samples showed no pen contact, followed by the first real pen-down sample with shoulders at zero. The nib had landed inside the sheet and the left cue amount was one. Source `app.js` begins a 350 ms smooth entrance at pen landing, so zero was the expected first sample. Thirty-three earlier samples had nonzero articulation.

The pre-repair driver terminated on that first frame. Its recording establishes ordinary admission and the first touchdown but leaves the later left/right answers undetermined. The corrected driver retains all zero-ramp rows and records the strongest genuinely positive lift per side while the nib is down on the paper. It continues to require both sides, the real deck and accepted confidence. No score or Worker timing changed for this harness correction.

Archive on Splatter: `%USERPROFILE%\agent-visualizer-visual-audits\package-i-phase2\c650284\writing\`.

| File | SHA-256 |
| --- | --- |
| ordinary-worker-answer.webm | 2e55240a6d552322176a3de8a069e40c3f24a046de401504bdcea9c53a73333e |
| worker-review.json | 25cb554ab51baaead533fc25c03003e25672147e0c57fb10e61f4f5a11f661ff |
