# AV12 and AV13 — gaze, attention and working behavior

The four robots follow the moving intake, sheet, nib, review work and outbound carrier with their registered eyes. During an authored working cycle, a fresh intake or active role can interrupt the current look. The eyes lead the turn, hold briefly and return to the target's current location. The hands keep following the primary choreography. A consultation nod requires an explicitly established Director consultation. A Continuity cue produces a shorter glance.

## Registration and acting

| Robot | Visible eye travel | Head and personality |
| --- | --- | --- |
| Pixel | Frontal cyan emissions use the existing visor. In each angular head, two masked patches reproduce the original photographed LED pair and move up to 13 horizontal and 7 vertical source pixels. | Registered front, side and downward heads blend at the original neck. Pixel has the shortest base turn and the widest pen adjustment. |
| Nexus | Existing frontal patches preserve the source expression. In the four turned heads, the iris patches move up to 2 horizontal and 1 vertical source pixels inside the fixed lid openings. | The frontal, downturned and side photos share their existing registration. Nexus uses a longer eye-to-head delay than Pixel and a smaller tilt. |
| Atlas | Only the optic carrier moves. The 97-pixel optic crop is centered at (571.5, 361.5) inside the existing curved aperture. Maximum travel is 21 source pixels horizontally and 6–8 vertically. The unobstructed central blue region extends at least 28 pixels from the center across the tested range. | Coarse side/down bias combines with independent local gaze. The outer shell and aperture retain the body transform. |
| Aureus | The brass mesh and dark pupil of each original eye move together within measured socket masks, up to 2.35 horizontal and 1.65 vertical source pixels. | Weighted yaw, pitch and tilt preserve the neck mount. Aureus has the smallest tilt and pen adjustment and the longest base turn. |

The working clock is independent of confirmed idle. A character and run seed supplies repeatable glance intervals, holds, blink timing, pen movement and idle pacing. A working glance can look up or adopt a thinking pose. A qualified pen adjustment rotates the owned prop about its grip while its nib is clear. The supplied interval starts and ends at exactly zero extra rotation. A fresh event takes priority over a cosmetic glance. Confirmed idle retains the existing settle, doze and wake sequence on the character's seeded clock. Saved observations stay settled. Reduced motion clears the acting layer. There is no publisher in this module.

The normal entry point samples the eye target in scene coordinates, transforms it to local right/down axes and composes the resulting head fields over the current pose. Animation time pauses with the cycle or hidden tab. Reconstructing the performer starts the new run or character's own schedule. Every directional head remains selectable in the Animation lab. All eye imagery comes from existing assets. The head blends use a front/photo transition over 205–290 ms following a 100–135 ms lead. They are fixed-camera projections.

## Verification

Eight deterministic tests in [awareness.test.mjs](../awareness.test.mjs) exercise scene-to-eye projection, event priority and deduplication, eye lead, smooth registered turns, current-target reacquisition, Atlas travel, distinct performer seeds, confirmed work, safe pen endpoints, reduced motion, reset and opaque head blending. The production app, scene and factual reducer were integrated by the campaign coordinator.

The [render script](../evidence/awareness-av12-av13/render.mjs) paints the actual rig SVG with Sharp/librsvg. For each robot and each of five views it changes only normalized gaze from (-1, -1) to (+1, +1). Both grip poses, including their angles, match exactly at the endpoints of all 20 pairs. At least one rendered pixel changes by more than 12 on an RGB channel in every pair. The [measurements](../evidence/awareness-av12-av13/measurements.json) give all pixel counts, changed bounds and SHA-256 values for the source modules and art. The [labeled comparison](../evidence/awareness-av12-av13/gaze-comparison.png) places both directions at the same scale within each pair.

A first raster comparison found the angled Nexus and Aureus overlays did not paint through references to nested SVG viewports. These overlays now draw a registered instance of the actual source sprite inside each stationary socket clip. The repeated 20-pair check passed. These are still-image geometry and visibility measurements. Native Chrome timing, queued-intake and normal writing evidence belong to AV15. Owner visual acceptance and actual producer qualification remain separate campaign stages.

## Source reference

This work extends the C9 campaign source at `33d26c30cc5ad67440f2b42b6859ff0842ff2cdd`. The reviewed awareness implementation has SHA-256 `3c7c9436e2194c550456d86a796f95514e1bfd291203e146da779a75f1487728`, Pixel head `e936dbd08bc22b4fd993d1f27bae03ed4fe7df7b5aed009c33b756bd4448161a`, and assembled cast rig `3ded333c09b653fb56a1c26dc99106fe596bddec355e78830d060a8cefc145d5`. The cast rig includes the separate AV14 author's seated support and articulated digit hooks. The source photographs and their existing registration files retain their original bytes.
