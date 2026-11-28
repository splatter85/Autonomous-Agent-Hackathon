# Staged ETHOS v15 setup

The [Prompt 1 recipe](../../setup/PROMPT_01_SETUP_ETHOS_V0_25.md) owns the contracts; the layout and build decisions are recorded there. The installed Hermes revision tested for the original desk is v0.23.4 (`8fc037444731`).

The Mailpit sample produced `receiving-report-PO-4471.md`. In a separate desk-drop trial the monitor woke Intake, which wrote order `000002`; the spool archived the original. A native Operator-attributed submission reached the Director and returned the requested ACK. These are distinct live receipts, not proof of authenticated peer identity, a direct Intake-to-Worker notice, or live deployment of the monitor changes below. The model-free inbox and objective record are independent of the messaging route.

## Local synthetic desk

Use Python 3.12+ and an existing, owner-selected, empty local directory for `DESK`. Never point this at a supplier mailbox or a previous rehearsal. Run from the checkout root:

```sh
python -B runtime/ethos/objectives.py --root "$DESK" init --mode rolling --objective "Process authorized synthetic receiving work."
python -B runtime/ethos/objectives.py --root "$DESK" status
python -B runtime/ethos/objectives.py --root "$DESK" peer-status worker
python -B runtime/ethos/objectives.py --root "$DESK" receipt director "$ADMISSION_ID"
python -B runtime/ethos/inbox.py --root "$DESK" scan

docker compose -p agentware-v15-ethos -f runtime/ethos/compose.yaml up -d --pull never
docker compose -p agentware-v15-ethos -f runtime/ethos/compose.yaml port mailpit 8025
docker compose -p agentware-v15-ethos -f runtime/ethos/compose.yaml port mailpit 1025
python -B runtime/ethos/inbox.py --root "$DESK" --mailpit "$MAILPIT_HTTP" scan
```

`MAILPIT_HTTP` is `http://` plus the published numeric loopback HTTP address; SMTP is separate. No relay or forwarding is configured; the volume retains this sandbox only. `watch` instead of `scan` runs the separate inbox process in the foreground; stop it with Ctrl+C and start it again with the same arguments. Scope Mailpit status and stop with the same Compose `-p` and `-f` arguments (`ps` and `stop`). Neither watcher nor model roles are started by this document or Compose.

- Submit a synthetic desk drop as a unique `desk-drop/ID.ready/` directory with `ticket.md` and regular attachments. Finish all writes in a staging name, set the directory timestamp to publication time, then rename to `ID.ready` on the same filesystem. Do not reuse IDs. Staged directories and links are not submissions.
- Both sources share one sequence. A scan assigns ascending numbers to observations by Mailpit's receipt timestamp or the ready directory timestamp, with deterministic ties. Previously published numbers never change if an older item arrives late. The API list is paged; a detected overlap during paging fails for retry instead of admitting a partial view.
- `inbox/N/source.json` gives source and attachment metadata. Payloads are byte copies in `message.eml` or `ticket.md` and numbered attachment files. A short allowlist retains reader-compatible extensions such as `.csv` or `.pdf`; other extensions become `.bin`. Sender-controlled display filenames never become local paths. The Mailpit v1.27.4 message detail API used for its attachment IDs marks the sandbox's copy as read. The ingress program does not use the body to make decisions, modify payloads, or send a reply. Configure the recipient with `--mailbox`; only exact visible To addresses are ingested in this sandbox.
- One serialized spool process publishes filled directories with a same-filesystem rename. Incomplete staging isn't eligible. `work-orders/N/order.md` is written last; only an exact terminal `END OF ORDER` moves `inbox/N` to `originals/N`. Scans remember both locations; they don't delete or rewrite external submissions. Disk copies live outside Git. Keep the desk filesystem writable only by the appropriate local owners before activating roles; the current setup is **not** an OS sandbox.
- `current-objectives.json` is the one record. `status` and `task` do not write. `hash` is limited to the objective, report and numbered work-order paths. `stop --reason ...` records a local operator hold even while off. Neither `run --session <id>` nor `run --owner-input <reference>` can clear that hold; a typed session ID or input description does not authenticate an owner continuation. Releasing a hold requires a verified native owner adapter, which is not enabled. Use `task --id ... --state open|waiting` to admit or update, and `task --id ... --close [--evidence ...]` to close the matching task without losing the existing order and evidence. Repeating the same bare close is a no-op.
- The pure `monitor_policy.py` has no effects. It evaluates owner controls, approvals, pending input, execution and uncertain delivery before suggesting an action. A legacy monitor ran on the live desk; the revised supervisor below was tested headless in a disposable desk with no enrolled roles. Neither setup installs a service, scheduled task or logon item.

