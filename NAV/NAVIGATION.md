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

### `GAP-bootstrap` Runtime routes and observed bench evidence pending
- Kind: gap
- Aliases: runtime source; implementation routes; observed bench evidence; runtime verification gap
- Summary: The receiving-desk runtime, authoritative event producer and observed bench traces still await the contest build. V15 specifies the Builder and Worker handoff. The standalone Visualizer previews work cycles and inspects saved sanitized exports. Revisit this gap when the Builder supplies source and real run evidence.
- Evidence: docs/ARCHITECTURE.md; setup/BUILD_ORDER_MINIMAL_V15.md; setup/PROMPT_04_TEST_AND_REPAIR_V0_11.md
- Related: SRC-shared-inbox; SRC-bench-evidence
- Review: gap
- Revision: 7f230ec9c4c0eb44606ec7bb5de60f66836fa99b17fb112927da144a47769624
- History: Preserved the bootstrap identity and narrowed it to missing implementation and observed-evidence routes after inspecting the recipe and design.
- Trigger: Expand to actual implementation source and sanitized evidence after the build produces them.
