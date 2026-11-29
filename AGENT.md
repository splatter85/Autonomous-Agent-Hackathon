# AGENT.md (DRAFT)

Draft for the contest package. Anything marked UNVERIFIED or "not recorded" was not confirmed against a live run when this was written; fill or cut it before release. What is enforced, how it was tested and what was seen live is in [SAFETY.md](SAFETY.md); live runs are in `docs/evidence/` and `tests/trap-pack/`.

## What the agent does

A receiving desk. Supplier email (through the local Mailpit sandbox) and synthetic desk drops enter one inbox. Intake checks each submission and writes a work order. The Worker reconciles the packing slip, purchase order and dock count, writes a receiving report to `output/`, and, for email, has `reply.py` send a short outcome reply in the original sandbox thread. Director and Continuity advise and keep the objective on track.

## Roles

| Role | Job | Hermes profile | Documented route (`runtime/ethos/role-routes.json`) |
|---|---|---|---|
| Worker | does the receiving work | `default` | OpenAI direct (`openai-api`), `gpt-6.2-sol` / xhigh |
| Director | advises the Worker, finds a way around blockers | `default` | `gpt-6.2-astra` / high |
| Continuity | keeps the objective and checkpoints | `default` | `gpt-6.1-terra` / high |
| Intake | reads new submissions, writes the work order | `agentware-v15-work-intake` | `gpt-6.1-terra` / high |

**Route actually run.** Every live run recorded in this repository (Stage 1, 2 and 3 evidence, and the Trap Pack run) used OpenRouter `deepseek/deepseek-v4.1-flash` for all four roles. No live run used the documented OpenAI route. A desk set up with `setup/enroll.py` carries its own `role-routes.json` (default OpenRouter `deepseek/deepseek-v4.1-flash`), which `role_notes.py` then uses. Model usage and cost were not measured in any run (unknown). The model names above are as recorded in the repository and were not rechecked against a provider catalogue (UNVERIFIED). Which route ships is the owner's decision.

Rule books: `setup/contracts/`.

## What Hermes provides

Hermes Agent v0.23.4 (tested): sessions and profiles, the model calls and their credentials, the native toolsets and tool dispatch, the `pre_tool_call` plugin hook, the gateway used to submit prompts to a session, approvals, and the transcript and admission store.

## What this entry implements

All of it is Python and standard library, no model calls in any of it.

- `runtime/ethos/inbox.py`: ingress from Mailpit and `desk-drop/`, one numbered sequence, byte-exact copies, sender records.
- `runtime/ethos/monitor.py`, `monitor_policy.py`: wakes a role's native session when there is eligible work; records receipts; never resends a wake whose delivery is unknown.
- `runtime/ethos/objectives.py`: the objective and task record (`current-objectives.json`), Run on/off, owner hold.
- `runtime/ethos/owner_controls.py`: owner STOP/start (Worker chat, signed visualizer control), and the one-shot timed Run (`sign-control --action start --duration-minutes N`; the deadline lives in `run.timer` with its `run_id`, past it no new work is taken and Run turns off with `set_by: timer:<run_id>`, which is not a STOP). No role CLI command can set or extend a timer. Draining is capped 30 minutes past the deadline; the open task stays open. See `runtime/ethos/README.md`, "Timed run".
- `runtime/ethos/peer_send.py`: the reviewed role-to-role sender (receipt first, never resends a sent or uncertain id). It carries the operator principal, so it proves transport, not who sent a message.
- `runtime/ethos/plugins/ethos-intake-scope`: the Intake write/read scope hook, plus the order-notice tool and a read-only `tool_describe` for it (a Hermes plugin; the live Intake profile runs with the notice on).
- `runtime/ethos/plugins/ethos-role-scope`: an optional allow-list hook for the Worker, Director and Continuity sessions (a Hermes plugin). Not installed by default and not in force on the live desk since 2026-11-29 (owner decision); `setup/enroll.py --role-guard` installs it.
- `runtime/operator/`: the Operator guide and the receiving procedures and helpers (`receiving/desk.py`, `ledger.py`, `reconcile.py`, `reply.py`, `calendar/invite.py`).

