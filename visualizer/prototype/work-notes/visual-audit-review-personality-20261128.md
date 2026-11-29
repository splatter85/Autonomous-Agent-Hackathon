# Independent visual review 3 of 3

## Result and evidence

Keep package B on hold. Atlas's raised arm appears detached during the Fictional desk pop. Other findings concern gesture legibility, prop staging, and work-route transitions.

Evidence directory: `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-full-cast`. All frame paths below are relative to that directory. Captured production source: `25a9e4c3bb5a224aba3801ac6a59ae1224c96bd7`. Executed capture harness: `689a6d31914887a058e0579f321bd818e3b6ebd5`. Review checkout at entry: `work/agent-visualizer-polish-small-20261128`, `e1162a22852d42e673f78b2171e22d7e5d5b5418`.

I reviewed 68 scene or detail contact sheets covering all 384 captured frames for idle and the 14 decorative routines on Pixel, Nexus, Atlas, and Aureus/C-3PO. That covers all 60 assigned cast/action cases, including 16 full-scene passer, cleaner, cart, and coffee sheets. I additionally inspected 113 original JPEGs, with at least one original per assigned case and 16 work-route spot-check frames. The run uses one room per cast: bright, study, observatory, and conservatory, respectively. I inspected the rendered frames before checking the source for gesture intent. The required handoff note exposed the original author's work findings before I selected separate frame IDs for my work spot-check. The initial personality review preceded reconciliation with the other reviewers.

## Initial findings

| Severity and case | Original frames and phase | Observation and proposed correction |
| --- | --- | --- |
| High, Atlas Fictional desk pop | `atlas/decor-desk-pop/0001.jpg` and `0002.jpg` at 1.440 s and 2.336 s. Compare `0000.jpg`, `0003.jpg`, and settled `0004.jpg`. | The viewer-right arm hangs above the chair with visible background between it and the shoulder. The gap is present before and after the pop. Give Atlas a lower, lateral, cast-specific pose that keeps the shoulder root registered, then check the whole raise, hold, and return. High confidence. |
| Medium, Nexus, Atlas, and C-3PO Approval gesture | `nexus/decor-thumbs/0001.jpg` and `0002.jpg`, `atlas/decor-thumbs/0001.jpg` and `0002.jpg`, and `aureus/decor-thumbs/0001.jpg` and `0002.jpg` during the hold. Compare `pixel/decor-thumbs/0002.jpg` and the cases' `0004.jpg` rest. | Pixel's upright thumb reads clearly. The other three hold their fingers down or show the thumb sideways against the palm. Give each rig a hand orientation and silhouette that visibly express approval. High confidence. |
| Medium, Paper blower | `nexus/decor-blower/0002.jpg`, `aureus/decor-blower/0001.jpg`, `pixel/decor-blower/0001.jpg`, and `atlas/decor-blower/0002.jpg` at extension. Compare each case's retracted `0000.jpg`. | The ribbon extends while the mouthpiece sits away from an apparent air source. Nexus and C-3PO hold it at chest or shoulder height. Align the mouthpiece with a plausible air outlet for each cast or show a deliberate hand-actuated mechanism. High confidence in the visible separation, medium confidence in intended actuation. |
| Low, C-3PO Wrist maintenance | `aureus/decor-wrist-check/0001.jpg` and `0002.jpg` during the check, compared with `0004.jpg` at rest. | The wrist barely rises above its resting silhouette near the keyboard and pen, and the glance is subtle. Give the hand a clearer inspection silhouette and visible gaze cue within the cast's stiff mechanics. High confidence in the readability issue. |
| Low, Copier coffee and rear vehicles | `pixel/decor-coffee/0001.jpg` and `0002.jpg`, `atlas/decor-coffee/0001.jpg` and `0002.jpg`, `pixel/decor-cleaner/0001.jpg` and `0003.jpg`, `nexus/decor-delivery-cart/0000.jpg` and `0002.jpg`. | The copier and actors are recognizable. The intake and chair hide much of the cup action, and the rear desk edge hides most of both vehicles' undercarriages. The cleaner is easy to mistake for a small passing character. Improve the visible vehicle silhouettes and stage the cups in a gap. Check gait and wheel contact in playback. |

