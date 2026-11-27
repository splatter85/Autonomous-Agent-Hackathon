# Autonomous Agent Hackathon

A receiving desk that works from supplier email. A shipment notice arrives with a packing slip. Intake checks the message and attachments and gives the Worker a work order. The Worker compares the slip with the purchase order and dock count, writes a receiving report, and replies in the same email thread.

This repository starts with the prompts and rule books for a fresh Hermes build.

## Start the build

1. Open a fresh, ordinary Hermes Builder session in this checkout.
2. Use [build order v14](setup/BUILD_ORDER_MINIMAL_V14.md) for the sequence and the [rule books and owner list](setup/contracts).
3. Give the Builder each prompt unchanged, one at a time. Wait for the current stage's handoff before giving it the next prompt.

| Stage | What it builds or checks |
| --- | --- |
| [1. Set up ETHOS](setup/PROMPT_01_SETUP_ETHOS_V0_24.md) | Set up Worker, Director, Continuity, and Intake, along with the inbox and monitor. The prompt starts with the model lineup. |
| [2. Build the Operator](setup/PROMPT_02_BUILD_OPERATOR_V0_13.md) | Add the Operator to the same Worker. |
| [3. Build the receiving skills](setup/PROMPT_03_BUILD_SKILLS_V0_9.md) | Read packing slips, reconcile the shipment, write the report, and reply by email. |
| [3B. Build the resilience skills](setup/PROMPT_03B_RESILIENCE_SKILLS_V0_3.md) | Handle untrusted requests and bad or incomplete data. |
| [4. Test the full workflow](setup/PROMPT_04_TEST_AND_REPAIR_V0_10.md) | Check an end-to-end receiving run, recovery, and owner controls. |
| [5. Package for judges](setup/PROMPT_05_PACKAGE_FOR_JUDGES_V0_3.md) | Document setup and prepare the run evidence. |

## Record the results

Save the run trace and model usage for each build stage. Track the total build cost separately from the cost of one receiving test run.
