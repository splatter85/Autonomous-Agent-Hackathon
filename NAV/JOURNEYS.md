# Repository Journeys

Status: SEEDED
Source revision: unresolved

Record user, data, item, and operational lifecycles with entry, transitions,
state, persistence, failure paths, and terminal conditions.

## Journeys

<!-- Add JRN-* records using SCHEMA.md. -->
### `JRN-visualizer-observations` Follow source observations from original receipt to Work and destination evidence
- Kind: journey
- Aliases: original capture evidence; received occurrence; source identity and replay; neutral unknown receipt; source-bound arrival; Hermes maintained feed; Stage 4 destination readback; source-to-screen recovery; scoped producer watermark; AV16 source-to-screen qualification; six historical receiving orders; sanitized export; transfer history; stale counters; dispatch and delivery; AV16 actual producer; saved not live; ETHOS Builder handoff; producer-owned snapshot; C14 observation architecture; maintained observation reader; C16 observer; authored fixture; fixed loopback GET; heartbeat expiry; producer-owned cut; synthetic rehearsal isolation
- Summary: Start at the contract and maintained feed. A new, contiguous version 2 received event may carry the authoritative mailpit or desk-drop source and its original UTC capture time. The accepted poll callback alone can offer that arrival. Missing route stays neutral. Snapshots, saved imports, duplicates, catch-up and reconnect baselines stay quiet. The six-slot visual queue can coalesce animation while Work keeps each observed fact. C21's actual transport and independently corroborated historical reports and destinations retain their original scope. For a synthetic test, launch the separate F2 studio. Its child suppresses observation startup and sandbox control before the rehearsal starts. The studio cannot validate an operational receipt.
- Evidence: visualizer/prototype/RUNTIME_INTERFACE.md; visualizer/prototype/receiving-arrivals.mjs; visualizer/prototype/observation-feed.mjs; visualizer/prototype/observations.js; visualizer/prototype/receiving-arrivals.test.mjs; docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/prototype/observation-source.json; visualizer/prototype/qa/c21-ethos-destination.py; docs/ARCHITECTURE.md; visualizer/prototype/work-list.js; visualizer/prototype/observation-feed.test.mjs; visualizer/prototype/fixtures/maintained-observation-fixture.json; visualizer/prototype/test-studio-runtime.mjs
- Related: SRC-visualizer-campaign; SURF-operators-workshop
- Review: candidate
- Revision: 3e4a091fdd8cf53c630cd9dd0f9aeb2e2a12ff3825394c43432152c94d8bfcdb

### `JRN-visualizer-av-qualification` Trace standalone visual, motion and audio qualification
- Kind: journey
- Aliases: Package E qualification; 27 equipment combinations; twelve delivery matrix; 21 email positions; same-PC performance; AV20 native films; C20 frozen qualification; Package D D3 regression; Cinema ResizeObserver; actual Hermes browser qualification; four-cast visual qualification; 64-case matrix; browser recording; audio sync; queued intake nib contact; sound fatigue; 80 ms; C14 qualification defects; archive preservation; C16 headed Chrome; qualified source run; mute-audio; contact displacement control; Package F studio qualification; F1 F2 camera and transport checks
- Summary: The checkpoint links the C20 and C21 four-cast engineering evidence and the AV20 Windows qualification at a85f798ef000934022b64dcfaba782e4e99552e2. Follow the Package E QA driver and public prototype guide for 27 equipment combinations, twelve courier deliveries, 21 email positions, four motion films and lifecycle checks. The matched comparison covers 7,940 frame intervals on one PC. Owner visual acceptance, physical listening and fatigue remain open. For F1 and F2, follow the prototype guide to the Windows browser qualification and unit checks. The studio check exercises 200 direct controls and 27 reference cases, delayed camera/work assertions, hidden and reduced-motion handling, and the ordinary viewer as a source-startup control.
- Evidence: visualizer/CHECKPOINTS.md; visualizer/prototype/qa/polish-e-qualification.mjs; visualizer/prototype/README.md; visualizer/prototype/package.json; visualizer/RUNTIME_DISTRIBUTION.md; docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/prototype/qa/polish-d2-browser.mjs; visualizer/prototype/qa/av15-browser.mjs; visualizer/prototype/qa/av15-probe.js; visualizer/prototype/qa/av15-edges.mjs; visualizer/prototype/qa/av15-audit.mjs; visualizer/prototype/preview-state.js; visualizer/prototype/preview-state.test.mjs; visualizer/prototype/qa/polish-f-studio-check.mjs; visualizer/prototype/test-studio-catalog.test.mjs; visualizer/prototype/test-studio-performers.test.mjs
- Related: SRC-visualizer-campaign; SRC-visualizer-sound; SRC-visualizer-awareness; SRC-visualizer-rig
- Review: candidate
- Revision: 3e4a091fdd8cf53c630cd9dd0f9aeb2e2a12ff3825394c43432152c94d8bfcdb
