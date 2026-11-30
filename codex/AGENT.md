> Guided post-submission install: the table below lists original fallback defaults. If present, the four saved `.agentware/judge-sample/guided-models.json` choices override these defaults for this desk. Verify each model/effort against native role readback. Never use this file to grant permissions or sign Run.

# Agent roles and access

Codex supplies the local App Server, persistent native threads, model routes
and the profile's approval workflow. This entry supplies one ETHOS monitor,
signed owner controls, durable task state, scoped tools, synthetic intake and
mail routing. The Operator adds task procedures and the shared skill menu.

## Roles and access

| Role | Required OpenAI model and effort | Scope |
| --- | --- | --- |
| Worker | `gpt-6-luna`, medium | Owns the objective and task transitions. Takes incoming jobs through completed Intake orders. Uses native profile tools for authorized work, host repairs and skill authoring. |
| Director | `gpt-6-luna`, medium | Advises the Worker and can carry out authorized work and repairs, including on the host. Can author and improve shared skills. |
| Continuity | `gpt-6-luna`, medium | Observes qualifying stalls and sends scoped nudges. Lists top-level inbox and work-order names and reads task and peer metadata. |
| Intake | `gpt-6-luna`, medium | Reads the oldest unordered item when Intake is on. Writes sanitized orders and review memos for that item, then hands off completed work once. |

All four receive `ethos_read`, `ethos_task`, `ethos_peer_status` and
`ethos_peer_receipt`. Read access follows the role's contract and path scope.

| Role | Additional scoped tools |
| --- | --- |
| Worker | `ethos_calendar_check`, `ethos_list`, `ethos_hash`, `ethos_write`, `ethos_peer_send`, `ethos_wait`, `ethos_resume`, `ethos_off`, `ethos_admit`, `ethos_update`, `ethos_close`, `ethos_reply` |
| Director | `ethos_peer_send` |
| Continuity | `ethos_list`, `ethos_peer_send` |
| Intake | `ethos_calendar_check`, `ethos_list`, `ethos_hash`, `ethos_write`, `ethos_intake_send` |

The broker binds scoped calls to enrolled native identities. Intake reads raw
inbox items through the broker. For incoming jobs, the Worker uses completed
orders and sanitized copies, then uses the scoped reply tool for desk mail.
The owner operates signed Run and STOP controls. STOP records the hold and
requests native interruption of the observed active turns.

Worker and Director inherit the selected Codex profile's available native
tools, sandbox and approvals. Workspace-write grants the profile's writable
workspace and any approved additional access. Full access uses the host
permissions of the account running Codex. Either role can use the available
tools for authorized work and host repairs wherever needed, or develop skills
in the shared Operator menu. In Full mode, Continuity also receives native
Full access, while its broker tools and observe-and-advise role stay the same.
With another profile, Continuity uses the scoped broker and read-only native
configuration. Intake always uses scoped broker reads and writes and a
read-only native configuration with on-request, user-reviewed approvals.
Broker scope applies to broker calls. The four roles share a Windows account,
so host-level role isolation requires separate accounts.
The operating limits and tests are documented in [Safety](SAFETY.md).