**Paper blower reconciliation.** The pinned source in `living-workshop.mjs` draws a hand-powered bellows and animates its press and folds as the ribbon extends. The off-face hold is consistent with that mechanism. At normal scene scale the cited frames show the ribbon much more clearly than the finger compression, so the remaining question is whether the bellows action reads in playback. If needed, make the press and fold movement clearer at the hand.

## Work spot-check

- Atlas's viewer-left arm appears to emerge through the opaque intake casing in `atlas/work-review/0039.jpg`, `0045.jpg`, and `0047.jpg` during the sheet reach. The upper link disappears behind the casing while the lower link starts within the visible face of the housing. Medium-high confidence in the visual conflict. Route the elbow around a visible edge and verify clearance at the grip boundary.
- `atlas/work-split/0117.jpg` reports “Writing with the nib on the paper,” but the nib remains visibly above the sheet in approximately the pose of the preceding hover in `0115.jpg`. The nib reaches the sheet in `0121.jpg`. Align the phase label with visible contact and inspect nib motion in a short clip.

## Passes and limits

- C-3PO's elbows-out rest reads in `aureus/idle/0000.jpg` and `0025.jpg`. The Atlas pupil moves left and right within the fixed aperture in `atlas/idle/0001.jpg` and `0007.jpg`. Sampled doze and awake states read across the cast, with Nexus's recovery visible in later patient sitting.
- The top and duck are concealed in the sampled storage phases, appear in the hand or on the desk as appropriate, and clear at return to rest. For example, `nexus/decor-desk-top/0001.jpg` shows placement and `0002.jpg` shows the top on the desk. `atlas/decor-desk-keepsake/0002.jpg` shows the held duck.
- Passing colleagues, popper confetti, fireworks, and the birthday banner read at scene scale. Pixel presents the party hat at chest height in `pixel/decor-hat/0001.jpg` and `0002.jpg`, a deliberate reach fallback in the captured source. The other three wear it on head or shell.
- The stills leave toy pickup and return handoffs, spinning and tapping contact, wheel and gait continuity, greeting timing, Atlas gaze frequency relative to A, and audio unverified. These need closely spaced boundary captures or playback. No production source files were changed and no captures were rerun.

## Supplement — non-author carrier retrieval cross-check

After the initial report, I inspected 19 original JPEGs and their per-frame receipts to cross-check another reviewer's carrier finding. This was reconciliation with a known hypothesis.

| Cast | Original frames | Projected right grip movement | Projected right wrist movement |
| --- | --- | ---: | ---: |
| Pixel | `pixel/work-split/0278.jpg` → `0279.jpg` | 0.81 px | 0.69 px |
| Nexus | `nexus/work-split/0278.jpg` → `0279.jpg` | 0.72 px | 0.58 px |
| Atlas | `atlas/work-split/0278.jpg` → `0279.jpg` | 0.23 px | 0.17 px |
| C-3PO | `aureus/work-split/0278.jpg` → `0279.jpg` | 0.35 px | 0.26 px |

**Confirmed across all four casts, high confidence.** Both frames are labeled “Retrieving the empty carrier from beneath the desk,” 96 ms apart. The viewer-right hand and lower arm disappear from over the review tray between the images while the upper-body position and open grip barely change. The receipts show `rightArmDepth` switching from `front` to `behind` in each case. This reads as a compositing cut. In each cast's later `0284.jpg` and `0288.jpg`, the body has shifted toward storage, the desk edge plausibly hides the lower arm, and the review sheet remains in the tray. Preserve that storage occlusion. Bring the arm toward the rear desktop edge before switching depth, or mask just the segment going below the desktop as it crosses the edge.

