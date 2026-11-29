# Polish-B/C reconciled findings and disposition

Reconciled only after the independent [paper](polish-bc-review-paper-20261129.md), [mechanical](polish-bc-review-mechanical-20261129.md), and [personality](polish-bc-review-comedy-20261129.md) reports were recorded. Production is `e1e17ee0df071a55c2392aa8092db85de3897df5`; executed QA is `70d9266d1b762c7bb0d256bf4d1c4b018526b4a2`. The prior eight B visual/lifecycle repairs remain closed in their original ledger. They are not counted as new work here.

## Repaired production finding

| ID | Character, action, actual phase | Evidence and observed defect | Severity / confidence | Correction and non-author result |
| --- | --- | --- | --- | --- |
| C01 | Pixel fixture; natural `cart-double-take`; `stop` at presentation 205,600 ms | Independent role-only and review-only publications advanced the accepted source cursor to 2 at the unchanged clock, but the cart task and visible node stayed active until 205,632 ms. This is a callback/lifecycle finding: the before/after source-state probe, rather than an isolated still, establishes the one-frame delay. Exact pre-repair source hash and reproduction are in the mechanical report; repaired `probe.json` and `active-audio.json` are retained with the evidence. | P2 / high | Root cancels an active or pending cart in the accepted source callback whenever strict story eligibility is lost, retaining the frame guard. Non-author checks cover both kinds × both source cuts before another RAF, plus two actively sounding cart cuts. The full frozen suite also verifies four same-clock interruptions and six ongoing suppression cases. Closed. |

The first C development suite advanced 1,024 ms before asserting source cleanup and therefore missed C01. That weaker successful receipt remains a development artifact. The amended and final receipts are separate and include the actual immediate assertion. No earlier receipt was relabeled or overwritten.

## Prototype findings resolved by choreography choice

These candidates were compared against qualified B and never promoted as accepted production motion.

| ID | Character, action, actual phase | Actual screenshot reference | Defect / severity / confidence | Disposition |
| --- | --- | --- | --- | --- |
| B-ALT-1 | Atlas, viewer-right intake; acquisition and lift | Paper study `atlas-1.jpg`, `atlas-2.jpg`, with `top/atlas/local/` and `slide/atlas/local/` originals | Far forearm crosses the optic and its proximal bend reads poorly attached. P2 / high. | Retain qualified viewer-left intake. A future alternative needs an optic-clear path with independently visible joint continuity. |
| B-ALT-2 | C-3PO, viewer-right intake; `Reaching for the edge of the sheet` and first lift | Paper study `base/aureus/local/04736.jpg`, `final/aureus/local/05344.jpg`, `05760.jpg`; `aureus-final-1.jpg` | Contact is preserved, but chair travel rises from 180 to 268 scene px and the intake obscures much of the torso. P2 / high. | Retain qualified viewer-left intake. Avoid expanding chair excursion simply to meet an arm label. |
| B-ALT-3 | All four, viewer-left dispatch; `Carrying the closed capsule to the outbound tube` | Capsule study `review-captures/current/pixel/1084.jpg`, `1160.jpg`; `current/nexus/1084.jpg`, `1160.jpg`; `current/atlas/1100.jpg`, `1176.jpg`; `current/aureus/1100.jpg`, `1176.jpg` | Permitted motion cannot seat the capsule. Excessive lean or chair travel crowds the arm/torso into the outlet and can obscure the optic. P2 / high. | Retain qualified viewer-right dispatch in every cast. Supported center handoff was feasible, but it did not make the subsequent reach convincing. |
| B-ALT-4 | Atlas, direct viewer-left dispatch; approach and seated hold | Capsule study `atlas-direct/current/atlas/1106.jpg`, `1131.jpg`, `1184.jpg`; corresponding `atlas-direct-lean5/current/atlas/` originals | An exact projected seat still obscures the blue optic or hides the upper link so the forearm appears to emerge through the shell. P2 / high. | Keep the established near-side route. Numerical contact accuracy is insufficient to override the independent silhouette finding. |

