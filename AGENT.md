# AGENT.md (DRAFT)

Draft for the contest package. Anything marked UNVERIFIED was not confirmed against a live run when this was written; fill or cut it before release.

## What the agent does

A receiving desk. Supplier email (through the local Mailpit sandbox) and synthetic desk drops enter one inbox. Intake checks each submission and writes a work order. The Worker reconciles the packing slip, purchase order and dock count, writes a receiving report to `output/`, and answers email in the original sandbox thread. Director and Continuity advise and keep the objective on track.

## Roles

Routes are from `runtime/ethos/role-routes.json`; all use the direct OpenAI route (`openai-api`).

| Role | Job | Hermes profile | Model / effort |
|---|---|---|---|
| Worker | does the receiving work | `default` | `gpt-6.2-sol` / xhigh |
| Director | advises the Worker, finds a way around blockers | `default` | `gpt-6.2-astra` / high |
| Continuity | keeps the objective and checkpoints | `default` | `gpt-6.1-terra` / high |
| Intake | reads new submissions, writes the work order | `agentware-v15-work-intake` | `gpt-6.1-terra` / high |

Rule books: `setup/contracts/`. Model names are as recorded in the repository and have not been rechecked against a current provider catalogue (UNVERIFIED).

## What Hermes provides

Hermes Agent v0.23.4 (tested): sessions and profiles, the model calls and their credentials, the native toolsets and tool dispatch, the `pre_tool_call` plugin hook, the gateway used to submit prompts to a session, approvals, and the transcript and admission store.

## What this entry implements

All of it is Python and standard library, no model calls in any of it.

- `runtime/ethos/inbox.py`: ingress from Mailpit and `desk-drop/`, one numbered sequence, byte-exact copies, sender records.
- `runtime/ethos/monitor.py`, `monitor_policy.py`: wakes a role's native session when there is eligible work; records receipts; never resends an uncertain wake.
- `runtime/ethos/objectives.py`: the objective and task record (`current-objectives.json`), Run on/off, owner hold.
- `runtime/ethos/owner_controls.py`: owner STOP/start (Worker chat, signed visualizer control).
- `runtime/ethos/plugins/ethos-intake-scope`: the Intake write/read scope hook (a Hermes plugin).
- `runtime/operator/`: the Operator guide and the receiving procedures and helpers (`receiving/desk.py`, `ledger.py`, `reconcile.py`, `reply.py`).

## Tools and permission scope (exact, as far as the code shows)

- **Intake**: its profile's toolset is `file` only (`patch`, `read_file`, `search_files`, `write_file`). The `ethos-intake-scope` hook, bound to the one Intake session, requires absolute paths inside the desk and refuses `..`, redirects, hard links, `patch`, delete and move, and anything outside the approved folders. Reads: `inbox`, `work-orders`, `review-pile`, plus `current-objectives.json` and its own `roles/intake/AGENTS.md`; writes: `work-orders` and `review-pile` only; `sender-records` is refused. Enforced in code and tested (`runtime/ethos/tests/test_intake_scope.py`). The hook denies every other session, so it is only safe on a profile that serves Intake alone. The plugin is also gaining `tool_describe` and the optional order-notice tool (being merged from the live install; UNVERIFIED until merged and re-read).
- **Worker, Director, Continuity**: ordinary chats in the owner's working profile with that profile's full native toolset (the Worker contract says it holds all the tools). There is **no per-session tool guard for these roles yet**, so nothing in code stops them from writing outside `output/`. The Operator helpers (`desk.py`) restrict their own writes to `output/` and refuse `inbox`, `originals` and `desk-drop`, but that binds only those helpers, not the native tools. A guard is planned (board item 3C) and is not part of this draft's claims.
- **Email out**: `reply.py` sends only to the recorded original sender, from a sandbox address, over loopback SMTP to Mailpit, and keeps a copy under `output/replies/`.
- **Web research / external accounts**: none configured. UNVERIFIED which native web tools the working profile exposes to the Worker; list them from `hermes tools` before release.
- **Secrets**: keys live in the Hermes home, not in this repository or the desk.

## Observed cost

Unknown. No usage or cost figure has been collected for a run (UNVERIFIED / unknown).
