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

### `SRC-visualizer-campaign` Find completed Package G, preserved F/E releases and separate source/owner gates
- Kind: source-family
- Aliases: AV20 Package E handoff; receiving expansion; Package E source pin; canonical viewer release; C21 integration; pinned viewer export; Hermes entry adapter; cumulative Packages A through D; C20 evidence reconciliation; visualizer work items; AV0-AV17; Operator's Workshop campaign; C14 independent review; C12/C13 findings; Builder coordination; AV0-AV19; C15 living workshop; AV18 living workshop; AV19 automatic DJ; automatic DJ implementation prompt; C16 recovery; C16 native closeout; AV16 maintained observer; completed implementation evidence; Package F F1 F2 campaign; F3 successor handoff; F4 background colleagues; Package F event inventory; modular test studio; Package F completed F1 F2 F3 F4 F5 F6; f388f796 standalone88; Splatter58022; final Package F closeout; Package G completed G1 G2 G3 G4 G5 G6 G7; b12ea00; Splatter58023; permanent copier; seven cowboy hats; smoking Bell; ten-second desk-pop board
- Summary: All seven G engineering stages and its scoped native campaign are complete on work/agent-visualizer-polish-f-20261129. Frozen runtime b12ea00f2a3fdb1818b907c01d720296ae5fb097 has a 98-file standalone release on Splatter 58023. Canonical campaign/checkpoints/prototype guide link exact G closeout, native/NAV/RAM and publication. G 1 repairs confirmed defects; G 2 formalizes composed contacts/ownership; G 3 adds four folders and seven Country hats; G 4 adds cigarette/lighter/Bell; G 5 qualifies the checkpoint; G 6 adds witnessed shots/chained digital board; G 7 qualifies the final build. Completed F f388f7965dcf217788f050db7e75ed5bad653961, qualified E a85f798ef000934022b64dcfaba782e4e99552e2, old previews and A-D/C 21 remain intact. AV 16, owner acceptance, main and live-desk adoption remain separate.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/POLISH_BACKLOG.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/release-files.txt; visualizer/export_viewer.py; visualizer/prototype/README.md; visualizer/prototype/test-studio.html; visualizer/prototype/test-studio-catalog.mjs
- Related: SRC-visualizer-sound; SRC-visualizer-awareness; JRN-visualizer-av-qualification; JRN-visualizer-observations
- Review: candidate
- Revision: 02b5f4807675b1ef656d08d379b2e80fa3fd23e47db25f3fa9ebc4f1ec51f036

### `SRC-visualizer-rig` Find composed attachments, original colleagues, Country hats and finite office performances
- Kind: source-family
- Aliases: courier choreography; Bolt Reginald Tank Zip; twelve courier routines; email feeder and gripper; shared equipment geometry; receiving camera priority; P34 camera closeups; cast-specific writing shot; desk and window shots; qualified runtime art; Pixel rig; paper curl; capsule; work choreography; room registration; Aureus seated; finger articulation; contact shadows; C14 contact review; reduced motion; Stop pen; C16 rendered contact; tracked paper and pen; quiet office life; F2 canonical rig rehearsal; walking rolling colleague variants; Lark; Spool; Pip; background-colleagues; copier mouth and banner contacts; simpler grippers; worker-attachments; actual crown mouth and dual grips; cowboy-hats; country-wardrobe; Pixel dressing clip; office-stories; Bell; desk-pop-shot; desk-pop-board; casing depth; muzzle-ray ceiling hit
- Summary: Original Lark, Spool and Pip retain distinct plated silhouettes and simpler grippers; a service Spool fills birthday station 4. G exposes actual composed head/shell, mouth and both material grip frames/layers. Seven original hats use physical don/doff, exclusive headwear and reserved hands; Pixel uses a real dressing clip. The smoking story binds lighter/mouth/tray contacts; Bell's reprimand prompts extinguishing. Desk-pop records only a visibly painted shot, moves the gun with gripper recoil, ejects a side casing and derives ceiling impact/fallout from the muzzle ray. Three variants are selected once per occurrence. The digital board has calibrated window lanes, two linked chains, a 10-second hold and complete cleanup. E couriers/equipment and source semantics remain intact.
- Evidence: visualizer/prototype/background-colleagues.mjs; visualizer/prototype/background-colleagues.test.mjs; visualizer/prototype/living-workshop.mjs; visualizer/prototype/living-workshop.test.mjs; visualizer/prototype/colleague-exchange.mjs; visualizer/prototype/cast-rig.js; visualizer/prototype/pixel-head.js; visualizer/prototype/grips.js; visualizer/prototype/receiving-couriers.mjs; visualizer/prototype/receiving-equipment.mjs; visualizer/prototype/test-studio-inspector.mjs; visualizer/prototype/qa/polish-f-cast-check.mjs; visualizer/prototype/qa/polish-f-colleague-review.mjs; visualizer/prototype/worker-attachments.mjs; visualizer/prototype/pixel-rig.js; visualizer/prototype/cowboy-hats.mjs; visualizer/prototype/country-wardrobe.mjs; visualizer/prototype/hat-dressing.mjs; visualizer/prototype/office-stories.mjs; visualizer/prototype/desk-pop-shot.mjs; visualizer/prototype/desk-pop-board.mjs; visualizer/prototype/ceiling-impact.mjs; visualizer/prototype/qa/polish-g-desk-pop-review.mjs
- Related: SRC-visualizer-awareness; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 02b5f4807675b1ef656d08d379b2e80fa3fd23e47db25f3fa9ebc4f1ec51f036

