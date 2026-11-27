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
- Summary: Start with build order v14 and follow Prompts 1, 2, 3, 3B, 4 and 5 one at a time. Each stage takes the prior stage's handoff. V14 resolves older sequence references found inside individual prompts.
- Evidence: setup/BUILD_ORDER_MINIMAL_V14.md; README.md
- Related: SRC-ethos-rule-books
- Review: candidate
- Revision: 6d461072c49b8d792277a8e39ce1acd3b5a3e72f03a472dc9c32568a66216176

### `SRC-shared-inbox` Shared inbox and work orders
- Kind: source-family
- Aliases: Mailpit; desk-drop; outside work; work intake; originals; review pile
- Summary: The architecture puts Mailpit and desk-drop submissions into one oldest-first Inbox. Prompt 1 and the Intake rules specify preserving the originals and writing one work order per item. The Worker starts from the complete order. The pinned prompt packet specifies the email baseline, and the architecture routes the expanded two-input scope.
- Evidence: docs/ARCHITECTURE.md; setup/PROMPT_01_SETUP_ETHOS_V0_24.md; setup/contracts/INTAKE_RULES_V1.md; setup/PROMPT_03B_RESILIENCE_SKILLS_V0_3.md
- Related: SRC-ethos-rule-books; SRC-bench-evidence
- Review: candidate
- Revision: 6d461072c49b8d792277a8e39ce1acd3b5a3e72f03a472dc9c32568a66216176

### `SRC-ethos-rule-books` ETHOS rule books
- Kind: source-family
- Aliases: ETHOS roles; Worker; Director; Continuity; Intake; owner list; STOP rules
- Summary: Build order v14 identifies the versioned Worker, Director, Continuity, Intake and STOP rule books and the owner's list. Use these files for role ownership, outside-request scope and the owner STOP boundary.
- Evidence: setup/BUILD_ORDER_MINIMAL_V14.md; setup/contracts/WORKER_RULES_V4.md; setup/contracts/DIRECTOR_RULES_V3.md; setup/contracts/CONTINUITY_RULES_V4.md; setup/contracts/INTAKE_RULES_V1.md; setup/contracts/STOP_RULES_V2.md; setup/contracts/OWNER_LIST_V1.md
- Related: none
- Review: candidate
- Revision: 6d461072c49b8d792277a8e39ce1acd3b5a3e72f03a472dc9c32568a66216176

### `SRC-bench-evidence` Bench evidence and judge traces
- Kind: source-family
- Aliases: benchmark evidence; evaluator; run trace; destination verification; judge package
- Summary: Prompts 4 and 5 specify independent destination checks, assistance and timing, model usage, and sanitized run traces. The architecture identifies the pending exact-duplicate and cross-route revision cases. Use these documents to plan and locate checks. Run receipts will need separate source-backed routes when available.
- Evidence: setup/PROMPT_04_TEST_AND_REPAIR_V0_10.md; setup/PROMPT_05_PACKAGE_FOR_JUDGES_V0_3.md; docs/ARCHITECTURE.md
- Related: none
- Review: candidate
- Revision: 6d461072c49b8d792277a8e39ce1acd3b5a3e72f03a472dc9c32568a66216176

### `SRC-visualizer-campaign` Visualizer campaign and verification
- Kind: source-family
- Aliases: visualizer work items; AV0-AV12; Operator's Workshop campaign
- Summary: Read the campaign for stage scope, producer dependency and qualification. The checkpoint ledger records reviewed prototype observations and the earlier APL-to-Hackathon transfer. The campaign links to the native work board for stage status.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; README.md
- Related: none
- Review: candidate
- Revision: 6d461072c49b8d792277a8e39ce1acd3b5a3e72f03a472dc9c32568a66216176

### `SRC-visualizer-rig` Robot rig, props and motion
- Kind: source-family
- Aliases: Pixel rig; paper curl; capsule; work choreography; room registration
- Summary: Start with the rig guide and scene calibration. The scene handles visible props and paper shape, while the motion module drives contacts for the shared workstation. Cast registration identifies the alternative character and room assets.
- Evidence: visualizer/README.md; visualizer/prototype/scene.js; visualizer/prototype/scene-calibration.json; visualizer/prototype/motion.js; visualizer/prototype/cast-registration.json
- Related: none
- Review: candidate
- Revision: 6d461072c49b8d792277a8e39ce1acd3b5a3e72f03a472dc9c32568a66216176
