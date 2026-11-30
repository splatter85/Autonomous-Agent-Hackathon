# Operator's Workshop — polish and quality-of-life backlog

**Current C21 delivery:** Packages A, B, C and D are engineering-qualified and cumulatively integrated after Rick's November 29 follow-up authorization. P34/D1, P40/D2 and combined D3 retain their exact qualified production `900276b04b60e148d2acfbd8a57165160c999730`. The [C21 closeout](prototype/work-notes/c21-closeout.md) and [evidence/publication receipts](prototype/evidence/c21/README.md) are current; the [Package D closeout](prototype/work-notes/polish-d-closeout.md) remains its historical qualification. C21 adds pinned viewer distribution, C20 archive reconciliation, actual historical destination checks and the RAM repair. Owner acceptance and a maintained source remain open. This closeout does not authorize another backlog proposal.

Owner direction, 2026-11-28: preserve all forty proposals; implement the thirteen remaining Small items first, plus the separately requested sandbox Start/Stop control (P35 replacement). Medium and Large items remain proposals, not authorization to implement. Build on C20's qualified runtime without disturbing C21 publication or changing ETHOS.

| ID | Effort | Proposal | Acceptance / intended experience |
|---|---|---|---|
| P01 | Small | Anticipatory tube lights | Lights lead approaching capsules; eligible robot glances toward the incoming tube before arrival. |
| P02 | Medium | Pneumatic pressure effects | Subtle air ripples, valve movements, condensation and pressure-release hiss. |
| P03 | Small | Mechanical intake display | Small receiving/scanning/printing indicator driven by actual animation phases, quiet chirps. |
| P04 | Medium | Paper inspection variations | Tilt or bring the sheet closer; contact-safe rustle. |
| P05 | Medium | Mechanical rubber stamp | Disposition-backed stamping with satisfying synchronized mechanical impact. |
| P06 | Medium | Visible document markings | Progressive generic marks/checks/diagrams, no private task contents. |
| P07 | Small | Satisfying counter mechanisms | Mechanical flip/odometer motion and tiny click on verified increments only. |
| P08 | Medium | Enhanced capsule physics | Rotation, easing, locking/catches and reflections along actual routes. |
| P09 | Medium | Individual movement styles | Character-specific rhythms, posture, reaction and mechanical sound. |
| P10 | Medium | Self-maintenance | Optic cleaning or inspecting/adjusting a joint. |
| P11 | Medium | Desk toys | Contact-safe Newton's cradle, top or magnetic toy during fresh idle. |
| P12 | Small | Music appreciation | Gentle beat-aligned head/finger motion when eligible; stoic gold robot excluded. |
| P13 | Small | Impatient waiting | Brief clock/role-sign glance or finger drum during evidenced waiting, never fabricated progress. |
| P14 | Small | Fourth-wall moments | Rare viewer glance/blink; no interruption of work, stoic gold robot excluded. |
| P15 | Medium | Personal desk accessories | Individual toys, notebook or maintenance kit. |
| P16 | Medium | Multi-part character gags | Recurring desk-object stories such as Pixel discovering and relocating a duck. |
| P17 | Medium | Day/night cycles | Gradual lighting and reflection changes. |
| P18 | Medium | Dynamic weather | Rain, snow, lightning, clouds, rainbows and corresponding sound. |
| P19 | Medium | Room-exclusive events | Distinctive spacecraft, butterfly or other window events. |
| P20 | Medium | Cleaning robot | Autonomous background vacuum with docking behavior. |
| P21 | Medium | Colleague interactions | Passing colleague pauses, waves or exchanges chirps. |
| P22 | Medium | Background delivery cart | Small package cart, wheel sound and gentle chime. |
| P23 | Small | Living environmental details | Subtle plants/dust/steam/clock/equipment activity, adapted to registered scene. |
| P24 | Medium | Recurring office comedy | Multi-stage background stories, e.g. crooked picture corrected with level. |
| P25 | Medium | Room-specific acoustics | Distinct subtle acoustic response per room. |
| P26 | Small | Randomized sound variations | Expand existing cue variation, controlled pitch/intensity differences without breaking contact timing. |
| P27 | Medium | Material-dependent sounds | Desk/contact and tube resonance varies with materials. |
| P28 | Medium | Robot vocal personalities | Original recognizable nonverbal robot vocabularies. |
| P29 | Small | Environmental sound layers | Subtle room-specific wind, ventilation, birds or electronics, respecting mute. |
| P30 | Small | Intelligent music ducking | Automatically attenuate DJ during significant cues, smoothly recover; volume-only normal control. |
| P31 | Medium | Musical punctuation | Original short rare-event motifs compatible with soundtrack. |
| P32 | Small | Audio fatigue management | Adapt optional cue frequency/intensity during sustained sessions; protect role/work cues. |
| P33 | Small | Cinema mode | Larger stage, minimal chrome, accessible reveal/exit and responsive layout. |
| P34 | Medium | Automatic cinematic close-ups | Gentle zoom/pan to meaningful actions and return, using current layers. |
| P35 | Replaced / scope to verify | Start/Stop sandbox jobs from viewer | Explicit owner-operated Start/Stop for authorized sandbox submissions; Start runs sandbox jobs through the existing supported ingress, Stop prevents subsequent submissions (does not claim to interrupt active work or stop ETHOS). Display actual source and controller receipts; no fictional auto-demo loop. Verify sandbox interfaces before enabling controls. |
| P36 | Medium | Discovery journal | Record encountered optional events separate from work facts. |
| P37 | Medium | Interactive desk objects | Harmless idle reactions; no actual instructions. |
| P38 | Large | Activity replay | Recent animation replay with corresponding event history, distinct from live activity. |
| P39 | Small | Persistent preferences | Restore successful appearance/material and display choices, keep audio opt-in and existing DJ-volume persistence. |
| P40 | Medium | Clickable physical status indicators | Open existing queue, review or role records from physical indicators. |

