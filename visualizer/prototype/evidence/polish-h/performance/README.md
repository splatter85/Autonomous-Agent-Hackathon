# Package H native performance and resource cleanup

The matched run served the ordinary viewer on Windows Splatter in Chromium 156.0.8078.4 at 1536 × 1100. A is frozen Package G `fb7ffdce9b70f725c30095f1104c3e2c07daec63` and B is frozen Package H `c0a8b4c15de4ae045a6a22e9582397a16da33ec5`. The same browser ran each case A/B/B/A in fresh contexts. Timings used native animation-frame intervals and DevTools Performance task durations during muted preview. Weather actively rendered alongside the indicated ordinary viewer action.

| Scenario | A1 task ms/frame | B2 | B3 | A4 | B–A mean | Native intervals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Idle | 0.325 | 0.326 | 0.331 | 0.319 | +0.006 | 1,012 |
| Night with snow | 0.820 | 0.848 | 0.837 | 0.838 | +0.013 | 1,012 |
| Night with party popper | 1.474 | 1.526 | 1.523 | 1.483 | +0.046 | 1,060 |
| Night with courier and cloud cover | 1.563 | 1.701 | 1.689 | 1.598 | +0.115 | 2,164 |
| Ordinary authored work with night and rain | 1.908 | 2.105 | 2.062 | 2.018 | +0.121 | 1,180 |

The 20 native runs contain 6,428 frame intervals. Every row has a 16.8 ms 99th percentile and maximum, with zero intervals above 25 ms. Every native row retains one DevTools document and 156 listeners before and after sample collection. The baseline and candidate each record the same change in node counts after a courier (+1) and during the sampled work opening (+9).

## Resource cleanup after complete lifecycles

One separate controlled resource assertion in the [original timing receipt](receipt.json) flagged baseline document count 1→2 when compared directly with a cold page after an authored-work exercise. All 20 native timing rows had already completed. This receipt also records the cold assertion as the original overall outcome.

The [separate resource receipt](cleanup/receipt.json) records both exact revisions. After a full warm authored cycle and reset, both measure three DevTools documents. Two further complete/Stop/work-interruption suites per revision keep that count at three and retain exactly 156 listeners. The settled node counts stay at 3,049 for A and 3,051 for B across both repeats. Each of the 12 measured teardown paths removes every event-owned node. The new party effect temporarily uses two owned roots where the baseline uses one. The fixed first-use document allocation was bounded on both revisions. The resource run verifies all 77 exact served payloads per revision against the pinned Git objects.

The native and accelerated measurements answer different questions. Frame intervals and task milliseconds describe the bounded desktop browser samples above. Accelerated teardown records owner and resource counts after garbage collection.

## Focused Pixel revision performance

A second exclusive native run matches `c0a8b4c` against the Pixel eye revision `1ab0b9c` at the same viewport and Chrome version. The active scenario begins on the ordinary work viewer after the Worker is considering the current assignment, then admits a real demonstration receipt. Every run observes the Pixel intake attention blend, the new pending assignment, continued work and return to writing.

| Scenario | c0 A1 task ms/frame | 1ab B2 | 1ab B3 | c0 A4 | B–A mean | Native intervals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Idle | 0.357 | 0.332 | 0.346 | 0.353 | −0.016 | 1,012 |
| Pixel work and intake transition | 1.916 | 1.955 | 1.986 | 1.969 | +0.028 | 1,252 |

All eight runs complete **2,264 intervals** with a 16.8 ms maximum and no intervals above 25 ms. Independent verification matches all 77 exact served Git payloads for each revision. [Native source and timing readback](final-pixel/native-source-readback.json)

The [original raw run](final-pixel/receipt.json) retains a failed accelerated baseline cleanup assertion after eight complete native timing samples. [Bounded cleanup rerun](final-pixel-cleanup/receipt.json) shows each of two further ordinary work and receipt reset cycles retains 2 documents and 156 listeners on each revision, with stable warmed node counts of 3,047 and 3,067. These resets return to one front view with empty hands and no receiving owner. Head descendants remain stable at 51 and 62 per revision.

A targeted [Reset-at-mixed-frame reproduction](final-pixel-reset-edge/receipt.json) identifies a distinct stale pose state. If Reset is pressed at a known mixed frame, both package revisions retain the same copied weights through 3,408 ms despite cleared work and receiving owners. On the Pixel-eye revision the shared visor stays visible because those weights remain stored in the base pose. The [pre-Reset crop](final-pixel-reset-edge/current-mixed.jpg) and [post-Reset scene](final-pixel-reset-edge/current-reset-3408.jpg) capture this edge separately from the ordinary stable-input cleanup.


## Explicit pose handoff

A 16 ms controlled ordinary-viewer run captures the same Pixel intake frame in all three cases. The head paint mixes 42.92% front with 57.08% working view while the Worker holds the pen. The pre-fix revision keeps that raster after public Reset, after public Stop followed by Left, and after public Stop followed by Play. Its mixed weights were still present after 3,408 ms for Reset and Left. [Pre-fix receipt](pose-edge-before/receipt.json) [Head crops](pose-edge-before/head-review.jpg)

On the independently reviewed candidate, public Reset restores the single front view and clears work, counts, hands and receiving state. Left selects the single left view and preserves frozen operational facts and held art. Play begins the authored cycle with its own left pose and retains the stopped operational facts. In both revisions the exact rendered head PNG bytes match before and immediately after Stop. Each run verifies 77 exact served runtime payloads. [Candidate receipt](pose-edge-candidate/receipt.json) [Head crops](pose-edge-candidate/head-review.jpg)


## Final isolated release measurements

Chrome 156.0.8078.4 sampled the frozen `4695b2e` standalone at a viewport of 1536 by 1100. The active sample admitted a demonstration receipt into ordinary work and observed the true intake blend with one item pending. Stop preserved the 26.11% Front and 73.89% Working weights, the held pen, and the queued item. After 150 ms, Play began a new authored cycle. The sample continued for 1,700 ms, reaching a single Left view with no weights copied from Stop.

| Native scenario | Intervals | P99 / maximum (ms) | Above 25 ms | Task ms/frame | Script ms/frame | Layout ms/frame | Style ms/frame |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Idle | 253 | 16.8 / 16.8 | 0 | 0.358 | 0.232 | 0 | 0 |
| Queued intake, Stop and replay | 409 | 16.8 / 16.8 | 0 | 1.842 | 0.654 | 0.078 | 0.182 |

The final Reset cleared visor, work, receiving, foreground, held art and queued work. Both native samples returned to their pre-work 156 listeners. The active case had two documents and 3,067 nodes after Reset. In a separate controlled test, both `1ab0b9c` and the final `4695b2e` build retained two documents, 3,067 nodes and 156 listeners through two additional complete cycles after warmup. The native release verified 77 served files against its pinned manifest. The cleanup exercise verified 77 served files per revision directly against Git. [Final native receipt](../delivery-checks/pose-handoff-native-settled/receipt.json) [Controlled cleanup](pose-edge-cleanup/receipt.json)

The earlier [native diagnostic](../delivery-checks/pose-handoff-native/receipt.json) retains both completed timing rows and its failed listener assertion. It compared Reset's 156 listeners to the active work sample's 157. The settled rerun measures both in each browser context and checks the Reset count against the pre-Play rest count. The earlier ABBA measurements above remain pinned to their tested revisions.
