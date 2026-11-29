# Package D — D2/P40 and combined D3 engineering qualification

Date: November 29, 2026 (America/Chicago). **Package D engineering PASS: D2/P40 complete and D1+D2 qualified together in D3.** Git publication and native filing have separate readback receipts.

All implementation, integration and qualification ran on Windows Splatter using Remote Desktop Commander. Repository: `splatter85/Autonomous-Agent-Hackathon`. Worktree: `C:\Users\splat\source\repos\autonomous-agent-hackathon-visualizer-polish-20261128`. Branch: `work/agent-visualizer-polish-small-20261128`. Pickup: `8c11f762b26dd43974dfa32fdf498b1fee739c7d`. Frozen production: **`900276b04b60e148d2acfbd8a57165160c999730`**.

A/B/C and the existing D1 implementation were retained. The [D1 closeout](polish-d1-closeout.md) remains the original qualification for P34; this delivery adds P40 and checks both together. [Evidence index](../evidence/polish-d3/README.md) separates the tested source, harnesses, media and final delivery receipts.

## Delivered interactions

Six native HTML controls sit on the office's physical status surfaces and open the existing Work reader:

| Physical control | Reader behavior |
| --- | --- |
| Pending plaque below Intake | Shows pending Worker submissions separately from cumulative received work, with accepted named records. |
| Completed counter | Shows independently evidenced completion, including explicit totals without named items. |
| Dispatch outlet | Shows dispatched transfer identities and accepted work associations. A snapshot-only transfer can remain unbound. Delivery does not imply dispatch. |
| Needs review plaque | Shows unresolved review slips in their own identity namespace. |
| Director | Shows only that role's accepted activity, quality and original field position. |
| Continuity | Shows its independent accepted activity, quality and original field position. |

Inactive role boards have restrained engraved names; the pre-existing current-activity lighting retains its meaning. Dispatch has a small plate on the lower outlet base. The original raster artwork, anatomy, joints and choreography are unchanged.

The Work panel offers a native Show selector, All work and Return to workstation. The header's Work details button provides the same entry when a closeup crops a physical indicator. Inspection in Cinema reveals the reader below the scene without changing the saved Cinema preference. Escape or Return restores the latest external opener; another Escape uses the original Cinema exit. Native selector arrow keys retain their focus.

D1's physical-target safeguards hold the actual transform through mouse/touch press and keyboard activation. Controls reproject using the rendered SVG matrix after camera changes and layout resize. Off-crop fixtures do not acquire relocated buttons over the robot. Normal inspected layouts have at least 44-pixel touch areas with no overlapping rectangles. Opening the reader returns the camera wide and suppresses new automatic visits until the inspection ends.

The same accepted source feeds both normal and selected Work views. Filtering occurs before 50-row paging; expanded details keep the existing 20-line cap and exact overflow count. Source/run/worker/queue identity and original field positions remain visible. Known empty, unavailable, stale and unnamed totals are different states. Inspection writes no work fact, role activity, observation cursor, command or discovery. The no-new-sound conclusion is supported by the code path; this slice adds no audio qualification.

## Team and independent review

Three additional native `gpt-6.2-astra` agents at `ultra` were available and used. All independently critiqued the source and interaction design before implementation. Root owned app/HTML/CSS/scene/geometry integration and all Git/native-record writes. The projection author owned the pure Work selector and its tests; a second helper owned input/source QA; the third owned rendered/native/performance evidence. File ownership and the shared contract were recorded before execution.

The projection author then independently reproduced and retested the lead's UI defects, compared original All-work behavior, and inspected actual new images. The input reviewer independently exercised the repaired UI and inspected native video-derived evidence. The media author inspected current controlled/affordance/native samples; the other two helpers and root scrutinized those results independently. The [projection](polish-d2-projection.md), [input](polish-d2-qa.md), [visual](polish-d3-visual.md) and [root image](polish-d-root-review.md) reports identify their actual reviewed scope.

## Verification

| Area | Result |
| --- | --- |
| Unit suite | 213/213 pass: 205 inherited tests and eight new physical-source projection regressions. |
| All-work preservation | 27 direct projection comparisons against the immutable pickup match; title and expansion behavior also match. |
| D2 browser | Eleven groups, 20 structured results and eight final PNGs; two supplemental input/layout groups. Zero unexpected browser errors. |
| Input intersections | 36 distinct routes: six physical indicators × mouse, Enter and trusted emulated touch × normal and manual Cinema. Space, Tab, Return, Escape and native selector arrows also exercised. |
| Responsive | Actual 390 × 844 PNG and trusted touch; 320 × 740 and 667 × 375 geometry/overflow checks. No overlap or horizontal overflow in those layouts. |
| Source state | Authored local/split work; current, stale, absent and total-only saved cuts; bound/unbound dispatch; namespace collisions; paging beyond the first 50 records; maintained fixture update and rejected-cut retention. |
| D1 combined regression | Existing six lifecycle/mobile checks plus four original defect regressions pass on final source. Only the deliberately failed artwork request returns 404. |
| Controlled visuals | Nine sequences / 45 original rendered positions, including all four robots and ordinary/extended work, desk and window camera visits; 16 boundary checks. |
| Physical appearance | Sixteen rest/pre-hover/hover/keyboard-return captures across four robot/room combinations. Repaired hover preserves 94.15–94.94% of interior luminance variation in the matched samples. |
| Native media | Four silent 1440 × 900 VP8 recordings with 435 camera/rectangle trace changes. Twenty calibrated decoded phase samples and 32 additional motion samples reviewed. |
| Source integrity | All 67 unique served input/edge resources match raw Git blobs at the production pin. Controlled/affordance runs each bind 68 served resources to the same pin. Native recordings retain their own complete source maps. |

