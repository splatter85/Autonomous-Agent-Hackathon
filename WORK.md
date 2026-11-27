# Current work

The next step is to start the first contest build in a fresh, ordinary Hermes Builder session. Use the [v14 build order](setup/BUILD_ORDER_MINIMAL_V14.md) and give the Builder Prompt 1 unchanged. Wait for its handoff and record the observed checks before giving it Prompt 2. The remaining stages follow in order: 3, 3B, 4 and 5.

The last verified public recipe commit is `254ce3763a576bab03ec135d918f0e7016ad2e5f`. It contains the six prompts and rule books. The pinned recipe covers sandbox email. The contest build is pending, and runtime verification and judge packaging are still open.

## Receiving desk scope

The contest workflow needs two input routes: supplier email through local Mailpit and a synthetic desk-drop ticket. Both feed the same oldest-first Inbox. Intake makes a separate work order for each item. The Worker uses the purchase order and shipment IDs to recognize when approved orders refer to the same shipment.

Two overlapping cases are prepared and await execution: an exact duplicate and a cross-route revision. Check the report against the effective shipment data and confirm that overlapping inputs do not duplicate receiving work or sandbox replies. This expanded scope remains open work beyond the pinned email recipe.

## Verify and resume

Use `git status --short --branch`, `git rev-parse HEAD` and `git diff --check` to check the checkout. Verify stage outcomes against the actual destination and the checks in the matching prompt. Record the source revision, observed results, unresolved work and next action on the contest repository's native board. See [Architecture](docs/ARCHITECTURE.md) for the roles and input flow.

After a context reset, read the selected stage and next action on the [native board](docs/WORK_ITEMS.md). Run `python tools/eutonos_project.py workflow expert precheck agentware-contest-build --root .` to retrieve the board item and linked RAM. If the wrapper needs a dev-linked runtime, point `EUTONOS_PYTHON` at the installed EUTONOS Python for the current shell. Use NAV to find the current source and prompt. Verify the revision and pick up the first unfinished check.

```tokenslang-work
{"goal":"Build and verify the Agentware receiving desk using the approved Hermes recipe.","optional":[],"profile":"eutonos.tokenslang.work.v1","required":[{"path":"README.md"},{"path":"setup/BUILD_ORDER_MINIMAL_V14.md"}],"status":"selected","work_id":"agentware-contest-build"}
```


```tokenslang-ram-links
{"links":[{"memories":["RAM/record-700db23d9738649c8bdf42e88990589f0ffe88d0d7d2540c66567c28a07b5212.json"],"work_id":"agentware-contest-build"}],"profile":"eutonos.tokenslang.ram-links.v2"}
```

## Concurrent Agent Visualizer work

Rick assigned the [Agent Visualizer campaign](docs/campaigns/AGENT-VISUALIZER/README.md), native ID `agent-visualizer`, on November 27. Continue from [C9](visualizer/CHECKPOINTS.md) and its [integration receipt](visualizer/prototype/work-notes/integration-closeout-c9.md). The clean interface and original artwork are preserved; native verification, provenance audit, imported transfer-history repair and paper-curl refinement are complete for the standalone slice (AV5-AV9). The native board owns AV10 repository/NAV/RAM delivery status. Rick and the coordinator confirmed that the ETHOS runtime has not been built, so AV11 actual-agent qualification is blocked and AV12 repair/regression/owner acceptance remains planned. This parallel scope does not replace or dispatch the receiving-desk build above.

To resume the visualizer from this checkout, run `python -X utf8 tools/eutonos_project.py workflow expert precheck agent-visualizer` and open the stage and evidence named in the result.
