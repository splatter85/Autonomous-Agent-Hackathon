# Pixel hand and wrist continuation

![Pixel holding the sheet in the full room, followed by six enlarged hand contacts](../../assets/continuation-20261127/pixel-grips/pixel-grip-contact-proof-v1.jpg)

The bright-room proof uses the actual scene, Pixel rig, head, pen, sheet and capsule modules. The six enlargements show the reading pinch, pen barrel behind the index plate with the nib over the supported sheet, capsule, review release, tray pickup and untouched open pose. These are static registration fixtures. Interaction and sample choreography have their own integration checks.

## Source and geometry

`prototype/grips.js` samples the existing left and right arm photographs. Each digit has two independently placed ceramic plates with a recessed pin. Both hands use their own textures and lighting. The open pose displays the original hand cutout, and the first 18% of closure blends into the articulated plates. The palm and far digits paint behind a held object. The near finger crosses the paper edge, two fingers bracket a writing tool, and three close across the cylinder. The two existing arm PNGs are the only hand image sources. No generative pass, new hand sprite, paid provider, live runtime or private store was used.

`prototype/pixel-rig.js` keeps these parts in the original shoulder/elbow/wrist chains. The seated source is 1086 × 1448. The source wrist and grip are (325,819) and (356,867) on the viewer's left, (776,819) and (743,867) on the right. Both socket ends now have concentric races. The wrist socket stays on the forearm while the ball turns with the hand. The rolled ends and bearings blend across the first 14° of elbow motion and 11° of wrist motion.

## Placement API

- `rig.setPose({leftGrip: 'sheet', rightGrip: 'open'})` accepts `open`, `sheet`, `pen` and `capsule` per side. The independent `leftGripAmount` and `rightGripAmount` values run from 0 to 1. Changing to a closed mode defaults to 1. Omitting a mode or amount preserves that setting. Set a mode and an explicit amount together to animate acquisition or release.
- `rig.getGripPose('left')` returns the registered contact's world `{x,y,angle}`, in 1536 × 865 room pixels and clockwise screen degrees from the neutral hand. The original `getAnchors()` entries remain available. A gripping hand's `Fingertip` tracks its articulated index tip.
- Parent the actual scene prop with `scene.placeProp('paper', rig.getGripLayer('left'))` after establishing contact. Compute the prop pose using the current wrist contact and a chosen attachment offset. This intermediate group's inverse transform leaves the prop API in room coordinates while preserving occlusion. Return a released prop with `scene.placeProp('paper')`. The desk prop layer lies below foreground arms.

## Reproduction measurements

The table gives the full-pose fixtures used in the contact sheet, with other joints at zero. S/E/W are shoulder, elbow and wrist degrees. The right arm at the writing pose also uses 9/−4/4°. The right arm in the reading pose uses −5/4/0°. Angles in the prop column are clockwise. Scale defaults to 1. Reported distances use the actual projected index tip and registered contact.

| Hold and side | Shift X, lean | S/E/W | Grip in room (x, y, angle) | Prop (x, y, angle) | Tip–contact |
| --- | --- | --- | --- | --- | --- |
| Read, left | −68, −2° | −1.4/−84.1/−5.4 | 644.01, 495.04, −92.9° | Page 696, 476, −12°, scale .9 | .96 px |
| Write, left | 0, −2° | −35.8/41.5/−.5 | 724.10, 616.99, 3.2° | Nib 708, 648, 117° | .48 px |
| Outlet, right | 180, 8° | −95.7/47/6.5 | 1120.02, 486.03, −34.2° | Capsule 1134, 480, −40° | 1.07 px |
| Review, right | 165, 3° | 16.9/−22.9/−9.6 | 1014.97, 615.02, −12.6° | Page 1033, 637, 0° | .96 px |
| Intake, left | −146, −8° | 25/50/5 | 415.80, 574.84, 72° | Page 364, 577, 0° | .96 px |
| Open, left | 0, 0° | 0/0/0 | 678.24, 593.16, 0° | Original open hand | — |

The earlier intake pose placed the index over the sheet's interior. Shorter horizontal travel puts it across the right edge. The writing sheet sits under the forearm so the visible nib can meet the paper. The seated puppet uses projected two-segment fingers. Strong manual joint angles can reveal more of the rolled socket than the choreographed grips show.

## Verification

