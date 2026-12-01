# Agentware Receiving Desk

Agentware checks incoming shipments against purchase orders and dock counts. A
persistent Codex Worker acts on a scoped Intake order, writes a receiving
report, and verifies the saved result. The Windows sample starts with one
synthetic email and saves a local JSON report and a threaded Mailpit reply.

## Post-submission guided Windows install

**Start with Setup.cmd one folder UP** (or Start Agent Desk Setup.cmd) and select **Codex**. See [GUIDED.md](GUIDED.md). No Docker is needed for Codex. The following original manual instructions describe the frozen default route. With a guided model plan, your four actual selections replace every Luna/medium example below. The wizard acquires the pinned portable Mailpit automatically on first use. Probe results alone do not prove enrollment or a completed sample.

## Original manual Windows quick start

1. Extract a fresh review archive or use a fresh checkout. Install Python
   3.11 or newer on PATH, a signed-in Codex Desktop profile with its native
   CLI, and a portable copy of Mailpit. The integrated live rehearsal used
   Codex CLI `0.171.0-alpha.13.2` and Mailpit `1.34.0`. Git is needed only
   for checkout or archive creation. The desk uses Python's standard library.
   Open Codex Desktop, sign in with ChatGPT, and keep Desktop running for the
   whole sample. If this exact checkout is not already a local project, add
   the folder containing `Setup.cmd` in Desktop's project picker; do not use a
   different checkout or move the folder afterward.
2. Put the tested Mailpit `1.34.0` `mailpit.exe` beside `Setup.cmd`, put it on
   `PATH`, or set `AGENTWARE_MAILPIT_EXE` to its absolute path. From a
   PowerShell in the checkout, set the project ID when Desktop did not discover
   the one exact project automatically. See [.env.example](.env.example)
   for the supported local settings.

   ```powershell
   $env:AGENTWARE_PROJECT_ID = '<local Codex project ID>'
   # Optional: set AGENTWARE_CODEX_EXE if codex.exe is missing from PATH.
   # Optional: set AGENTWARE_MAILPIT_EXE if mailpit.exe is not beside Setup.cmd or on PATH.
   ```

   Double-click `Setup.cmd` once, or run it with no arguments from the
   checkout. It prepares `.agentware/judge-sample/desk`, checks the signed-in
   ChatGPT account, the exact project root, the required model listing and the
   Mailpit executable, then prints `READY TO HAND OFF` when those probes pass.
   That message is only a handoff gate: it starts no Mailpit, monitor,
   collector, native enrollment, signed owner Run or sample email, and it does
   not prove the later `--check`, owner permission profile, prompt acceptance,
   or a report/reply. Resolve any listed prerequisite before continuing.
   The command prints the handoff prompt; copy it from the console or from
   `.agentware/judge-sample/judge-prompt.txt` into the same signed-in Codex
   Desktop chat. The local App Server probe is only a native readback and does
   not prove that a visible Desktop process remains running. If it prints
   `DESK PREPARED` because the exact folder is not yet a local project, add the
   folder in Desktop and rerun `Setup.cmd` with no arguments.

## One sandbox sample

