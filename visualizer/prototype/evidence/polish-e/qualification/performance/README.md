# Same-PC frame pacing and resources

The final Package E studio ran on Windows Splatter (Windows 10.0.26300, Intel Core Ultra 9 285K, Chromium 147.0.7727.15). A was the immutable pickup `209e63fbbed8e6f86a84b002697a8c5020e38887`. B was the repaired runtime `a85f798ef000934022b64dcfaba782e4e99552e2`. Every loaded resource matched its version's Git blob by SHA-256. The browser recorded zero page or resource errors.

Between 18:19:37 and 18:22:27 UTC on November 29, the browser ran A, B, B, A separately for each scenario, with fresh contexts, one unrecorded 6.6-second native animation window per context, identical 1536 × 1100 viewports and seeded Pixel/bright appearances. Sound, music, closeups and idle animation were off. The duck alone had office life enabled. Peer browser, encoding and performance work paused for this run.

## Native animation

Each row contains 794 intervals per version, or 1,588 total. Across 7,940 native intervals the maximum was 16.8 ms and none exceeded 25 ms. All groups averaged approximately 60 FPS. Previous Package D Windows qualification retained p95 of 16.7–16.8 ms and max 16.8 ms across 10,104 intervals; those samples stay in their original evidence set. [Historical D measurements](../../../polish-d3/performance/summary.json)

| Scenario | p95 ms A / B | Task ms per interval A / B | B minus A | Script ms per interval A / B |
| --- | --- | --- | ---: | --- |
| Settled demo | 16.7 / 16.8 | 0.583 / 0.606 | +0.023 | 0.158 / 0.156 |
| Settled imported ledger | 16.8 / 16.8 | 0.596 / 0.637 | +0.041 | 0.158 / 0.159 |
| Shared duck vignette | 16.7 / 16.7 | 1.187 / 1.277 | +0.090 | 0.387 / 0.390 |
| Default email demo | 16.7 / 16.7 | 1.375 / 1.365 | −0.009 | 0.440 / 0.446 |
| A idle / B active Tank two-finger preview | 16.7 / 16.8 | 0.581 / 1.137 | +0.556 | 0.158 / 0.284 |

Task time includes script time. Default email uses the same Play cycle input on both builds and reaches one recorded receipt in each. The new machine path spends more of that window transferring paper, while the earlier version advances through worker pickup sooner. The Tank row measures added activity against a feature-absent baseline. The courier remained onstage at the end of the 6.6-second sample, with 157 additional live elements in each B context.

## Resource and lifecycle measurements

- The measured sessions loaded 62 unique baseline files totaling 9,636,983 bytes, and 66 candidate files totaling 9,718,672 bytes. The difference was **4 files and 81,689 served bytes**. These counts describe this set of browser requests. The full pinned release has its own manifest.
- Settled demo had 1,497 live elements in A and 1,751 in B. The mean pre-window, post-collection JS heap was 2,432,938 bytes in A and 2,577,986 in B, an increase of 145,048 bytes.
- The separate controlled A/B/B/A block advanced 3,180 ticks per run, 12,720 ticks overall. Each B run mounted and retired all 12 courier routines. A advanced idle for the same amount of simulated time. After every delivery B had zero remaining courier body, overlay or paper elements. Both versions ended with their initial live DOM counts and each run had zero post-collection listener growth.
- Post-collection JS heap growth across the bounded lifecycle was 239,436 bytes in each A run and 736,052 / 736,480 bytes in B. This includes code warmup and bounded application history. The measurements do not isolate the cause of each retained byte or establish long-run memory behavior. Controlled ticks measure advancement cost separately from the native presentation intervals.

Only this machine, browser, viewport, short observation window and muted configuration were measured. No CPU utilization percentage or general device threshold was inferred.

## Reproduction and records

From `visualizer/prototype` in the frozen worktree, set `PLAYWRIGHT_MODULE` to the installed Playwright driver used by the existing Windows QA harness. Run `node evidence/polish-e/qualification/performance/measure.mjs a85f798ef000934022b64dcfaba782e4e99552e2` in an exclusive browser window, followed by `node evidence/polish-e/qualification/performance/summarize.mjs`. The driver rejects mismatched candidate bytes.

- [Raw intervals, CDP measurements, activity witnesses and SHA-256 manifest](performance.json)
- [Computed per-scenario summary](summary.json)
- [Measurement driver](measure.mjs) and [aggregation](summarize.mjs)
- [Interrupted pre-repair attempt](superseded.json), archived separately from the qualified run
