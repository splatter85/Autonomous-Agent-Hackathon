# D2 physical indicator qualification on Windows Splatter

## Independent design review before implementation

Reviewed against D1 checkpoint `8c11f762b26dd43974dfa32fdf498b1fee739c7d` in the isolated polish worktree. D1's input guard recognized the existing desk-object button and painted prop. Its projection runs after the actual SVG viewBox changes. D2 needs the same order and input ownership for independent physical sources. A transformed target can be visible, clipped, covered by a neighboring 44-pixel target, or missing altogether. A computed CSS coordinate alone cannot prove that a person can hit the intended feature. The browser checks measure real hit testing, keyboard and trusted mobile input.

The original Work list projects separate namespaces for work and unresolved reviews. It uses 50-row pages and authoritative totals can be supplied without identities. Display status can prefer completion over dispatch and delivery. Filtering the first rendered page or matching the row status would lose late rows, invent transfer membership, or equate pending work with received work. A transfer ID can match an unrelated job or review. Role lights report their own states and an inspect action must not start a consultation, change work, create a review, or count a discovery.

The D2 test matrix covers physical mouse, keyboard and coarse-pointer activation, accessible naming and destination focus, return to source, active camera movement, clipped controls, responsive layout, source-specific known empty/unavailable/last-known/total-only facts, and identity collisions beyond the first page. The independently run D3 media and performance package covers all four robots and the same-PC B/C comparison.

## Qualification outcome

Qualified production source `900276b04b60e148d2acfbd8a57165160c999730` on Windows Splatter in headless Chromium 147.0.7727.15. The primary run tested working-tree bytes before this commit. All 67 unique served resources across the four final receipts matched the raw Git blobs at the frozen commit byte for byte, without line-ending conversion. The four retained historical receipt hashes also matched their original archived files. The follow-up ran at the exact committed source. The source-serving harness records raw bytes separately from the Git revision at launch. [Primary browser receipt](../evidence/polish-d2/qa/qualification.json) · [Final input boundaries](../evidence/polish-d2/qa/input-boundaries.json) · [Integrity and historical attempts](../evidence/polish-d2/qa/integrity.json)

The consolidated 11 groups passed in 17.82 seconds, producing 20 structured results and eight viewport PNGs. The supplementary two-group run passed in 3.42 seconds and added the complete six-target desktop and mobile Cinema intersections plus 320-pixel portrait and narrow landscape checks. The tests produced zero unexpected browser errors.

| Checks | Observed result |
| --- | --- |
| Pixel, Sonny, Atlas and C-3PO at 1440 × 900 | All 24 target centers matched the painted geometry within two CSS pixels. Native hit testing reached the corresponding button at each actual artwork center. |
| Keyboard and mouse | All six native buttons appeared as unique Tab stops with a visible outline. Each opened the correct Work facet by mouse and by Enter in normal and Cinema views. Space opened the focused target. Escape returned focus to the latest external opener. Native select arrows retained focus through successive changes. |
| 390 × 844 coarse pointer | All six genuine Chromium touch clicks activated once in normal layout and all six in Cinema. Keyboard re-open and return also passed in mobile Cinema. All targets measured at least 44 × 44 CSS pixels. Clamping at the upper edge moved the largest touch-area center by 9.49 pixels while keeping its engraved center inside the correct control. No target rectangles overlapped. |
| 320 × 740 and 667 × 375 coarse layouts | No pair overlapped and no page overflowed horizontally. All six smaller portrait targets measured 44 × 44. Landscape targets measured 62.91–81.41 pixels wide and 44 high. |
| Cinematic crop and interrupt | A real camera hold cropped physical targets and kept them out of the hit surface. Work details still exposed the same sources through the selector. A pressed moving target stayed under the pointer through 192 ms of controlled animation. One release opened Work and restored wide. Dragging away released the camera without opening the panel. |
| Demo source | Completed local and split routes retained two receipts, two completions, one dispatch, one delivery and one unresolved note. Neither role acquired a work row. |
| Saved observations | The intake view paged 57 distinct receipts and one pending-only identity as 50 + 8. Completion and review rows with the same text kept separate identities. Bound and unbound dispatch transfers appeared and a delivery-only transfer stayed out. Known-empty, unknown, last-known, totals without IDs, and active/inactive role states stayed distinct. The panel showed source, run, worker, queue and original facet positions. |
| Maintained authored fixture | An already-open review view changed from empty to one named review on an accepted cut. A subsequent rejected cut retained the review with last-known qualification. Inspection did not change recorded work, source facts, visible counts or discoveries in the controlled navigation cases. |

