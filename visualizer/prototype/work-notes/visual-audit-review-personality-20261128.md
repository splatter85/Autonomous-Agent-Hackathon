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
