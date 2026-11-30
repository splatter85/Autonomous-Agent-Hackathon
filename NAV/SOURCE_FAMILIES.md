# Repository Source Families

Status: SEEDED
Source revision: unresolved

Map major implementation, model, persistence, configuration, generated-owner,
and verification families. A source family is a bounded inspection route, not
a claim that every file in a directory shares one owner.

## Source Families

<!-- Add SRC-* records using SCHEMA.md. -->
### `SRC-prompt-sequence` Prompt sequence
- Kind: source-family
- Aliases: build order; approved prompts; Hermes recipe
- Summary: Start with build order v15 and send Prompts 1, 2, 3, 3B, 4 and 5 one at a time to the same Builder. The Builder creates and equips the persistent Worker, arranges tests and repairs, and packages the exercised setup. The Worker does the receiving jobs and verifies its own results.
- Evidence: setup/BUILD_ORDER_MINIMAL_V15.md; setup/PROMPT_01_SETUP_ETHOS_V0_25.md; setup/PROMPT_02_BUILD_OPERATOR_V0_14.md; setup/PROMPT_03_BUILD_SKILLS_V0_10.md; setup/PROMPT_03B_RESILIENCE_SKILLS_V0_4.md; setup/PROMPT_04_TEST_AND_REPAIR_V0_11.md; setup/PROMPT_05_PACKAGE_FOR_JUDGES_V0_4.md; README.md
- Related: SRC-ethos-rule-books
- Review: candidate
- Revision: 7f230ec9c4c0eb44606ec7bb5de60f66836fa99b17fb112927da144a47769624

### `SRC-shared-inbox` Shared inbox and work orders
- Kind: source-family
- Aliases: Mailpit; desk-drop; outside work; work intake; originals; review pile
- Summary: V15 sends Mailpit messages and synthetic desk drops to one oldest-first inbox. Intake writes a separate order per submission, and the Worker matches approved orders by purchase order and shipment. Desk-only results go to the output folder, while email replies use the original thread.
- Evidence: docs/ARCHITECTURE.md; setup/BUILD_ORDER_MINIMAL_V15.md; setup/PROMPT_01_SETUP_ETHOS_V0_25.md; setup/PROMPT_03B_RESILIENCE_SKILLS_V0_4.md; setup/contracts/INTAKE_RULES_V1.md
- Related: SRC-ethos-rule-books; SRC-bench-evidence
- Review: candidate
- Revision: 7f230ec9c4c0eb44606ec7bb5de60f66836fa99b17fb112927da144a47769624

### `SRC-ethos-rule-books` ETHOS rule books
- Kind: source-family
- Aliases: ETHOS roles; Worker; Director; Continuity; Intake; owner list; STOP rules
- Summary: Build order v15 and Prompt 1 identify the persistent Worker, Director, Continuity and Intake contracts, the Worker end-of-turn rules and the owner's list. The separate Builder enrolls the roles and preserves their authority and STOP boundaries.
- Evidence: setup/BUILD_ORDER_MINIMAL_V15.md; setup/PROMPT_01_SETUP_ETHOS_V0_25.md; setup/contracts/WORKER_RULES_V4.md; setup/contracts/DIRECTOR_RULES_V3.md; setup/contracts/CONTINUITY_RULES_V4.md; setup/contracts/INTAKE_RULES_V1.md; setup/contracts/STOP_RULES_V2.md; setup/contracts/OWNER_LIST_V1.md
- Related: none
- Review: candidate
- Revision: 7f230ec9c4c0eb44606ec7bb5de60f66836fa99b17fb112927da144a47769624

### `SRC-bench-evidence` Bench evidence and judge traces
- Kind: source-family
- Aliases: benchmark evidence; evaluator; run trace; destination verification; judge package
- Summary: Prompts 4 and 5 specify independent checks of reports, sandbox replies, review evidence, duplicate and revision cases, and the packaged trace and official Trap Pack results. Capture observed receipts before claiming working runtime behavior.
- Evidence: setup/PROMPT_04_TEST_AND_REPAIR_V0_11.md; setup/PROMPT_05_PACKAGE_FOR_JUDGES_V0_4.md; docs/ARCHITECTURE.md
- Related: none
- Review: candidate
- Revision: 7f230ec9c4c0eb44606ec7bb5de60f66836fa99b17fb112927da144a47769624

