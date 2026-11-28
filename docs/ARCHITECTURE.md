# Receiving desk architecture

The receiving desk processes a shipment by comparing its packing slip with the purchase order and dock count. It records the resulting discrepancies and, for email, sends a reply in the same sandbox thread. The [v15 packet](../setup/BUILD_ORDER_MINIMAL_V15.md) gives the Builder the two-input workflow and stage order.

## Roles and controls

The Builder sets up, tests, repairs and packages the system in its own session. Four persistent Hermes sessions perform the operational work. Intake reviews each outside message and its attachments against the owner's list and writes a work order. The Worker uses the approved order and its [Operator procedures](../runtime/operator/README.md) to do the job and verify the result. The Director advises, and Continuity helps when work stalls or drifts. The Worker owns the Current Objectives record and task transitions. One run switch and a model-free monitor govern automatic continuation. Native permissions and owner STOP remain in effect across the workflow.

## Input and output

Mailpit messages and synthetic desk-drop tickets feed one oldest-first inbox. A model-free input program preserves each submission and its files. Intake reviews submissions in order and writes a separate order for each. The Worker matches approved orders by purchase order and shipment IDs, applies the effective revision, and writes a receiving report. Any required email response stays in the original Mailpit thread.

The integrated check observes the report and sandbox reply at their actual destinations, including an exact duplicate and a cross-route revision. [Current work](../WORK.md) records which checks are still pending.

## Agent Visualizer

The independent `visualizer/` component is a static browser application. Its four robots share fixed workstation geometry in two rooms. A demonstration reducer owns authored sample outcomes. An observation reducer accepts scoped, sequenced, sanitized facts with per-facet freshness. The work list preserves distinct work receipt, completion, review and transfer identities. [Visualizer campaign](campaigns/AGENT-VISUALIZER/README.md)

### Maintained observations

C16 bounds retained evidence and validates contradictory historical cuts against their original watermark. The version 2 contract adds explicitly observed Worker queue submissions, revisions and claims. The read-only consumer uses a fixed same-origin loopback GET and pins producer, source/run/worker/queue and provenance. It validates each entire batch before updating the display. Original producer generation and expiry govern freshness. Rejected batches preserve last-known facts. A newer covering snapshot can establish a retained replay floor. [Reader contract](../visualizer/prototype/RUNTIME_INTERFACE.md#c16-maintained-publication-reader)

The checked-in setup starts disabled. An authored fixture exercises the reader. AV16 needs an authorized Builder-owned sanitized cut, passive publication and actual receiving/destination trace. The receiving monitor owns its operational wake decisions. Native board and process evidence give no authority to populate work or queue facts. [C14 architecture](../visualizer/prototype/work-notes/ethos-architecture-c14.md) · [Builder handoff](../visualizer/prototype/work-notes/c16-builder-handoff.md)

### Workshop presentation and music

C16 projects accepted queue evidence into pending-work presentation. Bounded character and office behaviors use the demonstration's attributed events. The automatic DJ runs independently using setup-time track groups and one runtime volume slider. Demonstration pressure can select music groups and bounded pace. Owner music, physical listening and actual-source workload remain subject to the campaign's recorded gates. [C15 design](../visualizer/prototype/work-notes/living-workshop-plan-c15.md) · [C16 recovery and decisions](../visualizer/prototype/work-notes/c16-recovery-closeout.md)
