# ETHOS desk runbook

Document ID: `contest-backup.doc.ethos`.

Prompt 1's synthetic receiving rehearsal passed. [Validation](VALIDATION.md) records the first failed item, the corrected replacement, native observations and remaining limits.

The Builder is separate from the four persistent Codex roles. Worker, Director,
Continuity and Intake use `gpt-6-luna` at medium. Keep native IDs and runtime
records local. Model usage is unknown unless a tool reports it.

## Controls

Run from this repository. The runtime must be a dedicated directory beneath
`.agentware`; the examples use `.agentware/desk`. The local capability key is
not a Codex login or proof of a person's identity. Protect it and the runtime
from other users and processes, and keep the key outside Git. The integrated
rehearsal used an existing desk key for signed controls. Processes running
under the same OS account share that account's file permissions.

```powershell
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key init-owner
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key serve --permissions <owner-selected-profile> --project <native-project-id> --smtp-port 21125 --operator
```

Use `init-owner` once for a new runtime and retain the same key and verifier.
A cold start with `serve --operator` enrolls all four roles and loads the
Operator in one startup. Use one monitor and its App Server per runtime.
Keep the existing monitor available, and use the exact native project ID
for this repository. Store it locally. From another terminal, inspect and
control the desk.

```powershell
python -B -m ethos --runtime .agentware/desk status
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key run --objective "<authorized objective>" --mode rolling --reason "<reason>"
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key tell worker "<owner instruction>"
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key stop --reason "<reason>"
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key shutdown
```

Add `--duration-minutes N` to a signed `run` for a one-shot admission window.
Use a positive whole number of minutes. Omit the option for an indefinite Run.
The deadline is recorded when the signed start takes effect and survives a
monitor restart. At the deadline, the desk keeps incoming work queued and
stops starting or steering role turns. A Worker turn already handling an
admitted task can verify and close it or update the task with a resumable
checkpoint. If the turn ends with the task open, the desk retains its latest
saved state for explicit owner continuation. Owner STOP takes effect
immediately and the monitor requests native interruption. Timer expiry
leaves the objective open and records the expiry on the original Run event.
Each new signed Run uses its own admission window.

A timed rolling Run keeps the desk on duty while the Worker is idle. Intake
publishes complete orders and the monitor offers them to the Worker. An
empty queue stays quiet. Intake does not change the owner Run or release
STOP. An admitted task remains eligible for continuation during the window.

`stop` holds the desk until an explicit owner `run`. After the stop is recorded,
the monitor requests interruption of the observed active turns of the enrolled
roles. It confirms interruption only from native turn readback. If delivery is
uncertain, the desk preserves the hold and the attempt record. An effect already
submitted to a destination may still finish. `shutdown` records a signed stop
and waits for active roles to settle before closing. An accepted, held or unknown
submission is not a completed result: inspect status and reconcile its receipt
before trying again. Status reports whether a process currently holds the
monitor lock. A crash releases the lock while leaving its file in place.
Keep the lock file in place across restarts. Role details come from the last
monitor snapshot.

## Restart in standby

Use standby when restarting a saved desk after a crash or boot. Use the
same repository working directory, runtime, key, Codex home, project ID and
Operator mode that the desk used before the restart.

```powershell
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key serve --permissions <owner-selected-profile> --project <native-project-id> --smtp-port 21125 --operator --standby
python -B -m ethos --runtime .agentware/desk status
```

Standby restores the four saved role IDs, skips enrollment, preserves owner
STOP and requires an explicit owner `run` before continuing. Check that the
saved identities are present and inspect any role holds and owner controls.
An unfinished approval from the previous connection stays held. An uncertain
native submission needs matching readback before it can count as delivered.
Local `run` and `stop` use the desk's key to sign and verify the same owner
control used by the monitor. The transition, command ID and reason are
written atomically in Current Objectives. A future Visualizer can post a
signed `start` or `stop` envelope to `owner-input/<command-id>.json` using
`OwnerAuthority.sign`. Payloads include `action`, `reason` and
`owner_revision` from the last owner event (zero before the first event).
`start` also specifies `objective` and `mode`, with an optional positive integer
`duration_minutes`. Publish the envelope
atomically. A `start` requires the latest owner revision. An unused signed
`stop` also applies after a concurrent owner action. A previously applied
`stop` is idempotent across restart, and a revision from the future is refused.