### `SRC-visualizer-awareness` Trace environmental gaze, courier acknowledgement and optional idle events
- Kind: source-family
- Aliases: courier acknowledgement; busy Worker suppression; unknown-route gaze; idle hands-free glance; Entertainment Director; discovery journal; hands-free idle presentation; Atlas sideways eye; gaze while writing; working glances; pen adjustment; eye-first turn; C16 workshop gaze; held paper cues; reduced motion; F2 worker rehearsal; idle pen sleep wake; natural awareness sample; actual bass head motion; musicHeadBob; Atlas fixed shell lens dip; writing phase exit; audible Country wardrobe; exclusive headwear; finite optional performance; work preemption; permanent copier
- Summary: Primary choreography owns hands and objects while awareness blends tracked gaze/head turns. F's small head/optic movement follows measured soundtrack attacks during current quiet idle or head-down work, with working amplitude 65 percent of idle. G mounts headwear to that actual composed head or fixed Atlas shell. Audible Country admits finite dressing; busy work defers removal until a hand is free. Finite story, shot and board owners coordinate with work, camera and headwear within the existing loop. Stop, pause, hidden/reduced-motion and context/source changes cancel optional owners/cues. The copier is permanent scenery independent of temporary scenes. Decorations never mutate source facts.
- Evidence: visualizer/prototype/app.js; visualizer/prototype/music-motion.mjs; visualizer/prototype/music-motion.test.mjs; visualizer/prototype/automatic-dj.mjs; visualizer/prototype/pixel-head.js; visualizer/prototype/cast-rig.js; visualizer/prototype/polish.mjs; visualizer/prototype/polish.test.mjs; visualizer/prototype/awareness.js; visualizer/prototype/test-studio-catalog.mjs; visualizer/prototype/qa/polish-f-music-check.mjs; visualizer/POLISH_BACKLOG.md; visualizer/prototype/worker-attachments.mjs; visualizer/prototype/country-wardrobe.mjs; visualizer/prototype/office-stories.mjs; visualizer/prototype/desk-pop-shot.mjs; visualizer/prototype/desk-pop-board.mjs; visualizer/prototype/living-workshop.mjs
- Related: SRC-visualizer-rig; SRC-visualizer-sound; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 02b5f4807675b1ef656d08d379b2e80fa3fd23e47db25f3fa9ebc4f1ec51f036

### `SRC-visualizer-sound` Find local music folders, audible Country identity, bass motion and finite sound cues
- Kind: source-family
- Aliases: courier footsteps; original receiving foley; feeder motors; scoped receiving cancellation; email latch timing; cast audio; room and surface acoustics; owner listening and fatigue; Workshop sounds; cue timing; Director and Continuity volumes; original foley; printer sound; automatic DJ; independent music; owner track groups; volume slider; ducking; F2 Preview sound; 49 sound auditions; studio cue catalogue; createMusicMeter; real bass attacks; music-only analyser; independent SFX and soundtrack; Idle folder; Work ramping up; Working hard; Country folder; content SHA tags; audible dominant deck; durable byte-backed Blob; cigarette lighter drag Bell extinguish; desk-pop impact continuation
- Summary: Effects remain original local synthesis with independent effects/music controls. Owner-local setup has Idle, Work ramping up, Working hard and Country directory pickers. Content identity separates workload membership from Country tagging; Country-only tracks use explicit eligibility and bounded interludes. Verified byte-backed Blobs and atomic updates preserve songs after source folders move. getAudibleTrack exposes only an owned running dominant deck with positive output; blocked, suspended, hidden or silent playback cannot start dressing. F's 36-155Hz repeated-bass detector still drives eligible head motion without BPM tags, microphone or another soundtrack. G adds finite lighter, drag, boss, extinguish cues and a witnessed shot/impact; narrow same-occurrence continuation permits fast-rehearsal impact without relaxing unrelated cue exclusion. Disposal/prefix cancellation prevent late sound. Studio auditions are explicit; automatic music stays disabled. Physical listening/fatigue is separate.
- Evidence: visualizer/prototype/sound.js; visualizer/prototype/automatic-dj.mjs; visualizer/prototype/automatic-dj.test.mjs; visualizer/prototype/music-motion.mjs; visualizer/prototype/music-motion.test.mjs; visualizer/prototype/automatic-dj.config.json; visualizer/prototype/app.js; visualizer/prototype/test-studio-runtime.mjs; visualizer/prototype/test-studio-catalog.mjs; visualizer/prototype/qa/polish-f-music-check.mjs; visualizer/prototype/README.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/prototype/automatic-dj-core.mjs; visualizer/prototype/music-tags.mjs; visualizer/prototype/c18-dj-library.mjs; visualizer/prototype/c18-dj-prepare.mjs; visualizer/prototype/c18-dj-setup.mjs; visualizer/prototype/music-setup.html; visualizer/prototype/office-story-audio.mjs; visualizer/prototype/country-wardrobe.mjs; visualizer/prototype/desk-pop-shot.mjs
- Related: SURF-operators-workshop; JRN-visualizer-av-qualification
- Review: candidate
- Revision: 02b5f4807675b1ef656d08d379b2e80fa3fd23e47db25f3fa9ebc4f1ec51f036
