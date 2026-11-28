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

### `SRC-visualizer-campaign` Visualizer campaign and verification
- Kind: source-family
- Aliases: visualizer work items; AV0-AV17; Operator's Workshop campaign
- Summary: Read the campaign and latest checkpoints for scope, integration and remaining gates. AV12-AV14 have qualified standalone implementation; AV11 and AV15 retain actual listening. AV16 requires the actual producer and AV17 owns integrated regression and owner acceptance. The campaign links to the native status board.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/IMPLEMENTATION_PLAN.md; README.md
- Related: SRC-visualizer-sound; SRC-visualizer-awareness; JRN-visualizer-av-qualification; JRN-visualizer-observations
- Review: candidate
- Revision: 73c1540dea92fd15aae8f3145511e98750cf7bffce9db82b71f618dfb67fc73f

### `SRC-visualizer-rig` Robot rig, props and motion
- Kind: source-family
- Aliases: Pixel rig; paper curl; capsule; work choreography; room registration; Aureus seated; finger articulation; contact shadows
- Summary: Start at the C12 continuation, prototype guide and preserved scene calibration. The scene and contact solver preserve held paper, nib and carrier ownership; source-derived cast fingers and seated Aureus support retain those anchors. Scene finishing adds restrained shadows and tube reflections. Complete hidden anatomy remains outside the fixed-camera art.
- Evidence: visualizer/README.md; visualizer/prototype/README.md; visualizer/prototype/scene.js; visualizer/prototype/scene-calibration.json; visualizer/prototype/motion.js; visualizer/prototype/cast-registration.json; visualizer/prototype/cast-rig.js; visualizer/prototype/cinematic-rig.js; visualizer/prototype/scene-finishing.js; visualizer/prototype/cinematic.test.mjs
- Related: SRC-visualizer-awareness; JRN-visualizer-av-qualification
- Review: candidate
- Revision: c3a1a34a5e82d1b45f7a30eb2a7cae52b6aebeb71ab7a5539642010a2b2a4b5b

### `SRC-visualizer-awareness` Environmental gaze and working personality
- Kind: source-family
- Aliases: Atlas sideways eye; gaze while writing; working glances; pen adjustment; eye-first turn
- Summary: Awareness projects tracked prop positions into supported eye frames and leads registered head turns. Seeded glances compose over primary contact choreography; pen adjustment is limited to a clear nib interval. Confirmed-work and idle gates prevent cosmetic acting from inventing agent events.
- Evidence: visualizer/prototype/awareness.js; visualizer/prototype/awareness.test.mjs; visualizer/prototype/cast-rig.js; visualizer/prototype/pixel-head.js; visualizer/prototype/personality.js; visualizer/prototype/app.js
- Related: SRC-visualizer-rig; SRC-visualizer-sound; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 73c1540dea92fd15aae8f3145511e98750cf7bffce9db82b71f618dfb67fc73f

### `SRC-visualizer-sound` Local workshop sound and cue timing
- Kind: source-family
- Aliases: Workshop sounds; cue timing; Director and Continuity volumes; original foley; printer sound
- Summary: A sound gesture enables the original synthesized stereo mix. Physical draw hooks and explicit demonstration role events trigger cues; mute, pause, reset and hidden tabs cancel voices. Independent category gains keep frequent Continuity quieter. Source recipes and test/capture routes require no remote sound service; audible listening remains open.
- Evidence: visualizer/prototype/sound.js; visualizer/prototype/sound.test.mjs; visualizer/prototype/app.js; visualizer/prototype/qa/sound-evidence.mjs; visualizer/prototype/README.md
- Related: SURF-operators-workshop; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 73c1540dea92fd15aae8f3145511e98750cf7bffce9db82b71f618dfb67fc73f
