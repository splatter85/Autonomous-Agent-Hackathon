# C20 defect register

Initial published baseline: `bdc87a2440fb0f05f5d13a0d3911d62a938601dd`; C19 tested runtime: `553296fb34b8d8a57b7b8bff8295b37a9b578755`. Findings come from actual disposable failures or images opened by the reviewers. Historical failures, rejected calibrations and successful reruns retain their own source hashes.

## Confirmed product findings

| ID | Priority | Observed failure | Bounded correction and verification | Disposition |
| --- | --- | --- | --- | --- |
| C20-01 | P2 | Actual slate-desk or nickel-tube HTTP 404 committed the unavailable finish and produced the wrong Bright studio recovery warning. | Runtime author: decode before commit, independent request identity, preserve usable finish, asset-specific warning and safe late-render fallback. Audio/root source review; root opened actual corrected warning. | Fixed in `772670d8aa54e840163539c33cb600433c85f8c7`; fresh Chrome failures/retries preserve facts and recover. |
| C20-02 | P2 | Initial Pixel-body HTTP 404 advertised selecting Pixel while the active Pixel choice was hidden. | Runtime author: keyboard-operable current-artwork Retry, focus restoration, automatic preference preserved and manual choice precedence. Audio caught and author corrected an intermediate automatic-rotation side effect. Root opened corrected Retry. | Fixed in `772670d8aa54e840163539c33cb600433c85f8c7`; fresh Chrome retry/focus/preference verification. |
| C20-03 | P2 | C-3PO held a moving sheet with nearly straight dangling fingers; contact coordinates passed while the grip looked unattached. | Visual author: C-3PO sheet-only articulated pinch, original bearings/contact landmarks and other grips retained. Root/audio independent source and dense native before/after inspection; full 131-test suite. | Fixed in `34af3b3a7b8e615583bcd548f8a0f8774aa4a3cc`. |
| C20-04 | P2 | Split completion created a red-tab review note exactly over the written result; the page appeared to change face and reveal the result when lifted. | Runtime author: stage separate visible desk stationery before intake; approach its real position with a note-only pose. Failed reach, clamped-lean and keyboard-overlap calibrations preserved. Final exposed-desk position (995,569), note-only torso shift128/lean4 under rendered verification. | Fixed in a61fc64. Four exact-source split recordings and independent 80/160 ms samples show the separate note on exposed desk, the inked result still on the mat, and continuous delivery to the holder. |
| C20-05 | P2 | Sonny's hat placement/removal swept the broad foreground forearm across most of the face. | Visual author: change only Sonny's final crown wrist angle160°→60°; preserve crown, timing, reach guards and ownership. Root/runtime/audio opened native placement/removal; center face and opposite eye remain visible, with brief far-eye overlap. | Fixed in a61fc64. Independently reviewed native placement and removal retain legibility of the central face and opposite eye. Far-eye overlap remains. |
| C20-06 | P2 | Conventional party ribbon unfurled at chest height without mouth contact or visible actuation. | Visible opposing pump jaws and turquoise bellows compress under the existing fingers as the ribbon extends; unchanged arm route, cue ownership and facts. Root/runtime/audio opened matched final native images; four49c graph/Stop checks and131 package tests passed. | Fixed in `49c6163f31981b0e672c352dedc6237a2a72ec69`; exact reviewed patch independently adopted after external commit, then isolated delivery. |

## Original failures and repaired sequences

### Asset failures

[Original receipt](../evidence/c20/runtime/a01/chrome/receipt.json), [wrong warning](../evidence/c20/runtime/a01/chrome/desk-warning.png), [unavailable retry](../evidence/c20/runtime/a01/chrome/active-cast-retry.png).

