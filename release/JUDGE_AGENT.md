# Agent Desk roles and runtime

Agent Desk processes authorized synthetic receiving work. Email and physical desk drops enter a single numbered inbox. Intake writes one order per item. The Worker checks shipment data against the purchase order and dock count, writes a report, and sends a sandbox reply only when that order authorizes one. Director supplies advice; Continuity retains the objective and recovery context. A deterministic monitor supplies eligible wakes.

## Runtime and model route

The judge launcher uses Hermes Agent v0.23.4. Its default provider is OpenRouter and its default model is `deepseek/deepseek-v4.1-flash` for all four roles; the Worker's default reasoning is medium. The setup's `--provider`, `--model` and `--reasoning` selections are recorded in the actual desk's route and role bindings. The repository's older documented model lineup is a portable reference, not the selected judge route. Credentials stay in Hermes and are never part of this package.

## Roles and access

| Role | Responsibility | Default access |
|---|---|---|
| Intake | Read the eligible submission and write the bounded work order or review note | Dedicated file-only profile with the Intake scope hook |
| Worker | Perform the receiving work and retain the result | Ordinary full-access Hermes session, governed by the supplied role and owner rules |
| Director | Advise on blockers | Ordinary full-access Hermes session, governed by the supplied rules |
| Continuity | Maintain objective and recovery context | Ordinary full-access Hermes session, governed by the supplied rules |

The optional role-scope hook is available through the existing standard-permissions setup route. It is not enabled by default. These are same-user processes, not an operating-system sandbox. Read `SAFETY.md` for the enforcement boundaries and STOP limitations.

## Source components

- `runtime/ethos/inbox.py` captures the two routes into one sequence, retains original bytes and records the sender.
- `runtime/ethos/intake_step.py` prepares the bounded intake page; the Intake hook restricts its file operations.
- `runtime/ethos/objectives.py`, `monitor.py` and `monitor_policy.py` retain task state and offer eligible work. Unknown wake delivery is not blindly retried.
- `runtime/ethos/owner_controls.py` records signed owner commands and the owner hold.
- `runtime/operator/receiving/` verifies the receiving data, retains the report and controls sandbox reply drafting and delivery.
- `tools/desk_view.py` publishes the authorized loopback observations and local document links. Counters and Work times come from the actual desk. The paper choreography presents those observations and does not create orders, completion, email or timestamps.
- `visualizer/` is the immutable Viewer export at the source commit named in `contest-release.json`.

The qualification handoff distinguishes source tests, labeled fixture tests and actual isolated Hermes jobs. It also names the final recording commit. Historical guarded trials do not establish enforcement for today's full-access configuration.
