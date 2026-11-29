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

### `SRC-visualizer-campaign` Find completed Package F, standalone delivery and retained AV20/C21 gates
- Kind: source-family
- Aliases: AV20 Package E handoff; receiving expansion; Package E source pin; canonical viewer release; C21 integration; pinned viewer export; Hermes entry adapter; cumulative Packages A through D; C20 evidence reconciliation; visualizer work items; AV0-AV17; Operator's Workshop campaign; C14 independent review; C12/C13 findings; Builder coordination; AV0-AV19; C15 living workshop; AV18 living workshop; AV19 automatic DJ; automatic DJ implementation prompt; C16 recovery; C16 native closeout; AV16 maintained observer; completed implementation evidence; Package F F1 F2 campaign; F3 successor handoff; F4 background colleagues; Package F event inventory; modular test studio; Package F completed F1 F2 F3 F4 F5 F6; f388f796 standalone88; Splatter58022; final Package F closeout
- Summary: All six Package F engineering stages are completed on work/agent-visualizer-polish-f-20261129. The frozen runtime is f388f7965dcf217788f050db7e75ed5bad653961; its canonical standalone release contains 88 files. Follow the parent campaign, checkpoints and prototype guide to the final closeout, native records and immutable Splatter port 58022 preview. F3 supplies continuous capture and inspection, F4 original Lark/Spool/Pip colleagues, F5 supporting scene refinements and measured-bass head motion, and F6 consolidated Windows qualification. The original F1/F2 handoff is historical. Qualified Package E a85f798ef000934022b64dcfaba782e4e99552e2 and A-D/C21 remain intact. AV16 producer and owner visual/listening/fatigue gates remain separate; main and live desk deployment were not part of this target.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/POLISH_BACKLOG.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/release-files.txt; visualizer/export_viewer.py; visualizer/prototype/README.md; visualizer/prototype/test-studio.html; visualizer/prototype/test-studio-catalog.mjs
- Related: SRC-visualizer-sound; SRC-visualizer-awareness; JRN-visualizer-av-qualification; JRN-visualizer-observations
- Review: candidate
- Revision: 242d283646ed2e81b8173ab80c75b92a4beedf02bdc93bfa599066318991e330

### `SRC-visualizer-rig` Find original supporting colleagues, courier geometry and registered Worker motion
- Kind: source-family
- Aliases: courier choreography; Bolt Reginald Tank Zip; twelve courier routines; email feeder and gripper; shared equipment geometry; receiving camera priority; P34 camera closeups; cast-specific writing shot; desk and window shots; qualified runtime art; Pixel rig; paper curl; capsule; work choreography; room registration; Aureus seated; finger articulation; contact shadows; C14 contact review; reduced motion; Stop pen; C16 rendered contact; tracked paper and pen; quiet office life; F2 canonical rig rehearsal; walking rolling colleague variants; Lark; Spool; Pip; background-colleagues; copier mouth and banner contacts; simpler grippers
- Summary: Package F's background-colleagues module defines original Lark, Spool and Pip with distinct plated silhouettes, optics and simpler grippers; a Spool service variant occupies the fourth birthday station. Living Workshop retains passer, coffee and birthday timing while controlling grounded gait, wheel travel, visible cups, mouth/copier contacts, banner grips and the moving table handle. The qualified E courier and equipment modules retain four couriers, twelve routines and shared receiving anchors. The Worker keeps its registered limbs and object ownership; music movement composes only into the head or optic. The studio inspector frames or isolates the same canonical SVG rather than a separately maintained rig.
- Evidence: visualizer/prototype/background-colleagues.mjs; visualizer/prototype/background-colleagues.test.mjs; visualizer/prototype/living-workshop.mjs; visualizer/prototype/living-workshop.test.mjs; visualizer/prototype/colleague-exchange.mjs; visualizer/prototype/cast-rig.js; visualizer/prototype/pixel-head.js; visualizer/prototype/grips.js; visualizer/prototype/receiving-couriers.mjs; visualizer/prototype/receiving-equipment.mjs; visualizer/prototype/test-studio-inspector.mjs; visualizer/prototype/qa/polish-f-cast-check.mjs; visualizer/prototype/qa/polish-f-colleague-review.mjs
- Related: SRC-visualizer-awareness; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 242d283646ed2e81b8173ab80c75b92a4beedf02bdc93bfa599066318991e330

