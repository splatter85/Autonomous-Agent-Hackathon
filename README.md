# Agent Desk

Agent Desk turns a local shipment email or receiving-desk drop into a work order. Intake reads it, the Worker checks the packing slip against the order and dock count, Director advises, and Continuity watches for stalls. The Viewer shows the work and links to its result.

## Install on Windows

**Downloaded a ZIP?** In Explorer choose **Extract All**, keep the folder together, then follow the **README in that folder**. For the native guided package double-click **Agent Desk Setup.exe**. The command-launcher package and this source checkout use **Start Agent Desk Setup.cmd**. You do not need Git, Docker or an AI chat just to explore the packaged Sim and Studio.

- **Try it without a model:** From the extracted guided package choose **Open Agent Desk**. **Sim** runs a fictional workday; **Studio** lets you choose specific scenes. Neither enrolls a desk or runs an AI model.
- **Run a real desk:** In Setup choose Hermes, Codex, or both. Use your existing harness sign-in and select models for the four roles. The wizard guides you through Python/Tk, a dedicated local mailbox and any provider-specific enrollment. For Codex, **Prepared** is not **enrolled**; continue in the [included local project](codex/GUIDED.md). A real run can spend model credits.
- **Return or recover:** Open **Open Agent Desk.cmd** from the same extracted guided package. Use **Real Desk** for the selected, enrolled harness or **Manage desks** for setup. Reopen setup after interruptions. Do not delete an existing desk or approve a duplicate job to recover. **Ask my agent** copies a setup-only prompt; nothing is sent on your behalf.
- **Test one real job when ready:** Follow the selected harness's approval and sample steps. Check its receiving report and same-thread reply in the local mailbox. A role list or visible robot alone does not prove the full flow. On Hermes **Stop Desk** stops new work; closing the Viewer does not. For Codex see [the native guide](codex/GUIDED.md).

See the [native Windows walkthrough](release/GUIDED_README_NATIVE.md), [command-launcher walkthrough](release/GUIDED_README.md), or [original contest ZIP instructions](docs/POST-SUBMISSION-INSTALLER.md#run-the-original-contest-download). The frozen contest downloads are separate from this guided version.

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
