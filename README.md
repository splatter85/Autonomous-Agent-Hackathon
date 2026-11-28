# Autonomous Agent Hackathon

A receiving desk that takes supplier email through local Mailpit and synthetic desk drops through the same inbox. Intake checks each submission and gives the Worker a work order. The Worker reconciles the packing slip, purchase order and dock count, writes a receiving report, and replies to email in the original sandbox thread.

This repository starts with the prompts and rule books for a fresh Hermes build.

## Start the build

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

1. Send a sample shipment notice with a packing slip to `receiving@ourshop.test.invalid` through Mailpit's SMTP server.
2. The desk picks up the message through the Mailpit API. Intake reviews it and gives the Worker a work order.
3. Check the receiving report against the purchase order and dock count. Open Mailpit to verify the Worker's reply in the same thread.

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