## Independent repairs and evidence corrections

The initial run reproduced lost header focus after a Cinema inspection. The runtime now preserves the latest external opener, retains native select focus on arrow changes, and preserves Cinema while an inspection opens and returns. Reviewed initial screenshots also showed an opaque inherited hover fill covering the Continuity plaque. The repaired six indicators use a 0.06-alpha fill during hover. The existing Sonny desk keepsake now retains its intended 0.08-alpha fill. The corrected saved-source still visibly preserves the plaque lettering. [Visual role inspection](../evidence/polish-d2/qa/saved-last-known-role.png) · [Native keyboard focus](../evidence/polish-d2/qa/keyboard-focused-indicator.png)

Two initial evidence limitations were corrected in the test harness. The first `enter` camera sample can legitimately be exact wide. The activation test now waits for a measured viewBox change. An early Playwright screenshot temporarily restored desktop metrics during a real mobile touch run. All final images use native Chromium capture and verify the encoded PNG width and height against the live viewport. The resulting 390 × 844 image shows the responsive Work panel below the stage. [Verified mobile capture](../evidence/polish-d2/qa/touch-review-panel.png)

Unchanged D1 lifecycle and defect drivers passed on the same final production bytes, six and four checks respectively. Their 61 and 65 served resources independently matched checkout hashes. The failed-artwork test observed only its deliberate 404. BFCache and blur dispatch exercise lifecycle handlers. The tests use Chromium-emulated touch, authored fixture inputs, and a controlled presentation clock. Device hardware, screen-reader speech, a real producer connection, and native frame-time performance are outside these input receipts. [Lifecycle edges](../evidence/polish-d2/qa/d3-lifecycle-edges.json) · [Original D1 defect checks](../evidence/polish-d2/qa/d3-defect-regressions.json)

The complete local D2 archive is `C:\Users\splat\agent-visualizer-visual-audits\polish-d2-20261129`. Final captures are in `qa-combined-01` and `qa-input-boundaries-01`. The exact harness bytes used for both runs are retained beside their receipts. Historical camera-test and mobile-capture attempts remain separately identifiable there.

## Independent review of the D3 native recordings

I inspected the 20 decoded cells in `native-geometry-contact.jpg` and all four supplementary eight-frame sheets from `C:\Users\splat\agent-visualizer-visual-audits\polish-d2-d3-20261129\native\native-02`. The calibrated sheet selects a wide, push, hold, return and settled frame from each source video using encoded presentation timestamps and registration against room geometry. The 32 supplementary samples use requested video seek times. The calibrated sheet SHA-256 is `27b0793a58530d337631ba1ef50a6993ae4d8270d104b2c2e83e34212bb3ad2d`.

| Sequence | Calibrated hold | Visible composition |
| --- | --- | --- |
| Pixel writing | 34.80 s, 1.50× | The single settled eye pair, both hands, sheet and drawn lines remain together. The intake and dispatch fixtures stay at the scene edges. |
| Sonny with duck | 26.80 s, 1.44× | The crown, raised forearm and small yellow keepsake at the fingers remain inside the crop. The opposite hand remains visible near the desk. |
| Atlas wrist check | 22.80 s, 1.55× | The blue optic, raised wrist and both articulated arm arches remain visible. Neither elbow is cut by a side edge. |
| C-3PO window | 24.48 s, 1.23× | The shallow crop keeps the conservatory window structure, both upper role plaques, face and hands. The small window event has low visual prominence at sheet scale. |

All four sequences visibly return to their initial wide composition, measured at 1.00×. I found no additional cast clipping, duplicate face, or fixture obstruction in these reviewed frames. These observations apply to the decoded selections. The retained recordings and native traces carry the continuous timing evidence.