**Atlas emergence, confirmed secondary layer cut.** In `atlas/work-split/0296.jpg` at 28.864 s, the hand and held carrier are already visible above the rear desk edge, with the viewer-right forearm cut off at the edge. In `0298.jpg` at 29.056 s, the forearm and elbow segment appears over the desktop while grip and wrist travel only 3.77 and 3.13 projected px. The receipt switches `rightArmDepth` from `behind` to `front`, with the carrier held throughout. `0300.jpg` at 29.248 s keeps the newly visible arm silhouette. The held carrier also overlaps the lower optic in these samples, a separate clearance issue. Time the reveal to the physical crossing, then run a close-spaced before/after capture through the cap-opening entrance.


## Focused repair verification

The desk-pop prop now points upward from its rendered grip. The barrel's rendered SVG transform supplies the muzzle origin and direction. The ray intersects the registered upper trim for the active room. At impact, one short-lived group renders a small plaster mark, five chips, and four dust puffs. The vignette uses its existing presentation clock, cue, and count. The visual impact follows the rendered shot by 128 ms, the same offset used by the composed sound. Atlas's lower, lateral firing pose keeps its shoulder assembly connected.

The approval pose now presents the raised digit more clearly on Atlas and Nexus. Pixel's original pose remains the comparison. C-3PO's original hand pose was retained in this capture after wrist-angle trials from −80° to +150° left the thumb close to or behind the wrist. The hand-articulation follow-up is separately scoped to the cast rig.

- Evidence: `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-repair-personality`, capture script `capture.mjs`, and `verification.json` with all 63 served-file hashes. The original full-cast baseline remains in the original audit directory.
- Coverage: 16 desk-pop and 6 approval JPEGs for each of the four cast-room pairs, plus 13 interruption and delayed-frame JPEGs. All 101 image hashes verified. Browser reported zero errors.
- Compare the original Atlas `decor-desk-pop/0001.jpg` and `0002.jpg` with repaired `atlas/desk-pop/1824.jpg`, `1856.jpg`, `2176.jpg`, and `4032.jpg`. The raised arm reads as connected to the shoulder before and after the shot. Approval comparison frames are `atlas/thumbs/1632.jpg`, `nexus/thumbs/1632.jpg`, `pixel/thumbs/1632.jpg`, and `aureus/thumbs/1632.jpg`.
- All four `desk-pop` directories contain `1856.jpg` for the flash, `1984.jpg` for first impact, `2048.jpg` through `2816.jpg` for falling debris, and `4032.jpg` for clean rest. The captured impact points in scene coordinates are (923, 18) bright, (914, 19) study, (915, 22) observatory, and (928, 55) conservatory. The first above-muzzle ray intersections agreed with those points within one projected pixel.
- The Stop, work, reduced-motion, cast-switch, and dispose checks removed both the impact group and muzzle without adding a cue. Each normal preview counted exactly one desk pop, emitted a single cue, and left work facts and discoveries unchanged.
- A simulated late presentation update rendered the shot at 1884 ms and impact at 2012 ms, the same 128 ms delay. `lifecycle/late-frame/shot.jpg`, `before-impact.jpg`, and `impact.jpg` preserve the three observed states.
- `node --test ceiling-impact.test.mjs living-workshop.test.mjs` passed 12/12. The browser fixture mutes audio. Sound reception and native playback are part of the separate audio verification.

| File | SHA-256 |
| --- | --- |
| `living-workshop.mjs` | `84c2dfd6159b8c114feec31d2b60331aa94639f91cf110912beaaed6fe7002c8` |
| `ceiling-impact.mjs` | `aa869271b3c5657459c8aee886d3930c13065adead02476f5a47bb7200a7a3c2` |
| `ceiling-impact.test.mjs` | `c5d1060caf04ec5b54c15ff9ced8e8130838215661f7403c11cb8902c9e34c94` |
| `capture.mjs` | `a6e90f9f54b87d454719b2c373e41081cabdd224f324c44fb6e29022edca7a33` |
| `verification.json` | `cbc9d8b20b3afd70f2ddca0236bf024c745f21d3fa487ab41d2dd369f9f036d5` |