## Design guardrails

- Entertainment director: use local deterministic/stochastic scheduling, no inference. Illustrative cadence: micro-behaviors 5–20s, small environmental events 30–90s, character moments 2–5min, unusual events 8–20min, rare events 30–90min. Apply eligibility, cooldowns and the existing quiet budget; avoid simultaneous foreground vignettes.
- Work, source truth, prop ownership and role signals always take priority. Missing/stale activity is not idle. Decorative events do not change facts. Keep authored demonstrations, saved observations and verified live facts distinct.
- Use fixed-camera layered art and original sound synthesis; no new external music, model calls or broad renderer rewrite. Keep C-3PO restrained, use available safe rig geometry, preserve existing artwork and audio-only opt-in.
- Keep normal DJ control volume-only. Reduced motion, hidden tab, Stop, pause, reset, import, mute and disposal must cancel inappropriate optional behavior.
- Small scope: P01, P03, P07, P12, P13, P14, P23, P26, P29, P30, P32, P33, P39. P35 is superseded by the owner-directed sandbox control, not an autonomous fictional demo. Check existing implementation before duplicating. Acceptance includes regression suite, actual-browser observations and rendered/audio graph checks as appropriate; human listening is separate.
- Suggested first twelve priorities from the brainstorm: P35, P33, P17, P18, P24, P16, P28, P29, P05, P01, P19, P36. The owner's subsequent direction overrides the implementation order: Small first, but replace P35 with Start/Stop sandbox jobs. Original P35 automatic fictional demonstration is explicitly skipped.
- Multi-stage event example (future Medium scope): cleaner arrives with soft motor hum, bumps a chair and chirps, colleague nudges it clear, cleaner chirps happily and exits. No work-state effects.

## Status

Backlog recorded; implementation and acceptance tracked separately. Do not infer that a proposal is shipped from its inclusion here.

### Mechanical polish continuation (2026-11-28)

Owner authorized P02, P05, P06 and P08 after the Small pass. Implemented together on the isolated polish branch; [closeout and qualification](prototype/work-notes/polish-mechanical-closeout.md). Remaining Medium/Large proposals are not authorized by this change. P35 remains an unconnected sandbox-control boundary.

### Atmospheric polish continuation (2026-11-28)

