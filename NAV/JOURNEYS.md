# Repository Journeys

Status: SEEDED
Source revision: unresolved

Record user, data, item, and operational lifecycles with entry, transitions,
state, persistence, failure paths, and terminal conditions.

## Journeys

<!-- Add JRN-* records using SCHEMA.md. -->
### `JRN-visualizer-observations` Follow source observations from original receipt to Work and destination evidence
- Kind: journey
- Aliases: original capture evidence; received occurrence; source identity and replay; neutral unknown receipt; source-bound arrival; Hermes maintained feed; Stage 4 destination readback; source-to-screen recovery; scoped producer watermark; AV16 source-to-screen qualification; six historical receiving orders; sanitized export; transfer history; stale counters; dispatch and delivery; AV16 actual producer; saved not live; ETHOS Builder handoff; producer-owned snapshot; C14 observation architecture; maintained observation reader; C16 observer; authored fixture; fixed loopback GET; heartbeat expiry; producer-owned cut; synthetic rehearsal isolation; F3 capture provenance; F5 current activity gate
- Summary: Start at the maintained observation contract. Only a new contiguous version 2 received event carrying authoritative original capture evidence can nominate an arrival from the accepted poll callback. Missing routes stay neutral; snapshots, imports, duplicates, catch-up and reconnect baselines stay quiet. C21's actual transport and historical reports/destinations retain their original scope. Package F's synthetic child suppresses source and sandbox startup before construction, including inspection and capture. In the normal viewer, music head motion requires current explicit idle or working evidence; stale, unknown and imported facts cannot imply activity or queue emptiness. Decorative head motion never changes a source fact or creates a receipt.
- Evidence: visualizer/prototype/RUNTIME_INTERFACE.md; visualizer/prototype/receiving-arrivals.mjs; visualizer/prototype/observation-feed.mjs; visualizer/prototype/observations.js; visualizer/prototype/observation-source.json; visualizer/prototype/app.js; visualizer/prototype/test-studio-runtime.mjs; visualizer/prototype/test-studio-inspector.mjs; visualizer/prototype/qa/polish-f-studio-check.mjs; docs/campaigns/AGENT-VISUALIZER/README.md; docs/ARCHITECTURE.md
- Related: SRC-visualizer-campaign; SURF-operators-workshop
- Review: candidate
- Revision: 242d283646ed2e81b8173ab80c75b92a4beedf02bdc93bfa599066318991e330

### `JRN-visualizer-av-qualification` Trace standalone visual, motion and audio qualification
- Kind: journey
- Aliases: Package E qualification; 27 equipment combinations; twelve delivery matrix; 21 email positions; same-PC performance; AV20 native films; C20 frozen qualification; Package D D3 regression; Cinema ResizeObserver; actual Hermes browser qualification; four-cast visual qualification; 64-case matrix; browser recording; audio sync; queued intake nib contact; sound fatigue; 80 ms; C14 qualification defects; archive preservation; C16 headed Chrome; qualified source run; mute-audio; contact displacement control; Package F studio qualification; F1 F2 camera and transport checks; F3 continuous capture; F4 Lark Spool Pip review; F5 bass motion; F6 standalone export; 4340 native frame intervals
- Summary: The checkpoints retain C20/C21 and Package E engineering evidence at their original source pins. Package F is qualified on Windows Splatter at runtime f388f7965dcf217788f050db7e75ed5bad653961. Its scope includes 275 unit tests, all 200 direct studio actions, 18 continuous capture bookmarks, independent bright/study supporting-cast contact and motion review, and actual bass-driven head/optic measurements with synthetic untagged PCM. The matched A/B/B/A comparison to F1/F2 covers 4,340 native intervals and twelve complete controlled office lifecycles. An 88-file exact Git export, twelve refresh boundaries and cold exported browser capture pass. Physical listening, fatigue and owner visual acceptance remain separate. Each report retains its actual source and native-time versus controlled-clock scope.
- Evidence: visualizer/CHECKPOINTS.md; visualizer/prototype/README.md; visualizer/prototype/package.json; visualizer/prototype/qa/polish-f-studio-check.mjs; visualizer/prototype/qa/polish-f-inspection-check.mjs; visualizer/prototype/qa/polish-f-cast-check.mjs; visualizer/prototype/qa/polish-f-colleague-review.mjs; visualizer/prototype/qa/polish-f-music-check.mjs; visualizer/prototype/qa/polish-f-performance.mjs; visualizer/prototype/qa/polish-f-export-check.mjs; visualizer/prototype/qa/polish-f-preservation.py; visualizer/prototype/qa/c21-export-viewer-test.py; visualizer/RUNTIME_DISTRIBUTION.md; docs/campaigns/AGENT-VISUALIZER/README.md
- Related: SRC-visualizer-campaign; SRC-visualizer-sound; SRC-visualizer-awareness; SRC-visualizer-rig
- Review: candidate
- Revision: 242d283646ed2e81b8173ab80c75b92a4beedf02bdc93bfa599066318991e330
