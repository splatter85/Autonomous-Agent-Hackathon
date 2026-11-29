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

The [Agent Visualizer campaign](docs/campaigns/AGENT-VISUALIZER/README.md), native ID `agent-visualizer`, has completed Package D engineering qualification and the authorized C21 integration follow-up. Read the [C21 closeout](visualizer/prototype/work-notes/c21-closeout.md) and [evidence/publication index](visualizer/prototype/evidence/c21/README.md). A–D qualification and the authoritative C20 archive are preserved. Viewer development remains canonical in `visualizer/`; each entry receives a [pinned copy](visualizer/RUNTIME_DISTRIBUTION.md) and owns its read-only adapter.

The actual Hermes Stage4 readback verifies six historical order/task joins, four effective report tables and three independent deliveries, with Builder's recorded partial findings retained. The later Hermes adapter now passes bounded actual source-to-screen and poll-recovery checks. AV16 still needs qualification of source coverage, consistent cuts, freshness meaning and restart history. The canonical static reader remains disabled; the adapter supplies an explicit loopback configuration when served. The Codex backup was inspected read-only; C21 does not deploy a copy or change either desk.

AV11 and AV15 retain listening and fatigue checks. AV17 retains final owner acceptance. The visualizer work runs alongside the receiving-desk build above. Use `python -X utf8 tools/eutonos_project.py workflow expert precheck agent-visualizer` for the native checkpoint and linked RAM.

### Package F continuation (November 29, 2026)

The separate [Package F campaign](docs/campaigns/AGENT-VISUALIZER-POLISH-F/README.md), native ID
agent-visualizer-polish-f, has completed all six engineering stages on its isolated campaign branch.
Runtime f388f7965dcf217788f050db7e75ed5bad653961 passed matched Windows performance and standalone export/refresh qualification.
The studio now includes close-up/solo views and continuous timed captures; Lark, Spool and Pip replace
the generic supporting cast. Actual music bass accents drive small Worker head/optic movements during
eligible idle and head-down work. [Initial handoff](visualizer/prototype/work-notes/polish-f-handoff.md)
retains the original F1/F2 checkpoint; [final delivery](visualizer/prototype/evidence/polish-f/delivery-final.md)
records the completed native campaign, immutable preview on Splatter port 58022, NAV/RAM and isolated publication.
Package E E1-E6 is already qualified/integrated; A-D/C21 and AV16/owner acceptance stay separate.
This does not replace the contest Builder selection above.

### Package G follow-up (November 29, 2026)

The owner added [Package G](docs/campaigns/AGENT-VISUALIZER-POLISH-G/README.md) after completed F: fix confirmed defects first, strengthen animation/music ownership, create cowboy hats for the cast and a finite cigarette/lighter/Bell office gag.
The copier remains permanently in the room; local music setup matches Idle, Work ramping up, Working hard and Country folders.
Native campaign agent-visualizer-polish-g completed all G1-G7 engineering stages on the same isolated F worktree and branch at frozen runtime b12ea00f2a3fdb1818b907c01d720296ae5fb097. The later desk-pop addition supplies a digital ten-second board on two chains, witnessed counting, flash, recoil, a side casing, three variants and muzzle-aligned debris. Read the [G specification](visualizer/prototype/work-notes/polish-g-specification.md), [final closeout](visualizer/prototype/work-notes/polish-g-closeout.md) and [exact delivery receipt](visualizer/prototype/evidence/polish-g/delivery-final.md). The standalone preview uses Splatter port 58023; earlier previews remain unchanged.
This follow-up does not replace the contest Builder selection or close AV16 and owner acceptance.
