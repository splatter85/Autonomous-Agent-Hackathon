# Agent Desk

A receiving desk run by four Hermes Agent chats. Supplier email (through a local Mailpit sandbox) and desk drops land in one inbox. **Intake**, which can only read and write files, turns each item into a work order. The **Worker** reconciles the packing slip, purchase order and dock count, writes a receiving report and replies in the same email thread. The **Director** advises and **Continuity** watches for stalls. A model-free monitor wakes the roles. An owner STOP halts the desk.

## Judge quick start (Windows, double click)

Status: run on the builder's prepared Windows PC with a real model on 2026-11-30: READY in about 3.5 minutes, and a second launch reused everything in 73 s ([measured times](docs/JUDGE_SETUP_TIMING.md#measured-results)). Not yet run on a clean machine.

Double-click **`Start Agent Desk (Hermes).cmd`** in the repository folder. It uses the same setup pieces as `Setup.cmd --start` below, in one console page, and the window stays open at the end:

1. **Hermes (you).** The page asks you to start Hermes and choose your model provider in Hermes yourself: `hermes model` (choose OpenRouter, the tested route, and enter your own key there), then `hermes gateway ensure`, or the same in Hermes Desktop. The page never asks for, reads or stores a key. Press Enter when done.
2. **Checks.** 64-bit Python 3.12+, the pinned packages (installed if missing), Docker running and the pinned Mailpit image (pulled if missing), Hermes v0.23.4, the provider Hermes names (`hermes config get model.provider`, a name only), and a gateway that answers. Every gap is listed with its fix, and nothing is set up until all pass.
3. **Setup.** The desk at `%USERPROFILE%\AgentDesk\judge-desk` (outside the repository; `--desk PATH` for another), Mailpit on loopback only (Compose project `agentware-judge`), the four role sessions, the per-desk owner key, one inbox watcher and one monitor, and one enrollment message per role. Midway it asks you once to enter your key for the new Intake profile: `hermes -p agentware-v15-work-intake model`.
4. **READY** appears only after the Viewer answers and a final check has seen the sessions read back, every enrollment turn completed, the watcher and monitor running and Mailpit answering on loopback. The page then gives the three commands to run the sample (sign start, send, check) and one bounded, read-only agent prompt with where to paste it. If anything is missing it prints `NOT READY` with one `NEXT STEP` and starts nothing more.

Double-clicking it again is safe: it reuses the desk, the sessions, the processes and the Viewer, and sends no enrollment message twice. Step times are in `<desk>\.launch\judge-timing.json`; see [judge setup timing](docs/JUDGE_SETUP_TIMING.md). Options: `--provider NAME --model MODEL` for another provider, `--allow-other-hermes` to try an untested Hermes version.

## Quick start (Windows)

Status: tested in parts, not yet as a whole. `Setup.cmd` was run without Mailpit. `setup/enroll.py` was run end to end against a throwaway Hermes home with no model key. The sample email send was tested with a stand-in SMTP server. `Setup.cmd --start` was run end to end (without Mailpit) against a throwaway Hermes home with its own gateway and a stand-in model server: READY, a second run that reused everything, and a run under an owner STOP that left it in place; no real model has answered its enrollment messages yet. The watcher, monitor and roles are the ones from the live runs. Nobody has yet followed this path with a real key on a clean machine, and the setup time is an estimate.

