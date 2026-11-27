# Bright workstation scene and props

Owner: Astra scene/props helper. Scope: recovered bright room and chair, fixed camera, desk/near-rim clipping, preview props and visible source indicators. Root owns event acceptance, unique counts and routing. Robot body, arms, head and selectors belong to their assigned helpers.

## Source art

The reference is the original 1536 × 865 8-bit RGB bright-room-intake-role-panels.jpeg, SHA-256 b907612aa28c3250a91790ffc324681e897fb3bce7ea6a79fe16d2dd60af7495. The separate 1672 × 941 RGBA chair is shared-chair-brown-brass.png, SHA-256 4de5eed93e13c081d090036dc3629d4e2ae0e2a61b3a5bdc528162d758eacd31. Both are under assets/recovered-20261127/ in the Agent Visualizer design packet. No source raster edits.

## Scene coordinates

Pixel positions measured visually on the bright reference, with origin at top left. Every layer scales on the same master.

| Surface or feature | Center/reference pixel | Use |
| --- | --- | --- |
| Desk, center rear edge | 768, 529 | Draw torso and chair behind this clipped foreground |
| INTAKE lamp | 390, 496 | Idle unlit, known ordinary green and flagged red |
| Paper tray | 364, 577 | First support after printing |
| Reading pose | 645, 475 | Provisional handoff near robot for calibration |
| Work mat | 708, 648 | Ordinary work and pen |
| Review tray | 1033, 655 | Bounded unresolved stack, eight visible sheets maximum |
| Local result rest | 765, 752 | Completed, awaiting evidenced dispatch |
| Right sending saddle | 1134, 480 | Outbound animation begins on evidenced dispatch or first authoritative delivery only |
| Director sign | 456, 63 | Illuminates only on observed Director activity |
| Continuity sign | 1078, 63 | Independently gated on observed Continuity activity |

## Source-interface discovery

Read the local design packet's WORKFLOW_AND_RENDERING.md, SCENE_AND_ASSETS.md, BUILD_PROMPTS.md, and the local repository path inventory repo_paths.json. The common build brief identifies the APL repository as a design packet and calls for a separately identified contest submission checkout. The index lists ETHOS_CONTEST/contracts/DIRECTOR.md and CONTINUITY.md, rehearsal manifests, result receipts and ETHOS scripts. An index entry establishes file existence in the indexed tree, not an event schema, unique key, active role or current queue membership. This staged checkout contains no verified target runtime adapter. No live runtime or private account lookup was performed. Local previews must own their explicit identities, history and role facts. Production Received, Completed, review membership, send and role state require a verified observer/source for the target entry. All unsupported counters are unknown and the role signs stay dark absent evidence.

## Progress

Room and chair source verified and anchors shared. Scene module placement and browser verification pending.

## Implemented checkpoint

The implementation is in prototype/scene.js. The measured registration and source provenance travel with it in prototype/scene-calibration.json. The two original room copies share a single SVG image definition. The foreground traces the tabletop, printer and outbound fixture silhouettes, while a final set of clipped original tray lips crosses supported props. The robot rig owns the actual chair artwork inside chairLayer. The room module owns a single active page, a single movable pen, a single capsule and the independently persistent review stack. Ink lines, paper edge shading, paper seals, enamel signs and brass capsule details are SVG geometry. No new bitmap is required.

The host owns motion, dispatch gating and visible accessible source text. With no evidence, the module initializes all numeric indicators to an em dash, shuts off the lamp and both signs, and hides the paper/capsule. A known empty is shown as zero. The optional setPen method uses the pen nib as its anchor. No timers are installed.

### Verification

- Node 24.22 syntax check passed for scene.js.
- A local DOM-contract harness exercised initial unknown values, known zero, red flagged with Continuity only, and green with both roles active. A review count of 12 showed 8 sheets and an exact 12 label. Merely setting counters left the outbound capsule hidden.
- Checked explicit visible paper and capsule poses, calibration guide toggling and destruction/removal of the scene root.
- Serialized the actual SVG layer tree to a temporary fixture with a resolved local room image. Inkscape 1.4 rasterized the scene at 1152 px wide. Visual inspection confirmed readable signs, room registration, tray paper, pen on the mat, physical stack and capsule at the saddle.
- Compared rendered pixels with and without a test torso extending across the desk. The test color is visible at reference (780,490), hidden at (780,530), and absent from the keyboard and mat at (780,565) and (720,650). This isolates the holdout from the robot rig.
- Full Chromium session could not launch in the helper's local command environment: /usr/bin/chromium is a wrapper whose target /opt/codex/browsers/chromium/chromium is absent. These checks cover rendered SVG and its API; host browser integration and animated grip contact need separate verification.