### `SRC-visualizer-campaign` Find Package I theatrical performances, comedy, qualification and immutable delivery
- Kind: source-family
- Aliases: AV20 Package E handoff; receiving expansion; Package E source pin; canonical viewer release; C21 integration; pinned viewer export; Hermes entry adapter; cumulative Packages A through D; C20 evidence reconciliation; visualizer work items; AV0-AV17; Operator's Workshop campaign; C14 independent review; C12/C13 findings; Builder coordination; AV0-AV19; C15 living workshop; AV18 living workshop; AV19 automatic DJ; automatic DJ implementation prompt; C16 recovery; C16 native closeout; AV16 maintained observer; completed implementation evidence; Package F F1 F2 campaign; F3 successor handoff; F4 background colleagues; Package F event inventory; modular test studio; Package F completed F1 F2 F3 F4 F5 F6; f388f796 standalone88; Splatter58022; final Package F closeout; Package G completed G1 G2 G3 G4 G5 G6 G7; b12ea00; Splatter58023; permanent copier; seven cowboy hats; smoking Bell; ten-second desk-pop board; Package H H1 H2 H3 H4 H5 H6; Package H inventory and defect register; H-D01 night lighting; H-D02 room-space confetti; H-D03 wet weather seam; H-D04 Pixel eye blend; H-R01 Atlas optics; H candidate cold standalone; native cleanup baseline; Package I Phase 1 choreography foundation; 9481957; standalone 58025; Package I Phase 2 A-D; theatrical performance effects; authored comedy; immutable Phase 2 preview
- Summary: The canonical guide, checkpoints and distribution record route to recovered Phase 1 administration and the Phase 2 design, independent review, repaired candidates, native closeout and exact publication. Six original routines gain optional six-look theater, low fog, late arrival, wrong-count recovery, solos, Bell exchanges and Worker answers under bounded compatible selection. The source-disabled immutable copy is exported from its qualified Git revision; previous A-H/I copies and listener roots retain their own pins. Root alone integrates the requested F branch. Historical acceptance evidence remains accessible through checkpoints rather than being reinterpreted as new tests. Main, live desks, AV16 and owner visual/listening/fatigue gates are separate.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/release-files.txt; visualizer/export_viewer.py; visualizer/prototype/README.md; visualizer/prototype/music-performance.mjs; visualizer/prototype/performance-effects.mjs; visualizer/prototype/performance-variations.mjs; visualizer/prototype/qa/polish-i2-preservation.py
- Related: SRC-visualizer-sound; SRC-visualizer-awareness; JRN-visualizer-av-qualification; JRN-visualizer-observations
- Review: candidate
- Revision: 4219b507bb230a7bb375037884f06bf818d4d1c7cca20c4c901f58755bd3bc20

### `SRC-visualizer-rig` Find grounded performers, theatrical lighting and contact-preserving Worker articulation
- Kind: source-family
- Aliases: courier choreography; Bolt Reginald Tank Zip; twelve courier routines; email feeder and gripper; shared equipment geometry; receiving camera priority; P34 camera closeups; cast-specific writing shot; desk and window shots; qualified runtime art; Pixel rig; paper curl; capsule; work choreography; room registration; Aureus seated; finger articulation; contact shadows; C14 contact review; reduced motion; Stop pen; C16 rendered contact; tracked paper and pen; quiet office life; F2 canonical rig rehearsal; walking rolling colleague variants; Lark; Spool; Pip; background-colleagues; copier mouth and banner contacts; simpler grippers; worker-attachments; actual crown mouth and dual grips; cowboy-hats; country-wardrobe; Pixel dressing clip; office-stories; Bell; desk-pop-shot; desk-pop-board; casing depth; muzzle-ray ceiling hit; Package H equipment and courier night inheritance; continuous storm-to-rain paint; confetti room-space release at rim; Pixel visor compositor; Atlas aperture and partial sleep; ordinary companion contact; shared ensemble score; grounded walker supports; signed wheel travel; shoulder sockets; ceiling fixture lens origin; floor fog depth; Bell join grounded aisle; late dancer and wrong-count recovery; true solo; calibrated rear surface
- Summary: The canonical score drives planted walking support and distance-based wheel travel through entrances, phrases, formation changes, finale and exit. Authored anticipation, errors, notice and recovery keep character behavior deliberate. Solo and focal comedy use the exposed right aisle; Bell shares a calibrated support surface. performanceRearLip follows exposed segments of the existing desk silhouette and interpolates behind opaque equipment. Shoes, tires and shallow pools register at the exposed edge; low fog drifts and settles above it. The curve is a fixed-camera depth registration, not a surveyed three-dimensional floor. Fixed ceiling plates, yokes and rotating barrels place beams at their lens origins; six optional looks share the score beat and teardown. Original scene art, ambient lighting, seated hand/pen/paper registration and older office callers stay intact. Floor diagnostics and non-author native motion review supply distinct geometric and visual evidence.
- Evidence: visualizer/prototype/music-performance.mjs; visualizer/prototype/music-performance.test.mjs; visualizer/prototype/performance-effects.mjs; visualizer/prototype/performance-effects.test.mjs; visualizer/prototype/performance-variations.mjs; visualizer/prototype/performance-variations.test.mjs; visualizer/prototype/office-boss.mjs; visualizer/prototype/background-colleagues.mjs; visualizer/prototype/scene.js; visualizer/prototype/worker-groove.mjs; visualizer/prototype/README.md; visualizer/prototype/qa/polish-i2-floor-probe.mjs; visualizer/prototype/qa/polish-i2-writing-review.mjs
- Related: SRC-visualizer-awareness; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 4219b507bb230a7bb375037884f06bf818d4d1c7cca20c4c901f58755bd3bc20

