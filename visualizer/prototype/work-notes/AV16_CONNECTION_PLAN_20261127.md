# AV16 connection plan

**Saved plan; implementation deferred.** Rick requested this plan during C13 and explicitly excluded connecting committed repository work from the repair pass. The next chat is reserved for his visual changes. Neither repository work attachment nor live runtime attachment is implemented by this plan.

This plan records future work for **Actual ETHOS agent connection and qualification**, stable board ID `agent-visualizer-av11`. The stage now displays as AV16. The [original handoff](runtime-handoff-av11.md) retains its historical filename. Source inspected at `761530fd41851874e441945b90fea1f652d5db53`. The committed tree contains the project board, the receiving-desk build recipe, and the saved-observation consumer. It supplies no authoritative contest activity publisher. The state of concurrent, uncommitted Builder work is unknown. The campaign owns admission and AV16 remains blocked pending an actual source handoff.

## Repository work

For a first implementation, add a **Repository work** choice to the existing Work area. Serve the existing `visualizer/` assets and a fixed read-only `GET /api/repo-work` on loopback. Resolve the configured checkout's HEAD once per refresh. Read only the allowed Git blobs at that commit. Project the [native board](../../../docs/WORK_ITEMS.md) selected by [the board configuration](../../../eutonos.boards.json).

- Use `items[].id`, `parent_id`, `type`, `title`, `status`, and optionally `next_action`. Use the parent's `extensions.stage_order.rows[].id` and `label` for display and order. Use [the work order](../../../eutonos.work.json) for campaign priority.
- Label the result **Repository work · committed at <revision>**. Changes filed locally become visible when committed. On refresh failure, retain the last successful rows and revision with a refresh error.
- Scope the reader to the board projection and visualizer assets. Keep task rows independent of runtime counters, character motion, role lights, and review membership. The four cast choices select artwork.

## First Builder handoff

Ask the Builder for the actual build revision, normal launch context, one producer-owned sanitized v1 snapshot, and an explanation of the evidence behind each supported field. Record original evidence timestamps separately from display refresh time. Use stable opaque `source`, `run`, `worker`, and `queue` IDs and an inclusive source `seq`. Open the cut in **Animation lab → Inspect saved observations** and reconcile it to the receipts. Its badge remains **Saved observations · Not live**. See [the v1 contract](../RUNTIME_INTERFACE.md) and [the receiving-desk recipe](../../../setup/BUILD_ORDER_MINIMAL_V15.md).

| Facet | Required meaning |
| --- | --- |
| Received and completed | Document Worker admission and verified result identities independently. One intake order belongs to each submission. Multiple orders can concern one receiving result. An intake completion marker or finished role turn cannot establish a completed result. |
| Activity | Worker-owned objective or execution evidence supports the exact reported phase and item. Idle requires explicit evidence. With no observation, show activity unavailable. |
| Reviews | Complete membership of the unresolved queue by review-entry ID. Keep separate rows because v1 provides no review-to-item binding. |
| Dispatch and delivery | Record each evidenced stage independently. Keep a stable transfer ID. An item-bound event can associate a transfer with a work row. For an email receiving job, verify the reply at the sandbox destination in its intended thread. |
| Director and Continuity | Each role has its own activity evidence. Session existence, role availability, and the other role's state establish neither signal. |

Omit unsupported fields or send null. An empty list asserts a verified empty set. Give the visualizer only opaque IDs, approved fields, and field coverage. Keep private profiles, raw mail, transcripts, filenames, and commands out of the publication. Maintain original evidence metadata alongside the strict v1 payload.

## Maintained source and qualification

1. The Builder identifies the authorized read-only publication, its scope, producer heartbeat and expiry, and its sequence/restart guarantees. Start with complete, atomically published cuts. An HTTP response, file timestamp, or unchanged sequence alone cannot establish producer freshness. Use deltas only with a single producer-owned, immutable, contiguous sequence for the covered facts.
2. A fixed same-origin read endpoint exposes only that publication. In [the app](../app.js), retain [the reducer](../observations.js) state from `createObservationState(scope)` across polls. Apply a fully validated response using `applyObservation`, then render `observationView` via [the existing work projection](../work-list.js). Keep the last accepted state on malformed or conflicting input. Discard late replies after a source switch. Treat an unexpected new scope as a separate attachment. A sequence/counter reset requires a new run scope.
3. On cold start, the first verified cut settles silently. On failed contact or heartbeat expiry, apply `disconnect` and label preserved facts last known. Recover gaps with a snapshot covering the highest observed sequence. Replayed packets and snapshot recovery stay quiet. Only a qualified new incremental cue may trigger its corresponding effect. Preserve the demonstration and saved inspector as source choices.
4. Verify the pinned project board and its AV16 label with no runtime attached. Trace one authorized actual job from admission and Worker activity through review, result and separately evidenced transfer stages, exercising Director and Continuity independently. Verify duplicate intake and a cross-route revision do not multiply a receiving result or reply. Exercise partial/empty cuts, contradictory packets, gap, replay, disconnect, restart and reconnect. Confirm review retention, quiet recovery, interruption and reduced motion in the real browser. Preserve the sanitized trace and both source pins.

The [campaign](../../../docs/campaigns/AGENT-VISUALIZER/README.md) owns the live qualification decision and AV17 owner acceptance. This plan neither connects a source nor changes the build prompts, role contracts, or Hermes lifecycle.
