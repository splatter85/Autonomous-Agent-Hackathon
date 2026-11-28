# Agent Visualizer — implementation game plan

Approved by Rick on November 27, 2026: “Alright save this gameplan in the repo. As we do work and hit checkpoints record the progress. Work with 3 Astra high agents to start doing everything we need.”

## Resume from C16

Use the [current native campaign](../docs/campaigns/AGENT-VISUALIZER/README.md), [final C16 engineering index](prototype/evidence/c16-recovery-qualification/README.md) and [current Builder handoff](prototype/work-notes/c16-builder-handoff.md). The standalone build is qualified within its recorded scope. AV11 and AV15 retain listening and fatigue checks, AV16 needs an authorized producer and independent destination, and AV17 retains owner acceptance.

## Original APL pickup, November 27

Read [CHECKPOINTS.md](CHECKPOINTS.md) for the latest verified result, exact source and next action. The artwork is already preserved in [ASSET_REGISTER.md](ASSET_REGISTER.md) and [assets/ASSET_MANIFEST_20261127.json](assets/ASSET_MANIFEST_20261127.json). The preceding recovery/art session is [WORK_SESSION_20261127.md](WORK_SESSION_20261127.md). Do not regenerate or hunt for those files because the chat ended.

Historical APL work branch: `work/agent-visualizer-prototype-20261127`, initially based on recovery commit `3ee4aa375084efa877ef305ff91bf30b61235f2d` of `splatter85/Autonomous-Profit-Lab`. Root owns integration and branch updates. Each helper writes its own evidence and ownership notes. A saved checkpoint is a Git commit plus its verified outcome, rather than an assertion that everything was finished.

### November 27 continuation

The first implementation was merged through PR #123 at `ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9`. The continuation branch is `work/agent-visualizer-motion-20261127`; the original assignments and measurements below describe that earlier phase. The APL continuation helpers were `astra_grips`, `astra_cast_rooms` and `astra_runtime_review`, each requested as native `gpt-6.2-astra` / `xhigh`. Root remains the only integration owner. C4 onward records bounded ownership and the new calibrated contacts.

## First usable result

Build a small interactive **Pixel prototype in the bright studio** using the recovered artwork. It must let Rick choose a facial expression, turn the head left/right, look down in the working and thinking-hard poses, move both arms independently, and recline the chair. The chair, torso, head, desk and arms must remain separate layers with documented pivots. Include readable status and reduced motion. This is the first proof of the layered method before multiplying the rig across the cast.

The bright studio is the newly approved starting room; the older AV1 warm-study suggestion remains historical. This plan supplements the AV1–AV4 builder sequence and does not rewrite the ETHOS prompts or role contracts.

## Seven stages

| Stage | Work and result | Checkpoint evidence |
| --- | --- | --- |
| 1. Master scene assembly | Fix a 1536 × 865 scene, seat Pixel in the separate complete chair, register the bright room and foreground desk, and share the neck, shoulder, wrist and prop anchors. | Inspect the actual assembled scene; record source paths, coordinates, scale and occlusion limits. |
| 2. Character articulation | Separate head, torso, upper arms, forearms and hands. Register front expressions, neutral side views and the two downward poses. Build manual pose controls and supported chair movement. | Exercise the controls; inspect neck attachment and joint seams at working/rest/extreme poses. Record remaining art or rig limitations. |
| 3. Workstation props | Add paper, pen, outbound capsule and persistent review sheets at shared pickup, writing, release and tube anchors. | Inspect each settled contact/transfer; maintain one owner of each transient prop and an exact accessible review count. |
| 4. First animated work cycle | Demonstrate intake → pickup → reading/writing → local completion, review filing or separately evidenced dispatch. Keep completion and dispatch distinct. | Run a clearly labeled local fixture, interruption and reset. Test semantic separation and deduplication. Do not claim a fixture is a real runtime observation. |
| 5. Complete cast and rooms | Extend the calibrated arrangement to Nexus, Atlas and Aureus, and the dark teal study. Keep physical desk geometry and tube paths fixed across all eight combinations. | Registered contact sheet, independent keyboard-accessible robot/room selectors, all combinations checked during activity. |
| 6. Personality and idle | Add supported blink/gaze, relaxation, pen play, doze and wake, with quiet defaults and interruptions. | Actual motion samples for every robot. Idle behavior only when idle is established; reduced-motion equivalence. |
| 7. ETHOS integration and qualification | Connect the confirmed contest implementation's read-only observations. Reconcile exact counters, unresolved review identities, independently active roles, ordering, reconnect and interruption. | Trace actual source events to screen, verify the normal launch path, and separately report model review, owner acceptance and unverified live behavior. |

Runtime-interface discovery proceeds alongside stages 1–4. It must establish the actual target checkout, source identities, event meanings and snapshot guarantees before a live adapter is claimed. The APL documentation repository and rehearsal manifests are not themselves the contest runtime. Until that target is established, the visual proof lives in [prototype/](prototype/) and clearly identifies its manual demonstration state.

## Concurrent assignments