Inspected the complete reading frame, the six enlarged contacts and additional poses at maximum ±155° elbow and ±110° wrist. Rendering used the real ES modules with a local SVG DOM harness, native DOMMatrix math and Sharp/librsvg. An independent visual pass inspected the corrected contact images, including sheet-edge continuity, exposed nib and the capsule grip.

A fixture swept 361 different arm/chair poses on each side with all grip modes, partial closure, ±180 px travel, recline and independently changing desk depth. The 722 projected prop-space transforms returned a sample room coordinate with maximum error 7.48 × 10⁻¹³ px. It checked one paper element through pickup, depth change and release, partial-pose persistence, unsupported grip input and removal of the rig. Both new or changed ES modules passed `node --check`. The nine preview-state tests passed independently of this visual fixture.

| File | SHA-256 |
| --- | --- |
| Original viewer-left arm | `3d4e5c65d9d708cd02d3375abcb791d6091858de30369924947010a850e242ad` |
| Original viewer-right arm | `ca3bcd08ff47c57b3fb74ac4013757015d201f7ae9b37cb54dd2289236261793` |
| Grip contact proof JPEG | `5a791dd829df0118bce80000fdc690260dbe25824986a459cad0150d724ad7e1` |

## Application choreography checks

Run `node prototype/qa/choreography-check.mjs` from the visualizer directory with the development runtime's `@napi-rs/canvas` on Node's module path. The fixture reads the real HTML controls, imports the application and clicks its listeners with deterministic 32 ms animation frames. It does not render a browser or connect a source.

The eight normal/reduced outcome runs check received, completed, dispatch and unresolved-review totals of 1/1/1/0 (send), 1/1/0/0 (local), 1/0/0/1 (flagged) and 1/1/1/1 (split). Every attached object's registered material point stays within 0.000001 room pixels of its wrist anchor. The test also verifies the actual SVG parent, transitions from open carrier to loaded to closed, the flagged sheet's direct hand-to-hand transfer, a separately held review note pause/resume/stop/manual-pose behavior, and the world position of a carried sheet while character artwork is hidden. Normal-motion checks require the incoming capsule to appear without advancing the receipt count or moving the docked carrier. An open-rest render compared with the baseline rig had zero difference in all four channels over the full 1232 × 694 frame.

Running the real motions identified a 6.2 px writing miss and a 25.6 px rolled-paper pickup miss that isolated pose checks missed. The registration changes keep the pen on the page and allow the right hand to maintain the carrier while the left reaches down to the rolled result.

### Outbound carrier and motion evidence

[Watch the 29.60-second Pixel dispatch fixture, including inbound travel](../evidence/pixel-dispatch-motion-v2.mp4). The H.264 recording shows the whole stage at 1024 × 576 with the current motion caption in a 40-pixel strip below it. Each frame comes from the running application's SVG tree on a deterministic clock. The static contact study above uses the earlier center grip. In the final moving sample the right hand grips 14 px screen-right of the carrier center, leaving its left-facing mouth visible to the left hand.

The empty body rests in a shallow desk support centered at (894,606), clear of the keyboard. The detached lid rests in a separate recess at (796,603). The left hand follows the narrowing sheet before taking the rolled result. At the raised packing pose the carrier is at (818,550), its mouth is (788,550), and its right support is (832,550). The left hand holds the 62 px roll 25 px left of its center. Its leading edge crosses the visible rim and progressively reveals the contents through the glass. The sealed center reaches the outlet at (1134,480), with the offset right grip rotated around it. The original tube path determines the departure.

The current file contains 370 frames at 12.5 fps. The separate incoming capsule is visible inside the left glass at 1.9 s while Received remains zero, the printer tray is empty and the outbound carrier remains at its dock. Inspection covered pickup, reading, visible pen/nib contact, setting aside the cap, rolling the paper, insertion, closure, release and return to rest. FFmpeg decoded the entire H.264 stream successfully. A measurement of the kinematic path during insertion found up to 7.7 room pixels of vertical bow in the paper's centerline. Its endpoints align with the mouth, the carrier body moves less than .09 px during insertion, and the lid closes within .07 px of its seat.

[The earlier contact recording](../evidence/pixel-dispatch-motion-v1.mp4) contains 348 frames over 27.84 s and starts at the printing terminal. It preceded inbound traversal. An independent execution of the saved renderer reproduced its 1,366,925 bytes exactly. Both recordings depict authored demonstration events.

