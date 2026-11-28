# Repository Journeys

Status: SEEDED
Source revision: unresolved

Record user, data, item, and operational lifecycles with entry, transitions,
state, persistence, failure paths, and terminal conditions.

## Journeys

<!-- Add JRN-* records using SCHEMA.md. -->
### `JRN-visualizer-observations` Follow saved and maintained observations into the Work list
- Kind: journey
- Aliases: sanitized export; transfer history; stale counters; dispatch and delivery; AV16 actual producer; saved not live; ETHOS Builder handoff; producer-owned snapshot; C14 observation architecture; maintained observation reader; C16 observer; authored fixture; fixed loopback GET; heartbeat expiry; producer-owned cut
- Summary: Follow a scoped saved cut or setup-pinned read-only loopback feed into worker activity, revision-aware pending work, results, review and transfers. C16 adds retained contradiction/capacity handling and an authored maintained fixture. A stale or rejected publication preserves last-known facts. The deployed contest monitor does not provide the authorized AV16 cut, passive publisher or independent receiving destination trace.
- Evidence: docs/ARCHITECTURE.md; visualizer/prototype/RUNTIME_INTERFACE.md; visualizer/prototype/observations.js; visualizer/prototype/work-list.js; docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/prototype/observation-feed.mjs; visualizer/prototype/observation-source.json; visualizer/prototype/observation-feed.test.mjs; visualizer/prototype/fixtures/maintained-observation-fixture.json
- Related: SRC-visualizer-campaign; SURF-operators-workshop
- Review: candidate
- Revision: ab1006d1a5d234caa6a8b8aa6b2c56e31eae9b4dc0973e2f61ff7c0421eb5073

### `JRN-visualizer-av-qualification` Qualify full-cast audiovisual behavior
- Kind: journey
- Aliases: 64-case matrix; browser recording; audio sync; queued intake nib contact; sound fatigue; 80 ms; C14 qualification defects; archive preservation; C16 headed Chrome; qualified source run; mute-audio; contact displacement control
- Summary: Run isolated visible Chrome with the documented muted physical output flags. Bind matrix, recording and targeted edge evidence to the exact source commit/tree and manifest. The final 64-case visible Chrome matrix produced 408 timing pairs with 25.0 ms maximum absolute error. C16 applies the 80 ms timing threshold and tests the contact oracle with a deliberately translated rendered layer. Historical C12/C13 artifacts remain separate. Physical listening, owner acceptance and live ETHOS receiving are distinct gates.
- Evidence: visualizer/prototype/README.md; visualizer/prototype/package.json; visualizer/prototype/qa/av15-browser.mjs; visualizer/prototype/qa/av15-probe.js; visualizer/prototype/qa/av15-edges.mjs; visualizer/prototype/qa/av15-audit.mjs; visualizer/prototype/preview-state.js; visualizer/prototype/preview-state.test.mjs; docs/campaigns/AGENT-VISUALIZER/README.md
- Related: SRC-visualizer-campaign; SRC-visualizer-sound; SRC-visualizer-awareness; SRC-visualizer-rig
- Review: candidate
- Revision: ab1006d1a5d234caa6a8b8aa6b2c56e31eae9b4dc0973e2f61ff7c0421eb5073
