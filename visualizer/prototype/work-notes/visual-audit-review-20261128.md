# Full-cast independent visual review and repair checkpoint

**Current disposition: all eight reconciled defects are closed in the scoped engineering qualification.** Final production `84c62e1db61b2fe5ac478c86b396002331c5f73c`; final QA `8d626e5b4b24ef30c3f0ecf34d8cc70a1771f929`. [Complete closeout and limits](polish-b-closeout.md). Earlier failed attempts and provisional verdicts below are preserved as history.

## Source and review ownership

Owner retry on 2026-11-28 successfully launched three native `gpt-6.2-sol` agents at `xhigh`: `/root/visual_review_paper`, `/root/visual_review_capsule`, `/root/visual_review_personality`. Root remains sole Git integration owner. The earlier 0/3/unavailable status is superseded; it was not independent review. Each reviewer wrote and read back its own report in this repo. The source under review was checkout `e1162a22852d42e673f78b2171e22d7e5d5b5418`, with runtime unchanged from `0c137335e33e05548dd858afa8629903f2afbd98`. Captures are pinned to `25a9e4c3bb5a224aba3801ac6a59ae1224c96bd7`; the corrected capture harness is `689a6d31914887a058e0579f321bd818e3b6ebd5`. Published A remains `131a18320923a142a9b9e89d87d1c3b8784120ee`.

- [Paper and desk review](visual-audit-review-paper-20261128.md): 62 originals, 26 scene/detail sheets, 16 cross-cast comparisons; separate source-based repair design. First-report SHA256 after design supplement: `bc85d2cae519de2ed13e3b1ad2d9b560a384415b3c1f3cb83b448499991d84cd`.
- [Capsule and dispatch review](visual-audit-review-capsule-20261128.md): 224 original frame views/crops and phase comparisons. First-report SHA256: `2ce978a1315c1d5748f9573f4fb50b2b71eba7d77d0c87caef4ef15d9ec3d7e3`.
- [Personality and props review](visual-audit-review-personality-20261128.md): 68 contact sheets covering 384 idle/decorative frames; 113 original views including 16 work cross-checks. First-report SHA256 after reconciliation: `34d62800d8cbde255791c63186088a0e190ebf53df5e0a48ea796a4efd0e86ef`.

Coverage overlaps; these counts must not be added as unique images. All reviewers disclosed seeing the author's earlier triage in the required handoff note. These are independent non-author reviews, not blinded reviews. They established findings from actual pixels before source checks. Original evidence remains `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-full-cast/`; all 72 cases/1,576 originals and earlier qualification receipts are preserved.

## Reconciled defects — original findings and repair design

| ID | Confirmed visible problem | Key originals (relative to original evidence root) | Disposition |
| --- | --- | --- | --- |
| V01 | All four hands disappear at the foreground-to-storage depth switch without withdrawing; Atlas has a reverse elbow pop during emergence. | All casts `work-split/0278.jpg` → `0279.jpg`; Atlas `0296.jpg` → `0298.jpg`. Second reviewer confirmed less than one pixel wrist/grip travel at the first cut. | Stage withdrawal and emergence before depth transfer; preserve one carrier owner. |
| V02 | Atlas/C-3PO intake arm silhouette is severed by the opaque printer/flange. | Atlas `work-split/0039.jpg`, `0045.jpg`, `0047.jpg`, `0048.jpg`; Aureus `0045.jpg`, `0047.jpg`, `0048.jpg`. | Cast-specific elbow clearance around the housing. |
| V03 | Atlas/C-3PO side-note stamp and review placement intersect the outlet/lip. | Both casts `work-split/0227.jpg`, `0274.jpg`, `0275.jpg`; `work-review/0133.jpg`, `0134.jpg`. | Revise approach/body position while retaining prop contacts and review semantics. |
| V04 | Atlas upper link ends at rear tabletop edge while foreground elbow resumes below it. | `atlas/work-local/0226.jpg`, `0227.jpg`, with `0220.jpg`/`0236.jpg` context. | Narrowly clipped distal upper-link foreground segment over bare tabletop; shoulder and fixtures retain their depth. |
| V05 | Atlas outlet seat and C-3PO early outlet approach cut the upper link at the rim. | Atlas `work-split/0408.jpg`–`0415.jpg`; Aureus `0401.jpg` between `0393.jpg` and `0408.jpg`. | Clear elbow paths first; no global foreground repaint. |
| V06 | Atlas raised desk-pop arm appears detached from the shell/shoulder. | `atlas/decor-desk-pop/0001.jpg`, `0002.jpg`, with `0000.jpg`/`0004.jpg` contrast. | Lower/lateral cast-specific gesture with a visibly connected shoulder. |
| V07 | Approval thumb silhouette reads poorly on Nexus, Atlas and C-3PO. | Each `decor-thumbs/0001.jpg`, `0002.jpg`; Pixel `0002.jpg` is the clear reference. | Cast-specific wrist/pose correction, preserving work grip geometry. |