### `SRC-visualizer-awareness` Trace environmental gaze, courier acknowledgement and optional idle events
- Kind: source-family
- Aliases: courier acknowledgement; busy Worker suppression; unknown-route gaze; idle hands-free glance; Entertainment Director; discovery journal; hands-free idle presentation; Atlas sideways eye; gaze while writing; working glances; pen adjustment; eye-first turn; C16 workshop gaze; held paper cues; reduced motion; F2 worker rehearsal; idle pen sleep wake; natural awareness sample; actual bass head motion; musicHeadBob; Atlas fixed shell lens dip; writing phase exit
- Summary: Awareness blends tracked gaze and registered head turns while primary choreography owns hands and objects. Package F adds a separate small head/optic displacement from measured attacks on the actual music bus. Eligible quiet idle and head-down working use current evidence; working amplitude is 65 percent of idle. Pixel, Sonny and C-3PO move at the neck; Atlas moves the lens within its fixed shell. Higher-priority actions, manual posing, reduced motion, music mute, pause, Stop, hiding and the writing-to-thinking transition clear the response. No additional animation loop or source mutation is introduced. The studio's music reference is descriptive and starts no soundtrack.
- Evidence: visualizer/prototype/app.js; visualizer/prototype/music-motion.mjs; visualizer/prototype/music-motion.test.mjs; visualizer/prototype/automatic-dj.mjs; visualizer/prototype/pixel-head.js; visualizer/prototype/cast-rig.js; visualizer/prototype/polish.mjs; visualizer/prototype/polish.test.mjs; visualizer/prototype/awareness.js; visualizer/prototype/test-studio-catalog.mjs; visualizer/prototype/qa/polish-f-music-check.mjs; visualizer/POLISH_BACKLOG.md
- Related: SRC-visualizer-rig; SRC-visualizer-sound; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 242d283646ed2e81b8173ab80c75b92a4beedf02bdc93bfa599066318991e330

### `SRC-visualizer-sound` Find original cues, independent soundtrack and actual-bass motion signal
- Kind: source-family
- Aliases: courier footsteps; original receiving foley; feeder motors; scoped receiving cancellation; email latch timing; cast audio; room and surface acoustics; owner listening and fatigue; Workshop sounds; cue timing; Director and Continuity volumes; original foley; printer sound; automatic DJ; independent music; owner track groups; volume slider; ducking; F2 Preview sound; 49 sound auditions; studio cue catalogue; createMusicMeter; real bass attacks; music-only analyser; independent SFX and soundtrack
- Summary: Workshop sound remains locally synthesized with independent effects and music controls. The canonical soundtrack list is empty; owner tracks stay local to the browser origin. Package F lazily samples the existing running DJ mix for repeated 36-155 Hz attacks through music-motion.mjs, without BPM tags, microphone input or another soundtrack. Sustained bass and treble-only passages do not drive a timed nod. Music ownership, actual scheduled playback, context state and volume gate sampling; disposal disconnects the analyser. The studio can explicitly audition existing effects but never starts automatic music. Native PCM, graph and visible-motion measurements are engineering evidence; physical listening and fatigue await the owner.
- Evidence: visualizer/prototype/sound.js; visualizer/prototype/automatic-dj.mjs; visualizer/prototype/automatic-dj.test.mjs; visualizer/prototype/music-motion.mjs; visualizer/prototype/music-motion.test.mjs; visualizer/prototype/automatic-dj.config.json; visualizer/prototype/app.js; visualizer/prototype/test-studio-runtime.mjs; visualizer/prototype/test-studio-catalog.mjs; visualizer/prototype/qa/polish-f-music-check.mjs; visualizer/prototype/README.md; visualizer/RUNTIME_DISTRIBUTION.md
- Related: SURF-operators-workshop; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 242d283646ed2e81b8173ab80c75b92a4beedf02bdc93bfa599066318991e330
