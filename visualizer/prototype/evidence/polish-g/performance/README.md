# Package G native Windows performance

Windows Splatter measured the frozen F runtime `f388f7965dcf217788f050db7e75ed5bad653961` and G runtime `fba1743572ec0474b24715e1e47d4daaf624acba` between 2026-11-29T23:01:15.317Z and 2026-11-29T23:03:40.634Z. The browser was Chromium 147.0.7727.15 on Intel(R) Core(TM) Ultra 9 285K, with a 1536 × 1100 viewport. Each measurement used a fresh context and a fixed random seed. Studio qualification and art captures completed before this run. Chromium speaker output was muted.

## Matched scenes

For each scene, the machine ran F, G, G, F. Each run measured approximately 3.6 seconds of native animation-frame intervals. The table pools the intervals within each version and weights DevTools task and script duration by the number of observed intervals. Task duration includes script time.

| Scene | Native intervals F / G | p95 interval F / G (ms) | Task F / G (ms/frame) | G − F task (ms/frame) | Script F / G (ms/frame) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Settled demonstration | 434 / 434 | 16.7 / 16.7 | 0.665 / 0.685 | 0.020 | 0.180 / 0.210 |
| Passing colleague | 433 / 434 | 16.7 / 16.7 | 1.136 / 1.177 | 0.041 | 0.273 / 0.311 |
| Copier coffee | 434 / 434 | 16.8 / 16.8 | 1.347 / 1.371 | 0.024 | 0.305 / 0.342 |
| Birthday gathering | 434 / 434 | 16.7 / 16.7 | 1.564 / 1.559 | -0.005 | 0.357 / 0.393 |
| Working with music playing | 434 / 434 | 16.7 / 16.8 | 1.054 / 1.195 | 0.141 | 0.344 / 0.405 |

Across the five matched scenes, 2169 F intervals and 2170 G intervals were recorded. The largest interval was 16.8 ms. Intervals above 25 ms numbered 0 in F and 0 in G. Every sampled office scene had its expected actors. Both music fixtures played the same synthetic PCM from a genuinely running native DJ graph and held the current working pose. The largest head dip was 0.650 / 0.650 (F / G).

## New scene costs

Each G-only row covers one full silent Studio rehearsal at 1× on the native frame clock. The story reached Bell’s reprimand and the wardrobe moved through hand, head and removal. The last column counts remaining scene-specific art nodes after completion.

| G-only rehearsal | Intervals | Duration (s) | p95 interval (ms) | Max interval (ms) | Task (ms/frame) | Script (ms/frame) | Remaining art |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Aureus and Bell | 1187 | 19.78 | 16.8 | 16.8 | 1.285 | 0.512 | 0 |
| Pixel hat handling and wear | 613 | 10.22 | 16.8 | 16.8 | 0.999 | 0.390 | 0 |

## Lifecycle and payload

Four additional controlled-clock contexts ran the complete passer, coffee and birthday sequences. All twelve performances returned to zero mounted extras. The final live-element counts were 1751 in F and 1795 in G. Post-collection listener deltas were 0 in F and 0 in G. Document deltas were 0 in F and 0 in G. Post-collection JavaScript heap growth over the three-scene sequence ranged from 553,816 to 555,228 bytes in F and 645,896 to 646,340 bytes in G. These windows include setup and bounded scene history. Long-running memory behavior and other hardware require separate measurements.

The matched routes requested 67 files and 9,746,860 bytes in F, and 75 files and 9,814,092 bytes in G. Including G-only Studio rehearsals, G requested 83 files and 10,513,401 bytes. Each served file matched its pinned Git blob. Synthetic music and source responses were served in memory. Browser and resource errors numbered 0.

## Reproduce

From the repository root on Splatter, set `PLAYWRIGHT_MODULE` to the installed Playwright driver and use a fresh output directory.

```powershell
node visualizer/prototype/qa/polish-g-performance.mjs fba1743572ec0474b24715e1e47d4daaf624acba NEW_OUTPUT_DIRECTORY
```

[Raw intervals, scene witnesses, CPU and heap counters, and source hashes](receipt.json) · [Measurement driver](../../../qa/polish-g-performance.mjs) · [Earlier F comparisons](../../polish-f/performance/README.md)

Receipt SHA-256 `41472720d0965fae79851a111125f802d2c4fc6b7d784108e73668c92e93945f`. Driver SHA-256 `6fc3148230ff179c25de0e02be7813f28687c41c20e30b78dd4c62b3ade2c958`.