Owner authorized P17, P18 and P19, especially moving sunset light through windows and dust illuminated within its shafts. Implemented and qualified on the isolated polish branch; [closeout](prototype/work-notes/polish-atmosphere-closeout.md). Default accelerated 18-minute day, optional browser local clock, simulated weather, and eight room-exclusive events. Sandbox Start/Stop remains separately blocked.

### P41 ? Lightweight Entertainment Director (planned; not implemented)

Owner direction: keep this deliberately simple and low-CPU. One local event/cooldown coordinator, evaluated from the existing animation tick at no more than 4 Hz (plus explicit source events). Use a small registry of eligible event IDs, last-played timestamps, one foreground reservation and a bounded recent history. Reuse the existing personality, office-life, atmosphere, and audio modules; no model, network calls, service, new continuous rendering loop, or heavy simulation. Work and confirmed source state take precedence. Pause/hidden/reduced-motion/Stop must clear pending optional work without catch-up bursts. Optional events may develop into short multi-stage stories with randomized quiet gaps; don't fake job progress or role signals. Prevent repetitions and overlapping foreground/sound moments. Keep music automatic and volume-only in normal use. Measure incremental CPU/frame cost against the current viewer before declaring it lightweight.

The next authorized implementation package is P09 (individual motion styles), P25 (room acoustics), P27 (material-dependent sounds), P28 (robot voices), and P31 (musical punctuation). P41 remains a separate future item.

### Character and audio polish continuation (2026-11-28)

Owner authorized P09, P25, P27, P28 and P31. Implemented and qualified; [closeout](prototype/work-notes/polish-character-audio-closeout.md). P41 lightweight Entertainment Director remains planned, not implemented. Sandbox Start/Stop remains separately blocked.

### Entertainment director and discovery journal continuation (2026-11-28)

Owner authorized P41 and P36. Implemented and qualified together; [closeout](prototype/work-notes/polish-entertainment-closeout.md). The existing animation loop admits automatic office/window events through a shared lightweight policy; 18 decorative discoveries are saved independently from work state. Sandbox Start/Stop remains separate.

### Harder-feature campaign — owner-approved order (2026-11-28)