To reproduce the recording in the development fixture, run `node prototype/qa/choreography-check.mjs --record-dispatch /path/to/new-preview.mp4`. This optional mode also uses Sharp/librsvg and FFmpeg. The visualizer itself does not depend on those recording tools. The encoder declines to overwrite an existing destination.

| Captured component | SHA-256 |
| --- | --- |
| app.js, final capture | `351da756d13df43a83202d90f136c9c0aaf5b99630b5126bd99d2dd14463d51a` |
| app.js, earlier capture | `4bc6271bc9887093547f0ba259d062515b9b0680b30016cfdca6211f31819ab1` |
| scene.js, final capture | `3cb37b6de0a5c90a4e4e2d1a287b54bfa7b7a174050d49f7786237ef5498abc2` |
| scene.js, earlier capture | `df8d607252becc8d719731e14ae4b17a48d0ca1796191f145412d62b273d2329` |
| motion.js | `1736e317ed5a88640b7bcf111c19f0d9b4177886d0c7cd5ada832b87492fafb9` |
| pixel-dispatch-motion-v1.mp4 | `fe1cfe866733066956026fa87188fe0a93573aba0e628c60a5efde59bab4264b` |
| pixel-dispatch-motion-v2.mp4 | `de6d67ac65f673f43062be2d1cbae2b28ca842a7053eecebe81a1bc401f8e7fb` |

### C6 source and release-document review

Compared the published C6 Git tree at `363744e52eefb39f809c0de6910829ea4ab6260a` with the tested project. The production JavaScript modules, calibration, QA fixture and optional renderer matched. The newer narrow-layout CSS, final recording and this review note belong to the following checkpoint. All coordinates and route samples in the calibration matched the exported scene anchors. The camera image matched its declared SHA-256.

The frozen run passed all 28 focused tests and all eight full application-listener runs. It verified visible inbound travel before receipt, a stationary separate outbound carrier, a direct flagged-sheet wrist transfer, the camera-space position of held props while character artwork is hidden, and independent dispatch, delivery and unresolved-review counts. The final MP4's application and scene hashes match these C6 runtime modules. Its exact file hash and frame count are recorded above.

### Work list and preview controls

The production work list uses the explicit work and review identities in the demonstration history. For a split result, the summary retains its completion and its unresolved review. Expanding the row reveals the work ID, event history and outstanding review ID. Saved observations show reported member IDs. A totals-only observation produces a summary, and an imported review with no declared work association has its own row.

An additional non-browser check drove the actual header, import, resolution and reset listeners. Four successive header cycles produced 4 received assignments, 3 completed assignments and 2 pending reviews. Expanded rows retained their DOM identity through those updates. Assignment 3 displayed `sample-3`, `review-3`, the status “Completed · Needs review” and the combined marker selector `completed-review`. Resolving its specific review returned the selector to `completed`.

Reimporting the same scope at a later sequence retained the expanded item. Changing each of source, run, worker and queue independently created a fresh collapsed row for an identical item ID. Returning to the demonstration cleared the imported list. Starting a preview while an earlier example fetch or file read was pending left the newer preview running when that read finished.

The application module tested here had SHA-256 `aa84a056ca1ebdddcb4b9d819f62fd0a39e447161ccb070e47963e5f53d8ccf5`. The 34 focused tests and eight complete motion scenarios also passed, including pause, resume, stop and held-paper movement under both motion preferences.

### Independent review of imported item evidence

Reviewed the subsequent observation and work-list changes by the runtime reviewer. The source SHA-256 values were `6fced9f055ecb13d8a0219621815b727ffbbe6c591cf46d7a19ed555b3b0eaf9` for `observations.js` and `8ba223fffd15f474ddfcdaa8dfab2100b558512d05fb1c17784b20aa3d6213f6` for `work-list.js`.

The named rows matched independently tracked receipts and completions at all 784 positions across 28 generated packet histories. Directed cases covered count-only snapshots, duplicate and delayed occurrences, gaps, disconnection, covering snapshots and worker-scope isolation. The real application's import listener also retained a previously named completion beside a larger numeric total. A future completion appeared only after a snapshot covered its source sequence. The aggregate row stayed neutral, and an active item with only a numeric completion total had no completion check.

An older snapshot delivered after a newer accepted snapshot is ignored in full. An identity appearing solely in that older snapshot therefore remains unavailable. Named receipts and completions already accepted in this scope survived later, larger numeric totals.

All 20 focused observation and work-list tests passed, as did the full 38-test suite and all eight motion flows. This review used synthetic exports and the non-browser application listener fixture.