## Independent review of work-route repairs

I compared 79 original JPEGs and read the matching phase, hand-depth, and ownership receipts. The prior full-cast audit supplies the baseline at production commit `25a9e4c3bb5a224aba3801ac6a59ae1224c96bd7`. The later evidence is under `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-repair-work`. The folders `depth-final` and `fixture-v3` pin `app.js` to `02cfa159a11a20821a2ca3df2081ec04cf9c47e98bf554564e68f983981665f6` and `8924dab4bcf6addedbf995005e08e23b3ecdd47bf58200154b920b02bd883829` respectively. The `fixture-final` direct-review and Atlas dispatch captures pin it to `95e56c954e12161a9201d672d429eaaebae15e3a10a0e3314917ebf57ebcc80f`.

| Check | Evidence and independent result |
| --- | --- |
| Carrier depth switch | Pass on the abrupt compositing loss. On the early split captures, Pixel and Nexus keep their arm silhouette over `0848→0849` and `0896→0897`, Atlas over `0876→0877` and `0924→0925`, and C-3PO over `0864→0865` and `0912→0913`. On exact final Atlas dispatch, `0645→0646` and `0693→0694` also pass. The arm stays in frame and appears continuous through each switch. |
| Atlas optic clearance during retrieval | Remaining projection overlap, high confidence. Atlas's own forearm masks the lower/right portion of the optic during withdrawal and the held carrier masks it on emergence. Visible in exact final `fixture-final/atlas/dispatch/0645.jpg`, `0646.jpg`, `0693.jpg`, and `0694.jpg`. The neighboring early split frames `0876–0879` and `0924–0926` corroborate it. Clear the optic on the next pass if the alternate reach can keep the depth transfer continuous. A projected overlap by itself cannot establish solid interpenetration. |
| Atlas and C-3PO intake | Pass on visible clearance. In both `fixture-v3/*/split` routes, `0105`, `0137`, `0148`, and `0160` show the fingers approach the sheet edge from inside the opening and move with the sheet on pickup. Compare original `*/work-split/0039.jpg`, where the approach ran alongside or across the opaque facing before pickup. |
| Side-note stamp and split review tray | Pass on fixture clearance and contact. In both casts, split `0700` and `0707` put the stamp on the note with the arm inside of the outlet profile. Atlas `0842`, `0853→0854`, and `0861`, and C-3PO `0830`, `0841→0842`, and `0849` show the note seat and hand release. Atlas's upper forearm crowds the lower optic rim near `0853–0861`. |
| Direct review | Both exact final routes clear the tray walls and outbound housing. Atlas's hand acquires the page after `0345/0362/0368`, and the engaged paper and hand clear the optic at the `0388` inward swivel. At `0414` and the `0428–0433` seat and release, the inward arm approaches the lower shell and overlaps its contour in projection. The iris and paper stay legible. C-3PO `0368`, `0409`, `0416→0417`, and `0427` show a clear progression from mat to tray. Original review `0118` and `0134` show the longer arm path and outlet conflict. |
| Outbound capsule seating | Pass in the sampled `fixture-v3` paths. Atlas `1204/1230/1266/1272/1279` and C-3PO `1192/1213/1242/1245/1252` show the carrier move with the fingers, settle in the outlet mouth, and remain as the grip opens. Original split `0401` shows the former exterior approach. |

The dense pairs verify visible continuity directly at the affected layer switches. The remaining fixture samples verify the listed poses, with finite coverage between samples. The depth and first full split fixture verdicts apply to their recorded pins. The direct-review and Atlas dispatch verdicts apply to the later exact app pin.

