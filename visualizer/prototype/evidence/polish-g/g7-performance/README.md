# Final G desk-pop performance

Windows Splatter compared `fba1743572ec0474b24715e1e47d4daaf624acba` (G5) with `b12ea00f2a3fdb1818b907c01d720296ae5fb097` (G6), from 2026-11-29T23:28:15.607Z to 2026-11-29T23:30:14.899Z. The exclusive run used Chromium 147.0.7727.15, Intel(R) Core(TM) Ultra 9 285K, a 1536 × 1100 viewport, fixed seeds and fresh contexts. Chromium speaker output was muted.

## Matched runs

Each row ran G5, G6, G6, G5. The two ordinary routes ran for 3.6 seconds each. The desk-pop route ran for 14 seconds on both builds, through removal of the G6 sign. The same synthetic source and running native music graph drove the working pose in both builds. Duration metrics are weighted by observed native frame counts. Task time includes script time.

| Scene | Native intervals G5 / G6 | p95 interval G5 / G6 (ms) | Task G5 / G6 (ms/frame) | G6 − G5 task (ms/frame) | Script G5 / G6 (ms/frame) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Settled demo | 434 / 434 | 16.8 / 16.7 | 0.702 / 0.305 | -0.396 | 0.216 / 0.207 |
| Working with music playing | 434 / 434 | 16.7 / 16.7 | 1.037 / 0.767 | -0.271 | 0.350 / 0.342 |
| Complete desk-pop window | 1682 / 1682 | 16.8 / 16.8 | 0.955 / 0.719 | -0.236 | 0.294 / 0.285 |

The run recorded 2,550 G5 and 2,550 G6 intervals. The longest was 16.8 ms. Across the two versions, 0 G5 and 0 G6 intervals exceeded 25 ms. Both builds rendered the working head dip (maximum 0.650 in G5 and 0.650 in G6).

## Flash, trim and hanging sign

The same four DevTools samples on each build bracketed the short visual event and the settled sign. These overlapping segments are part of the complete desk-pop row above. They do not isolate an individual function.

| Fixed window after preview | Native intervals G5 / G6 | Task G5 / G6 (ms/frame) | Layout G5 / G6 (ms/frame) | Chrome layouts in each of two runs, G5 / G6 |
| --- | ---: | ---: | ---: | ---: |
| 1.65–2.10 s, flash and trim | 55 / 53 | 1.306 / 1.363 | 0.116 / 0.080 | 28, 29 / 27, 26 |
| 4.50–11.60 s, stable sign | 852 / 852 | 0.749 / 0.383 | 0.094 / 0.005 | 426, 426 / 69, 68 |

The short event window included the visible flash and ceiling contact on both builds. Total G5 layout work in the two windows was 3.094 and 3.307 ms. G6 measured 2.195 and 2.069 ms. G5 assigned the sidebar counter text on each native frame. G6 updates the accessible counter when the value changes. The held-sign window compares G5 after its four-second celebration finished with G6 retaining the stationary sign. Each route registered one occurrence, then returned to zero mounted celebration, casing, ceiling and sign nodes.

Both full desk-pop routes retained zero additional documents or event listeners after explicit garbage collection. Post-collection JavaScript heap growth over the complete event was 482,556 to 493,972 bytes in G5 and 549,008 to 549,024 bytes in G6. Both versions began and ended each desk-pop run at 1,795 live document elements. The fixed window covers one initialized event per fresh context. Longer-running memory behavior and other hardware require separate observation.

Matched routes requested 75 G5 files (9,814,092 bytes) and 77 G6 files (9,834,521 bytes), a change of 20,429 bytes. Every served payload matched its pinned Git blob. The synthetic source and music responses were injected in memory. No unexpected browser or resource failures occurred.

## Reproduce

On Splatter, set `PLAYWRIGHT_MODULE` to the installed driver and run from the repository root with a fresh output directory.

```powershell
node visualizer/prototype/qa/polish-g-desk-pop-performance.mjs b12ea00f2a3fdb1818b907c01d720296ae5fb097 NEW_OUTPUT_DIRECTORY
```

[Native samples and scene witnesses](receipt.json) · [Driver](../../../qa/polish-g-desk-pop-performance.mjs) · [Earlier G5 comparisons](../performance/README.md)

Receipt SHA-256 `9f3b1d09a0ffa5c373f41acee8732a998123708d5d1d74e8d03e3a0d20526a36`. Driver SHA-256 `1209170f908e9e2ae60a937ffb0b16f6d776a63060279fea03b7a3f420f6242c`.
