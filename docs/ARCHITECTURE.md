# Receiving desk architecture

The receiving desk processes a shipment by comparing its packing slip with the purchase order and dock count. It records the resulting discrepancies and, for email, sends a reply in the same sandbox thread. The [v15 packet](../setup/BUILD_ORDER_MINIMAL_V15.md) gives the Builder the two-input workflow and stage order.

## Roles and controls

The Builder sets up, tests, repairs and packages the system in its own session. Four persistent Hermes sessions perform the operational work. Intake reviews each outside message and its attachments against the owner's list and writes a work order. The Worker uses the approved order and its Operator skills to do the job and verify the result. The Director advises, and Continuity helps when work stalls or drifts. The Worker owns the Current Objectives record and task transitions. One run switch and a model-free monitor govern automatic continuation. Native permissions and owner STOP remain in effect across the workflow.

## Input and output

Mailpit messages and synthetic desk-drop tickets feed one oldest-first inbox. A model-free input program preserves each submission and its files. Intake reviews submissions in order and writes a separate order for each. The Worker matches approved orders by purchase order and shipment IDs, applies the effective revision, and writes a receiving report. Any required email response stays in the original Mailpit thread.

The integrated check observes the report and sandbox reply at their actual destinations, including an exact duplicate and a cross-route revision. [Current work](../WORK.md) records which checks are still pending.

## Agent Visualizer

The independent `visualizer/` component is a static browser application. Its renderer shares fixed workstation geometry across four robots and two rooms. A demonstration reducer owns authored sample outcomes; a separate observation reducer accepts sanitized source facts, with explicit scope, sequence, freshness and unknown values. Work-list projection preserves separate receipt, completion, review and transfer identities. The component does not invoke or control ETHOS roles. An actual producer binding and end-to-end runtime qualification remain open in the [visualizer campaign](campaigns/AGENT-VISUALIZER/README.md).

### C14 actual-source integration recommendation

The [independent review](../visualizer/prototype/work-notes/independent-review-c14.md) and [AV16 architecture](../visualizer/prototype/work-notes/ethos-architecture-c14.md) distinguish the published C12 application, preserved unqualified local C13 repairs, and the Builder's untracked runtime implementation. The latter has two-route spool and objectives/monitor primitives, but actual Worker transitions and an authoritative publisher are not qualified. The [concise Builder contract](../visualizer/prototype/work-notes/builder-handoff-av16-c14.md) names the missing handoff.

Proposed flow: Builder-owned operational evidence → one consistent sanitized publication → a fixed same-origin loopback read endpoint → the existing scoped observation reducer and work projection. Reuse v1 for supported facts; add explicit versioned arrival/queue/revision facts only when the producer can prove them. The consumer must repair historical-cut contradiction handling and define capacity before attachment. Polling, source freshness and passive publication remain proposed work, not an implemented feed.

An event-driven presenter must hold observed work until actual activity changes and update facts before optional animation. It must not invoke a timed demonstration to invent completion, consultation or delivery. Repository board state remains a separate revision-labeled source and cannot establish runtime activity. Observer failure must not block or control ETHOS. No role contract, Hermes lifecycle, production account or Builder environment change is authorized by this review.

### C15 planned presentation extensions

[AV18/AV19 research](../visualizer/prototype/work-notes/living-workshop-plan-c15.md) keeps accepted ETHOS observations as the only source of actual queue/work state. Truthful pending intake, bounded acting and optional office fiction project outward from that state and cannot write back to ETHOS. The [automatic DJ prompt](../visualizer/prototype/work-notes/automatic-dj-implementation-prompt-c15.md) specifies an independently written background player inspired by EUTONOS behavior, with owner-selected calm/ramp/high groups at setup and only a volume slider during use. It does not reuse EUTONOS code/player/private media or require a music command bridge. Repository status, decorative actors and music remain separate from actual runtime activity. These are planned extensions, not shipped interfaces; the C14 actual-producer contract and current blockers remain authoritative.