The existing Worker records a resumable wait with `objectives.py --root "$DESK" pause --session SESSION_ID --reason 'What would let work resume'`. This turns Run off without closing the current objective or making an owner hold. For a new, actionable continuation on the matching open task, use `checkpoint --session SESSION_ID --id TASK_ID --next-step 'Concrete next action'` instead of bumping the objective revision. Repeating the same checkpoint text is a no-op. These local controls are operator-attributed to the enrolled Worker; a supplied session ID is not owner authentication.

The two peer inspections attach to the enrolled role's configured Hermes profile. `peer-status` shows whether the peer is running, its queued admission IDs, and outstanding native prompts. Approval details stay on the native screen. The installed snapshot does not supply approval age, so its value is null. `receipt` takes the native 32-digit hexadecimal admission ID and returns the status, outcome and generation for that peer. Both refuse unknown roles and leave submissions and approvals untouched. Use the Python environment with the documented Hermes WebSocket client dependency for these two operations.

## Monitor and inbox programs

`monitor.py` reads the desk and the bound session, decides with `monitor_policy.py`, and submits one fixed wake to the role's native session over an attached gateway. Both programs are model-free and install nothing: no service, scheduled task or logon item. The current setup is **not** an OS sandbox. Run from the checkout root:

```sh
python -B runtime/ethos/monitor.py --root "$DESK" --once [--dry-run] [--role worker|intake]
python -B runtime/ethos/monitor.py --root "$DESK" --supervise
python -B runtime/ethos/monitor.py --root "$DESK" --status
python -B runtime/ethos/monitor.py --root "$DESK" --stop

python -B runtime/ethos/inbox.py --root "$DESK" [--mailpit "$MAILPIT_HTTP"] [--mailbox ADDRESS] scan
python -B runtime/ethos/inbox.py --root "$DESK" [--mailpit "$MAILPIT_HTTP"] [--mailbox ADDRESS] watch
```

- `--once` prints a decision and can submit one wake. `--once --dry-run` never submits or writes wake state. `--supervise` watches both roles and restarts an unexpectedly exited child up to five times. It does not start the separate inbox watcher.
- `DESK/.monitor/state.json` retains the request ID before sending. The monitor reconciles it against the exact target session in its profile admission store, read-only. Queued is not started; an unknown delivery prevents any retry for that role until reconciled. Intake uses the item number as its receipt key; Worker uses the preceding native turn. A pending native queue head stays queued rather than getting a second prompt. The wake contains no item content.
- The Worker recovery receipt also pins its objective/checkpoint and native input position. An exact clean completion with no intervening native input or fresh checkpoint closes that recovery in the original receipt; repeated scans and monitor restarts do not wake the Worker or Continuity for it. Older receipts without these pins are not treated as no-op proof. Native queued input, fresh checkpoints, failures, interruptions and Pause/STOP retain their normal handling.
- Reproduce the isolation check with `python -B runtime/ethos/tests/native_monitor_recovery.py --hermes-source HERMES_SOURCE` using the installed Hermes Python and a disposable `TMPDIR`. It uses Hermes' real admission operations and restarts the monitor scan in a separate process, with no model, socket, or live desk.
- `watch.sqlite` and `supervisor.sqlite` are process guards; keep the files in place. `--status` shows supervisor and watcher ownership and both roles' last decisions. `--stop` requests cooperative process stop, never force-kills a recorded PID, and exits 5 while either process remains; recheck `--status`. Starting the supervisor clears the process stop marker, not the owner hold in Current Objectives. Stop a legacy runtime before starting the revised one; a dry-run is read-only and does not perform a cutover.
- An idle Worker with no current task can be woken for the oldest unrecorded, archived order. Intake's order header is `# Work order NNNNNN`, a blank line, and `Work requested: Yes.` or `Work requested: No.`. Only Yes plus the whole final `END OF ORDER` line is eligible. The header signals work availability, not permission; the Worker still verifies approved scope. This path does not replace Intake's authenticated peer notice. A Worker waiting for a needed reply is not woken by this scan.
- Wake eligibility requires an enrolled route, known native pending input and approvals, idle execution, authorized work, and run on with no owner hold. The monitor rechecks these before admission. Hermes does not expose an atomic owner-controls-plus-submit operation; recipient rechecks still matter for already accepted wakes. Exhaustion and attention are visible in status; companion notice delivery and a live receiving run on the revised monitor remain unqualified.
- Intake waits on the oldest `inbox/N` whose `work-orders/N/order.md` does not end with `END OF ORDER`. `inbox.py` creates `inbox`, `originals`, `work-orders`, `review-pile`, `desk-drop`, `output` and scratch `.inbox-staging`, serializes with `.inbox-lock.sqlite`, writes `inbox/N/source.json` with `message.eml` or `ticket.md` and numbered attachments, and archives only a complete order to `originals/N`. `scan` runs once; `watch` polls every 2 s in the foreground and reports captures, archives, or invalid submissions. A malformed submission is reported by source ID without discarding it or blocking later valid submissions.

