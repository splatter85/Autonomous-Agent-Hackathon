# Finish Polish-B and Package C — paper intake

## Pickup and routing

The Mac checkout on `work/agent-visualizer-polish-small-20261128` began at `595dc209617004336c2da67698267ed306fb63a0`. The tracked tree was clean at pickup. The paper-related runtime files are identical to the qualified production base `84c62e1db61b2fe5ac478c86b396002331c5f73c`.

- `app.js` resolves a cast-specific pinch in `playCycle`, closes the viewer-left hand, and keeps that hand through reading and `layPaper`. The qualified route pinches the far edge for Pixel and Sonny/Nexus and the near edge for Atlas and C-3PO/Aureus. The latter two use an explicit clearance waypoint.
- The common contact solver bounds shoulder, elbow, and wrist to 135°, 145°, and 95°. Non-Pixel artwork overlays the same grip targets with cast-specific shoulders and link lengths. Atlas elbow swivel already applies to either side.
- The near paper edge at about (410, 552) is the relevant opposite-hand trial. A machine-facing reach must visibly clear the optic or chest, lamps, outlet machinery, and intake flange through approach, grip, lift, carry, and lay. The intake figure at the far edge is about (304, 572).
- `samplePaperInspection` biases viewer-left arm joints. A candidate that keeps the sheet in the viewer-right hand through inspection needs to mirror those deltas on the active side. Later pen, stamping, and review routines use their existing ownership.

Candidate work is isolated from tracked production sources for the first visual comparison.

## Isolated Chromium trials

Mac Chromium 151.0.7922.34 served the Git-qualified base `84c62e1db61b2fe5ac478c86b396002331c5f73c` and, in separate captures, source `595dc209617004336c2da67698267ed306fb63a0` with only the paper trial app and inspection overlay overridden. The final override app SHA-256 is `e87c2dc9d0aad18e53a5557948fa2d14c2972e87b89f55631ac29f281a5fad56`. Its inspection module is `4f2f94e17526b2bdd62a9756bdedf79945e88e1ae9d8014a9f6713959e784e9d`. `paper-preview.patch` is the production-format patch corresponding to those overrides. The evidence root is `/Users/rickkaplan/agent-visualizer-visual-audits/20261129-polish-bc-paper/`.

The existing y=-15 near-edge contact misses by about 6.4 scene pixels at the new side even at the shared seat/lean extremes. The trials moved the pinch to the top-right artwork corner at (50, -31) and compared the original ejection position with an additional 20 scene pixels of tray travel. I compared the four local outcomes with both variants through approach, ownership, lift, inspection, lay and release. Atlas's cross-body elbow and forearm cover the optic and appear detached from the far shoulder. Both Atlas candidates fail this visual test even though the reported grasp is precise.

The first Pixel, Sonny and C-3PO trials sent the spare hand across the tray rim. An exposed brace created arm overlap. The selected tucked route parks the spare hand behind the desk while the active arm reaches to the tray and returns the sheet to the mat. At pickup (5312/5344 ms) the final before-owner distance is 0.4282 scene pixels. Inspection, seat and release stay in the right hand with no intervening transfer. The paper receives its bend during the lift. I checked the original scene frames and `{pixel,nexus,aureus}-final-{1,2}.jpg` comparisons, plus adjacent `{pixel,nexus,aureus}-final-depth.jpg` sheets at 3552/3584 and 10144/10176 ms. The spare hand is above the desktop when the depth setting changes. It descends behind the desk afterward and reappears from the desk edge after the paper is released. The pre/post desk depth frames show no detached fingers or discontinuity at the switch. C-3PO's brass fingertips are less distinct against the forearm at full scene scale, and its chair covers more lateral travel than in the qualified route.

| Cast | Tested final intake side and mark | Max acquisition/read/lay body shift / lean, qualified → trial | Worst held material / ownership error, scene px |
| --- | --- | --- | --- |
| Pixel | Right (50, -31) | 280 / 8° → 268 / 10° | 0.000170 / 0.000169 |
| Sonny / Nexus | Right (50, -31) | 280 / 8° → 268 / 10° | 0.000040 / 0.000039 |
| Atlas | Left (50, -15), qualified | 175 / 6° → 175 / 6° | 0.000044 / 0.000044 |
| C-3PO / Aureus | Right (50, -31) | 180 / 6° → 268 / 10° | 0.000051 / 0.000042 |

The maximum tested anatomical link scale for Sonny's visible picking chain was 1.074 compared with 1.080 on the qualified left route. Atlas's qualified pre-owner distance is 0.4649 scene pixels at 4704/4736 ms. Material errors project the original unbent artwork point through its face transform. Ownership errors independently project the bend-adjusted held point through the prop root. Neither metric alone establishes visible contact or arm continuity.

All 12 isolated right-side outcome cases reached the expected final facts and empty ownership. Atlas's qualified local cycle also matched. Review cases had 71 intake contact samples per alternate cast. Other routes had 133 each. Atlas local had 127. No browser errors were reported. The canonical original receipts are `final/<cast>/<outcome>/receipt.json` and adjacent local captures are `final/<cast>/local/adjacent/receipt.json`. A superseded mixed output directory is excluded. The disjoint captures and prior trials have 1,815 matching screenshot hash entries. This is controlled frame sampling of the paper route, with final combined-runtime and non-author judgment recorded separately.

## Selected route

The final production selection enables viewer-right intake for Pixel and Sonny. Atlas retains its qualified left arm because the right-side trials crossed the optic. C-3PO retains its qualified left arm after a non-author comparison. The candidate reversed grip read, but the 88-scene-pixel additional chair slide and 4° additional lean were unnecessary for the visible gain. The original and rejected right-side C-3PO captures remain available under the same evidence root. The production-format selection is `paper-preview-selected.patch` SHA-256 `f6d92ed4f8b9ba17ae415281c2e0a5812f2eda4d2680e22f08db63687799aa13`. It applies cleanly against the Mac C worktree. See [non-author paper review](polish-bc-review-paper-20261129.md).

Package A's updated browser probe independently pins the sheet artwork mark and the expected prop parent for each cast. Pixel and Sonny require the viewer-right grip layer and (50, -31). Atlas and C-3PO require the viewer-left grip layer and (50, -15). Both material and ownership errors retain the separate 0.05 scene-pixel bounds. The probe samples only intake, reading and laying and requires that the reported owning side agrees with the actual SVG grip layer.

## Integrated browser verification

The updated Package A work probe passed against integrated Mac `app.js` SHA-256 `4bbb4cb83ea428c53b6c42509fc3bf2d375288e072e42aca31b9037e236f9920`. The receipt is `/Users/rickkaplan/agent-visualizer-visual-audits/20261129-polish-b-paper-integrated/receipt.json`, SHA-256 `3eaf1665710a72ee69faf9895513a586a6863a8530f7f454ed98e3e6b71def04`. It records five completed work cases, eight source gates, zero browser errors and 19 hash-verified original captures. Actual ownership and SVG grip parent were right in Pixel dispatch and Sonny local, and left in Atlas split and both C-3PO cases. The highest material error was 0.000170 scene pixels. The highest ownership error was 0.000169 scene pixels.
