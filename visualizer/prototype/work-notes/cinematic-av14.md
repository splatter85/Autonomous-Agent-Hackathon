# AV14 physical presentation and AV15 qualification handoff

The fixed 1536 × 865 desk, chair, hand contacts, pen nib, page curl endpoints and capsule mouth retain their registered coordinates. Changes to presentation live in `cinematic-rig.js` and `scene-finishing.js`. The additional cast rigs call the first module when they mount the torso and hands. The workstation sends each prop's existing world pose and current owner to the second module.

## Source use and geometry

These changes add source masks and projection code. No raster was redrawn, generated, recolored or replaced. The original production atlas files and hashes are:

| Source under assets/continuation-20261127/cast-and-room | SHA-256 | AV14 use |
| --- | --- | --- |
| nexus-parts.png | af5fb03ea5f86182701ffea25c8f873f18828e7422c54f85f466557183866049 | Four finger bands per hand |
| atlas-parts.png | fd70a72ecd14afa82a22473d6a5e529f398f156e451e6267285cd0f0ed1faf85 | Three finger bands per hand |
| aureus-parts.png | 9b0a8e1b1e9bdb809fe8ded714673969947f8ac2e4b7a237d1d0d505a53b7ad8 | Four finger bands per hand and existing waist, hip shell and upper-thigh surfaces |

Each hand has four measured rows across the existing finger sprite. Dividing lines follow the spaces between the machined knuckles, middle segments and tips. The shared hand orientation still meets the actual prop, while each visible digit closes by a different amount about its own knuckle. The intact single sprite is shown at an open endpoint to prevent hairline seams. Atlas has three visibly separable finger tracks per hand. Pixel already has its own source-derived finger articulation.

Aureus uses two upper-thigh plates projected forward from their existing hip bearings, a foreshortened hip shell, and a chest clipped to the original waist. The existing desk naturally occludes most of the lap at the fixed camera angle. The source reference ends at the upper thighs. The rear view and below-desk legs are outside this seated projection. Switching rooms preserves the silhouette, support and all contact positions.

A radial attenuation gradient follows visible desk props at contact. Its spread increases modestly during a lift, and the shadow disappears above the desk work area. A low-opacity reflection follows an unheld travelling carrier within the original glazing clip, behind the photographed front rings. The detached cap has a small raised-edge highlight under the gripping fingers. These details have no timers, notification lights or independent paths.

## Verification and evidence routing

`node --test cinematic.test.mjs` exercises the six additional hands, 22 individual digit pivot groups, intact open endpoints, each grip mode, seated-source assembly, reflection gating and shadow visibility. Numerical grip ownership and the physical branch outcomes remain tests at the assembled host boundary.

The dependency-free Node browser harness `qa/av15-browser.mjs` runs installed Chrome with a temporary profile on a private loopback HTTP server. Its 64-case matrix comprises all four robots, both rooms, all four demonstration outcomes, and both motion preferences. The `cases/` results record observed phases, ink changes, held objects, maximum measured grip slip, final counters, scheduler receipts and the case failures. A separate screenshot/video pass records compositor frames and the real post-master Web Audio track into a VP8/Opus file. It decodes the resulting audio to measure peak and RMS. The `edges` pass tests actor/room switches, normal and extended work, overlap, pause/resume/stop/reset, denied audio, missing artwork, saved observations and tab visibility. The matrix and recordings belong to the specific browser/source run named in the generated receipts. Human listening and owner visual acceptance require separate decisions.

## Recorded qualification findings and repairs

The first native Chrome 158.0.8127.37 capture on Splatter reached the end of the Atlas/study/split work cycle and saved stills. The QA transport then stopped on its byte-length assertion. The browser-generated MIME type contained `codecs=vp8,opus`, introducing a comma before the data URL's base64 payload. The repaired extractor reads after the explicit base64 delimiter. This was an evidence transport failure, not a completed recording in the first attempt. The initial visibility edge also failed in its driver when CDP tried to return a Window object by value. The repaired driver retains the cover-tab handle in the page and returns a scalar. The other five initial edge groups passed, including preserved sheet ownership across pause and cast change, extended writing with queued intake and both roles, saved-cut replay/reconnect, denied audio and missing character artwork.

Initial browser probe SHA-256 `a4d55ca52bc9bfd9dbd92d672583e0cc565cd25e20ffe2e15ed8f5669e1a3123`. Repaired recording/cue probe `51a0c92004873f0aa34795fa8c25f4df4c1ba756c688d3da1bae8a5f7ef1b446`. Initial edge driver `6fd0117d9902ebeb092cd5e0b8a649a1f227fc0ce7ccdb3df7d993d273d9ef78`. Visibility repair `0beb7b2adacbff0e77fb4892d5b350c203eaab70a2df5db5afba8fa8ad22717d`. The separate cue audit rechecks the original immutable matrix rows against all cues expected for each branch and rejects decorative audio in reduced motion. The reports distinguish measured timing against sampled frame markers from physical speaker or headphone latency.

Non-author review of AV11 caught a retry defect after partial audio graph allocation. Sound now builds its nodes and wiring in a private candidate and closes it on failure; a subsequent gesture initializes a new complete graph. The reviewer verified the correction on `sound.js` SHA-256 `d4dad4ed6aee5d7172d409b9d1483d6391340f5cdde978501906220da2ef95ab` and reran all seven sound tests. A separate 17-combination, deterministic render sweep through actual cast modules found zero difference at the shared grip anchors and maximum extra link extension 1.085 × the source length in that sweep. This sweep does not replace the browser matrix or owner review.

The complete first matrix returned 64 work/ownership passes. Its independent visual-frame timings initially exceeded the 80 ms target on 74 of 408 comparisons: 28 intake, 30 printer and 16 roll, maximum 128.1 ms. The integration owner moved those triggers to the physical draw and requested a full second matrix. A seventh edge regression now checks that replacing the demonstration with an unknown saved cut removes a queued sheet from both the logical world and rendered SVG. The seven-group edge driver SHA-256 is `c7ae241f7d589c9168c3a1a2b72e46f4d7be83938c39b7d4b4f74a34a6151bd4`. The first native Atlas overlap and insertion screenshots were independently inspected: printing the queued assignment preserved the active sheet, pen and separate work rows, and insertion preserved the distinct completion/review marks and the independently lit Director panel.
