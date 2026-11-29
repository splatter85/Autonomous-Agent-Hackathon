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

### `SRC-visualizer-campaign` C21 Visualizer integration and pinned release distribution
- Kind: source-family
- Aliases: C21 integration; pinned viewer export; cumulative Packages A through D; C20 evidence reconciliation; visualizer work items; AV0-AV17; Operator's Workshop campaign; C14 independent review; C12/C13 findings; Builder coordination; AV0-AV19; C15 living workshop; AV18 living workshop; AV19 automatic DJ; automatic DJ implementation prompt; C16 recovery; C16 native closeout; AV16 maintained observer; completed implementation evidence
- Summary: Start with the campaign and C21 checkpoint for authoritative C20 evidence, cumulative A–D engineering qualification and native delivery receipts. The canonical viewer lives in visualizer/. The distribution guide and immutable Git exporter build a pinned static copy for each entry and retain entry-owned observation settings on verified refresh. The native board owns stage status. Owner audition, final visual acceptance and an authorized maintained publisher remain open.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/POLISH_BACKLOG.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/export_viewer.py; visualizer/IMPLEMENTATION_PLAN.md; README.md
- Related: SRC-visualizer-sound; SRC-visualizer-awareness; JRN-visualizer-av-qualification; JRN-visualizer-observations
- Review: candidate
- Revision: 90eaf546eb48099622650bbe54073c39abd6a88e601f8498c43cc8678fdbc24a

### `SRC-visualizer-rig` Robot rig, prop handling and cast-specific camera closeups
- Kind: source-family
- Aliases: P34 camera closeups; cast-specific writing shot; desk and window shots; qualified runtime art; Pixel rig; paper curl; capsule; work choreography; room registration; Aureus seated; finger articulation; contact shadows; C14 contact review; reduced motion; Stop pen; C16 rendered contact; tracked paper and pen; quiet office life
- Summary: The four robots retain their registered artwork and calibrated contact geometry. P34 selects cast-specific writing, desk and window shots from witnessed moments. The camera uses one presentation clock, holds the rendered viewBox stable for activation and returns wide on interruption. The campaign checkpoint links C20's original handling inspections and the subsequent D1/D3 camera qualification.
- Evidence: visualizer/README.md; visualizer/CHECKPOINTS.md; visualizer/prototype/presentation-camera.mjs; visualizer/prototype/presentation-shots.mjs; visualizer/prototype/README.md; visualizer/prototype/scene.js; visualizer/prototype/scene-calibration.json; visualizer/prototype/motion.js; visualizer/prototype/cast-registration.json; visualizer/prototype/cast-rig.js; visualizer/prototype/cinematic-rig.js; visualizer/prototype/scene-finishing.js; visualizer/prototype/cinematic.test.mjs; visualizer/prototype/grips.js; visualizer/prototype/living-workshop.mjs
- Related: SRC-visualizer-awareness; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 90eaf546eb48099622650bbe54073c39abd6a88e601f8498c43cc8678fdbc24a

### `SRC-visualizer-awareness` Environmental gaze, working personality and optional idle events
- Kind: source-family
- Aliases: Entertainment Director; discovery journal; hands-free idle presentation; Atlas sideways eye; gaze while writing; working glances; pen adjustment; eye-first turn; C16 workshop gaze; held paper cues; reduced motion
- Summary: Awareness projects a tracked point into the eye frame and blends registered head turns while preserving work contact. The Entertainment Director schedules optional events only during eligible visible, idle, hands-free periods and suspends them during work, stale input, reduced motion or Stop. The discovery journal records witnessed decorative events separately from work and role evidence.
- Evidence: visualizer/prototype/awareness.js; visualizer/prototype/entertainment-director.mjs; visualizer/POLISH_BACKLOG.md; visualizer/prototype/awareness.test.mjs; visualizer/prototype/cast-rig.js; visualizer/prototype/pixel-head.js; visualizer/prototype/personality.js; visualizer/prototype/app.js
- Related: SRC-visualizer-rig; SRC-visualizer-sound; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 90eaf546eb48099622650bbe54073c39abd6a88e601f8498c43cc8678fdbc24a

### `SRC-visualizer-sound` Workshop foley, room acoustics and independent music
- Kind: source-family
- Aliases: cast audio; room and surface acoustics; owner listening and fatigue; Workshop sounds; cue timing; Director and Continuity volumes; original foley; printer sound; automatic DJ; independent music; owner track groups; volume slider; ducking
- Summary: The workshop sound module synthesizes local stereo workshop cues and manages ambient and weather playback. Character audio applies cast and room or material treatment while keeping role cues dry. The automatic DJ uses its independent soundtrack lifecycle and user-selected track groups. The canonical track list ships empty. Source-pinned engineering checks are recorded in the campaign. Music choice, physical listening and fatigue remain open.
- Evidence: visualizer/prototype/sound.js; visualizer/prototype/character-audio-polish.mjs; visualizer/prototype/automatic-dj.mjs; visualizer/prototype/README.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/prototype/sound.test.mjs; visualizer/prototype/app.js; visualizer/prototype/qa/sound-evidence.mjs; visualizer/prototype/automatic-dj.config.json; visualizer/prototype/automatic-dj.test.mjs
- Related: SURF-operators-workshop; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 90eaf546eb48099622650bbe54073c39abd6a88e601f8498c43cc8678fdbc24a