The native holds measure Pixel 1.50x, Sonny 1.44x, Atlas 1.55x and C-3PO 1.23x; all return to exact 1.00x wide. Pixel retains a settled single face, both hands and paper. Sonny's fingers retain the keepsake. Atlas's low optic, wrist action and bilateral elbow arcs remain visible. C-3PO's shallower environmental framing retains head, hands, plates and glazing. The butterfly remains subtle at contact-sheet scale. Decoded media timestamps are calibrated from actual frame geometry, not assumed browser/video clock equivalence.

## Repairs

Four product findings are closed with independent reproduction or verification: restoring the latest physical/header opener; retaining keyboard focus during native select changes; preserving qualified role summaries in All work; and correcting inherited hover specificity that obscured fixtures and the existing desk-object button. The [defect ledger](polish-d2-defects.md) retains causes and verification.

Evidence-only corrections preserved their original attempts: waiting for an actually transformed enter frame, capturing mobile images with native CDP at verified dimensions, and waiting for the first wide native trace sample before an immediately admitted wrist action. These did not require production changes or rewritten original receipts.

## Same-machine performance

Twenty-four unrecorded ABBA windows compare immutable B/C `e1e17ee0df071a55c2392aa8092db85de3897df5` and D1 `e949f395d94d4e6e2480f21168985d2266be42d3` with D production `900276b04b60e148d2acfbd8a57165160c999730` on Splatter. Chromium 147.0.7727.15 uses fresh contexts, a 1440 × 900 viewport, matching cast and seed. Three scenarios cover programmatic existing-ledger row toggles, the opening six seconds of authored work, and a nine-second armed duck/camera visit.

All 10,104 sampled intervals (168.393 seconds) yield about 60.002–60.003 FPS, p95 16.7–16.8 ms, maximum 16.8 ms, and zero intervals above 25 ms. Independent recomputation of every row and pooled pair found no arithmetic discrepancy.

| Baseline and workload | Browser task ms/interval: baseline → D | Browser script ms/interval: baseline → D | Cropped samples: baseline → D |
| --- | --- | --- | --- |
| B/C, saved ledger | 0.695 → 0.693 | 0.182 → 0.196 | 0 → 0 |
| B/C, opening authored work | 1.477 → 1.614 | 0.480 → 0.527 | 0 → 0 |
| B/C, duck/camera | 1.246 → 1.628 | 0.411 → 0.457 | 0 → 490 |
| D1, saved ledger | 0.703 → 0.720 | 0.203 → 0.212 | 0 → 0 |
| D1, opening authored work | 1.578 → 1.577 | 0.533 → 0.533 | 0 → 0 |
| D1, duck/camera | 1.515 → 1.699 | 0.439 → 0.460 | 490 → 490 |

No frame-pacing regression was detected in these bounded windows. The duck workload has a measured task-cost increase of **0.382 ms per interval over B/C** and **0.184 ms over D1**; script increases are 0.046 and 0.021 ms respectively. B/C does not have automatic closeups; the D1 comparison includes the same camera visit. Script is part of task time, not additive to it.

Eight trusted physical Completed opens and eight returns took **12.1–14.9 ms** from click capture to the next animation callback, with conventional median **14.05 ms**. All opens focused the Work heading, all returns focused Completed, and saved observations were unchanged. This current-only measurement has no historical physical-control equivalent and does not measure compositor or physical-device latency.

[Raw timings and source hashes](../evidence/polish-d3/performance/performance.json), [paired summary](../evidence/polish-d3/performance/summary.json), and [independent recalculation](../evidence/polish-d2/qa/performance-review.json) retain the evidence. FPS uses intervals over first-to-last timestamp duration; percentiles use nearest rank; task/script costs are weighted by sampled interval count. The CDP numerator brackets action setup as well as the rAF window. Raw pre/post CDP counters were not retained, so arithmetic verification starts from the supplied per-run costs and verifies conversion in the harness. Two runs per version per scenario are descriptive, not statistical significance, endurance, whole-machine CPU, GPU, energy, long-run memory or subjective-fatigue qualification.

## Delivery and preserved boundaries

The 151 pre-existing untracked files were individually hashed and remain unchanged. The concurrent Builder checkout was read only for its initial identity; no Builder file, branch, runtime or role contract was changed by this work. Root alone commits and publishes the isolated polish branch. Main integration and C21 remain unexecuted.

The native parent `agent-visualizer` remains active with unknown overall effort; Package D is a polish-local completion, not a new native stage or completion of the whole campaign. Native filing, exact RAM retrieval and Git publication have separate receipts in the evidence packet.

Actual ETHOS producer/destination qualification, physical device and screen-reader speech checks, owner listening/fatigue and final acceptance remain separate. Imported and maintained authored fixtures are not a live producer. BFCache tests dispatch lifecycle handlers rather than claiming an actual browser-cache traversal. Native image review covers encoded samples and traces; no uninterrupted human video playback or audio audition is claimed.

An analytical stress model at an unusually short 83–85 CSS-pixel painted stage found up to 2.13 pixels of overlap at the outer touch-padding edges, with both fixture centers still accessible. This was not reproduced at the usable phone/landscape viewports tested above; the Work selector remains the alternative at constrained or cropped views. The Intake entry is specifically its Pending plaque, not every pixel of the intake machine or the separate Received counter.

No replay, sandbox activation, shift system, scheduling or unassigned successor was added. Owner acceptance and subsequent C21/main work require their own authorization.