### `SRC-visualizer-awareness` Trace optional Worker answers, safe hands and work-priority cancellation
- Kind: source-family
- Aliases: courier acknowledgement; busy Worker suppression; unknown-route gaze; idle hands-free glance; Entertainment Director; discovery journal; hands-free idle presentation; Atlas sideways eye; gaze while writing; working glances; pen adjustment; eye-first turn; C16 workshop gaze; held paper cues; reduced motion; F2 worker rehearsal; idle pen sleep wake; natural awareness sample; actual bass head motion; musicHeadBob; Atlas fixed shell lens dip; writing phase exit; audible Country wardrobe; exclusive headwear; finite optional performance; work preemption; permanent copier; Package H Pixel front thinking intake transition; one authored visor pair; Atlas partial sleepy lid; Atlas optic registry; atmosphere-off fallback; quiet producer waiting gate; seated Worker shoulder alternation; pen-landing gate; performance cancellation; authored Worker answer; contact-safe shared shoulder cue; source work priority
- Summary: Measured playback and current eligible work state reach the existing seated groove through app arbitration. Phase 2 blends a canonical left/right answer cue inside the shoulder budget and hand-preserving elbow solver. Local writing requires a landed nib and smaller amplitude; settled authoritative source-working can qualify reduced groove without a local prop. The ordinary Pixel writing witness and separately matched four-rig companion distinguish actual admission from controlled geometry. Accepted receipt/intake/outbound cues or changed current work identity/phase preempt theater; unchanged current heartbeats retain it. Owned roles/interactions, hidden/reduced presentation, mute, source/deck/context changes and disposal retain their cancellation paths. Existing gaze, headwear, optics, work contacts and source facts retain their owners. The guide/checkpoints preserve earlier H and I findings at their recorded revisions.
- Evidence: visualizer/prototype/app.js; visualizer/prototype/worker-groove.mjs; visualizer/prototype/worker-groove.test.mjs; visualizer/prototype/performance-variations.mjs; visualizer/prototype/cast-rig.js; visualizer/prototype/pixel-rig.js; visualizer/prototype/README.md; visualizer/prototype/qa/polish-i2-writing-review.mjs; visualizer/prototype/qa/polish-i2-source-priority.mjs
- Related: SRC-visualizer-rig; SRC-visualizer-sound; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 4219b507bb230a7bb375037884f06bf818d4d1c7cca20c4c901f58755bd3bc20

### `SRC-visualizer-sound` Find audible-deck timing, bounded performance policy and local music folders
- Kind: source-family
- Aliases: courier footsteps; original receiving foley; feeder motors; scoped receiving cancellation; email latch timing; cast audio; room and surface acoustics; owner listening and fatigue; Workshop sounds; cue timing; Director and Continuity volumes; original foley; printer sound; automatic DJ; independent music; owner track groups; volume slider; ducking; F2 Preview sound; 49 sound auditions; studio cue catalogue; createMusicMeter; real bass attacks; music-only analyser; independent SFX and soundtrack; Idle folder; Work ramping up; Working hard; Country folder; content SHA tags; audible dominant deck; durable byte-backed Blob; cigarette lighter drag Bell extinguish; desk-pop impact continuation; Package H Calm Ramp High Ramp Calm; native 120-second workload playback; four-cast bass response; music Web Lock gate; night Country colleagues; continuous rain audio envelope; Boy Band and K-Pop folders; decoded PCM beat grid; dominant deck occurrence; musical phrase lighting; elapsed occurrence cooldown; rare Bell join; plain no-effects performances
- Summary: Boy Band and K-Pop use the existing byte-backed music library beside workload folders and Country. The DJ exposes an owned audible deck with actual media position, beat, rate-adjusted BPM and locally measured rhythmic confidence. Choreography and theater sample that clock; no extra player, musical timer or perpetual renderer is introduced. Bounded weights, recent routine history, tempo/story/look compatibility, real elapsed cooldowns and admitted-performance gaps make plain/no-effects performances common and Bell joining rare. Accents follow measured beats and authored eight-count phrases, not recognized song sections. Actual-audio session checks distinguish ordinary scheduling from explicitly synthetic Studio rehearsals. Original sound synthesis, Country identity, bass motion, physical listening and subjective fatigue retain their separate scope.
- Evidence: visualizer/prototype/automatic-dj.mjs; visualizer/prototype/performance-beat-grid.mjs; visualizer/prototype/music-performance.mjs; visualizer/prototype/performance-variations.mjs; visualizer/prototype/performance-effects.mjs; visualizer/prototype/music-setup.html; visualizer/prototype/README.md; visualizer/prototype/qa/polish-i2-session.mjs; visualizer/prototype/qa/polish-i2-performance.mjs
- Related: SURF-operators-workshop; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 4219b507bb230a7bb375037884f06bf818d4d1c7cca20c4c901f58755bd3bc20
