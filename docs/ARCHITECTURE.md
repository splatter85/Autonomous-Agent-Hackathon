# Receiving desk architecture

The receiving desk processes a shipment by comparing its packing slip with the purchase order and dock count. It records the resulting discrepancies and, for email, sends a reply in the same sandbox thread. The [v14 packet](../setup/BUILD_ORDER_MINIMAL_V14.md) specifies the email baseline and builds it one stage at a time in Hermes.

## Roles and controls

Four persistent Hermes sessions do the work. Intake reviews each outside message and its attachments against the owner's list and writes a work order. The Worker uses the approved order and its Operator skills to do the job and verify the result. The Director advises, and Continuity helps when work stalls or drifts. The Worker owns the Current Objectives record and task transitions. One run switch and a model-free monitor govern automatic continuation. Native permissions and owner STOP remain in effect across the workflow.

## Input and output

The expanded workflow is designed to take independent Mailpit messages and desk-drop tickets through one oldest-first Inbox. A model-free input program preserves each submission and its files. Intake reviews submissions in order and writes a separate order for each. The Worker matches approved orders by purchase order and shipment IDs, applies the effective revision, and writes a receiving report. Any required email response stays in the original Mailpit thread.

The integrated check observes the report and sandbox reply at their actual destinations, including an exact duplicate and a cross-route revision. [Current work](../WORK.md) records which checks are still pending.