## Enrolled role layout

| Session | Local profile | Configured direct OpenAI route | Contract |
|---|---|---|---|
| Worker | `default` | `gpt-6.2-sol` / xhigh | [Worker v4](../../setup/contracts/WORKER_RULES_V4.md), [STOP v2](../../setup/contracts/STOP_RULES_V2.md) |
| Director | `default` | `gpt-6.2-astra` / high | [Director v3](../../setup/contracts/DIRECTOR_RULES_V3.md) |
| Continuity | `default` | `gpt-6.1-terra` / high | [Continuity v4](../../setup/contracts/CONTINUITY_RULES_V4.md) |
| Intake | `agentware-v15-work-intake` | `gpt-6.1-terra` / high | [Intake v1](../../setup/contracts/INTAKE_RULES_V1.md), [owner list](../../setup/contracts/OWNER_LIST_V1.md) |

**Decided layout (owner-approved 2026-11-27).** The Builder, Worker, Director and Continuity are ordinary chats in the owner's working profile, so they share one sidebar and one credential scope. Work intake has its own profile, `agentware-v15-work-intake`, as Prompt 1 item 2 requires - which is also what makes its tool surface and write scope enforceable, since the scope hook is deny-all for any session it is not bound to and is therefore safe only where the profile serves that one session. The earlier per-profile Worker, Director and Continuity sessions and the `(shared v15)` set were removed as superseded. [role-routes.json](role-routes.json) pins the native launch settings; the desk's `role-bindings.json` records exact stored IDs, profiles, routes, working directories and note hashes. Each cwd has its own `AGENTS.md`, generated by [role_notes.py](role_notes.py). The earlier blank `agentware-v15-intake` profile was left untouched and is not the enrolled Intake.

All four reported the configured model and projected wire effort in `session.info`, with no provider fallback, no admissions, and zero model calls. The three new profiles retained `approvals.mode=smart` and set `agent.max_turns=unlimited`. Native tool readback listed only `patch`, `read_file`, `search_files`, and `write_file`. Path confinement is the scope hook below, enabled on the Intake profile and bound to that exact session - not the toolset alone, which accepts any path.

The default Hermes profile resolves direct OpenAI. Profile-bound `setup.runtime_check(openai-api)` first returned **no usable credentials**, because the root route is environment-class (`env:OPENAI_API_KEY`) and an environment-class route cannot be shared into another profile while a persisted route can. The Intake profile now carries its own provisioned key and passes strict native readiness with its pin intact; removing that key from the profile's `.env` undoes it. Standard setup is `hermes -p PROFILE model` → **OpenAI** → **OpenAI API**, where the owner enters the approved key at the masked prompt if the named profile lacks a configured credential. Use authorized profile-scoped OpenAI credentials and repeat strict native readiness; never send a key in chat or in command arguments. Native blank-profile creation can mirror stored credentials only into a new profile, not backfill the four existing identities. Do not mirror the full default profile or delete/recreate these sessions to get around credential isolation.

A separate Intake profile and the `file` toolset are not a path sandbox. The candidate [`ethos-intake-scope`](plugins/ethos-intake-scope) uses Hermes's native `pre_tool_call` hook, bound to one exact Intake session. It leaves the status and enrollment notes readable while off, lists approved folders by filename only, limits writes to `work-orders` and `review-pile`, and refuses `patch`, delete/move tool routes, redirects, hard links and out-of-scope access. The Intake-to-Worker send, once the actual peer transport is qualified, accepts only the absolute path of a complete numbered order and its stable `intake:order:NNNNNN` operation ID. No separate reply is requested.

