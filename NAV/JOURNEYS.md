# Repository Journeys

Status: SEEDED
Source revision: unresolved

Record user, data, item, and operational lifecycles with entry, transitions,
state, persistence, failure paths, and terminal conditions.

## Journeys

<!-- Add JRN-* records using SCHEMA.md. -->
### `JRN-visualizer-observations` Follow saved and maintained observations to Work and destination evidence
- Kind: journey
- Aliases: Stage 4 destination readback; AV16 source-to-screen qualification; scoped producer watermark; six historical receiving orders; sanitized export; transfer history; stale counters; dispatch and delivery; AV16 actual producer; saved not live; ETHOS Builder handoff; producer-owned snapshot; C14 observation architecture; maintained observation reader; C16 observer; authored fixture; fixed loopback GET; heartbeat expiry; producer-owned cut
- Summary: Use the runtime contract to follow a scoped saved cut or a setup-pinned same-origin publication into the Work reader. The consumer checks producer, scope, watermark and original freshness, then preserves last-known facts when a publication is rejected. C21 verified six historical order/task joins, four effective reports and three destination receipts. The shipped feed remains disabled pending an authorized maintained publisher and a fresh end-to-end check.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/prototype/RUNTIME_INTERFACE.md; visualizer/prototype/observation-feed.mjs; visualizer/prototype/observation-source.json; visualizer/prototype/qa/c21-ethos-destination.py; docs/ARCHITECTURE.md; visualizer/prototype/observations.js; visualizer/prototype/work-list.js; visualizer/prototype/observation-feed.test.mjs; visualizer/prototype/fixtures/maintained-observation-fixture.json
- Related: SRC-visualizer-campaign; SURF-operators-workshop
- Review: candidate
- Revision: 90eaf546eb48099622650bbe54073c39abd6a88e601f8498c43cc8678fdbc24a

### `JRN-visualizer-av-qualification` Trace standalone visual and audio qualification
- Kind: journey
- Aliases: C20 frozen qualification; Package D D3 regression; Cinema ResizeObserver; four-cast visual qualification; 64-case matrix; browser recording; audio sync; queued intake nib contact; sound fatigue; 80 ms; C14 qualification defects; archive preservation; C16 headed Chrome; qualified source run; mute-audio; contact displacement control
- Summary: Begin at the campaign checkpoint to locate the C20 frozen candidate and the cumulative A–D qualification. C21 retained D's runtime bytes, ran 213 tests and checked the integrated four-cast viewer. Manual Cinema geometry is measured after the stage resize notification. Historical recordings and audio timing results keep their original source and conditions. Physical listening, fatigue, music preference and final visual acceptance remain owner decisions.
- Evidence: docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/CHECKPOINTS.md; visualizer/prototype/README.md; visualizer/prototype/qa/polish-d2-browser.mjs; visualizer/prototype/package.json; visualizer/prototype/qa/av15-browser.mjs; visualizer/prototype/qa/av15-probe.js; visualizer/prototype/qa/av15-edges.mjs; visualizer/prototype/qa/av15-audit.mjs; visualizer/prototype/preview-state.js; visualizer/prototype/preview-state.test.mjs
- Related: SRC-visualizer-campaign; SRC-visualizer-sound; SRC-visualizer-awareness; SRC-visualizer-rig
- Review: candidate
- Revision: 90eaf546eb48099622650bbe54073c39abd6a88e601f8498c43cc8678fdbc24a
