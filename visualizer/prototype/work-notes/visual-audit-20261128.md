# Full-cast visual audit — capture complete; independent review recorded

Update on the owner's retry: three native GPT-6.2 Sol XHigh reviewers launched successfully and each saved findings in this repo. [Reconciled review, reports and repair checkpoint](visual-audit-review-20261128.md). The earlier unavailable/OPEN language below records the capture-only checkpoint; independent review is now complete, confirmed repairs and the owner's added desk-pop ceiling effect are in progress.

## Reproduction
The actual assembled Chromium viewer is driven through public controls under a controlled presentation clock. The harness inventories work phases at 96 ms, repeats at the same cadence, captures planned phase positions plus actual phase entries/grip changes and retains the actual per-frame state. A replay mismatch is a triage fact, not an inferred screenshot label. Quick mode exercises split, local and flagged review, plus every 14 office-preview option and a long explicit idle episode, for each of four robots. Full mode additionally includes standalone dispatch and denser decorative samples. The split outcome covers shared capsule loading and outbound motion in quick mode.

Tools: `qa/visual-audit.mjs`, `qa/visual-audit-sheets.py`, `qa/visual-audit-review.py`. Example from visualizer/prototype (point PLAYWRIGHT_MODULE to an installed Playwright module if needed):

```sh
node qa/visual-audit.mjs /path/to/new-audit --quick
python3 qa/visual-audit-sheets.py /path/to/new-audit
python3 qa/visual-audit-review.py /path/to/new-audit
node qa/visual-audit.mjs /path/to/targeted-audit --cast=atlas --action=work-split
```

Current program commits: `689a6d31914887a058e0579f321bd818e3b6ebd5` (executed capture logic); `3d6a66a8427b20a03f6b3b1d188bce4611cac5bc` (filtered rerun and gallery, targeted Aureus wrist-check smoke passed). Served source pinned to Git `25a9e4c3bb5a224aba3801ac6a59ae1224c96bd7`; 62/62 served source hashes match. It inherits the owner-feedback runtime `0c137335e33e05548dd858afa8629903f2afbd98` unchanged.

## Executed run
- MacBook Air: `/Users/rickkaplan/agent-visualizer-visual-audits/20261128-full-cast/`; open index.html locally.
- 72 completed cases, 1,576 original JPEG captures, all 1,576 file hashes verified; 189.256 seconds capture time; zero browser errors.
- 344 ordered scene/detail contact sheets and 29 cross-cast split-work phase comparisons.
- Per-frame actual pose, anchors, held props, projected prop contact residuals, visible props, cast link extension where exposed, phase and factual totals. Numerical contact residual does not establish visible finger contact or absence of clipping.
- Original images and large review gallery remain on the Mac rather than inflating the Git branch (~475 MB total). Repo retains the reproducible tooling and this receipt.
- Controlled time and finite screenshots are not native-time playback or every rendered frame. Quick run used one registered room per cast, did not separately execute standalone dispatch, and did not cover every cosmetic permutation/interrupt or live source. No new runtime changes.

## Author visual spot review / concrete triage
These are evidence-backed observations or candidates, NOT independent findings, and do not justify a blanket PASS.

1. Shared intake lateral travel: pixel/work-split/0047.jpg and aureus/work-split/0047.jpg visibly shift robot and chair far toward intake. All four share maximum body shift 280 scene px. Assess whether a smaller lean/turn, revised reach or alternate-arm plan is more realistic. C-3PO's viewer-left forearm appears to pass over the intake housing edge; inspect adjacent originals for occlusion/clearance. Do not simply swap hand labels.
2. Atlas capsule/optic: atlas/work-split/0298.jpg shows held carrier and fingers crossing in front of the lower optic during lift-to-cap transition. Inspect neighboring frames and consider a lower or offset lift if it remains inside reach. 0360.jpg shows close overlapping hands and capsule at packing; inspect grip readability.
3. Nexus cap removal: nexus/work-split/0310.jpg records projected left link extension 1.131 (13.1%). Grip registration is exact numerically but the long reach deserves anatomy scrutiny.
4. C-3PO cap closure: aureus/work-split/0382.jpg shows crossed foreground forearms with the lower hand near the pen; projected link extension 1.035. Inspect actual occlusion, wrist orientation and prop clearance. Writing frame 0133.jpg shows pen and both hands close together; inspect finger closure and nib visibility at full size.
5. Atlas outlet: atlas/work-split/0409.jpg shows arm, fingers, capsule and outlet rim overlapping. Check layer ordering and whether the capsule actually seats in the mouth before release.
6. No visual claim is made for unseen frames. No repair was applied during the audit.

## Independent three-reviewer handoff
Native Sol XHigh spawning was unavailable in this ChatGPT session (0/3 launched, no substitute). When available launch three native GPT-6.2 Sol XHigh agents, independently and in parallel. Use the full-res photos, not merely contact sheets or pose math. Lead reconciles findings only after independent reports. Each finding must include robot, action, actual stage, frame filename(s), symptom, severity, confidence and suggested correction. Report passes and uncertainty too.

- Reviewer 1: all four robots, intake/reach/read/lay, pen pickup/writing/return, stamp and local/review placement. Examine ownership-transition frames and both full scene and detail sheets.
- Reviewer 2: all four robots, carrier retrieval/open/roll/load/cap/dispatch/tube travel, arm/fixture collision, occlusion, finger/prop contact, gaze, and projected limb distortion. Review alternate-arm feasibility without implementing it yet.
- Reviewer 3: all four robots, idle, sleep/wake, gestures, celebrations, desk items, colleague/cleaner/cart routines; visual continuity, physical credibility, collisions and proportions. Also independently sample high-risk work transitions from reviewers 1/2 before reading their findings.

Then reconcile a defect ledger; repair confirmed issues with exclusive file ownership, rerun only affected captures first, obtain non-author before/after visual verification, repeat regression and source-pinned full audit. Do not conflate successful screenshots with visual approval. Package B remains HOLD for independent review; no C/D, main integration, remote promotion, or changes to the user's existing worktree.
