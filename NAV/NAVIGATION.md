# Repository Navigation

Status: SEEDED
Source revision: unresolved

Read this first. Search canonical names and aliases, follow the linked stable
IDs, then inspect current source before editing.

## Common Requests

| Human request | Start at | Why |
| --- | --- | --- |
| Add routes during source review | `GAP-bootstrap` | Replace the bootstrap Gap with reviewed records. |

## Areas, Systems, And Gaps

### `GAP-bootstrap` Qualify the Hermes adapter's source coverage and restart behavior
- Kind: gap
- Aliases: Stage 4 historical receiving; actual destination evidence; AV16 adapter source coverage; consistent source cut; cross-process resume; historical maintained publisher gap; runtime source; implementation routes; observed bench evidence; runtime verification gap; C14 Builder handoff
- Summary: The implemented Hermes loopback publisher reached the actual viewer and recovered from one interrupted poll. C21 independently corroborated three Stage 4 destination receipts and four effective reports across six historical order rows. The current adapter can publish partial inputs as complete, assigns sequence and freshness on collection, and can lose earlier history on file resume. Full AV16 needs source-consistent scope and time, coverage, stable identities and durable restart evidence.
- Evidence: docs/ARCHITECTURE.md; docs/campaigns/AGENT-VISUALIZER/README.md; visualizer/RUNTIME_DISTRIBUTION.md; visualizer/prototype/RUNTIME_INTERFACE.md; visualizer/prototype/qa/c21-ethos-destination.py; setup/BUILD_ORDER_MINIMAL_V15.md; setup/PROMPT_04_TEST_AND_REPAIR_V0_11.md
- Related: SRC-shared-inbox; SRC-bench-evidence
- Review: gap
- Revision: eb0595c066b8c4fbfe7e52e6ec454665f7ec6a626a485c4bd2a1932cd49e4a67
- History: C14 and the first C21 readback predated the implemented Hermes transport. The late upstream adapter passed the bounded stable-desk screen and polling check. The original Stage 4 evidence remains scoped to its recorded orders, reports and destination receipts.
- Trigger: Revisit when entry-owned evidence establishes per-facet coverage and meaning, a source-consistent watermark and original freshness, stable identities and restart history under change.
