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

### `SRC-visualizer-campaign` Find AV20 receiving expansion, C21 integration and pinned viewer distribution
- Kind: source-family
- Aliases: AV20 Package E handoff; receiving expansion; Package E source pin; canonical viewer release; C21 integration; pinned viewer export; Hermes entry adapter; cumulative Packages A through D; C20 evidence reconciliation; visualizer work items; AV0-AV17; Operator's Workshop campaign; C14 independent review; C12/C13 findings; Builder coordination; AV0-AV19; C15 living workshop; AV18 living workshop; AV19 automatic DJ; automatic DJ implementation prompt; C16 recovery; C16 native closeout; AV16 maintained observer; completed implementation evidence
- Summary: Use the campaign, checkpoints and distribution guide to reach the AV20 receiving expansion and its frozen runtime a85f798ef000934022b64dcfaba782e4e99552e2. The canonical Git-pinned export contains 79 payloads and preserves entry settings across verified refreshes. Separate Hermes and Codex copies were staged. The existing C21 integration remains the baseline. Adapter deployment, full AV16 source qualification and owner visual/listening acceptance remain separate.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/release-files.txt; visualizer/export_viewer.py; visualizer/POLISH_BACKLOG.md; visualizer/prototype/README.md; visualizer/IMPLEMENTATION_PLAN.md; README.md
- Related: SRC-visualizer-sound; SRC-visualizer-awareness; JRN-visualizer-av-qualification; JRN-visualizer-observations
- Review: candidate
- Revision: 720c878e87f4525e6070b74b31d0f6d6d5290f8d0b09a8e6966bcfc778fb0938

### `SRC-visualizer-rig` Find courier choreography, feeder geometry and cast-specific camera shots
- Kind: source-family
- Aliases: courier choreography; Bolt Reginald Tank Zip; twelve courier routines; email feeder and gripper; shared equipment geometry; receiving camera priority; P34 camera closeups; cast-specific writing shot; desk and window shots; qualified runtime art; Pixel rig; paper curl; capsule; work choreography; room registration; Aureus seated; finger articulation; contact shadows; C14 contact review; reduced motion; Stop pen; C16 rendered contact; tracked paper and pen; quiet office life
- Summary: The four original walking couriers each have a normal delivery and two comic routines. Their sheet feeds into the same registered rollers as the email gripper's sheet. Three machine families and independent inbound and outbound pipe styles preserve the original tray and outlet. The receiving camera frames a witnessed arrival when eligible. Work and desk shots take priority. Existing Worker casts retain their registered rig, grips, writing shots and interruption behavior.
- Evidence: visualizer/prototype/receiving-couriers.mjs; visualizer/prototype/receiving-equipment.mjs; visualizer/prototype/receiving-delivery.mjs; visualizer/prototype/presentation-shots.mjs; visualizer/prototype/presentation-camera.mjs; visualizer/prototype/presentation-shots.test.mjs; visualizer/prototype/receiving-couriers.test.mjs; visualizer/prototype/receiving-equipment.test.mjs; visualizer/README.md; visualizer/CHECKPOINTS.md; visualizer/prototype/README.md; visualizer/prototype/scene.js; visualizer/prototype/scene-calibration.json; visualizer/prototype/motion.js; visualizer/prototype/cast-registration.json; visualizer/prototype/cast-rig.js; visualizer/prototype/cinematic-rig.js; visualizer/prototype/scene-finishing.js; visualizer/prototype/cinematic.test.mjs; visualizer/prototype/grips.js; visualizer/prototype/living-workshop.mjs
- Related: SRC-visualizer-awareness; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 720c878e87f4525e6070b74b31d0f6d6d5290f8d0b09a8e6966bcfc778fb0938

### `SRC-visualizer-awareness` Trace environmental gaze, courier acknowledgement and optional idle events
- Kind: source-family
- Aliases: courier acknowledgement; busy Worker suppression; unknown-route gaze; idle hands-free glance; Entertainment Director; discovery journal; hands-free idle presentation; Atlas sideways eye; gaze while writing; working glances; pen adjustment; eye-first turn; C16 workshop gaze; held paper cues; reduced motion
- Summary: Awareness projects a tracked point into the eye frame and blends registered head turns while preserving work contact. In AV20 the idle, hands-free Worker can glance at a visible desk-drop courier and acknowledge its handoff. Busy work, held props and reduced motion suppress that response. Unknown routes provide no directional target. The Entertainment Director and journal keep optional witnessed idle events separate from work and role facts.
- Evidence: visualizer/prototype/app.js; visualizer/prototype/awareness.js; visualizer/prototype/receiving-delivery.mjs; visualizer/prototype/qa/polish-e-qualification.mjs; visualizer/prototype/entertainment-director.mjs; visualizer/POLISH_BACKLOG.md; visualizer/prototype/awareness.test.mjs; visualizer/prototype/cast-rig.js; visualizer/prototype/pixel-head.js; visualizer/prototype/personality.js
- Related: SRC-visualizer-rig; SRC-visualizer-sound; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 720c878e87f4525e6070b74b31d0f6d6d5290f8d0b09a8e6966bcfc778fb0938

### `SRC-visualizer-sound` Find original receiving foley, room acoustics and independent music
- Kind: source-family
- Aliases: courier footsteps; original receiving foley; feeder motors; scoped receiving cancellation; email latch timing; cast audio; room and surface acoustics; owner listening and fatigue; Workshop sounds; cue timing; Director and Continuity volumes; original foley; printer sound; automatic DJ; independent music; owner track groups; volume slider; ducking
- Summary: The workshop synthesizes four courier footstep families and three machine feed cues locally. The receiving controller ties steps, latch and roller sounds to visible beats. Muting, reduced motion, quiet limits and receipt cancellation use the existing sound graph. Character and room treatment and the independent DJ retain their own controls. The canonical music list is empty. Engineering checks cover signal and scheduling. Physical listening and fatigue await the owner.
- Evidence: visualizer/prototype/sound.js; visualizer/prototype/receiving-delivery.mjs; visualizer/prototype/receiving-sounds.test.mjs; visualizer/prototype/app.js; visualizer/prototype/character-audio-polish.mjs; visualizer/prototype/automatic-dj.mjs; visualizer/prototype/README.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/prototype/sound.test.mjs; visualizer/prototype/qa/sound-evidence.mjs; visualizer/prototype/automatic-dj.config.json; visualizer/prototype/automatic-dj.test.mjs
- Related: SURF-operators-workshop; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 720c878e87f4525e6070b74b31d0f6d6d5290f8d0b09a8e6966bcfc778fb0938