[Source-pinned recovery receipt](../evidence/c20/runtime/final-772670d/chrome/receipt.json), [correct warning](../evidence/c20/runtime/final-772670d/chrome/desk-warning.png), [actionable Retry](../evidence/c20/runtime/final-772670d/chrome/active-cast-message.png). Slate/nickel failures retain maple/copper; successful retry clears the warning without changing factual work. This receipt contains seven successful groups and a separate failed native-visibility harness attempt. It is not an eight-group pass.

### C-3PO pinch

On `772670d8`, [native contact frames](../evidence/c20/visual/attempt-decoded/attempt-record-path-glue/sequence-005.jpg) at5.84–6.56s show the almost straight fingers through contact/lift. The original partial WebM and finalizer error remain distinct from completed cases.

The [before/after contact sheet](../evidence/c20/visual/repair-calibration/c3po-before-after.jpg), [corrected dense contact](../evidence/c20/visual/repair-calibration/native2-decoded/aureus-observatory-dispatch-normal/sequence-005.jpg) and [progressive release](../evidence/c20/visual/repair-calibration/native2-decoded/aureus-observatory-dispatch-normal/sequence-009.jpg) show opposing finger closure, continuous pickup and opening on the desk. The first dirty implementation omitted the required SVG attributes object and failed to mount. Chrome caught the error; the corrected implementation was re-recorded before commit. Reviewers acknowledged that their first source-only review missed it.

### Split stationery

[Original source34af3b3 split](../evidence/c20/visual/pre-note-hat-34af3b3/decoded/aureus-conservatory-split-normal/frames.json) shows the note-face materialization. The original completed page and review identity were factually distinct; the visual transition was defective.

- Calibration1 at(858,674) retained an unreachable pose: native C-3PO stopped after completion, before dispatch/review. [Failed native receipt](../evidence/c20/visual/split-calibration/native/aureus-conservatory-split-normal/receipt.json).
- Calibration2 used lean20°, while the actual driver clamps lean to10°. Numerical reach appeared acceptable, but attachment jumped approximately(+15,-18) scene units. [Rejected painted result](../evidence/c20/runtime/split-calibration-2/receipt.json).
- Calibration3 at(937,569), shift70/lean4 gave all four actual SVG rigs a0.11-scene-unit transfer delta and passed held-note Stop/reset. Its native paper origin was continuous, but the original-resolution [fixed-desk comparison](../evidence/c20/visual/split-calibration/native-comparison/note-1.jpg) exposed keyboard overlap. [Four-cast receipt](../evidence/c20/runtime/split-calibration-3/receipt.json).
- Calibration4 translates the note and torso+58 horizontally, preserving relative reach while moving the sheet onto bare desk. The final four-cast native sequences confirm placement clearance and continuous painted transfer.

### Sonny hat

[Independent native fixed-head sequence](../evidence/c20/runtime/sonny-hat-calibration/fixed-head.jpg) shows lateral approach, crown ownership, withdrawn hand, re-grasp and removal. At63.36–64.24s the near forearm no longer blankets the face; one eye remains partly hidden. At64.56–65.68s the hat stays seated while the hand is clear. At66.56s the same hand returns and carries it away by67.28s. This is a bounded improvement, not a claim that every silhouette is free from overlap.

## Harness and evidence findings, separate from product defects

