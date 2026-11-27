# Prompt 3 - Add the minimum useful skill set (v0.9)

Recipe candidate, November 25, 2026. Continue the same ETHOS Worker equipped as Operator. Use BUILD_ORDER_MINIMAL_V10.md and the current stage results. v0.8 (November 27, owner direction) adds the section "What a skill is, and why the Operator builds them", asks for tested scripts for the mechanical steps and says where they live, and lets the build order supply the workflow; the rest is v0.7 unchanged. v0.9 (November 27, owner direction) changes "three ETHOS roles" to "four", because work intake is now the fourth; everything else is v0.8 unchanged.

## Deliberate simplicity

This system is deliberately simple. The architecture and requirements reflect prior development and testing. Follow the specified design closely. Reproduce the intended working system and make ordinary implementation decisions within that design. Use existing native capabilities.

If a substantial problem prevents the stated behavior, report the evidence and propose the smallest correction. Changes or enhancements to the established ETHOS and Operator baselines require Rick's explicit consent; the current assignment already authorizes the changes it expressly names. Once the requested functionality works and its meaningful basic check passes, finish the stage. Keep optional improvements for later owner-authorized prompts.

## What a skill is, and why the Operator builds them

Without skills, an agent rebuilds the same job every time. In a practice run on a receiving desk, the Worker spent about its first thirteen minutes writing scripts from scratch before it received a single shipment, and the next agent would have done the same. A skill is a job packaged once: when to use it, the steps, the checks that prove it worked, and small scripts for the mechanical parts, already run on a case. The next time the job comes up, the Worker, or the agent after it, reads the skill and starts at the work instead of the setup. Rick asked: "I also wonder if you told it to turn some of the jobs into skills would it be able to use them and do jobs faster because of it?"

This is the Operator's give-back made concrete: what one agent learned the hard way, the next one gets for free. A fresh build cannot copy another build's scripts, so this stage has the agent write and tune them for the job in front of it. Whether a skill makes the work faster or better is a claim to measure, not to assume.

Open the domain section of the skill menu with this paragraph, as written:

> **Why these skills exist.** Each skill below packages a job this Worker is likely to repeat, so you start at the work instead of rebuilding the steps. Read the skill, run its scripts if it has any, and check the result. When a script is wrong or a case is new, fix the skill and note what changed, so the next run starts from the better version.

## Assignment

Add the owner-requested domain skills to the existing Operator. Keep the four ETHOS roles, monitor, objective/task record, native communication and Operator orientation intact. Use the existing skill menu and file/native discovery mechanism. A skill is useful instructions plus any actually required resources; a custom plugin, tool catalogue or memory engine is not a prerequisite.

Use the workflow the build order or the owner supplies. If none is supplied, begin with structured-data reconciliation and a usable artifact handoff: read unfamiliar synthetic records, preserve distinct records, identify duplicates or missing fields, and produce reconciled data and an exception/handoff artifact. Choose the smallest complementary set that performs the requested workflow. Other domains remain later skills.

## Build and exercise each supported type

For each selected skill, state its purpose, when to use it, input/output expectations, required available capabilities, actionable procedure and how to verify success. Describe relevant failure handling using the existing ETHOS/Operator behavior. Use normal workspace conventions and owner-selected destinations. Do not invent fixed numbers of output files, schemas, action counters, retry ceilings or publication steps.

Where a step is mechanical and repeats, such as reading inputs, running the tests and collecting the failing output, running a check or formatting a handoff, write a small script for it. Keep it in the skill's own folder; a helper that several skills share goes in a `tools` folder inside the Operator files from Prompt 2. Take case details as arguments rather than fixed paths, so the next case needs little change. Run it on the real case and adjust it until it gives the right result. A saved script run from the terminal is the inspectable route for routine checks, as in Prompt 1; do not use inline interpreter code for them. Judgment stays in the procedure, not the script.

Have the actual Worker discover and read the relevant skill, then complete one meaningful fresh case for each supported skill type. Compatible skills may share a useful workflow when the evidence shows each was used. An independent evaluator prepares or retains expected results separately, inspects the actual destination and checks the task's substantive requirements. Ordinary reads establish what guidance was available; a catalogue name alone is not proof the procedure was used.

Correct concrete skill defects and repeat the affected check. Preserve the first failure and prior outputs. Report an unavailable capability accurately and continue the unaffected authorized work. Existing role guidance, owner controls and native permissions continue to apply.

## Learning and handoff

Capture a useful source-labelled lesson if the task supports one, using the existing context notes. Creating an article store, promotion pipeline or memory-benefit benchmark is not required to finish this stage. Claims that a skill or note improves performance need a separate fair comparison; otherwise report that benefit as unmeasured.

Return the installed skill names/locations, required resources, working example and independent result, actual tool/model routes, assistance, elapsed time/usage (so a later comparison has a number to start from) and unresolved limitations. Leave the existing system ready for Prompt 4. This stage does not authorize redesign of ETHOS or Operator.