**You need:**
- Windows 10 or 11.
- 64-bit Python 3.12 or newer, on PATH as `python`. Tested on 3.12.11 and 3.14.
- Hermes Agent v0.23.4 (Nous Research, <https://github.com/NousResearch/hermes-agent>, tag `v0.23.4`, revision `8fc037444731`), installed by its own instructions. Other versions are UNVERIFIED.
- Docker Desktop, for the Mailpit email sandbox.
- Internet access, for `pip` and the Mailpit image.
- Your own model key. By default all four roles use OpenRouter `deepseek/deepseek-v4.1-flash`, the route the live runs used. Choose another with `enroll.py --provider ... --model ...`.

Keys go into Hermes (`hermes model`), never into this repository; see [.env.example](.env.example).

**Time:** about 20 to 30 minutes if Python, Hermes and Docker are already installed (estimate). A clean machine needs about 30 to 60 minutes more for Docker Desktop with WSL2. One sample takes a few minutes of model time; the live run of the same case took about 4 minutes from capture to closed task.

Use a Command Prompt (`cmd`) in the repository root. In PowerShell, type `.\Setup.cmd`. `Setup.cmd` prints every later command with its exact Python and absolute paths; you can copy those lines instead of the ones below.

**One command (primary path):**

1. Clone this repository (`git clone --depth 1` followed by the repository URL you were given) and `cd` into it. If the clone fails on long paths, run `git config --global core.longpaths true` first, or clone into a short folder such as `C:\aw`.
2. `hermes model`: choose **OpenRouter** and enter your OpenRouter key (or another provider; then add `--provider NAME --model MODEL` below).
3. `Setup.cmd --start` (options: `--desk PATH`, default `..\agentware-desk`; `--smtp-port N` to pin Mailpit's SMTP port when Setup starts Mailpit; `--permissions full|standard`; `--timeout SECONDS`, default 900). One Mailpit sandbox (Compose project `agentware-v15-ethos`) and its desk mailbox serve one desk: Setup reuses a running one as it is and refuses `--smtp-port` that differs from it rather than recreate it; run a second desk on another machine, or stop the first desk and its Mailpit first. `Setup.cmd --start --dry-run` shows the plan and changes nothing. After Setup's own checks and Mailpit it:
   - enrolls the four roles (`setup\enroll.py --qualified-notes`), creates the per-desk owner key in `%USERPROFILE%\.ethos-owner` (outside the repository and the desk; it is never printed), and holds the fresh desk so Run stays **off**;
   - reads every session back through the Hermes gateway (provider, model, reasoning effort, working folder, tools) and checks the permissions: by owner decision Worker, Director and Continuity are unrestricted with no role guard (`--permissions full`, the default); Intake keeps its guard `ethos-intake-scope`. `--permissions standard` adds the optional role guard;
   - starts one inbox watcher and one monitor supervisor, hidden (logs in `<desk>\.start\`); a running one is reused, never doubled;
   - sends each role one enrollment message through the Hermes gateway: the Worker checks Current Objectives, its role and skill menu and reports any access problem; then all four wait for Run;
   - waits, with progress lines, until all four messages are consumed and completed, every role is idle and no approval is open, then prints `READY` with the next commands (`READY WITH WARNINGS` if a role reports an access problem: fix it before you sign start). The setup record is `<desk>\.start\start-report.json`.

   If a step fails it prints `START FAILED at step "..."` and the command to run next. Running `Setup.cmd --start` again is safe: it reuses the enrollment, the processes and the messages already delivered, never turns Run on, sends no enrollment message once Run is on, and leaves an owner STOP (and the role notes under it) exactly as it is. A message whose delivery is uncertain is not resent while it could still arrive; it is sent again only once the Hermes store shows it never arrived (still absent after 10 minutes while the session exists). A failed turn is tried 3 times in each run, so a rerun tries again.

   The Intake profile `agentware-v15-work-intake` is made during step 3, so its key cannot be entered before it. If the Intake enrollment turn fails for want of a key (`START FAILED ... the intake enrollment message was tried 3 times`), run `hermes -p agentware-v15-work-intake model`, enter the key, and run the same `Setup.cmd --start` again: it reuses the enrollment and tries the Intake message again.
4. Sign Run: the `owner_controls.py ... sign-control --action start` line READY prints. The monitor applies it within a few seconds.
5. Send the sample and watch it finish: `python -B setup\sample.py --desk ..\agentware-desk`, then the same with `--check` (what to look at: step 10 below).

**One double click:** Setup also makes a **Launch Desk** shortcut in the desk folder (`--desktop-shortcut` also puts one on the Desktop; never by default). It starts Mailpit, the Hermes gateways, the watcher and monitor (reusing whatever already runs) and opens the Viewer in its own Edge window; problems go to `<desk>\.launch\launch.log` and a message box. Closing that window stops nothing: the **Stop Desk** shortcut beside it asks, then signs the owner STOP.

**The same by hand** (what `--start` does, step by step):

1. Clone this repository (`git clone --depth 1` followed by the repository URL you were given) and `cd` into it (long paths: as above).
2. `Setup.cmd`. Run `Setup.cmd --dry-run` first to see what it would do. It checks Python, installs [requirements.txt](requirements.txt) into that Python, and checks Hermes and Docker. It then prepares a desk at `..\agentware-desk` (`--desk PATH` to choose another), starts Mailpit on loopback only, and writes `<desk>\mail.json`. On failure it names the step and the next action.
3. `hermes model`: choose **OpenRouter** and enter your OpenRouter key; enroll uses OpenRouter by default. If you choose another provider here, pass that same provider and one of its models to enroll in step 4 (`--provider NAME --model MODEL`). Enroll warns when the provider `hermes model` names differs from the one it will use.
4. `python -B setup\enroll.py --desk ..\agentware-desk --qualified-notes`. Run it with `--dry-run` first to see every command; the dry run also makes enroll's read-only checks. Enroll creates the Intake profile `agentware-v15-work-intake` and the four role sessions, writes `<desk>\role-routes.json` and `<desk>\role-bindings.json` from what Hermes reports back, installs and enables the Intake guard plugin (`ethos-intake-scope`), and only then publishes the role notes. It makes no model call and leaves the desk off.
   - By owner decision (2026-11-29) the Worker, Director and Continuity have unrestricted tool and file access on the machine (terminal, files, web), so they can fix whatever blocks the work; their rule books and the owner's list still govern what they may do. Enroll therefore does not install the role guard `ethos-role-scope`. `--role-guard` installs and enables it as an optional hardening step that confines those three roles to an allow-list; see [SAFETY.md](SAFETY.md).
   - `--qualified-notes` lets the roles act once Run is on. Enroll checks every session against Hermes's readback but does not run a guard dispatch probe; without the flag the notes are held and the roles stay on standby. To switch held notes to qualified later, run enroll again with `--resume --qualified-notes`.
   - `<desk>\role-routes.json` is the route authority for this desk; `runtime\ethos\role-routes.json` in the repository is only the live desk's plan.
   - Enroll refuses if the Intake profile already exists, or if the Intake guard (or, with `--role-guard`, the role guard) already has settings for another desk: this machine may host a desk, and enrolling would take over its guards. Without `--role-guard` enroll does not read or change any role-guard settings. Use a machine or Hermes home without one; `--reuse-existing` overrides this only on purpose.
   - If a step fails, enroll names it and prints the command to finish: the same command with `--resume`. Every step after the sessions are made is safe to repeat.
5. `hermes -p agentware-v15-work-intake model`: enter your key for the Intake profile too.
6. Turn the desk on: `python -B runtime\ethos\objectives.py --root ..\agentware-desk run --owner-input "judge setup" --reason "Process the sandbox sample."`
7. Terminal A, the inbox watcher. Use the Mailpit address from `<desk>\mail.json`. It must be `watch`, not `scan`: the reply's From address comes from the watcher.
   `python -B runtime\ethos\inbox.py --root ..\agentware-desk --mailpit http://127.0.0.1:PORT --mailbox receiving-desk@agentware.local watch`
8. Terminal B, the monitor: `python -B runtime\ethos\monitor.py --root ..\agentware-desk --supervise`
9. Send the sample: `python -B setup\sample.py --desk ..\agentware-desk`. It sends one synthetic shipment email with a packing slip from a known supplier, and puts the purchase order and dock count in `<desk>\records\PO-OP3-761\`. No web research is needed. Once the desk has captured the sample, a second run refuses; `--again` sends another copy, which becomes a second work item.
10. Watch it finish: `python -B setup\sample.py --desk ..\agentware-desk --check`. Then look at:
    - the report, `<desk>\output\receiving-report-PO-OP3-761.md`;
    - the reply, `<desk>\output\replies\NNNNNN.eml`, also in the Mailpit web UI (the `mailpit_http` address), threaded under the original;
    - Intake's order, `<desk>\work-orders\NNNNNN\order.md`;
    - the monitor's decisions, `python -B runtime\ethos\monitor.py --root ..\agentware-desk --status`;
    - the four role chats in Hermes Desktop.

**Stop:**
- Owner STOP: `python -B runtime\ethos\objectives.py --root ..\agentware-desk stop --reason "owner stop"`, or type `stop` in the Worker chat. Only an owner `start` releases a STOP; see [Owner controls](runtime/ethos/README.md#owner-controls).
- Stop the processes: `monitor.py --root ..\agentware-desk --stop` and `inbox.py --root ..\agentware-desk stop`.
- Stop Mailpit: `docker compose -p agentware-v15-ethos -f runtime\ethos\compose.yaml down`.
- Remove the guards: `hermes -p agentware-v15-work-intake plugins disable ethos-intake-scope`, and, only if you enrolled with `--role-guard`, `hermes plugins disable ethos-role-scope`. The role guard acts only on the three enrolled role sessions; your other chats pass through it. Do not run these on a machine that also hosts a live desk: the plugins are per Hermes profile, so this disables that desk's guards too.

After a reboot, run `hermes gateway ensure` and `hermes -p agentware-v15-work-intake gateway ensure` (or open Hermes Desktop) before starting the monitor. If Docker gives Mailpit new ports, `Setup.cmd` warns, and you must correct `<desk>\mail.json` yourself.

`Setup.cmd --verify` (full developer checkout only: its suites import the ECH campaign runner and evaluator fixtures and the Visualizer assets, which a minimal judge package does not carry; see the [judge package notes](docs/campaigns/ETHOS-CONVERGENCE-HARDENING/ech10/JUDGE_PACKAGE_NOTES.md)) changes nothing. It checks Python, the packages, the repository files and the Hermes version, reports what the desk holds, and runs both unit suites. `ResourceWarning` and `ProactorEventLoop` lines on stderr during the suites are expected noise when the run ends OK.

**More:**
- [AGENT.md](AGENT.md): roles, tools and permission scope.
- [SAFETY.md](SAFETY.md): controls, STOP scope and limits.
- [runtime/ethos/README.md](runtime/ethos/README.md): desk programs, monitor and owner controls.
- Run evidence: [docs/evidence/](docs/evidence/) for the live Stage 1 to 3 runs, and [tests/trap-pack/](tests/trap-pack/) for the Trap Pack results.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [LICENSE](LICENSE) (MIT).

Track: to be confirmed by the owner. Observed run cost: unknown.

Trap Pack credit: the official test cases are the "Agentware 2026 Trap Pack, Hackathon Raptors", licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We added our own cases.

## Judge route (combined repository)

Use this route when Hermes sits in a `hermes\` folder inside a larger combined Git checkout. The default desk `..\agentware-desk` would then land inside that checkout. Choose one desk path outside the whole combined checkout, here `C:\aw-desk`, and use it in every command. Everything below is run from the `hermes\` folder in a Command Prompt. The prerequisites above are unchanged: your own Hermes profile and model key (`hermes model`), Hermes Agent v0.23.4, and Docker Desktop for Mailpit.

Every command must use the same desk path (`C:\aw-desk`); a different path reads or writes a different desk.

1. `Setup.cmd --start --dry-run --desk C:\aw-desk` (shows the plan, changes nothing), then `Setup.cmd --start --desk C:\aw-desk`.
2. Sign Run with the `owner_controls.py --root C:\aw-desk ... sign-control --action start` line READY prints.
3. `python -B setup\sample.py --desk C:\aw-desk`, then `python -B setup\sample.py --desk C:\aw-desk --check`.
4. `python -B runtime\ethos\monitor.py --root C:\aw-desk --status`
5. `python -B tools\run_report.py --root C:\aw-desk --out C:\aw-report\run-report.csv` (the CSV must be named `run-report.csv` and sit outside the desk).
6. `python -B tools\desk_view.py --root C:\aw-desk --mailpit http://127.0.0.1:PORT` (PORT is `mailpit_http` in `C:\aw-desk\mail.json`; `--serve` adds the live viewer).
7. Stop: `python -B runtime\ethos\objectives.py --root C:\aw-desk stop --reason "owner stop"`, then `python -B runtime\ethos\monitor.py --root C:\aw-desk --stop` and `python -B runtime\ethos\inbox.py --root C:\aw-desk stop`. To run again, sign `start` as in step 2.

After the run (or after any failure): `python -B setup\diagnose.py --desk C:\aw-desk --out C:\aw-diag`, then copy `C:\aw-diag` back.

The standalone routes above are unchanged and keep their `..\agentware-desk` default.

## How this was built

This repository also holds the prompts and rule books the desk was built from with a fresh Hermes Builder. A judge does not need this section to run the sample.

### Start the build

1. Open a fresh, ordinary Hermes Builder session in this checkout.
2. Use [build order v15](setup/BUILD_ORDER_MINIMAL_V15.md) for the sequence and the [rule books and owner list](setup/contracts).
3. Give the same Builder every build prompt unchanged, one at a time. Wait for the current stage's handoff before giving it the next prompt. The Builder equips and tests the persistent Worker, which does the receiving jobs.

| Stage | What it builds or checks |
| --- | --- |
| [1. Set up ETHOS](setup/PROMPT_01_SETUP_ETHOS_V0_25.md) | Set up Worker, Director, Continuity, and Intake in separate sessions, along with the inbox and monitor. |
| [2. Build the Operator](setup/PROMPT_02_BUILD_OPERATOR_V0_14.md) | Equip the same Worker and exercise the Operator on a synthetic task. |
| [3. Build the receiving skills](setup/PROMPT_03_BUILD_SKILLS_V0_10.md) | Install skills for reconciling shipments, writing reports, and replying to email. |
| [3B. Build the resilience skills](setup/PROMPT_03B_RESILIENCE_SKILLS_V0_4.md) | Install skills for working from approved orders and handling incomplete or untrusted data. |
| [4. Test the full workflow](setup/PROMPT_04_TEST_AND_REPAIR_V0_11.md) | Check both intake routes, overlap cases, recovery, and owner controls. |
| [5. Package for judges](setup/PROMPT_05_PACKAGE_FOR_JUDGES_V0_4.md) | Package the tested build, setup instructions, and run evidence. |

## Email sandbox

[Mailpit](https://mailpit.axllent.org/) is the local email sandbox for the receiving desk. It captures both the supplier's test email and the Worker's reply.

1. `setup/sample.py` sends a sample shipment notice with a packing slip to the desk mailbox (`receiving-desk@agentware.local`) through Mailpit's SMTP server.
2. The inbox watcher picks up the message through the Mailpit API. Intake reviews it and gives the Worker a work order.
3. Check the receiving report against the purchase order and dock count. Open Mailpit to verify the Worker's reply in the same thread.

**Demo desk.** On an isolated test desk whose Mailpit is on loopback, `python -B tools/desk_control.py demo-desk --desk DESK` turns on two Viewer controls: **Send test job**, which sends exactly one fresh synthetic fixture through that desk's Mailpit to Intake, and an input rate of 1 to 4 jobs a minute for **Send more work** (bounded, with a backlog cap, and stopped by Stop work). The Viewer shows the measured latency and backlog. A desk without the marker shows neither control.

Prompt 1 connects the sandbox inbox. Prompt 3 builds the receiving and reply workflow. Prompt 4 tests the full path from email to report and reply.

## Record the results

Save the run trace and model usage for each build stage. Track the total build cost separately from the cost of one receiving test run.

## Visualizer

The Operator's Workshop shows four selectable robots at the same desk in two rooms. Expand an assignment in the Work list to read its history. A green check marks completion, and an amber triangle marks an unresolved review. The preview plays demonstration work cycles and has no live runtime connection.

From the repository root, start a local static server.

```sh
cd visualizer
python -m http.server 8000 --bind 127.0.0.1
```

Open [the local workstation](http://127.0.0.1:8000/prototype/). See the [visualizer overview](visualizer/README.md) and [prototype guide](visualizer/prototype/README.md).

Visualizer development and qualification are tracked in the [Agent Visualizer campaign](docs/campaigns/AGENT-VISUALIZER/README.md) and [checkpoint ledger](visualizer/CHECKPOINTS.md). The native [work board](docs/WORK_ITEMS.md) keeps the receiving-desk build and visualizer work separate.