These are visual qualification defects, not evidence of changed work facts. Ordinary Atlas optic occlusion, Nexus long reach, C-3PO pen readability, conspicuous chair translation and partially hidden vehicles remain separate polish/coverage questions. The paper blower is already a hand-actuated bellows; distance from the mouth is not a confirmed defect. The writing phase includes its landing reach, so an entry-frame hover is not evidence of a failed stroke. Captured sheets flatten, stamps remain legible, review papers settle, capsule loading and upper-glass travel read, idle optics stay registered, and optional desk props clear at sampled rest. Stills do not establish native-time continuity, all room/material combinations, audio or live-source qualification.

## Owner's added ceiling impact and file contracts

The owner explicitly added falling drywall at the fictional desk-pop ceiling hit while asking the three agents to preserve their reports. This bounded addition extends the existing desk-pop event; it does not open Package C/D, replay, sandbox control or main integration. Use the actual rendered muzzle ray to place a localized upper-ceiling impact, a few chips and dust; fully clear the transient group. Reuse the existing event clock, Director, work priority, discovery rules, cancellation and quiet budget. Agreed timing is a 128 ms impact delay after the existing shot. One composed desk-pop sound buffer carries both shot and plaster crack/rattle, retaining the single decorative voice and reservation.

Exclusive production ownership: paper reviewer `cast-rig.js`; capsule reviewer `app.js`; personality reviewer `living-workshop.mjs` and new `ceiling-impact.mjs`/focused helper test; root `sound.js`, shared QA/package configuration and consolidated records. Each agent may append only its own report. Root alone stages, commits or pushes. All source and original artwork/evidence outside the assigned changes remain preserved.

## Qualification boundary

First reviews are complete and saved; repairs and the newly requested effect are IN PROGRESS. Use focused before/after rendered checks during implementation, rotate agents into non-author verification, then freeze the combined source and run one consolidated regression/capture/performance pass. No new PASS, repaired-state test total or publication is claimed by this checkpoint. B remains HOLD and remote A stays intact until combined qualification. Exact result commits and final evidence will be appended here.

## Focused repair handback

All three reviewers have completed their scoped repairs and non-author verification. The all-cast hand/storage depth transfers, Atlas/C-3PO intake and review/outlet routes, Atlas tabletop link, Atlas desk-pop shoulder and all-cast approval gestures passed the focused rendered checks recorded in the individual reports. Final C-3PO approval uses a wrist roll with the original thumb artwork at natural length; the earlier enlarged candidate is superseded. Ordinary Atlas optic occlusion remains a disclosed projection limitation.

V08 was found by the independent B code review: disposing the viewer during a cart/cleaner exit left the retiring vehicle outside its removed rear group. `living-workshop.dispose()` now invokes the existing rear cleanup; public-app and standalone reproductions for both vehicles, repeated disposal and audio cancellation passed non-author verification. `qa/vehicle-disposal.mjs` preserves the regression.

The bounded ceiling effect passed four-cast focused pixel review, work/Stop/reduced/cast/dispose cleanup and a delayed-frame check. It latches the actual rendered shot and impacts 128 ms later, with five chips and four dust puffs. The first 128 ms of the composed sound remain PCM-identical to the prior shot across four rooms, four takes and two sample rates; representative existing cues remain unchanged. These measurements do not establish human speaker audition.

Frozen runtime file SHA256 values before consolidated qualification:

| File | SHA256 |
| --- | --- |
| app.js | `95e56c954e12161a9201d672d429eaaebae15e3a10a0e3314917ebf57ebcc80f` |
| cast-rig.js | `d579e8a07281ec7c80dfe37e5483cfd40533d25570cca0aea342acd06744a571` |
| living-workshop.mjs | `efb89bcbf0756e1c9fb876b6b19f021f1b80fe5cc16ba1396e5dca9f37818fa3` |
| sound.js | `f29a7abe44f692689fc144d07368ae46e477f0060610e40cb63aac3bbebb0a32` |
| ceiling-impact.mjs | `aa869271b3c5657459c8aee886d3930c13065adead02476f5a47bb7200a7a3c2` |