### Open calibration

The bright camera is verified; the warm room still needs a separate registered background. The recovered bright plate's intake and review trays are beyond the short native Pixel arm's natural reach from its initial pose. The physical targets above stay fixed; a full hand-to-paper transfer requires a calibrated extended arm pose or reach solution, plus final inspection with the composed rig. The right port rim, both brass couplings and printer receiving collar are full-opacity holdouts. Original room pixels at 30% opacity glaze a capsule traveling in either glass tube. A rendered crossing at (1434,166) retained the original brass pixels with the capsule behind it, while the same capsule visibly changed pixels above and below the coupling. This is registered image compositing; optical refraction is unmodeled. No production queue, handoff or role facts were inferred from the artwork.

## Host integration review

Ran all nine reducer tests successfully. A separate deterministic event-loop harness loaded the actual prototype/app.js against the controls parsed from prototype/index.html, the actual scene/rig/head modules and native DOMMatrix. Startup succeeded. Normal complete-and-send, complete-locally, flagged-review and split runs ended with (received, completed, dispatched, unresolved) counts of (1,1,1,0), (1,1,0,0), (1,0,0,1) and (1,1,1,1). The completed-only paper remained visible on the desk. Delivery added no second capsule, and full sample reset cleared the active page, capsule, counts and roles.

Findings sent to the application owner on the first candidate:

1. Pausing invalidated the current async cycle and Play created a new item. Pausing split work after the Director start and then completing a local-only sample left the earlier Director lamp lit with no accessible path to finish its activity.
2. Reset pose and manual pose presets discarded heldPaper and heldCapsule associations without settling their visible props. A capsule remained floating at the former hand location after Reset pose.
3. The capsule was shown while the observed dispatch count was still zero. Its transfer into the right saddle preceded the sample dispatch event.
4. Plain dispatch recorded an unsolicited Director end event; this branch had no Director start. Manual head changes left the SVG accessible description at its last event's head view. The outlet pose's −95.7° shoulder exceeded the slider's −65° minimum.
5. The flagged transfer crosses the desk using an interpolated free paper from reading to tray. It is not animated as a continuous right-hand grip. INTAKE currently illuminates and prints at the tray; no carrier is animated down the available intakeRoute in this first sample.

The host exposes status, counters, controls, focus styles, reduced motion and a stacked small-screen layout. Browser-specific hit testing/viewport review belongs to the root's live browser pass. These findings apply to the inspected first candidate and are sent before the owner's correction pass.

### Repaired candidate verification

Retested the updated app.js (15,358 bytes, SHA-256 a2d182d8ed50059e0573069c553af15ef040fdf24bda9104d1cde58f3a4a8b6e) and index.html (8,949 bytes, SHA-256 a688db09e1dacab3df94a2944186e7dea5781c9f2247d63490739c98e689e8bf). All four full runs retained their expected totals and the original nine reducer tests passed. The first capsule appearance followed a dispatch event, and plain dispatch emitted no unmatched Director end. The exact right-grip-plus-offset capsule transform persisted after stopping and resetting pose. A mid-read sheet followed the left grip when switching to the relaxed preset. Starting a new local sample after interrupting split work explicitly extinguished the previous Director activity. The head description updated for a manual right view, front gaze could shift down, and the revised right shoulder control includes the full outlet angle. Stop cycle advertises cancellation and the next Play begins a distinct paper.

One residual cross-run copy issue was reported. Completing a send and then running flagged-only review kept the previous “completed, then dispatched once” sample note visible. The review pile, event log and numeric state still reflected the correct outcome. The owner has the exact reproducer.

### Final disposition

The cross-run note issue is fixed. With final app.js (15,838 bytes, SHA-256 81a3880c536804428e7a57eef604d0c94bb97bc01396ebf5c9072309216f577d) and the same index.html (8,949 bytes, SHA-256 a688db09e1dacab3df94a2944186e7dea5781c9f2247d63490739c98e689e8bf), the deterministic send→flagged-review reproducer replaced the prior dispatch message with “The flagged paper went straight to review. It was not completed or sent.” The app also assigns each sample's own note at its start. The parent’s separate Chrome check observed Received 2, Completed 1 and Needs review 1 after the same sequence. Resolving the slip changed only Needs review to 0. All reported host defects from the first candidate are closed; the documented art/workflow scope limits remain.
