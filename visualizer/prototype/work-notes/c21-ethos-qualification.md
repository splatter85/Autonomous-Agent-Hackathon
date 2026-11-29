# C21 actual ETHOS source and destination qualification

On November 29, 2026 at 15:18 UTC, a read-only check of the enrolled contest desk on Windows Splatter verified six historical Stage 4 orders, four effective receiving reports and three deliveries at the independent contest Mailpit destination. AV16's maintained source-to-screen qualification remains open. The checked-in Visualizer configuration is disabled, and the Builder has supplied neither a saved Visualizer cut with a bound scope nor a maintained publication endpoint. [Sanitized readback](../evidence/c21/ethos/stage4-readback.json) · [Builder Stage 4 evaluation](../../../docs/evidence/STAGE4_LIVE_2026-11-29.md)

## What the observed work established

| Existing job | Current readback | Historical Builder grade |
| --- | --- | --- |
| S4-MAIL-801, order 000024 | Mail capture, closed Worker task and one effective report. One destination message matched the saved receipt. | Partial. Some supplier claims appeared as facts in report prose. |
| S4-DROP-802, order 000025 | Desk-drop capture, closed Worker task and one effective report. The ledger contains no reply receipt. | Pass. |
| S4-REV-803, orders 000026 and 000027 | The mail and subsequent desk drop reference one shipment. The revision supersedes 000026. The effective report recomputes from 000027. Only 000026 has a reply receipt, with one matching destination message. | Pass. |
| S4-DUP-804, orders 000028 and 000029 | Both originals identify mail capture. The duplicate links to 000028 and records that it required no new work. The original remains effective. Its one reply receipt matches one destination message. The Builder ledger mislabels 000029 as desk-drop. | Partial. The historical bad route persists in the desk ledger. The Builder added a guard for subsequent registrations. |

Each of the six original capture records joined to a complete Intake order, one receiving-ledger entry and one closed Worker task referencing that order. The six closed records include the duplicate and the revision. The four effective output reports each passed a cell-by-cell table recomputation using the copied owner PO, dock count and currently registered slip, including the named input digests. The original independent grades cover report prose and other behaviors beyond these table checks. The preserved route discrepancy originated at Builder registration and is visible directly in the producer records before any Visualizer import. [Builder findings](../../../docs/evidence/STAGE4_LIVE_2026-11-29.md)

For each of the three replies, the saved copy matched the capture's original sender, original Message-ID, In-Reply-To and References. At the independent destination a list-only GET found one message with the matching outgoing Message-ID, sole recipient and subject, zero conflicting rows with the same ID, and one recipient/subject candidate. The destination timestamps were 11:10:26.601Z, 11:16:27.724Z and 11:21:56.667Z on November 29. Thread header comparisons used the desk's saved copy. The earlier independent Builder evaluation also records a direct thread and body check. The new readback accessed summary metadata at Mailpit. [Current receipt](../evidence/c21/ethos/stage4-readback.json) · [Original evaluation](../../../docs/evidence/STAGE4_LIVE_2026-11-29.md)

## Sources and method

The running contest monitor and inbox watcher independently referenced the same enrolled desk. The check used only the selected Stage 4 source metadata, tasks, report inputs and outputs, sender records, saved reply copies and the configured contest loopback destination. The native ledger is version 2, and the objectives record declares `ethos.current-objectives.v1`. The source manifest across the 39 inspected desk files had identical SHA-256 before and after the run. Original capture, registration and delivery times remain in the readback. That matching manifest establishes stability of these reads over the check interval. It supplies no historical cross-system transaction ordering.

The Builder identifies its Stage 4 runtime candidate as `8df20157dc3eed5c8058a2b28e9c5e0b1dfba5bc`, with early receiving scripts matching `140b50199ca460f2d9f9769cfd3b3558d8958ddc`. Its stage evaluation is Git blob `0949468dadc3d17fb8c82dc7a8bc4d9389486f3c` on contest main `99500e870ddec3b691b37a02a65569b6dbe67090`. The report verifier's SHA-256 matched the installed contest-desk verifier. Stage 2 also records independently graded earlier receiving runs. [Stage 2 evidence](../../../docs/evidence/STAGE2_LIVE_2026-11-29.md)

From the repository root, rerun against the operator-selected existing Stage 4 desk on Splatter. The check prints only a sanitized receipt to standard output. The report CLI records successful checks in its ledger, so it runs against a disposable copy. Destination verification uses the listing operation from the configured contest Mailpit; the normal reply check can reconcile pending state into the live ledger. [Readback harness](../qa/c21-ethos-destination.py)

```powershell
& "$env:USERPROFILE\.eutonos\runtime\Scripts\python.exe" -I -B visualizer/prototype/qa/c21-ethos-destination.py --desk $contestDesk
```

## Remaining AV16 contract

| Boundary | Evidence at pickup |
| --- | --- |
| Publisher and transport | The maintained consumer accepts `agent-visualizer.observation-publication.v1` with configured provenance, producer identity, packet version, scope, generated/expiry times and a fixed same-origin loopback endpoint. The shipped config contains only `{"enabled":false}` (Git blob `491f90e7a93ecbe04768f2aaf9cd3658345efbef`). The profile was absent from the 91 tracked files under runtime, tools and setup at main `99500e8`, and from those trees at the Stage 4 candidate. |
| Producer snapshot | The live desk's only file whose name matched observation, publication or visualizer was the historical Prompt 1 JSONL drop probe. Its first record contains an event, epoch, records, monitor wake admissions, objective hash and known item numbers. The receiving ledger owns shipment dispositions. Its version field identifies the schema. The objectives revision is local to the task record. Neither source establishes a shared committed watermark across admissions, role activity, work results and destination delivery. |
| Qualification needed | The Builder/operator supplies a sanitized saved cut bound to source/run/worker/queue, its inclusive watermark and facet coverage, then a fixed maintained publication with original heartbeat/expiry and restart/replay guarantees. The maintainer can compare the saved cut to existing independently verified jobs, open the configured publication, verify real source labels, preserve unknown facets and exercise quiet recovery. Source-bound role overlap, freshness, disconnect and recovery remain unverified on an actual publisher. |
| Owner acceptance | AV17 retains Rick's visual, listening and fatigue acceptance. |

Receipt counts and order IDs here carry historical source provenance. The Visualizer received no synthetic publisher identity, current heartbeat or inferred event sequence. The default config, Builder settings and live services were left in their observed state. [Runtime interface](../RUNTIME_INTERFACE.md#c16-maintained-publication-reader) · [Builder handoff](builder-handoff-av16-c14.md)
