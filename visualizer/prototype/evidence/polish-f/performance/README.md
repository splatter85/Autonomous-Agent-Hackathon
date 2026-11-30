# Package F native Windows performance

On November 29, 2026, from 21:24:06 to 21:26:03 UTC, Windows Splatter ran the frozen F1/F2 baseline `ed7107de5d7f3f5db958f51934bb4f55f0b716b4` and the F3–F6 candidate `f388f7965dcf217788f050db7e75ed5bad653961`. Both used Chromium 147.0.7727.15, an Intel Core Ultra 9 285K, a 1536 × 1100 viewport, the same seeded appearance, and fresh contexts. Other qualification browsers and encoders were closed during the measurement.

Each scenario ran baseline, candidate, candidate, baseline. Each context supplied 3.6 seconds of native animation-frame timestamps and Chrome DevTools Protocol performance counters. Scenario witnesses verified one passer, two colleagues at coffee and four at the birthday gathering in both versions. The music scenario played the same untagged, synthetic PCM on a genuinely running DJ graph in a synthetic current-working source context. The baseline's maximum head dip was 0 and the candidate's was 0.650. Browser speaker output was muted throughout.

| Scenario | p95 interval, baseline / candidate (ms) | Task time, baseline / candidate (ms/frame) | Task delta (ms/frame) | Script time, baseline / candidate (ms/frame) |
| --- | ---: | ---: | ---: | ---: |
| Settled demonstration | 16.8 / 16.7 | 0.867 / 0.845 | −0.022 | 0.230 / 0.247 |
| Passing colleague | 16.8 / 16.7 | 1.470 / 1.523 | +0.053 | 0.350 / 0.397 |
| Copier coffee | 16.8 / 16.8 | 1.344 / 1.447 | +0.104 | 0.309 / 0.321 |
| Birthday gathering | 16.7 / 16.8 | 1.341 / 1.439 | +0.098 | 0.317 / 0.326 |
| Working with music playing | 16.7 / 16.8 | 1.067 / 1.252 | +0.185 | 0.278 / 0.415 |

There were 434 native intervals per version in every row, or 4,340 total. The largest measured interval was 16.8 ms. None exceeded 25 ms. Task time includes script time. Native samples cover the initial portion of each office animation; the separate lifecycle exercise ran each complete passage.

## Residency and resources

Four fresh controlled-clock contexts ran the complete passer, coffee and birthday sequences in order, for twelve complete sequences. Both builds returned to **1,751 live document elements and zero mounted extras** after each sequence. All four contexts had zero post-collection event-listener and document growth. Candidate live elements during the observed birthday sample reached 2,300, compared with 1,845 in the baseline.

Across these bounded lifecycles, post-collection JavaScript heap growth ranged from 465,940 to 466,728 bytes in the baseline and from 554,652 to 554,712 bytes in the candidate. The sample includes initialization and bounded scene history. Its duration limits conclusions about long-running memory behavior.

The scenarios requested 65 baseline payload files (9,727,852 bytes) and 67 candidate files (9,746,860 bytes), an increase of two files and 19,008 bytes. Every served payload hash matched its corresponding Git revision. The source and music files injected by the test remained in memory and are excluded from payload totals. No page or unexpected resource errors occurred. These timings apply to the measured hardware and browser configuration; the release manifest reports the full standalone size separately. [Earlier Package E measurements](../../polish-e/qualification/performance/README.md)

## Reproduce

From the repository root on Splatter, set `PLAYWRIGHT_MODULE` to the established installed Playwright driver and run the script below with a fresh output directory. The script verifies the supplied candidate revision against the bytes it serves.

```powershell
node visualizer/prototype/qa/polish-f-performance.mjs f388f7965dcf217788f050db7e75ed5bad653961 NEW_OUTPUT_DIRECTORY
```

[Raw native intervals, witnesses, CPU/heap counters and source hashes](receipt.json) · [Measurement driver](../../../qa/polish-f-performance.mjs)

Receipt SHA-256 `c75d8e40892dc2e1a6031c254c2c3caa9dc0e15339036112588ef615a7341187`. Driver SHA-256 `6b6624b8950ef4c64d698979f69bccf5e0e6907e8db1fece4f4bfdd9e5e549b8`.
