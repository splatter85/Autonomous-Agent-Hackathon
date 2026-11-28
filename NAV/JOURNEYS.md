# Repository Journeys

Status: SEEDED
Source revision: unresolved

Record user, data, item, and operational lifecycles with entry, transitions,
state, persistence, failure paths, and terminal conditions.

## Journeys

<!-- Add JRN-* records using SCHEMA.md. -->
### `JRN-visualizer-observations` Follow a saved observation into the Work list
- Kind: journey
- Aliases: sanitized export; transfer history; stale counters; dispatch and delivery; AV16 actual producer; saved not live
- Summary: Follow the saved file through scope and sequence validation to independent receipt, completion, review, dispatch and delivery facts. The Work list projects accepted evidence and keeps missing or stale details visible. AV16 awaits an authoritative actual producer; imported files remain saved observations.
- Evidence: docs/ARCHITECTURE.md; visualizer/prototype/RUNTIME_INTERFACE.md; visualizer/prototype/observations.js; visualizer/prototype/work-list.js; docs/campaigns/AGENT-VISUALIZER/README.md
- Related: SRC-visualizer-campaign; SURF-operators-workshop
- Review: candidate
- Revision: c3a1a34a5e82d1b45f7a30eb2a7cae52b6aebeb71ab7a5539642010a2b2a4b5b

### `JRN-visualizer-av-qualification` Qualify full-cast audiovisual behavior
- Kind: journey
- Aliases: 64-case matrix; browser recording; audio sync; queued intake nib contact; sound fatigue; 80 ms
- Summary: Follow the prototype guide to run all 64 combinations into a fresh evidence directory, then audit cue coverage and six instrumented timing families. Check interruption and source cases, the representative actual Atlas video and the complete cue catalog. Human listening remains a separate gate; these demonstrations do not qualify an actual producer.
- Evidence: visualizer/prototype/README.md; visualizer/prototype/package.json; visualizer/prototype/qa/av15-browser.mjs; visualizer/prototype/qa/av15-probe.js; visualizer/prototype/qa/av15-edges.mjs; visualizer/prototype/qa/av15-audit.mjs; visualizer/prototype/preview-state.js; visualizer/prototype/preview-state.test.mjs
- Related: SRC-visualizer-campaign; SRC-visualizer-sound; SRC-visualizer-awareness; SRC-visualizer-rig
- Review: candidate
- Revision: 73c1540dea92fd15aae8f3145511e98750cf7bffce9db82b71f618dfb67fc73f