This is a tool-policy candidate, not OS isolation. The operator owns the folder structure and must verify the hook on the intended profile without other unreviewed hooks changing tool arguments. Use `plugins.entries.ethos-intake-scope.settings.desk_root` and `.session_id` from the exact local role binding; do not enable it globally. It passed stock `plugins validate` and real read/write dispatch in a disposable Windows Hermes home, which left protected files unchanged after refusals. It **is enabled** on the contest Intake profile, where that profile serves only the enrolled Intake session, with `plugins.entries.ethos-intake-scope.settings.desk_root` and `.session_id` taken from the exact role binding. Do not send real roles intake material or work turns before the provider, file-tool, peer and owner-control gates are verified.

### Peer transport qualification

The owner-approved local `hermes-peer-messaging` v0.2.0 source passed 30 focused tests and its seven native Windows checks on this installed Hermes revision. Those checks used two disposable ordinary gateway sessions and a deterministic loopback provider. They verified busy delivery, an idle wake, next-turn delivery, signed receipts, deduplication/forged ACK rejection, hold/resume and recovery. They did not use the contest profiles or a direct OpenAI turn. The plugin is not installed or enabled in the contest profiles.

**Selected transport.** Prompt 1's decision 4 allows the documented Hermes SDK route with operator attribution: attach, resume the exact enrolled destination, submit with one `input_id`, and reconcile that ID against native receipts. Per-peer keys are optional. An operator receipt proves transport and the destination's response, not who initiated the request. The optional peer plugin is not enabled; its one-peer-per-profile layout does not cover all roles in the selected shared profile.

**Live handoff gate.** Compare the peer destinations in the installed role notes against the actual `role-bindings.json`, not just the stored note hashes. The current live notes still name superseded peers. The generator defaults to held setup; `role_notes.py --qualified` reproduces qualified, run-governed notes for an already qualified enrollment. It still refuses overwrites and requires an off, idle desk; it is not a live repair command. Updating existing protected notes requires explicit approval. The Intake catalog is file-only and exposes no callable order-notice operation. An archived order and a monitor wake do not prove an Intake-initiated notice; a Director ACK to an operator probe does not prove a Director reply delivered to the Worker. Reconcile the enrollment notes and qualify a bounded notice that preserves Intake's file-tool restrictions before claiming either handoff. Do not inject a test turn or replace the objective while the enrolled Worker is waiting on its existing dependency.

The optional Intake order-pointer tool is packaged with the scope plugin. It requires the existing Intake session binding and the explicit profile setting `plugins.entries.ethos-intake-scope.settings.order_notice=true`. Its single native `peer_send` operation sends only the absolute path of a complete numbered order that requests work. It binds the sender to the host-supplied session, profile and route and attaches to the enrolled Worker using the documented gateway. The durable notice ledger is `.intake-notices.sqlite` at the desk root. A response lost after submission leaves one uncertain receipt. Qualify it on the intended profile before recording `order_notice_verified` and the observed tool catalog in the role enrollment. The existing Worker wait prevents admission.

Rotating Hermes compaction assigns the running agent a physical child ID in the timestamp-based form `YYYYMMDD_HHMMSS_<hex>`. The disposable native lineage fixture confirms that a child stays outside the exact Intake enrollment even with the same conversation root. Delegates can also inherit that root. The adapter accepts only an enrolled `local-<64 hex>` identity, so entering the timestamp-based child ID in its configuration cannot restore access. The Builder must verify a supported enrollment path before resuming that role. In-place compaction retains the bound ID.

## Verification

On Windows, set `$env:TMPDIR = $env:TEMP` in PowerShell first. The tests create disposable desks under that directory outside the checkout. On other shells, set `TMPDIR` to an existing local scratch directory.

```sh
python -B -m unittest discover -s runtime/ethos/tests -v
```

Against an **empty, isolated** Compose mailbox, `python -B runtime/ethos/tests/live_mailpit.py --http "$MAILPIT_HTTP" --smtp-port "$MAILPIT_SMTP_PORT"` sends one synthetic fixture, compares saved raw and attachment bytes, checks both routes share the FIFO, and leaves the one message in Mailpit as evidence. It does not exercise Intake or the Worker. Do not reuse the smoke mailbox for a judge run; use a new sandbox rather than deleting evidence.