Rick expressly requested **three Astra High agents**. These native workers are requested with `gpt-6.2-astra`, reasoning effort `high`; this records tool configuration, not an inferred provider bill or independently verified backend identity.

| Owner | Exclusive files / work | Integration boundary |
| --- | --- | --- |
| Root | Plan, checkpoint ledger, page/UI, fixture state and choreography, validation, integration | Shared SVG scene contract, source preservation, exact commits and final review |
| `astra_pixel_rig` | `prototype/pixel-rig.js`; body, chair and limb pivots; own work log | Takes supplied scene layers; exposes head mount, pose API and anchors |
| `astra_head_system` | `prototype/pixel-head.js`, head registration data; own work log | Fits all selected heads at one neck mount; front eyes stay within visor |
| `astra_scene_props` | `prototype/scene.js`, scene calibration; own work log | Owns room/desk layers and prop presentation; discovers runtime evidence read-only |

Helpers do not push or edit each other's modules. When a slice is ready, a non-author inspects the assembled result and root resolves material findings. The next commit records the actual result and remaining work. No recursive helper spawning is needed.

## Shared scene contract

- Fixed scene: `viewBox="0 0 1536 865"`; both room layers use identical bounds. Bright desk back edge is approximately y529.
- Layers: room → chair → torso/head → desk foreground → foreground arms → transient props → readable labels. Arms can change desk depth without replacing the room.
- Pixel source frame: 1086 × 1448; initial seated scale 0.48 and origin y177, center x768. Calibrate against rendered contact, not only source bounds. Initial neck anchor is source (543,535).
- Room anchor candidates: intake lamp (390,496), printed sheet (364,577), reading (645,475), writing (708,648), review stack (1033,655), finished holding area (765,752), outbound saddle (1134,480). Record any visual correction in scene calibration.
- Assets are referenced from `../assets/`. Original files remain byte-for-byte intact. Runtime SVG masks/clips are non-destructive rendering, and any future edited raster gets a distinct versioned file with source/prompt/hash records.
- Modules use standard browser JavaScript and SVG, with no package installation or service dependency for this proof. A static server is sufficient. A renderer/module split lets an actual host app adopt the geometry later without inheriting demonstration state.

## Required behavior

Pixel has cyan eyes and no mouth. Turned heads use neutral expressions; downward working and thinking-hard retain their separate authored expressions. Nexus must coordinate its silver face rather than wear floating sticker eyes. Atlas retains its low sphere and moving optic behind the fixed opening rim.

Ordinary paper intake lights green. Source-flagged work with an established review route lights red and goes directly to the pile. Completion does not dispatch a capsule. A safe result may dispatch while a separate review note remains. Received is top left, Completed top right, Needs review above the persistent stack. Director and Continuity panels remain independently blank until their activity is established. Selection and cosmetic motion never create a runtime outcome or reset the pile.

## Checkpoint discipline

Save progress at each reviewable boundary: plan persisted; calibrated assembly; interactive articulation; complete local cycle; additional character/room; qualified source integration. Save sooner when an expensive image generation or a meaningful failed approach must survive.

For each checkpoint record: source/branch, changed files, agent contributions, what actually works, exact checks and results, unresolved limitations, and the next concrete action. Keep exact image prompts and measured metadata when new raster art is made. Do not mark a whole stage complete because one candidate image or module exists. Append concise source-level outcomes to the repository trace at integration.

## Scope and acceptance

This request authorizes the saved plan, art/prototype development and progress records. It does not establish a live runtime feed, change ETHOS contracts, start/stop a running worker or publish/deploy an application. The existing source archive remains the recovery baseline. A prototype passing its checks is a reviewable implementation checkpoint, not Rick's final visual approval or a verified contest submission.

## Historical C9 continuation and former stage labels

The [native Agent Visualizer campaign](../docs/campaigns/AGENT-VISUALIZER/README.md) now owns the continuation stages and supersedes the original assignment table for current work. Rick authorized local/GitHub integration and selected three additional native GPT-6.2 Astra Ultra helpers; root keeps integration, shared geometry, interfaces and application state. C9 verified the existing C7/C8 work, corrected imported transfer detail and refined continuous paper rolling with the existing artwork. The final standalone candidate passed 42 focused tests and independent native Chrome review.

Continue from [C9](CHECKPOINTS.md), not the original builder prompts. AV10 covers repository, NAV and RAM delivery; AV11 requires the not-yet-built contest runtime's actual producer-owned read-only source; AV12 covers real-source repairs, regression and Rick's acceptance. The [integration receipt](prototype/work-notes/integration-closeout-c9.md) records actual delivery and the [AV11 handoff](prototype/work-notes/runtime-handoff-av11.md) defines the future sanitized snapshot qualification. Do not start Hermes or replace role contracts as part of visualizer continuation.

The nine-step [paper curl](prototype/evidence/paper-roll-c9.png) and actual-browser evidence guide subsequent visual decisions. Additional seated Aureus art, individual fingers, extreme-pose transitions, pen play, richer consultation and cinematic polish remain optional refinements whose value should be checked in the running application. C9 added evidence images and reused the existing production artwork. Preserve the original prompts, artwork, source calibration and provenance when further work is authorized.

