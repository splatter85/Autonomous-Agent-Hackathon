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

The [Agent Visualizer campaign](docs/campaigns/AGENT-VISUALIZER/README.md), native ID `agent-visualizer`, preserves the qualified A–C packages and adds Package D's Windows Splatter engineering qualification on the isolated polish branch. D2/P40 and combined D3 close at production `900276b04b60e148d2acfbd8a57165160c999730`. Use the [current closeout](visualizer/prototype/work-notes/polish-d-closeout.md) and [delivery/evidence](visualizer/prototype/evidence/polish-d3/README.md); do not repeat C16, A/B/C or D1. Main integration and C21 require their own authorization.

The maintained observer is disabled by default and qualified using an authored fixture. AV16 needs the Builder's authorized saved cut, maintained publisher and independent destination trace from an ordinary receiving job. The Builder records a deployed monitor and lifecycle checks. At the November 28 06:30 UTC readback, Prompt 1 was active with a Director recommendation awaiting the owner's decision. Prompts 2 through 4 remained planned. [Builder handoff](visualizer/prototype/work-notes/c16-builder-handoff.md)

AV11 and AV15 retain listening and fatigue checks. AV17 retains final owner acceptance. The visualizer work runs alongside the receiving-desk build above. Use `python -X utf8 tools/eutonos_project.py workflow expert precheck agent-visualizer` for the native checkpoint and linked RAM.