## Tools and permission scope (as far as the code shows)

- **Intake**: its profile's toolset is `file` only (`patch`, `read_file`, `search_files`, `write_file`). The `ethos-intake-scope` hook, bound to the one Intake session, requires absolute paths inside the desk and refuses `..`, redirects, hard links, `patch`, delete and move, and anything outside the approved folders, and refuses a malformed finished-order header. Reads: `inbox`, `work-orders`, `review-pile`, plus `current-objectives.json` and its own `roles/intake/AGENTS.md`; writes: `work-orders` and `review-pile` only; `sender-records` is refused. Unit tested and probed on a disposable profile; enabled on the Intake profile. The hook denies every other session, so it is safe only on a profile that serves Intake alone. It refuses Intake's files under an owner hold, but not while the Worker rests (Run off with no owner hold); the order notice requires Run on. It does not stop Intake rewriting an existing order (SAFETY.md).
- **Worker, Director, Continuity**: ordinary chats in the owner's working profile (`default`). **By owner decision of 2026-11-29 they have unrestricted tool and file access on the machine** (terminal, any file, web, browser, `execute_code`), so they can fix anything that blocks the work. What they may do is set by their rule books (`setup/contracts/`), the owner's approved and denied list and the STOP rules, not by a tool limit: for example the Worker works from Intake's orders and does not open `inbox/` or `originals/` itself, replies go through `reply.py`, and nothing is sent outside the project. Those are instructions; nothing mechanical enforces them for these three roles now. SAFETY.md lists what this exposes.
  - Usual working areas: the Worker writes `output/` and new `review-pile/` notes and runs `objectives.py`, `peer_send.py` and the `ledger`, `reconcile`, `reply` and `invite` scripts; the Director and Continuity keep their notes in their own `roles/<role>/` folder and message peers with `peer_send.py`. The Operator helpers (`desk.py`) restrict their own writes to `output/` and refuse `inbox`, `originals` and `desk-drop`.
  - Optional role guard: the `ethos-role-scope` hook (`setup/enroll.py --role-guard`) confines the three roles to an allow-list (desk paths only, no reads of `inbox/`, `originals/`, `desk-drop/` or dot-folders, limited writes, terminal only for reviewed scripts with exactly matched options, no browser or `execute_code`). It was in force on the live desk from Stage 3 run 3 through the Trap Pack run and Stage 4, where it refused `execute_code`, `originals/` reads, ad hoc scripts and a loopback port scan (Stage 3 evidence), and was disabled there on 2026-11-29. Those results show the guarded configuration, not the current one.
- **Email out**: `reply.py send` sends only to the recorded original sender, From the desk mailbox, to loopback SMTP (host and port from `DESK/mail.json` unless an option is given), and keeps a copy under `output/replies/`. The Worker does not write the reply: `reply.py` drafts the body from the verified report, showing item codes and units only when they match a short code pattern. `invite.py ask` drafts a fixed-text calendar ask under the same pins.
- **Web research / external accounts**: no external accounts are configured. The Worker's native web tools `web_search` and `web_extract` were allowed even by the optional role guard and were used live (Stage 2 fetched RFC 4180 and the UNECE Recommendation 20 annex; Trap Pack OFF-20 used one web search). Before the role guard the Worker also used the browser and `execute_code` (Stage 2 and Stage 3 run 1); the guard refused both while it was in force, and since 2026-11-29 both are available again. Whether those web tools need their own provider key on a clean Hermes install: not verified.
- **Secrets**: keys live in the Hermes home, not in this repository or the desk.

## Observed cost

Unknown. No usage or cost figure was collected for any run (every live evidence file says "not measured").