Independent review also hardened the new QA: verify actual event admission and material application, fail on unknown filters or strict depth-census divergence, assert actual incoming work, capture the frame before the impact, record incomplete receipts and close browsers on write failure. The two meaningful ceiling ray tests are included in `npm test`; native A/V timing is checked through the rendered browser instead of a literal constant assertion. Consolidated qualification and publication remain pending.

## First consolidated run — retained findings, not a final PASS

Implementation freeze `302248f8cb209a9e28ab67ad805517b4fbc9a6f1` passed 185/185 unit tests, 72 strict-depth full-cast cases (1,580 originals in 192.719 seconds; 344 contact sheets and 29 cross-cast comparisons), eight focused ceiling/approval cases with ten lifecycle checks (113 images), and the Package A desk checks. All twelve work census/replays had zero phase, ownership and depth differences. The source-pinned outputs remain at `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-qualified-repairs/`.

The A work regression then stopped with an 11.0294 scene-pixel pinch discrepancy in Atlas's split route. Independent source and pixel review identified a QA coordinate-space error: the updated near-edge grip stores a bend-adjusted point in the paper root, but the legacy check sent that point through the flat-face transform again. QA-only correction `229cbf878865d1c5875abb0658fb5fd70678a56f` projects the fixed unbent artwork mark through the actual face CTM and separately checks the held point through the paper-root CTM. Both retain the original strict <0.05 scene-pixel criterion. Paper reviewer approved the independent transform logic; the original failed receipt/log are preserved. No production weakening or tolerance increase.

Final-image scrutiny also reopened V03 for Atlas: direct-review `0142`–`0144` and split `0284`–`0285` at the frozen source hide the upper arm behind the shell, making the foreground elbow appear attached to the lower optic rim. Paper reviewer, personality reviewer and root agree this is a sustained severed-looking silhouette, distinct from ordinary foreground overlap. Sheet support and release pass. A bounded Atlas approach/seat repair is assigned to the app author with subsequent non-author pixel verification. Qualification resumes only after that defect closes; completed unaffected checks will be retained rather than repeating the entire matrix.

## Final repaired-source qualification

V03's Atlas tray follow-up is closed at production `84c62e1db61b2fe5ac478c86b396002331c5f73c` (app SHA256 `58913abe9a5bb7b435805f2277ae7348da5ae2742e49aac33b3b8325c081c030`). Both non-authors inspected and passed the direct and split approach/held/release/withdrawal originals; the personality reviewer additionally verified both true final-rest frames. Root's new 32 ms audit added 236 source-pinned images with strict census/replay agreement; the original full-cast routes remain available for comparison.

The final unit suite passes 185/185; corrected work qualification passes five routes and eight authored source gates, with <0.000135 scene-pixel paper-contact/ownership error. The 26 desk checks, 12 B sequences, cart/cleaner disposal regression, eight native B cues, controlled ceiling/lifecycle checks and four native ceiling/material cases pass. Native setup initially canceled its own asynchronous cast request by dispatching a rotation change afterward; QA-only `8d626e5` orders setup first and preserves all assertions. The failed native attempt is retained.

The isolated 40-sample performance comparison completed with 4,560 native intervals per version, median 16.7 ms, final p95 18.2–18.6ms and zero intervals over 25 ms. The colleague response adds approximately 0.566 ms active task time per frame in the two-run means; no sampled pacing drop. Source and media integrity checks, raw results, selected actual pictures and seven native clips are [archived in the repo](../evidence/visual-audit-repair/README.md). The three agent reports contain their own evidence counts and limitations; counts overlap and are not additive unique reviews.

Original artwork, historical qualification and the original 1,576-image audit are preserved. Remaining fixed-camera/vehicle-floor/Atlas carrier-overlap limits, human audition, actual ETHOS source and the proposed opposite-arm redesign are explicit in the closeout. No general Package C/D, replay, sandbox control or main integration.

Published qualified implementation/evidence result: `e2d21e97167e876658683902d081546bc05e6bf4` on `work/agent-visualizer-polish-small-20261128`; exact remote readback is recorded in the [publication receipt](../evidence/visual-audit-repair/publication.json). Tested production remains `84c62e1db61b2fe5ac478c86b396002331c5f73c`; this result pinning is documentation-only.
