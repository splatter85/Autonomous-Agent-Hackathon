# C21 Hermes adapter qualification

On November 29, 2026 at 16:18 UTC the Hermes entry's read-only desk adapter served the enrolled receiving desk to the canonical viewer on Windows Splatter. Chromium displayed **ETHOS observations · Current**, preserved the last known values through one interrupted poll, and recovered on the next successful poll. This qualifies attachment, display and reconnection for the observed desk. AV16 remains open for input coverage, a consistent source watermark and file-mode restart history. [Qualification receipt](../evidence/c21/ethos/adapter/adapter-qualification-curated.json) · [Browser capture](../evidence/c21/ethos/adapter/actual-current.png)

## What reached the screen

| Desk evidence | Browser observation |
| --- | --- |
| Numbered item folders, worker objectives, work orders and review notes | 29 received, 27 distinct closed order numbers displayed as Completed, 25 review entries and zero pending. The adapter summary reported zero unreadable orders and no failed source steps. |
| Receiving ledger and contest Mailpit list | Six ledger-recorded transfers appeared as dispatched and six as delivered. The independent destination comparison covers the three Stage 4 transfers for 000024, 000026 and 000028. |
| Stage 4 work and review rows | All six order numbers, 000024 through 000029, appeared on the Completed page. The review page showed four opaque rows for 000024 and one for 000025. |
| Activity, roles and assignment origin | The desk's run state was off and the status read Stopped. Director, Continuity and assignment origin remained unavailable. |

The six Stage 4 closed orders include the superseded 000026 and duplicate 000029, which required no new work. Four effective reports had independently verified table contents. Each of the three identified replies had one matching destination receipt. Those observations measure task closure, report effectiveness and outbound delivery separately. [Stage 4 destination receipt](../evidence/c21/ethos/stage4-readback.json) · [Original qualification](c21-ethos-qualification.md)

## What ran

The adapter came from upstream commit `2766a13ae79be767aee4ee53823f7bfcdc59641e` and ran at integration commit `2bb29a84cd5fe41493e1a9aa4c3de8d28e5860ca`. The canonical viewer release used source commit `b9de16bd7693204edc5e21b0987bf9bd790027d5`. The earlier 15:18 UTC pickup documented the tree then available, before the adapter reached main. [Adapter source identities](../evidence/c21/ethos/adapter/adapter-source.json) · [Desk view interface](../../../docs/DESK_VIEW.md)

Two successive invocations of `tools/desk_view.py --out` used the same external output path and run. The adapter emitted the same facts at sequence 1 with generation times 16:18:54.199Z and 16:18:55.651Z, each with a 60-second lifetime. The four files are byte copies of its original outputs. [First publication](../evidence/c21/ethos/adapter/current-1.json) · [First summary](../evidence/c21/ethos/adapter/summary-1.json) · [Second publication](../evidence/c21/ethos/adapter/current-2.json) · [Second summary](../evidence/c21/ethos/adapter/summary-2.json)

The official `--serve` path bound a fresh numeric loopback port, overlaid the enabled source configuration and served the pinned viewer. Chromium 147 used its actual clock, followed the normal page startup, and received an adapter-generated run identity. The browser test interrupted one observation GET at the client. Counts and cursor 1 remained visible as **Last known** before the next real publication returned the badge to **Current**. The browser captures preserve the original publication fields and timestamps using indented JSON. The disabled configuration and all 75 release-file hashes remained unchanged on disk. The same 39 Stage 4 source files matched the earlier readback's aggregate SHA-256 before and after this check. [Browser receipt](../evidence/c21/ethos/adapter/browser.json) · [First served snapshot](../evidence/c21/ethos/adapter/served-first.json) · [Recovery snapshot](../evidence/c21/ethos/adapter/served-recovery.json)

## Remaining AV16 evidence

- **Source watermark.** The adapter assigns a producer timestamp after reading multiple independently updated sources in sequence. The desk was stable across this check. Qualification during changes still needs an entry-owned cut that establishes which inputs each snapshot covers.
- **Partial coverage.** On a disposable test desk, the adapter published a Received list with two of the three input directories missing. It also published zero pending while its summary identified one unreadable order. These cases require an unavailable facet or an independently justified complete count.
- **File-mode restart.** A continuously running publisher rotated its run when a departed queue submission returned or a cumulative ID disappeared after an omitted facet. Resuming the last output file lost the earlier history and accepted both regressions in the original run at sequence 3. The entry must preserve that history or establish a new run on restart.
- **Entry binding.** The adapter uses fixed source, worker and queue labels. Subsequent deployments must bind those labels and the run to the intended enrolled desk.

The two upstream reader-acceptance tests passed against their scratch desks. The coverage and restart observations above also used isolated inputs. Rick's visual, listening and fatigue acceptance remains an AV17 decision. [Coverage and resume checks](../evidence/c21/ethos/adapter/coverage-and-resume.json)
