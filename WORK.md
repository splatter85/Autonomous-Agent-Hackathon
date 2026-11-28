# Current work

Start the first contest build in a fresh, ordinary Hermes Builder session. Use the [v15 build order](setup/BUILD_ORDER_MINIMAL_V15.md) and give the Builder Prompt 1 v0.25 unchanged. Wait for each observed handoff before giving the same Builder the next prompt. The Builder creates and equips the persistent Worker, which handles the receiving jobs.

The previous public email recipe is pinned at `254ce3763a576bab03ec135d918f0e7016ad2e5f`. The contest build, runtime verification and judge packaging are pending.

## Receiving desk scope

The contest workflow needs two input routes: supplier email through local Mailpit and a synthetic desk-drop ticket. Both feed the same oldest-first Inbox. Intake makes a separate work order for each item. The Worker uses the purchase order and shipment IDs to recognize when approved orders refer to the same shipment.

Two overlapping cases are prepared and await execution: an exact duplicate and a cross-route revision. Check the report against the effective shipment data and confirm that overlapping inputs do not duplicate receiving work or sandbox replies.

## Verify and resume

Use `git status --short --branch`, `git rev-parse HEAD` and `git diff --check` to check the checkout. Verify stage outcomes against the actual destination and the checks in the matching prompt. Record the source revision, observed results, unresolved work and next action on the contest repository's native board. See [Architecture](docs/ARCHITECTURE.md) for the roles and input flow.

After a context reset, read the selected stage and next action on the [native board](docs/WORK_ITEMS.md). Run `python tools/eutonos_project.py workflow expert precheck agentware-contest-build --root .` to retrieve the board item and linked RAM. If the wrapper needs a dev-linked runtime, point `EUTONOS_PYTHON` at the installed EUTONOS Python for the current shell. Use NAV to find the current source and prompt. Verify the revision and pick up the first unfinished check.

```tokenslang-work
{"goal":"Build and verify the Agentware receiving desk using the approved Hermes recipe.","optional":[],"profile":"eutonos.tokenslang.work.v1","required":[{"path":"README.md"},{"path":"setup/BUILD_ORDER_MINIMAL_V15.md"}],"status":"selected","work_id":"agentware-contest-build"}
```


```tokenslang-ram-links
{"links":[{"memories":["RAM/record-700db23d9738649c8bdf42e88990589f0ffe88d0d7d2540c66567c28a07b5212.json"],"work_id":"agentware-contest-build"}],"profile":"eutonos.tokenslang.ram-links.v2"}
```

## Concurrent Agent Visualizer work

Continue the [Agent Visualizer campaign](docs/campaigns/AGENT-VISUALIZER/README.md), native ID `agent-visualizer`, from **C15 living workshop and automatic DJ planning**, using the C14 independent review and integration architecture. Read the [findings and repair sequence](visualizer/prototype/work-notes/independent-review-c14.md), [actual-source architecture](visualizer/prototype/work-notes/ethos-architecture-c14.md) and [delivery receipt](visualizer/prototype/work-notes/integration-closeout-c14.md). Published implementation at review pickup was C12 `761530f`; local C13 `50cc3a8` and its incomplete qualification were recovered and preserved, not silently integrated. C14 delivers review documentation and native records only.

Two native GPT-6.2 Astra Max reviewers and one native Astra High architect worked alongside the primary review. Seven P2 and two P3 defects have proposed corrections and reproductions; no material code correction is part of this assignment. AV11/AV15 retain the actual listening/fatigue gate, AV12–AV14 retain historical scoped completion, AV16 remains blocked on an authoritative producer, and AV17 remains planned. The Builder now has untracked inbox/objectives/monitor implementation and a recorded isolated spool smoke, but no qualified Worker activity publisher. Use the [Builder handoff](visualizer/prototype/work-notes/builder-handoff-av16-c14.md). This parallel review does not replace or dispatch the receiving-desk build above.

C15 adds planned AV18 (truthful intake, expression and sparse office life) and AV19 (automatic soundtrack and bounded workload pace). Read the [research plan](visualizer/prototype/work-notes/living-workshop-plan-c15.md), [detailed independent DJ prompt](visualizer/prototype/work-notes/automatic-dj-implementation-prompt-c15.md) and [C15 delivery](visualizer/prototype/work-notes/integration-closeout-c15.md). Rick selected volume-only runtime DJ controls, automatic operation and setup-time music choices; do not copy/reuse EUTONOS code/player/private media. Three native GPT-6.1 Terra researchers were used. This checkpoint adds no product implementation and leaves the C14/AV16/AV17 gates intact.

To resume the visualizer from this checkout, run `python -X utf8 tools/eutonos_project.py workflow expert precheck agent-visualizer` and open the stage and evidence named in the result.