| ID | Finding | Resolution / boundary |
| --- | --- | --- |
| C20-H1 | Historical matrix demanded a played thought even after hum consumed their shared6-second quiet budget. | Require actual coalesced request plus earlier played thought/hum in the same epoch and interval. Four removed/invalid-witness negative controls fail. Original receipts preserved; audio/root reviewed. |
| C20-H2 | Default Playwright tab/window probes failed to obtain trusted native visibility transitions. | Preserve failures. Separate externally launched Chrome obtained genuine hidden/visible and pagehide events. The first successful hidden interval was only15.5ms; The final-source native visibility test measured 2.6 seconds hidden with trusted restoration and pagehide. |
| C20-H3 | Legacy runner lacked its output parent directory. | Create parent before launch. No execution/pass credited to the setup failure. |
| C20-H4 | RDC stdout misdisplayed middle dots. | Raw UTF-8 contained five correctC2 B7 sequences and no replacement characters. |
| C20-H5 | Native video finalizer called rename on a string returned by Playwright. | Convert to Path. Original WebM/states/error preserved; partial attempt excluded from completed count. |
| C20-H6 | Audio fixture seeded localStorage on two opaque initial blank pages. | Preserve page errors and runner hashes; restrict seeding to authored localhost page and rerun lifecycle. |
| C20-H7 | Sparse80/160ms screenshot alignment could not establish an80ms cue-to-frame limit; full25fps videos contain retained old frames. | Inspect every encoded frame.15 source34af3b3 recordings had37 first-painted-state events above80ms. Three Pixel printer holds165–207ms were personally inspected. A quiet unrecorded native probe found paper DOM mutation+0.20ms and next real RAF39.5–39.6ms, without reproducing the holds. Neither result establishes physical display/speaker latency or a universal decoded-video pass. |
| C20-H8 | Early Sonny alternative-angle comparison spanned an app-note edit without per-variant app hashes. | Preserve as exploratory mixed-source evidence; exact served-source comparison and independently pinned native sequences are required for closure. |

## Retained limits and owner gates

Pixel uses the existing handheld hat fallback; the worn-crown request remains partial. Read-only plausible crown-reach alternatives still missed by93.57 scene units at best against a4-unit contact limit. No speculative limb extension or full renderer replacement was authorized. C-3PO's dark pen shaft is partly obscured by the fingers, though exposed nib contact and marks identify writing. Sonny retains brief far-eye overlap on the crown path. The fixed-camera layered rig cannot establish arbitrary-view volumetric contact.

Six confirmed P2 findings are repaired and independently verified. No confirmed P0/P1 remains. Final counts/source applicability and C21 readiness are recorded in the [consolidated checkpoint](c20-closeout.md). Owner visual acceptance, music preference, physical speaker/headphone listening, fatigue, artwork/name rights clearance, live ETHOS integration and unattended contest completion are not inferred.

## Additional actual-render finding: C20-06

**P2, physical actuation of the party blower; source a61fc64e13aa12c3a1a85e660ff3d617aae1cc92.** Root, visual, runtime and audio independently opened [Sonny's native blower sequence](../evidence/c20/visual/decoration-panels/nexus/blower-native-1.jpg). From 70.88 to 72.00 seconds a conventional curled party ribbon unfurls from the raised palm at chest height. The mouth remains visibly distant, with no separate pump, squeeze or motor explaining the action. The prop is attached to the hand, but attachment alone does not make its actuation convincing.

The original full Sonny local movie and timestamped sheet are preserved. A mouth route was rejected for crossing the throat/shoulder, and an initial bellows outside the fingers looked self-actuating. The final candidate puts a fixed palm jaw opposite a moving pressure plate under the fingers. Green folds compress as the connected ribbon straightens and reopen as it recoils. The final49c commit is byte-identical to the independently reviewed candidate.

[Matched all-cast native sequence](../evidence/c20/visual/blower-native-comparison-49c/all-four-final-native.jpg) · [Paired source/frame/raster receipt](../evidence/c20/visual/blower-native-comparison-49c/receipt.json) · [Actual1× playback](../evidence/c20/visual/blower-native-comparison-49c/playback/receipt.json) · [Four-cast graph/cue/Stop/fact verification](../evidence/c20/audio/final-pump-49c6163/receipt.json).

The lead, runtime and audio independently opened the repaired press/release/Stop images. The visual reviewer played all four final clips to their natural ends at1×. Every cast has one complete plus one interrupted action with unchanged work facts. One-pixel Pixel edge-detection noise is disclosed; independent static registration confirms identical projection and fixed native crops. This closes C20-06 within the layered rig. Partial hand occlusion remains a depth/readability limitation.