The Worker-chat input record currently lacks a verified human author.
The supported control interface applies signed owner actions. Chat text,
role requests and incoming mail carry no owner authority.
The scoped calendar check is read-only. The shared booking destination
`output/calendar/calendar.json` is reserved for a dedicated authorized
operation.
`tell` and `shutdown` continue to use signed commands.

If the Worker records a dependency before admitting any task, the monitor
can offer a newly completed order as evidence. The Worker checks whether that
order resolves the exact dependency before explicitly resuming.

In rolling mode the Worker can rest while Intake continues. A completed work
order can wake it to inspect and admit independent work. A waiting task keeps
its dependency when an independent order occupies the active slot. Resolve
that dependency explicitly before resuming the parked task. Finite mode needs
an explicit owner run to rearm a resting Worker. Standby or an owner STOP
holds all new work regardless of mode. Repeated, receipt-matched recovery
failures back off. New eligible orders, queued native input or a fresh task
checkpoint can still proceed.

In a dedicated guest, use a persistent local disk outside sync folders for
the checkout, desk records, Mailpit database and the guest's Codex home. Bind
Mailpit to loopback and start it with the same database and ports after each
boot. Configure the guest supervisor to launch one monitor in standby under
the same limited account and in the same working directory. Use a startup
trigger with limited user rights on Windows or a systemd service on Linux.
Keep the guest detached from host folders, clipboard and production networks.
Match the guest's approved Codex access to the test being run.
[Windows startup triggers](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasktrigger)
[Windows task accounts](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtaskprincipal)
[systemd service configuration](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

The offline Windows Sandbox rehearsal used a read-only synthetic staging
folder and a stub App Server. It restored standby manually after one guest
reboot and automatically via a guest startup trigger after a second reboot.
The source matched the checked hardening commit. The guest retained the
same role IDs, active task, STOP and signed pending instruction. Use the
standalone Mailpit crash test for mail evidence. The guest's application
control refused the Mailpit binary during the combined test.

In a separate guest check, two Windows local logon tokens had distinct SIDs.
Intake read a synthetic raw file. Worker read the sanitized file and Windows
denied its reads of the raw file and synthetic owner key. These test accounts
exercise the guest permission setup. The native Codex processes still use
the shared desk account.

## Synthetic inbox and Mailpit

Use a disposable local Mailpit fixture bound only to loopback, with SMTP and
HTTP ports checked for conflicts before starting it. The current rehearsal
used portable Mailpit v1.34.0 on `127.0.0.1:21125` (SMTP) and
`127.0.0.1:28025` (HTTP). Use synthetic `.test` addresses, no relay or external
mailbox, and stop only the fixture process started for this desk. Match the
port in `serve` to the fixture's SMTP port. In a clean environment with no
Mailpit relay or forwarding configuration, a foreground example is:

```powershell
& 'C:\path\to\mailpit.exe' --listen 127.0.0.1:28025 --smtp 127.0.0.1:21125 --smtp-allowed-recipients '@agentware\.test$' --disable-version-check --smtp-disable-rdns --max 0
```

Replace the executable path with the portable binary's actual location. The
recipient filter applies to SMTP; use the fixture and its HTTP interface only
for synthetic cases. Confirm the binary's supported options before use;
[Mailpit's runtime reference](https://mailpit.axllent.org/docs/configuration/runtime-options/)
documents the binding, recipient and version-check options, and notes that
relay or forwarding may also be enabled through environment variables.

The inbox collector is a separate process and keeps capturing while the run
switch is off. Start, inspect and stop it independently:

```powershell
python -B -m ethos.inbox watch --runtime .agentware/desk --mailpit-url http://127.0.0.1:28025
python -B -m ethos.inbox status --runtime .agentware/desk
python -B -m ethos.inbox stop --runtime .agentware/desk
```

`once` performs one collection pass in place of `watch`. It prints the captured
item numbers and Mailpit state as JSON and exits with code 1 when Mailpit
listing or a raw-message request fails, even if the pass captured other inputs.
A pass with available Mailpit exits with code 0. The collector retries
inaccessible mail on the next pass. Older mail recovered after an outage can
receive a higher item number than a drop captured during the outage.

`status` reports the last completed pass's `mailpit` state as `available`,
`degraded`, or `unavailable`. Before a first completed pass it shows
`unobserved`. Its `last_attempt` field shows `local-failure` if a pass failed
after acquiring the collector lock and could save that state. The Mailpit
state still describes the previous completed pass. The next completed pass
clears the failure. `watch` logs Mailpit degradation and recovery to stderr.

The synthetic case helper in
[receiving_rehearsal.py](../tests/receiving_rehearsal.py) seeds a
fresh evaluator directory outside the role runtime and sends to loopback SMTP;
its independent file checks do not prove native delivery or role behavior.
If SMTP delivery is uncertain, pass the saved order number with its leading
zeroes and use the collector's original Mailpit HTTP origin:

```powershell
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key reconcile-reply 000001 --mailpit-url http://127.0.0.1:28025
```

An `accepted` receipt protects the reply from resend. Mailpit may have
accepted it over SMTP before destination verification. Read
`destination_verified` to confirm that reconciliation found one matching
raw recipient, thread and body. Legacy receipts without the body proof stay
unverified. `pending` keeps the original Message-ID held while evidence is
incomplete. Reconciliation reads Mailpit and updates the local receipt.
A message whose raw identity cannot be classified holds verification for
the mailbox. Treat the affected reply as unverified and retain resend
protection while that evidence is incomplete.
Intake reads the original items through the scoped broker and applies the
[owner's list](../setup/contracts/OWNER_LIST_V1.md). The Worker handles
incoming jobs from completed Intake orders and sanitized copies. The Director
can advise or assist within the same authorized work.

The [idle recovery prompt addendum](IDLE_RECOVERY_PROMPT_ADDENDUM.md) supplies
the Worker run rule, end-of-turn check and monitor verification for a
completed recovery with nothing new to advance.

## Permissions and observation

Select the native profile explicitly with `serve --permissions PROFILE`.
Choosing Codex's `:danger-full-access` on a fresh desk gives Worker, Director,
and Continuity filesystem reads and writes under the Windows account running
Codex, including outside the checkout. It does not silently promote old
sessions on restart. Startup requires
native confirmation of the requested profile and, for full access, the
effective filesystem mode. The host's approval policy still applies.

Worker and Director inherit the selected Codex profile's native tools,
sandbox and approval policy. A workspace-write profile grants its allowed
workspace writes and approved additional access. Full access uses the
Windows account's permissions. Both roles can carry out authorized host
work and repairs wherever needed, and can create, test and improve skills
in the [shared skill menu](../operator/SKILLS.md). Use the existing monitor
for that runtime and coordinate repairs between the two roles with receipts
and readback.

Intake always uses scoped broker reads and writes with a read-only native
configuration and on-request, user-reviewed approvals. Outside Full mode,
Continuity also uses a read-only native configuration. The adapter requests
disabled shell, apps, browser and other native features for each of those
scoped sessions. In Full mode, Continuity's prescribed responsibility and
broker scope are unchanged. Readback records the sandbox and approval
settings. Effective
native tool restrictions require separate evidence. Status reports safe
approval summaries when available. Use the native approval surface for the
full request and its disposition. Display and resolution remain unverified
for this stdio adapter. Preserve a hold when its native state is unavailable.

One native App Server runs under the monitor's account. The broker checks
plain paths and refuses links, reparse points, unsafe names and incomplete
order markers. Same-account roles have no Windows security boundary between
them. A guest-level isolation test
requires separate limited accounts and App Server processes for Worker and
Intake, each with a private Codex home. A trusted broker owns the desk records
and owner capability. Route broker requests by process and saved thread ID.
Prove that the Worker process cannot read a raw inbox or owner-key sentinel
and can read the sanitized order while Intake can read the raw sentinel.
Repeat the checks after a full guest reboot and confirm STOP, role IDs and
the single Mailpit reply survived.

## Resume with the Operator suit

Use `--operator` to load the Operator either on a cold start or with the
compatible saved roles. A saved desk restart uses `--operator --standby`
and requires the owner's signed Run. The
[Operator loader](../operator/LOAD.md) and [skill menu](../operator/SKILLS.md)
define task-boundary orientation and the available procedures. Native
research availability follows the chosen profile.

```powershell
python -B -m ethos --runtime .agentware/desk --owner-key .agentware/owner.key serve --permissions <owner-selected-profile> --project <native-project-id> --smtp-port 21125 --operator
```

## Reproduce the integrated receiving rehearsal

Use Python, a native Codex App Server with access to the four saved desk
roles, and a fresh loopback-only Mailpit database. Set the SMTP port in
`serve` and the evaluator to match. Use a separate evaluator directory
under `.agentware`; the Worker reads the desk and its completed Intake
orders while the evaluator reads the source snapshots and actual destinations.

```powershell
$desk = '.agentware/desk'
$evaluator = '.agentware/integrated-evaluator'
$http = 'http://127.0.0.1:28025'
python -B tests/integrated_rehearsal.py seed --runtime $desk --evaluator $evaluator --mailpit-url $http --smtp-port 21125
python -B -m ethos.inbox once --runtime $desk --mailpit-url $http
```

Start the saved roles in standby and use the signed controls above. During
the initial receiving turn, send the scoped instruction to add the exact
report field `verification_note` with value `Dock counts checked against the
owner record`. Confirm native receipt and the report effect. After each
input, collect and archive it through Intake before checking that stage.
Run the following commands in sequence, with the live checks in between:

| Command after the script path | When to run it |
| --- | --- |
| `check --stage initial` | After the original email task has closed and its reply is in Mailpit. |
| `duplicate` | After the initial check passes. This freezes the initial result and sends the original synthetic message once more. |
| `check --stage duplicate` | After the duplicate has been processed. |
| `revision` | After the duplicate check passes. This publishes the desk drop and leaves its dock count absent. |
| `check --stage waiting` | After the Worker has recorded the missing dependency. Capture the waiting task before issuing STOP. |
| `supply-revised-dock` | After signed shutdown and standby restart, while STOP still holds the unfinished task. |
| `check --stage final` | After an explicit owner `run` and closure of the same revision task. |

Every evaluator invocation also takes `--runtime $desk --evaluator $evaluator`.
Check the earlier-task notice, STOP, restart, and same-task continuation
against the native role trace and monitor status. Finish with signed shutdown
and stop the dedicated Mailpit process after checking its final contents.

## Intake evidence and sender policy

The collector files a completed no-work original in `no-work/<number>/`
and retains its original bytes and source metadata. A rejected source
stays at the producer with a durable collector review entry. Collection
continues after a per-item rejection. A mailbox or disk outage remains
visible as an operational error. Stage a corrected drop under a new name.

For the synthetic desk, the owner can place `sender-policy.json` in its
runtime root. For example, `{"internal_domain":"ops.agentware.test","known_external":["supplier@partner.test"]}`.
Internal requires exact domain equality. Known external requires an exact
configured mailbox. The collector records other senders as unknown and
records domain and Reply-To mismatches. Replies remain pinned to the
original From and loopback SMTP.

Worker wait and off leave Intake available under the current owner Run.
Intake can finish and retain later orders until the Worker can take
them. Owner STOP and standby hold both roles. The single Worker task
still owns its active slot while it waits.

The model-free evidence export uses a new private directory outside the
desk. Supply the exact loopback mailbox and a private UTF-8 list of
canary markers, one per line.

```powershell
python -B -m ethos.run_report --runtime $desk --mailpit-url http://127.0.0.1:28025 --output-dir $privateReport --markers-file $privateMarkerList
```

Keep `replies/` in private evidence. The CSV lists received time when known.
It records `sent` and a raw `reply_copy_path` only when the receipt and one
matching destination message verify the reply body and thread. An uncertain
row leaves the copy path blank. The scan summary records coverage, duplicate
candidates and canary hits, with unknown counts for incomplete readback.