## Sensory polish continuation (after C9)

Owner-approved sequence: AV11 sound; AV12 awareness; AV13 personality and working glances; AV14 physical/cinematic polish; AV15 full-cast audiovisual qualification; AV16 actual ETHOS connection (former AV11, stable ID unchanged); AV17 repair and owner acceptance (former AV12). Earlier entries retain their historical labels. Read [research and acceptance](prototype/work-notes/SENSORY_POLISH_RESEARCH_20261127.md) and [handoff](prototype/work-notes/SENSORY_POLISH_HANDOFF_20261127.md) before implementing. No implementation or media acquisition occurred in this planning checkpoint.

## Sensory implementation pickup after C11

Continue from the [C10/C11 receipts](CHECKPOINTS.md), the [actual AV15 evidence](prototype/evidence/av15/README.md) and the native campaign board. The implementation reuses C9 art and adds local procedural sound, independent clipped optics, composed working reactions, cast-specific pen adjustments, additional source-derived finger segments and restrained environmental finishing. The native Chrome matrix passed all 64 combinations and all eight interruption/failure groups. All 408 measured sound/visible-frame pairs meet the 80 ms target after repairs. These results do not certify a live producer or physical audio output.

The remaining AV11/AV15 gate is real headphone/speaker audition of the selected cues, including repeated Continuity and long-work sound fatigue. This model session could record and decode audio but could not listen to it; leave the gate open until someone actually listens. AV12–AV14 have independent source, geometry and actual image review within the fixed-camera demonstration scope. Preserve the first failed timing run and later passing records. Do not regenerate art to repair unseen below-desk geometry without a justified visual requirement.

AV16 still requires the Builder’s actual authorized ETHOS producer, snapshots, sequence and scope guarantees. AV17 remains integrated regression, repair and Rick’s owner acceptance. Demonstration completion, saved facts, source unavailability and actual observations stay distinct. Do not start/stop Hermes or modify ETHOS role contracts as part of this continuation.

## C14 — review-led continuation

The [C14 independent review](prototype/work-notes/independent-review-c14.md) superseded the earlier pickup instructions at C14. The C16 pickup above is current. Published C12 `761530f` and recovered local C13 `50cc3a8` are distinct; local repairs and partial evidence are preserved. C14 uses two native Astra Max reviewers and one native Astra High integration architect alongside the primary reviewer. This assignment is review/planning and documentation/native/Git delivery, not unrestricted code correction.

Read the saved [repair sequence and exact regressions](prototype/work-notes/independent-review-c14.md) before implementation: protect qualification/evidence integrity, repair contradictory observation handling and capacity, then fix transport clocks and reduced-motion/Stop boundaries. Integrate and freshly qualify the exact combined candidate; retain original artwork and failed evidence. Do not reopen the completed sensory campaign or infer acceptance from historical results.

The [AV16 architecture](prototype/work-notes/ethos-architecture-c14.md) and [Builder handoff](prototype/work-notes/builder-handoff-av16-c14.md) reuse the observation reducer and work browser with a producer-owned, read-only consistent publication. The staged Builder inbox/objectives/monitor work has no qualified activity publisher yet. Repository board status cannot substitute for actual agent activity. An actual-source presenter must follow observations rather than advance a timed demonstration.

Current gates: AV11/AV15 actual listening and fatigue; AV16 qualified producer and end-to-end actual trace; AV17 integrated regression and Rick's acceptance. AV12–AV14 remain complete only within their historical qualified scope. Reliability, live source truth and a simple judge launch take priority over new art/refactoring before November 30, 2026 noon CST. [Native/Git closeout](prototype/work-notes/integration-closeout-c14.md).

## C15 — historical research and feature plan

Read the [Living Workshop plan](prototype/work-notes/living-workshop-plan-c15.md) and [automatic DJ implementation prompt](prototype/work-notes/automatic-dj-implementation-prompt-c15.md). Three native GPT-6.1 Terra researchers worked alongside the primary agent. AV18 adds truthful pending intake, expressive non-Aureus faces, restrained gestures, complete original celebrations and sparse background office life. AV19 adds an independently implemented automatic soundtrack and bounded workload pace. The only runtime DJ control is volume; owner music selection happens in setup. No EUTONOS code/player/assets/private music is copied or reused. Earlier manual-DJ/embed suggestions are superseded.

Both stages are planned, with no implementation in this checkpoint. Keep all AV0–AV17 labels/IDs and prior evidence; AV17 qualifies whichever new features are included in the contest build. Follow the C14 repair sequence first, obtain the actual producer, then take small independently reviewed slices. Preserve the running application and artwork. [C15 native/Git receipt](prototype/work-notes/integration-closeout-c15.md).

## C16 recovery and qualification

C16 combines the recovered C13 source and C15 planning history. The [recovery and decisions record](prototype/work-notes/c16-recovery-closeout.md) tracks the bounded workshop, independent DJ, maintained observer fixture and remaining acceptance checks. Use the [Builder handoff](prototype/work-notes/c16-builder-handoff.md) for the authorized actual cut and destination trace.