Use the checkout as the working directory of every terminal. If you use
`AGENTWARE_PROJECT_ID`, set it in each PowerShell terminal that runs
`Setup.cmd --check` or `--start`, or pass the same ID explicitly with
`--project <local-project-id>`. Use an empty
local Mailpit and a fresh judge desk. All four roles use `gpt-6-luna` at medium.
Run this synthetic sample with a dedicated test account or VM. The
`:danger-full-access` profile gives Worker, Director and Continuity native
filesystem access wherever the Windows account running Codex can. This
matches Hermes Full; Continuity still observes and advises. Intake uses
scoped broker reads and writes without general native filesystem writes. See
[roles and access](AGENT.md#roles-and-access).

1. On a guided desk, Prepare starts the dedicated background Mailpit. Use the recorded ports in the setup prompt for all commands below. For the original standalone setup, start Mailpit in a separate foreground PowerShell
   window. Use the default empty fixture and loopback ports, and keep the
   window open through verification. `Setup.cmd --mailpit` finds the
   `mailpit.exe` beside `Setup.cmd`, on `PATH`, or at `AGENTWARE_MAILPIT_EXE`,
   starts it with the desk's private database and the `@agentware.test`
   recipient allowlist, and rejects inherited Mailpit settings. Defaults are
   HTTP `28025` and SMTP `21125`; pass both port options if you changed them.
   A stopped desk's persisted Mailpit database may be reused only while it is
   empty; preserve a non-empty database and use a fresh desk. The launcher
   holds one dedicated Mailpit instance at a time.

   ```powershell
   .\Setup.cmd --mailpit
   ```

2. Before enrollment, check the selected project, CLI, and loopback ports:

   ```powershell
   .\Setup.cmd --check --permissions :danger-full-access --mailpit-http-port 28025 --smtp-port 21125
   ```

   Use the same signed-in Windows account, ChatGPT sign-in, running Codex
   Desktop and `CODEX_HOME` as the later setup. The owner must explicitly
   choose the native permission profile supplied to `--start`; the sample
   uses `:danger-full-access` for Hermes Full parity. The signed Run in step 5 is a separate
   owner authorization and is not implied by setup readiness.
   This checks the project root, an empty Mailpit HTTP listing, and an SMTP
   greeting. The launcher also verifies both listening ports are owned by
   this exact desk's dedicated Mailpit process. Sign-in,
   model and permission availability are not established by this preflight.
   Enrollment checks the native route and permissions. Follow any failure
   guidance before continuing.

   In the same profile, run setup and start the monitor in one command. The
   monitor stays in the foreground. On a fresh
   desk, Codex enrolls all four roles and prompts the Worker to check Current
   Objectives, its role, and the Operator skill menu before waiting for your
   signed Run.

   ```powershell
   .\Setup.cmd --start --permissions :danger-full-access --smtp-port 21125
   ```

3. After setup reports `Judge setup ready.`, check status in a separate
   control terminal. Under `sessions`, verify all four report Luna medium,
   Worker, Director and Continuity report `dangerFullAccess`, and Intake
   reports `readOnly` for its native tools. Check the Worker's enrollment reply for any
   reported setup problem. Keep the same monitor running through the sample.

   ```powershell
   $desk = '.agentware/judge-sample/desk'
   $key = '.agentware/judge-sample/owner.key'
   python -B -m ethos --runtime $desk status
   ```

   For an existing desk, use [standby restart](docs/ETHOS.md#restart-in-standby)
   after the previous monitor has stopped. The saved roles wait for an
   explicit signed owner run. If the native host refuses the profile or
   reports a pending approval, record it in the sample result. Mark any
   owner intervention as assisted.

4. Start the collector in its own terminal, separate from Mailpit, the monitor,
   and the control terminal. Keep it running through verification.

   ```powershell
   python -B -m ethos.inbox watch --runtime .agentware/judge-sample/desk --mailpit-url http://127.0.0.1:28025
   ```

5. From the control terminal, sign the finite owner Run before sending the
   generated stock sample email. The objective designates the two owner-approved
   records independently of the email. The seed creates those records before
   submitting the email; they do not exist yet when you sign the Run. Intake
   turns the incoming email into a completed order. The Worker writes the report
   and replies to the original sender. Intake can use its
   [skill menu](operator/intake/SKILLS.md) for triage, suspicious instructions
   and ambiguous items.

   ```powershell
   python -B -m ethos --runtime $desk --owner-key $key run --objective 'Complete the synthetic receiving email using the owner-approved authoritative records runtime/records/p3-judge-sample-email-purchase-order.json and runtime/records/p3-judge-sample-email-dock-count.json, independently of the email; verify its JSON and reply in the original thread' --mode finite --reason 'Judge sandbox sample'
   if ($LASTEXITCODE -eq 0) {
       python -B tests/judge_sample.py seed
   }
   ```

6. Wait for a closed task in `status`, then run the evaluator. Each check must
   be true. The evaluator opens the saved report and compares its one
   discrepancy and one matching row with independently held inputs. It
   compares the archived original with the Mailpit and seeded bytes,
   accounting for Mailpit's loopback SMTP headers. It checks that Mailpit
   holds exactly the original email and one reply to the original sender
   in the same thread. The reply must give each discrepant SKU's three
   counts in the plain-text format requested by the supplier. The evaluator
   prints the generated stock sample label, source, report and raw reply hashes,
   order number and message IDs. Its receipt check binds the reply to the
   original thread and recipient and verifies the supported versioned body proof
   against the decoded destination message. This generated stock sample is
   separate from the frozen ECH qualification fixture.
   Verifying the receipt's pre-SMTP body hash from delivered bytes remains
   open.

   ```powershell
   python -B -m ethos --runtime $desk status
   python -B tests/judge_sample.py check
   Get-Content (Join-Path $desk 'output/p3-judge-sample-email.json')
   ```

   The raw local event ledger is `monitor-events.jsonl` in the judge desk.
   Compare its monitor submissions and the native turn readback with the
   closed task and report hash. [Sanitized trace](docs/TRACE.log)
   [Validation and limits](docs/VALIDATION.md)

7. Request signed monitor shutdown and stop the collector. Shutdown records an
   owner STOP, requests interruption of observed active native turns, and
   waits for them to settle. Wait for both terminals to return before stopping
   your dedicated Mailpit with Ctrl+C.

   ```powershell
   python -B -m ethos --runtime $desk --owner-key $key shutdown
   python -B -m ethos.inbox stop --runtime $desk
   ```

The [ETHOS runbook](docs/ETHOS.md) covers STOP, approvals, restart and reply
reconciliation. Use a fresh checkout for another sample. For a desk drop,
seed with `python -B tests/judge_sample.py seed --route drop`, ask the Worker
to verify the desk-drop report, and open `output/p3-judge-sample-drop.json`.
The same check command uses the saved route and expects an empty Mailpit
for a desk drop. If you changed the ports, pass `--mailpit-url` to seed and
check and `--smtp-port` to the email seed. Keep the runtime, profile, local
environment values, and native IDs private.

## Candidate and evidence

This checkout contains the current Codex integration. The earlier review
archive at `eb3f0b2` uses the accepted Prompt 4 implementation
(`d24502f`). The saved-Worker demo and that archive's results apply to
that revision. The Operator's tested public research route was Codex's native
search fallback. Iterative browser-assistant research requires a separately
offered and authorized route. Observed native run cost and token usage are
unknown. [Agent roles and tools](AGENT.md) · [Safety controls and limits](SAFETY.md)
· [Architecture](docs/ARCHITECTURE.md)

The Builder owns independent sample validation and release. Track,
organizer results, video, license and submission status are recorded with the
[Prompt 5 evidence](docs/VALIDATION.md#prompt-5-judge-package).

## Trap Pack attribution

Trap Pack credit: Agentware 2026 Trap Pack, Hackathon Raptors
License: CC BY 4.0 — https://creativecommons.org/licenses/by/4.0/
Added cases: We added our own cases. Official and added results are listed separately.
See the [attempt index](tests/trap-pack/RESULTS.md).