## C-3PO approval articulation review

At cast rig SHA-256 `a043a44fd2601ed92f988081edc27f2e6ab643cdbb6dbd11b30c33a3e03cb894`, I inspected the directly matched originals in `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-repair-rig/aureus-approval/final`, including `thumb-0480/0640/0992/1632/2304/2528/2848.jpg` in both variants. The longer thumb has a clearer silhouette in the `1632` crop. At full scene scale, its angle and dark background still make the overall hand read as fingers down. Approval legibility remains partial at this pin. The matching `2848` originals retain the outturned elbows and settled hands. The `work-0102/0133/0188.jpg` pairs preserve the sampled counterhand, pen, and stamp poses. This is a non-author visual judgment of the cast-rig change. I authored the unchanged decorative gesture target used by that capture.

## Rear retirement cleanup on disposal

Public preview disposal now invokes existing rear cleanup before removing the life layers. The same cleanup releases active rear audio when needed and removes any vehicle retirement node held directly by the office layer. Guarding repeated disposal still happens before cleanup, and the animation schedule is unchanged. Updated `living-workshop.mjs` SHA-256 `efb89bcbf0756e1c9fb876b6b19f021f1b80fe5cc16ba1396e5dca9f37818fa3`. The twelve focused Node tests passed. Independent reproduction of the original cart interruption is tracked separately.

The capsule reviewer independently passed the original cart reproduction and the cleaner equivalent at this exact source pin. Public disposal cleared the retiring vehicle immediately and at 2400 ms. Standalone renderer checks covered active disposal, interrupted disposal, and repeated disposal. Active audio was cancelled and audio already cancelled on interruption did not replay. Receipt `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-repair-work/b-acceptance/after/receipt.json`, SHA-256 `a3b02d60135cebe547df51348aa9217e47986ce82be7c917722537d0f2c9d6a9`. Browser reported zero errors.


### C-3PO approval wrist-roll follow-up

The wrist-roll revision at cast rig SHA-256 `d579e8a07281ec7c80dfe37e5483cfd40533d25570cca0aea342acd06744a571` passes the approval silhouette check and supersedes the earlier partial verdict above. At scene scale, the curled fingers point sideways and the raised thumb forms a separate upright silhouette at `thumb-0480.jpg`, `thumb-0640.jpg`, and `thumb-1632.jpg`. The reflection and chest backdrop still make the gesture subtle. `thumb-2304.jpg` and `thumb-2528.jpg` show the fingers returning toward the original neutral pose. The matched `thumb-2848.jpg` originals preserve the visible elbows-out stance. The matched `work-0102.jpg` and `work-0133.jpg` pairs preserve the sampled sheet and pen contact. Evidence is in `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-repair-rig/aureus-approval/wrist-final`, with source and frames in `receipt.json` SHA-256 `55f1bc36c5f56b455f395d5f11955af7238a4290c0788fcd12351d5fccdfd0b8`. I visually checked the whole scene originals at the recorded checkpoints.


## Frozen visual recheck at 302248f

I verified the full-cast audit at production commit `302248f8cb209a9e28ab67ad805517b4fbc9a6f1` under `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-qualified-repairs/full-cast`. Its `audit.json` SHA-256 is `61e38af5645b49d93de71b99c1a7c788b985065f5da36578d17b5ab64e73911c`. The audit records 72 cases, 1,580 original JPEGs, 63 served source hashes, strict depth replay, and zero capture errors. It served the same final `app.js`, `cast-rig.js`, and `living-workshop.mjs` hashes recorded above. I inspected 54 frozen originals and eight baseline originals in this recheck, verified all 62 image hashes against their receipts, and checked phase, ownership, depth, and final facts across all 12 work receipts.