The [native campaign scope and acceptance](../docs/campaigns/AGENT-VISUALIZER/README.md#post-c20-polish-continuation--harder-feature-campaign-owner-approved-2026-11-28) now defines the ordered continuation from implementation checkpoint `295c7c361db8c4289a7c2f2e4d71ba5dcb106b79`. The earlier Small-first and P41-planned language records historical decisions; P41 and P36 are implemented. Current approval is:

| Order | Package | IDs | Status |
|---|---|---|---|
| 1 | Polish-A — Desk personality | P04, P10, P11, P15, P37 | Engineering-qualified; [closeout](prototype/work-notes/polish-a-closeout.md) |
| 2 | Polish-B — Background characters | P20, P21, P22 | Engineering-qualified; [closeout](prototype/work-notes/polish-b-closeout.md) |
| 3 | Polish-C — Animated storytelling | P16, P24 | Engineering-qualified; [B/C closeout](prototype/work-notes/polish-bc-closeout.md) |
| Complete | Polish-D - Presentation | P34, P40 | D1/P34 and D2/P40 engineering-qualified together by D3 on Splatter; owner/producer acceptance remains separate |
| Separate | Activity replay / sandbox control | P38 / P35 | Outstanding; separate scope |

**Owner constraint:** the desk remains work-focused. One optional toy and one personal keepsake at most, normally hidden under the desk/in side storage; only one recreational item out at a time. Retrieve, handle or briefly play, then physically put it away. No permanent toy display, work obstruction, or stranded props. New entertainment uses the existing lightweight director, quiet audio and discovery journal. See the campaign for complete physical, source-truth, performance and acceptance requirements. Packages A, B and C are engineering-qualified; later packages remain separate assignments.


### Polish-A closeout (2026-11-28)

All five authorized IDs implemented and scoped-qualified at `20df416e619ea2af52b154a5d484f70e668c67f5`: 173/173 tests, 26 desk-browser checks, five work cases, independent visual review and source/evidence audit. The top and duck remain hidden at rest; paper and wrist routines use existing choreography and Director policy. [Evidence and limitations](prototype/work-notes/polish-a-closeout.md). Package B is next only on owner assignment.

### Owner feedback after Polish-B candidate (2026-11-28)

- C-3PO/Aureus relaxed elbow clearance: implemented locally, hands and wrist positions unchanged.
- Atlas: more frequent and wider horizontal/elevated idle scans within the existing optic aperture; implemented locally.
- Rain: quieter continuous overlapping loop, retain bed across storm/rain and work admission; implemented locally.
- **Open — alternative-hand work choreography:** evaluate viewer-right hand for intake pickup and viewer-left hand for outbound tube placement (anatomical right/left are reversed from viewer labels). Owner phrased this as a tentative change. Existing near-side choreography remains intact pending a focused reach, handoff, grip/contact, occlusion and full-cast rendered qualification pass. Do not merely swap side labels. No Package C/D expansion.


### Independent visual audit and desk-pop ceiling impact (2026-11-28)

Three native GPT-6.2 Sol XHigh reviewers have now saved [independent reports and a reconciled defect register](prototype/work-notes/visual-audit-review-20261128.md). Confirmed arm layering/clearance and capsule depth-transfer defects are in repair; approval-pose readability is also assigned. Owner explicitly requests drywall chips/dust falling from the ceiling where the fictional desk-pop shot hits. This is a bounded extension of the existing event with synchronized original sound, no lasting clutter, and normal work interruption/cleanup. B remains HOLD pending repairs, non-author verification and consolidated qualification. No general Package C/D authorization is inferred.


### Polish-B and visual audit closeout (2026-11-28)

P20/P21/P22, the retained C-3PO rest/Atlas gaze/continuous quieter rain feedback and the explicitly requested falling-drywall desk pop are engineering-qualified at production `84c62e1db61b2fe5ac478c86b396002331c5f73c` with final QA `8d626e5b4b24ef30c3f0ecf34d8cc70a1771f929`. [Closeout and three independent reports](prototype/work-notes/polish-b-closeout.md); [source-pinned evidence](prototype/evidence/visual-audit-repair/README.md). Eight reconciled visual/cleanup findings are closed, including a final Atlas review-tray silhouette follow-up verified by two non-authors.

185/185 tests, full-cast intermediate-frame review, A/B regressions, native cue timing, discovery/interruption/disposal checks and the isolated 40-sample performance comparison pass. Existing assets and qualification history remain unchanged. The opposite-arm proposal above remains unimplemented. Fixed-camera floor/dock coverage, Atlas carrier overlap, owner audition and actual ETHOS qualification are explicit limitations. General C/D, replay, sandbox control and main integration were not started.

Published qualified implementation/evidence result: `e2d21e97167e876658683902d081546bc05e6bf4` on `work/agent-visualizer-polish-small-20261128`; exact remote readback is recorded in the [publication receipt](prototype/evidence/visual-audit-repair/publication.json). Tested production remains `84c62e1db61b2fe5ac478c86b396002331c5f73c`; this result pinning is documentation-only.

### Remaining B and authorized C closeout (2026-11-28 owner assignment; November 29 UTC evidence)

The owner authorized the remaining alternate-arm evaluation and all P16/P24 work. [Consolidated closeout](prototype/work-notes/polish-bc-closeout.md); [reconciled findings](prototype/work-notes/polish-bc-defects-20261129.md); [evidence](prototype/evidence/polish-bc/README.md).

- **B alternate arms closed:** Pixel/Sonny now retrieve the paper with viewer-right arms. Atlas/C-3PO retain viewer-left intake because optic clearance and chair economy are better. All four retain viewer-right outbound placement after independent visual rejection of less credible reversed prototypes. Original artwork and joint calibration remain intact.
- **P16 implemented:** “A confidential squeak” retrieves, squeezes, listens, reacts and stows the existing duck with four character-specific performances and safe interruption.
- **P24 implemented:** “The cart has second thoughts” stops, creeps, reverses and leaves, with distinct cast reactions and a changed later encounter. Existing journal counts select two variants; no new scheduler or narrative store.
- **Qualification:** 193 package tests; three native Sol XHigh reviewers; 84 full-cast plus eight recurrence cases and 5,127 verified original images; existing A/B regressions; 64 C work interrupts, 18 C lifecycle cases, four immediate source cuts, source/recurrence checks, native recordings/audio and a 32-sample B comparison. C01 source-callback cancellation is repaired and independently verified. The legacy mock failure and failed QA attempts remain separate.
- **Performance:** about 59.98 FPS for both versions; one 33.3 ms rain/cart interval per version in this run. The largest added native task cost is about 0.138 ms/frame for the duck; no material pacing regression observed in measured windows.

This supersedes the earlier open alternate-hand and planned-C status. D, replay, sandbox control, shifts, general camera/room redesign, C21 and main integration remain outside this delivery. Human listening/visual acceptance and actual ETHOS producer qualification stay separate.

Qualified payload `a1f082c1fdc7126324b29f2e504ecb0852e93887` is published on the isolated branch. The scoped native checkpoint and memory are filed, with the parent active and other stages unchanged. [Publication receipt](prototype/evidence/polish-bc/publication.json).


### D1 / P34 closeout (2026-11-29)

Automatic closeups are implemented and focused-qualified on Splatter. Three native GPT-6.2 Astra Ultra helpers developed/criticized shot concepts, implemented disjoint modules and rotated through non-author verification. 205/205 tests, nine four-cast sequences/45 actual stills, 26 browser/edge checks, four native-time recordings and a new paired Windows B/C comparison pass. Four product findings and one evidence-labeling finding are independently closed. Wide-view dwell, persistent control, OS reduced motion, source/role priority, active-art failure and mouse/keyboard/touch interruption are verified. See [closeout](prototype/work-notes/polish-d1-closeout.md).

Next is D2/P40 through the existing source-specific work interface, followed by D3 consolidated regression/performance. No replay, sandbox controls, shifts, scheduling, C21 or main integration.

## Polish-D completion — engineering PASS (2026-11-29)

P40 adds six physical entries into the existing source-specific Work reader: Intake/Pending, Completed, Dispatch, Review, Director and Continuity. D1 camera projection/press safeguards, native keyboard controls, Cinema reveal and source provenance are retained. Three native GPT-6.2 Astra Ultra helpers critiqued the design, owned disjoint work and rotated into non-author verification. All four confirmed product defects are repaired.

Combined qualification: 213 tests; 36 source/input/view routes plus supplemental keyboard/responsive/source/lifecycle checks; 45 controlled rendered positions; 16 physical affordance images; four native films and 52 independently inspected decoded samples. Same-machine ABBA against B/C and D1: 24 runs / 10,104 intervals, p95 16.7–16.8 ms, max 16.8 ms, none above 25 ms. Duck/camera task cost increased by 0.382 ms/interval over B/C and 0.184 over D1. These are bounded browser measurements.

[Closeout](prototype/work-notes/polish-d-closeout.md) and [evidence](prototype/evidence/polish-d3/README.md) identify exact source, repaired defects, method limits and publication/native receipts. Next is owner acceptance and separately authorized actual ETHOS producer/destination qualification. No C21, main merge or new backlog item is authorized by this package closeout.

## Package E / AV20 — Receiving & Delivery Expansion (engineering-qualified, 2026-11-29)

Owner approved the detailed [E1–E6 plan](prototype/work-notes/polish-e-specification.md): email tube delivery, walking desk-drop couriers, common feeder and tray anchors, three machine and pipe families, twelve courier routines, and combined audiovisual/source qualification. This new native stage is implemented and consolidated-qualified at a85f798ef000934022b64dcfaba782e4e99552e2. It preserves A–D and C21. [Closeout](prototype/work-notes/polish-e-closeout.md), [actual render/motion/source/audio evidence](prototype/evidence/polish-e/qualification/README.md), and [delivery records](prototype/evidence/polish-e/delivery.md) cover 252 passing tests, 27 equipment combinations, twelve deliveries, four native films, 7,940 matched Windows frame intervals and the 79-file pinned export/refresh. AV16 and owner acceptance remain separate.

## Package F - Animation Test Studio and Supporting Cast (2026-11-29)

The owner assigned [Package F](../docs/campaigns/AGENT-VISUALIZER-POLISH-F/README.md), including the F3-F6 continuation and actual-music head motion. All six engineering stages are complete. The [inventory](prototype/work-notes/polish-f-event-inventory.md) retains 227 entries, 200 direct controls and 27 coupled references. The final runtime is `f388f7965dcf217788f050db7e75ed5bad653961`, published to the isolated F branch.

| Stage | Outcome | State |
| --- | --- | --- |
| F1 | Complete registry with variants, phases and source references | Completed |
| F2 | Isolated studio using the canonical viewer | Completed; 200 direct actions rechecked |
| F3 | Five inspection views, solo layers, continuous timed captures and silent Repeat | Completed |
| F4 | Original Lark, Spool and Pip with distinct forms and simpler grippers | Completed |
| F5 | Coffee/birthday contact and visibility fixes, plus actual-bass head/optic response | Completed |
| F6 | Independent art/motion/source review, matched Windows performance and canonical release | Completed |

The consolidated gate passes 275 unit tests, 4,340 native timing intervals, twelve complete cleanup sequences, all 88 standalone payloads and twelve export/refresh boundaries. Cold exported normal/studio checks confirm disabled source defaults, isolated storage/DJ behavior and a decoded full-resolution capture. [Closeout](prototype/work-notes/polish-f-closeout.md) and [final delivery](prototype/evidence/polish-f/delivery-final.md) preserve exact scopes, remaining acceptance and native/Git records.

The earlier F1/F2 handoff remains historical. The qualified E release, AV16 and owner visual/listening/fatigue gates remain separate; no main merge, live desk deployment or submission occurred.


## Package H - comprehensive animation and visual audit (2026-11-29)

Rick authorized H1-H6 on the established isolated Splatter branch. The [Package H campaign](../docs/campaigns/AGENT-VISUALIZER-POLISH-H/README.md) expands the existing screenshot/animation utility, inventories the current implementation, assigns three native GPT-6.2 Sol Medium reviewers with rotated non-author scrutiny, fixes confirmed defects and qualifies ordinary combined sessions.

The [defect register](prototype/work-notes/polish-h-defect-register.md) separates shared lighting, released-confetti ownership, wet-weather continuity and Pixel's overlapping eye emitters from the bounded Atlas expression refinement and optional artistic choices. The [quality report](prototype/work-notes/polish-h-closeout.md) and [delivery receipt](prototype/evidence/polish-h/delivery-final.md) own the final qualification, exact source/preview and native/publication state. Historical A-G evidence, prior standalone releases, AV16 and owner visual/listening/fatigue acceptance remain separate.

## Package I Phase 1 - choreography foundation (2026-11-29)

The owner assigned I1-I3 on Windows Splatter. Engineering-qualified runtime `948195764233bf4d30d7c94d2b80d145c1bb07e8` adds independent Boy Band/K-Pop folders, measured audible-deck timing, six original routines, two/three/four-member formations, left/right entrances, transitions, finales and exits, plus contact-preserving seated Worker shoulders. The existing art and all walking/rolling designs remain.

[Research](../docs/campaigns/AGENT-VISUALIZER-POLISH-I/RESEARCH.md), [Phase 1 delivery](../docs/campaigns/AGENT-VISUALIZER-POLISH-I/DELIVERY.md), [independent motion review](prototype/evidence/polish-i/qualification/README.md) and [Phase 2 handoff](../docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE1-HANDOFF.md) distinguish actual rendered review, structural checks, audio timing, performance and source gates. Final Node checks pass 346/346, Studio passes all 222 direct actions, and the separate immutable preview uses port 58025. The delivery record owns native status and exact target/Git/NAV/RAM readback.

Phase 2 remains planned: lights/beams, smoke/fog, late/off-beat dancers, solos, Bell comedy/rare participation, advanced combinations and extended-session qualification. AV16, owner visual/listening/fatigue gates and live desk adoption remain separate.
