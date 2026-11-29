# Repository Journeys

Status: SEEDED
Source revision: unresolved

Record user, data, item, and operational lifecycles with entry, transitions,
state, persistence, failure paths, and terminal conditions.

## Journeys

<!-- Add JRN-* records using SCHEMA.md. -->
### `JRN-visualizer-observations` Follow saved and maintained observations to Work and destination evidence
- Kind: journey
- Aliases: Hermes maintained feed; Stage 4 destination readback; source-to-screen recovery; scoped producer watermark; AV16 source-to-screen qualification; six historical receiving orders; sanitized export; transfer history; stale counters; dispatch and delivery; AV16 actual producer; saved not live; ETHOS Builder handoff; producer-owned snapshot; C14 observation architecture; maintained observation reader; C16 observer; authored fixture; fixed loopback GET; heartbeat expiry; producer-owned cut
- Summary: The Hermes adapter serves a configured pinned viewer over loopback. The actual browser showed Current, Last known after one dropped poll, then Current in the same run. It projected 29 received and 27 closed order numbers. Six Stage 4 order rows, four effective reports and three independent destination receipts have separate historical evidence. The canonical static configuration starts disabled. Full facet coverage, source-consistent timing and durable restart behavior remain open.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/prototype/RUNTIME_INTERFACE.md; visualizer/prototype/observation-feed.mjs; visualizer/prototype/observation-source.json; visualizer/prototype/qa/c21-ethos-destination.py; docs/ARCHITECTURE.md; visualizer/prototype/observations.js; visualizer/prototype/work-list.js; visualizer/prototype/observation-feed.test.mjs; visualizer/prototype/fixtures/maintained-observation-fixture.json
- Related: SRC-visualizer-campaign; SURF-operators-workshop
- Review: candidate
- Revision: eb0595c066b8c4fbfe7e52e6ec454665f7ec6a626a485c4bd2a1932cd49e4a67

### `JRN-visualizer-av-qualification` Trace standalone visual and audio qualification
- Kind: journey
- Aliases: C20 frozen qualification; Package D D3 regression; Cinema ResizeObserver; actual Hermes browser qualification; four-cast visual qualification; 64-case matrix; browser recording; audio sync; queued intake nib contact; sound fatigue; 80 ms; C14 qualification defects; archive preservation; C16 headed Chrome; qualified source run; mute-audio; contact displacement control
- Summary: Locate C20's frozen evidence and the cumulative A?D viewer qualification from the campaign checkpoint. C21 checked all four casts and retained D's runtime bytes. The Hermes transport check separately verified the real desk reaching a pinned viewer and recovery from a single failed poll. Completed order projections and effective reports have different evidence. Owner audition, fatigue and final visual acceptance remain open.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/prototype/README.md; visualizer/prototype/qa/polish-d2-browser.mjs; visualizer/prototype/package.json; visualizer/prototype/qa/av15-browser.mjs; visualizer/prototype/qa/av15-probe.js; visualizer/prototype/qa/av15-edges.mjs; visualizer/prototype/qa/av15-audit.mjs; visualizer/prototype/preview-state.js; visualizer/prototype/preview-state.test.mjs
- Related: SRC-visualizer-campaign; SRC-visualizer-sound; SRC-visualizer-awareness; SRC-visualizer-rig
- Review: candidate
- Revision: eb0595c066b8c4fbfe7e52e6ec454665f7ec6a626a485c4bd2a1932cd49e4a67