| Finding | Frozen pixel evidence and result |
| --- | --- |
| V01 carrier depth | Pass on the abrupt hand and forearm cut. Pixel and Nexus `work-split/0282→0283` and `0298→0299`, Atlas `0291→0292` and `0307→0308`, and C-3PO `0287→0288` and `0303→0304` straddle the front/behind and behind/front changes. The hand and lower arm remain visible through both switches on each cast. Atlas `0298` shows plausible storage occlusion at the desk. Its forearm and capsule still mask part of the optic during the two switches. |
| V02 intake | Pass on the prior visible severing at the intake facing. In Atlas and C-3PO `work-split/0042` and `0049`, the approaching limb follows the opening and the fingers reach the paper edge while the forearm stays legible. |
| V03 note stamping and review | Pass on sampled outlet clearance, stamp contact, and paper placement. Both `work-split/0233` originals show the press inside the outlet edge. The seated sheet is steady across Atlas split `0284→0285` and C-3PO `0280→0281`. C-3PO direct `0127` and `0138→0139` give a clear pickup and release. Atlas now approaches the review tray on the inner side of the outlet. The arm silhouette remains partial at the tray seat on both routes. |
| V04 Atlas holding-area set-down | Pass on the original tabletop-edge gap. The upper link stops at the desk edge in baseline `atlas/work-local/0226` and `0227`, above the detached foreground elbow. In frozen `0225` and `0232→0233`, the link visibly connects into the elbow over bare tabletop and the page stays steady at release. The earlier work-mat lowering samples `0079`, `0086`, and `0090→0091`, plus direct-review `0065→0066`, also show a stable placement. |
| V05 outbound seat | Pass on the sampled handoff. Atlas `work-split/0423→0424` and C-3PO `0414→0415` show the carrier supported inside the mouth as ownership clears, with the arms visually connected and routed around the rim. |
| C-3PO approval | Final `aureus/decor-thumbs/0000–0002` show the sideways fist and separate raised thumb. `0003` releases toward `0004` elbows-out rest. The whole-scene visibility agrees with the independent wrist-roll comparison above. |

The work stills include the observed motion boundaries at 96 ms cadence. The earlier 32 ms focused pairs corroborate the passing depth transitions. Clearance judgments apply to the sampled viewpoints in one mapped room per cast. This verdict applies to the frozen visual evidence.

### Atlas tray arm silhouette reconciliation

A second reviewer flagged the arm at Atlas direct-review seating. I rechecked frozen `work-review/0123`, `0128`, `0142–0144`, and `0160` at full size, revisited the split `0284→0285` originals, and compared baseline direct `0133→0134`. In the original route, the outlet interrupts the visible shoulder-to-elbow path. In the frozen direct and split seats, the outer shoulder arc stays visible but the shell masks the intervening upper link. The foreground elbow appears to emerge from the lower optic rim. The approach at `0128` and the return at `0160` show a connected chain. At `0142–0144`, the receipts retain the front arm depth and inward elbow while sheet ownership clears, with the shoulder near (1070, 360) and elbow near (957, 516) in scene coordinates. This is a sustained silhouette interruption at the inward seating pose. The tray clearance and release checks pass at the same sampled poses.


## Frozen desk toy lifecycle review

At production commit `302248f8cb209a9e28ab67ad805517b4fbc9a6f1`, I examined 35 original JPEGs in `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-qualified-repairs/a-desk`. I read its `receipt.json` at SHA-256 `07255e35550c3b935f013628adbe562fab6257a57e51ac054c25346397089393`, matched the core served source hashes against the frozen full-cast audit, and verified all 61 JPEG hashes.

