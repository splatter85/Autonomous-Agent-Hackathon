# Receiving desk architecture

The receiving desk processes a shipment by comparing its packing slip with the purchase order and dock count. It records the resulting discrepancies and, for email, sends a reply in the same sandbox thread. The [v15 packet](../setup/BUILD_ORDER_MINIMAL_V15.md) gives the Builder the two-input workflow and stage order.

## Roles and controls

The Builder sets up, tests, repairs and packages the system in its own session. Four persistent Hermes sessions perform the operational work. Intake reviews each outside message and its attachments against the owner's list and writes a work order. The Worker uses the approved order and its Operator skills to do the job and verify the result. The Director advises, and Continuity helps when work stalls or drifts. The Worker owns the Current Objectives record and task transitions. One run switch and a model-free monitor govern automatic continuation. Native permissions and owner STOP remain in effect across the workflow.

## Input and output

Mailpit messages and synthetic desk-drop tickets feed one oldest-first inbox. A model-free input program preserves each submission and its files. Intake reviews submissions in order and writes a separate order for each. The Worker matches approved orders by purchase order and shipment IDs, applies the effective revision, and writes a receiving report. Any required email response stays in the original Mailpit thread.

The integrated check observes the report and sandbox reply at their actual destinations, including an exact duplicate and a cross-route revision. [Current work](../WORK.md) records which checks are still pending.

## Agent Visualizer

The independent `visualizer/` component is a static browser application. Its renderer shares fixed workstation geometry across four robots and two rooms. A demonstration reducer owns authored sample outcomes; a separate observation reducer accepts sanitized source facts, with explicit scope, sequence, freshness and unknown values. Work-list projection preserves separate receipt, completion, review and transfer identities. The component does not invoke or control ETHOS roles. An actual producer binding and end-to-end runtime qualification remain open in the [visualizer campaign](campaigns/AGENT-VISUALIZER/README.md).
