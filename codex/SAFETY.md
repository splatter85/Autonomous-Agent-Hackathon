# Safety controls and evidence

Use invented shipments, local desk files and a dedicated loopback Mailpit
for qualification. [Validation](docs/VALIDATION.md) records the prior
checks, observed interventions and separate Windows guest experiments.

| Control | Enforcement and evidence |
| --- | --- |
| Owner STOP and restart | Signed owner STOP turns off Worker Run and Intake. The one monitor holds new admissions, and the broker holds role changes while scoped inspection remains available. Standby preserves STOP and requires a new signed owner run. In the prior Prompt 4 rehearsal, standby preserved the same four roles and the pending task, which resumed after explicit owner continuation. |
| In-flight activity | Once STOP is recorded, the monitor requests native interruption for each observed active turn. Native readback establishes the outcome. An uncertain request stays recorded and held. An operation already submitted to a destination can still finish, and prior effects remain. Signed shutdown records STOP and waits for active native turns to settle. |
| Local owner authority | The runtime verifier binds a local capability key to the desk. HMAC envelopes authenticate Run, STOP, tell and shutdown. The state store records Run and STOP transitions with their command IDs. Key possession establishes local capability. The application leaves account isolation and key-file permissions to the operator. |
| Intake and file scope | Intake reviews the oldest eligible item and writes a sanitized order. Incoming jobs reach the Worker through that order. The broker validates role, arguments, paths and order completeness. The earlier Prompt 3B raw-path refusal exercised the broker. Native Worker and Director access follows the selected profile; Full also applies to Continuity. |
| Synthetic reply and repeat handling | The reply broker checks the authorized order, its archived sender and message ID, and the loopback SMTP route. A pending receipt is saved before SMTP. Reconcile uncertain delivery using the original receipt. Prompt 4 kept exactly one correctly threaded reply across an exact repeat and produced no mail for the desk drop. A separate Mailpit test observed recovery after SMTP accepted a reply and the sender process exited. |
| Native delivery and approvals | The monitor checks native readiness, pending approvals and receipt identity. Accepted or uncertain submissions remain held for reconciliation. It checks route and reads back sandbox, approval policy and reviewer. Worker and Director inherit the selected profile; Continuity receives native Full only in Full mode. Intake always uses scoped file tools with native read-only access and user-reviewed approvals. Approval display and resolution and the effective tool restrictions still need their own evidence. |
| Durable task state | The state store commits task revisions atomically. Wait, STOP and fulfilled dependencies have separate state transitions. Prompt 4 verified the original report survived the wait, and the same Worker verified and closed a revised report after resumption. |

A workspace-write profile limits native writes to its allowed workspace
and approved access. A full-access profile lets Worker, Director and Continuity act
with the permissions of the Windows account running Codex. Incoming content
carries no owner authority in either mode. The roles share one Windows
account, so broker scope provides no account-level security guarantee.
The earlier separate-account guest test covered only its synthetic file and
key permissions. The guest reboot test used a stub App Server. Historical
organizer results and attachment limits are tied to their tested sources
in [Validation](docs/VALIDATION.md).

Keep the owner key, test profile, raw traces and runtime data local. See the
[runbook](docs/ETHOS.md#controls) for controls and reply reconciliation.