| Cast and material | Whole sequence inspected at scene scale |
| --- | --- |
| Pixel, bright original | `pixel-desk-top-*.jpg` shows the hand cross behind the desktop, bring the top back in its fingers, and place it to the right of the keyboard. The same hand returns it behind the desk and comes back empty. `pixel-desk-keepsake-use.jpg` shows the duck supported in the raised hand. |
| Nexus, study maple | `nexus-desk-keepsake-*.jpg` shows the reach disappear behind the desk edge, the small duck lift and stay with the fingers, then the empty hand reappear and settle. `nexus-desk-top-use.jpg` shows the top seated off the keyboard. |
| Atlas, observatory slate | `atlas-desk-top-*.jpg` shows a connected arm through the hidden reach, lift, supported play, and return. The tiny top sits partly behind the fingers during lift and return. It reads clearly on the surface in use. `atlas-desk-keepsake-use.jpg` shows a separate duck silhouette against the raised grip. |
| C-3PO, conservatory maple | `aureus-desk-keepsake-*.jpg` shows the duck rise from storage, stay against the grip during use and return, and disappear before the hand settles back to elbows-out rest. `aureus-desk-top-use.jpg` shows the top supported beside the keyboard. |

The eight geometry traces independently show storage ownership during the hidden reach and grasp, hand ownership on lift and return, desk support during top play, and hand support during duck inspection. All eight finish with zero prop nodes, zero shadows, and the interaction disabled. `keyboard-keepsake-focus.jpg` shows visible focus at the duck. The receipt records accessible object-specific names and target alignment in ordinary, wide Cinema, and narrow views. `work-interrupt-stow.jpg` shows the hand pick up the top to clear the work area. All 12 interruption and cleanup checks passed in the receipt. Natural top, duck, and wrist-check discoveries each qualified once in view, persisted after reload, and preserved work receipts.

I observed no new desk-prop presentation defect in the sampled originals. Hidden grasp contact, later teardown, and discovery persistence rely on the geometry and interaction receipts. The capture used 32 ms controlled animation frames with muted output. The Atlas review-tray upper-link limitation remains documented separately in the frozen work check.


## Atlas tray continuity follow-up

**Pass at app.js SHA-256 `58913abe9a5bb7b435805f2277ae7348da5ae2742e49aac33b3b8325c081c030`.** I compared 24 candidate originals from `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-repair-work/atlas-tray-visibility-v1/atlas` with four frozen originals at commit `302248f8cb209a9e28ab67ad805517b4fbc9a6f1`. All 28 JPEG hashes matched their receipts. Both candidate browser audits served the exact app hash and recorded zero errors. This follow-up resolves the Atlas review-tray upper-link limitation recorded above.

- Split route `0814`, `0818`, `0830`, `0842`, and `0850` show a readable shoulder-to-elbow chain as the note approaches and descends. The upper link stays legible beside the shell and clears the outlet. The note is flat and stable across `0853→0854` as hand ownership clears, and the elbow remains connected in `0858` and `0861–0864`. `1369` shows clean settled hands and the note still in the tray. Its `split/receipt.json` SHA-256 is `c5323bd6a79c401d7f67641d456163a3beff2354e2182f982bf7a8a25713a959`.
- Direct route `0385`, `0393`, `0405`, `0417`, and `0425` show the visible link through approach and descent. `0429→0430` holds the sheet flat across release, with the shoulder connected to the outer elbow and the optic clear. `0449` and `0469` keep the arm connected while it withdraws. `0498` shows the final empty hands and seated sheet. Its `review/receipt.json` SHA-256 is `539fad6a725ca1a0713c96e351bf146847628571d04e99abf94b0271fcec48d2`.
- Frozen `atlas/work-split/0284.jpg` and `atlas/work-review/0142.jpg` show the earlier gap where the shell masks the upper link and the elbow appears to start at the optic rim. The same optic is clear at both new tray seats. The arm can still overlap the shell during the later carrier reach, as shown in candidate `split/0868.jpg` and frozen `atlas/work-split/0289.jpg`. Those frames are 192 ms into the subsequent retrieval phase.

The receipts retain front arm depth across both 32 ms release pairs and record the intended terminal work facts with empty held sets. This is a non-author visual pass at the sampled approach, seat, release, withdrawal, and rest checkpoints.
