# Agent Desk

Open this folder with your agent and give it this request.

> Get Agent Desk working. Run the included test shipment and show me the discrepancy report and the reply in the original email thread. Ask me if you need me to sign in or approve the sample.

Use your existing Hermes or Codex sign-in and the local synthetic sample. For manual setup, follow the Windows steps below.

A synthetic shipment lands by email or at the receiving desk. **Intake** reads it and makes a work order. The **Worker** checks the packing slip against the purchase order and dock count, writes a report and, when called for, replies in the local sandbox. **Director** advises; **Continuity** watches for stalls. The live Viewer lets you open the input and the actual finished work.

## Install on Windows

**Using this post-submission branch? Extract the whole folder, then double-click `Start Agent Desk Setup.cmd` at its top level.** Do not launch the static Viewer, run an inner setup script, or copy just the launcher to the desktop. Keep the extracted folder where you plan to use it.

1. **Pick Hermes, Codex, or both.** Use your already signed-in harness. Choosing both configures two separate desks with one model-selection screen per harness; it does not combine their jobs.
2. **Follow the prerequisite screen.** The wizard needs 64-bit Python 3.12+ with Tcl/Tk. New Hermes and Codex desks use the same verified portable Mailpit executable, with separate local mailboxes. Setup attempts to start Hermes and its gateway if needed. Complete any required sign-in in the harness itself, never in this installer. Live model use can count against your provider allowance.
3. **Pick models for all four roles.** Select a cost preset or set each role’s **model** and **thinking** separately. Only use combinations offered by that harness. On Hermes, **Work Intake is a separate role** even if it isn’t in your default chat sidebar. Reopening an enrolled Hermes desk preserves its original choices.
4. **Check a job, not just the welcome screen.** Follow the chosen harness’s readiness and approval steps. When you see **Codex prepared. Enrollment required.**, use **Copy setup prompt** and **Open Codex project**, then paste the prompt into the included `codex` subfolder opened as a **local project**, not into the outer download folder or an unrelated chat. Codex Prepare starts the dedicated mailbox. For an enrolled desk, choose **Reopen with saved permissions**. To view a verified Codex sample, choose **Open verified sample Viewer** and supply its independent binding and pins. On a ready, isolated demo desk, start work, send **one** sample, and open its completed Work row. Check the input, receiving report, and one same-thread sandbox reply. For Hermes, use **Stop Desk** when done. For Codex, use the signed shutdown and mailbox stop in [the Codex guide](codex/GUIDED.md).

**Downloaded a contest ZIP instead?** The files and launchers are different. [Open the original ZIP instructions and known workarounds](docs/POST-SUBMISSION-INSTALLER.md#run-the-original-contest-download). You need **one** ZIP for the route you want, not one inside the other. [Frozen contest release](https://github.com/splatter85/Autonomous-Agent-Hackathon/releases/tag/agent-desk-2026).

**Hit a blocker?** [Copy the short diagnostic prompt](docs/POST-SUBMISSION-INSTALLER.md#ask-your-agent-for-help). It tells your agent to check this exact folder, use your existing sign-in, and stop before touching another desk. [What was actually verified](docs/POST-SUBMISSION-INSTALLER.md#verification-scope).

## Explore without running a model

For a preview only, run the following in the extracted repository root and open <http://127.0.0.1:8765/prototype/>. Choose **Preview → Inspect saved observations → Load synthetic example**. This does not use your harness or produce new work. Press Ctrl+C in the terminal to stop the preview.

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory visualizer
```

## Runtime, safeguards and build evidence

- [Role responsibilities](AGENT.md) · [permission and STOP boundaries](SAFETY.md) · [monitor and owner controls](runtime/ethos/README.md).
- [Live-run evidence](docs/evidence/) · [Trap Pack results](tests/trap-pack/). Trap Pack cases: *Agentware 2026 Trap Pack*, Hackathon Raptors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); additional cases are ours.
- [Third-party notices](THIRD_PARTY_NOTICES.md) · [license](LICENSE).
- For maintainers reproducing older experiments, the [frozen source README](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/d7a44483416a4d617fc6b55a6d7a768f76104573/README.md) preserves the historical manual enroll/monitor commands. Those are **not** the guided first-install steps.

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

The Operator's Workshop shows four selectable Worker robots at the same desk in four rooms, with separate equipment and finish controls. Expand an assignment in the Work list to read its history. A green check marks completion, and an amber triangle marks an unresolved review. The disconnected preview plays demonstration work cycles and has no live runtime connection. See the [Viewer feature and trigger matrix](docs/GUIDED-VIEWER-FEATURES.md) for the difference between a live desk, the disconnected preview and Animation Test Studio.

From the repository root, start a local static server.

```sh
cd visualizer
python -m http.server 8000 --bind 127.0.0.1
```

Open [the local workstation](http://127.0.0.1:8000/prototype/). See the [visualizer overview](visualizer/README.md) and [prototype guide](visualizer/prototype/README.md).

Visualizer development and qualification are tracked in the [Agent Visualizer campaign](docs/campaigns/AGENT-VISUALIZER/README.md) and [checkpoint ledger](visualizer/CHECKPOINTS.md). The native [work board](docs/WORK_ITEMS.md) keeps the receiving-desk build and visualizer work separate.
