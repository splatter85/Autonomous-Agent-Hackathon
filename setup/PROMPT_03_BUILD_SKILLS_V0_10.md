# Prompt 3 - Add the minimum useful skill set (v0.10)

Follow [build order v15](BUILD_ORDER_MINIMAL_V15.md). The Builder installs the receiving skills on the same ETHOS Worker equipped as Operator.

## Deliberate simplicity

This system is deliberately simple. The architecture and requirements reflect prior development and testing. Follow the specified design closely. Reproduce the intended working system and make ordinary implementation decisions within that design. Use existing native capabilities.

If a substantial problem prevents the stated behavior, report the evidence and propose the smallest correction. Changes or enhancements to the established ETHOS and Operator baselines require Rick's explicit consent; the current assignment already authorizes the changes it expressly names. Once the requested functionality works and its meaningful basic check passes, finish the stage. Keep optional improvements for later owner-authorized prompts.

## What a skill is, and why it helps the Worker

Without skills, an agent rebuilds the same job every time. In a practice run on a receiving desk, the Worker spent about its first thirteen minutes writing scripts from scratch before it received a single shipment, and the next agent would have done the same. A skill is a job packaged once: when to use it, the steps, the checks that prove it worked, and small scripts for the mechanical parts, already run on a case. The next time the job comes up, the Worker, or the agent after it, reads the skill and starts at the work instead of the setup. Rick asked: "I also wonder if you told it to turn some of the jobs into skills would it be able to use them and do jobs faster because of it?"

This is the Operator's give-back made concrete: what one agent learned the hard way, the next one gets for free. A fresh build starts with the receiving workflow. The Builder writes and tests reusable helpers when they save repeated work.

Open the domain section of the skill menu with this paragraph, as written:

> **Why these skills exist.** Each skill below packages a job this Worker is likely to repeat, so you start at the work instead of rebuilding the steps. Read the skill, run its scripts if it has any, and check the result. If a skill or script breaks, report what happened so the Builder can fix it.

## Assignment

As Builder, add the receiving skills to the existing Operator. Keep the four ETHOS roles, monitor, objective/task record, native communication and Operator orientation intact. Use the existing skill menu and file/native discovery. A skill is useful instructions plus the resources it needs.

Use the receiving workflow in the build order. Choose the smallest set of skills that performs it.

## Build and exercise each supported type

For each selected skill, state its purpose, when to use it, input/output expectations, required available capabilities, actionable procedure and how to verify success. Describe relevant failure handling using the existing ETHOS/Operator behavior. Use normal workspace conventions and owner-selected destinations. Do not invent fixed numbers of output files, schemas, action counters, retry ceilings or publication steps.

Add a small script where a recurring mechanical step benefits from one. Keep it with its skill, or in the Operator's tools folder if several skills share it. Take case details as arguments where they vary. Exercise each script on an actual case and use the existing inspection rules from Prompt 1. Leave case judgment with the Worker.

Arrange the smallest set of fresh receiving cases that demonstrates the installed skills. The Worker finds and uses the skills, performs the desk work and verifies its result. The independent evaluator keeps expected results separately and checks actual outputs at their destinations.

The Builder corrects concrete skill defects and repeats the affected check. Preserve the first failure and prior outputs. Report an unavailable capability accurately and continue the unaffected authorized work. Existing role guidance, owner controls and native permissions continue to apply.

## Learning and handoff

Capture a useful source-labelled lesson if the task supports one, using the existing context notes. Creating an article store, promotion pipeline or memory-benefit benchmark is not required to finish this stage. Claims that a skill or note improves performance need a separate fair comparison; otherwise report that benefit as unmeasured.

Return the installed skill names/locations, required resources, working example and independent result, actual tool/model routes, assistance, elapsed time/usage (so a later comparison has a number to start from) and unresolved limitations. Leave the existing system ready for Prompt 4. This stage does not authorize redesign of ETHOS or Operator.