Paper study root: `/Users/rickkaplan/agent-visualizer-visual-audits/20261129-polish-bc-paper/`. Capsule study root: `/Users/rickkaplan/agent-visualizer-visual-audits/20261129-capsule-evaluation/`. The complete source/patch identities and original paths are in the author and independent notes. Early mixed replay captures were moved aside; the final paper capture receipts were rebuilt into disjoint folders and their image hashes checked. They are not interchangeable evidence.

## Accepted low-severity observations and visibility limits

| Character / action | Actual final evidence | Observation and confidence | Decision |
| --- | --- | --- | --- |
| Pixel and Sonny, direct flagged review | `visual/full-cast/{pixel,nexus}/work-review/0324.jpg`, `0400.jpg`, `0465.jpg` | The spare hand stays in its chest-height clearance pose while the active hand stamps and files. P3 / high. The pose is stable and clears the face, active hand and desk. | Retain; it returns to rest normally. A future polish pass may lower the spare hand during this branch after fresh clearance checks. |
| Atlas, carrier storage retrieval/lift | `atlas/work-dispatch/0645.jpg`, `0646.jpg`, `0682.jpg`, `0693.jpg`, `0694.jpg` | Previously qualified partial lower-optic overlap; clears during manipulation and at outbound seat. P3 / high, inherited. | Preserve the qualified route; no regression demonstrated. |
| All cast, duck `squeeze` / `reconsider` | Final duck originals and native strips cited in the personality report | Small prop and fingers hide much of the compression. Pixel's eyes/retry read more broadly than Sonny/Aureus's restrained acting. Low-severity readability limit / high. | Retain the supported grip and small scale. Human preference and muted readability acceptance remain separate. |
| All cast, cart `creep` / `reverse` / `settle` and cleaner travel | Final cart/cleaner originals cited in the personality report | Packages and mast show directional correction; desk hides wheels, floor contact and docking. Atlas masks part of the cart at the far stop. High confidence for visible silhouette only. | Retain fixed camera and original room. Do not claim hidden geometry was visually verified. |
| Pixel hat and legacy coffee scene | `pixel/decor-coffee/0000.jpg`, `0001.jpg`, `0719.jpg`, `0720.jpg`; final hat samples in personality report | Inherited chest-level hat fallback and a visible legacy copier entrance/exit cut. Low severity / high. Renderer unchanged from B. | Document without reopening the qualified campaign. |

Final image paths above are relative to `/Users/rickkaplan/agent-visualizer-visual-audits/20261129-polish-bc-final/` unless a shorter cast path is given, which is under `visual/full-cast/`.

## Qualification-tool limitation

The optional old Node presentation fixture fails before application boot because the DOM mock lacks `prepend`. Independent baseline reproduction and identical source hashes establish that this predates B/C. It is preserved under `evidence/polish-bc/historical-tooling/`. The 193-test package suite and actual-browser qualification pass independently. No passing result is claimed for that legacy command.

The first new benchmark attempt timed out before sample one because its readiness wait used the paused test RAF clock. A QA-only change to numeric 45 ms polling at `cd096526c2342b7c8f4eb9cdb48a16861433705c` allowed the fresh 32-sample run to complete. The failed attempt remains separate. The bounded UI supplement also retained an initial assertion failure that omitted two existing work-row labels; the corrected check matches all three real rows. Neither repair changes product behavior, broadens tolerances, or reclassifies a failed receipt as passing.

## Final reconciliation

No new blocking physical defect remains in the reviewed production samples. C01 is repaired and independently verified. Rejected alternate-arm experiments are archived, not shipped. Low-severity inherited and framing limits are explicitly retained. Geometry, successful capture and metadata integrity supported the three independent image reviews; none were substituted for viewing actual rendered images.
