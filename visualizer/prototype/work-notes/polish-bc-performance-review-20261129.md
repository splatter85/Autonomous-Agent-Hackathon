# Independent Polish-B/C audio and performance review

Production pin `e1e17ee0df071a55c2392aa8092db85de3897df5`. Frozen qualification checkout `70d9266d1b762c7bb0d256bf4d1c4b018526b4a2`. The results below use the final Mac qualification under `/Users/rickkaplan/agent-visualizer-visual-audits/20261129-polish-bc-final/`.

## Encoded Package C audio

I independently decoded all eight final mixer WebMs through Chromium's OfflineAudioContext. All eight files match byte count and SHA-256 in `native/c-native/native-stories.json`, SHA-256 `65247e8ee6078ea76e4f9222094fc090141b33a748e7f8d1f24f54f7a7900dd1`. WebM track entries contain `A_OPUS` and `OpusHead`. All eight files decoded to stereo, 48 kHz PCM.

| Cast | Duck, duration / peak | Cart, duration / peak |
| --- | --- | --- |
| Pixel | 11.34 s / 0.04843 | 17.22 s / 0.04973 |
| Sonny / Nexus | 11.28 s / 0.04316 | 17.28 s / 0.04884 |
| Atlas | 11.34 s / 0.04658 | 17.22 s / 0.04944 |
| C-3PO / Aureus | 11.34 s / 0.05108 | 17.28 s / 0.04899 |

Peak means normalized PCM sample amplitude. Files contain 520,193–1,287,762 samples above 0.001 across both channels. The native scheduling receipt separately records 17 played cues, 0.1–23.4 ms dispatch lag, and a same-frame match to each expected rendered phase. The decode checks the whole mixer, which includes its ambient bed. Speaker output was muted during capture. Details and exact file hashes are in `native/c-native/encoded-audio-verification.json`, SHA-256 `d2e83606cdc71224be94b24ee99ec6e60216e00db52c3b25df4e394e7ef4e47b`. These are the frozen-run values.

## Isolated performance setup

The first frozen attempt at `performance/performance/performance.json` stopped before its first sample during baseline Atlas setup and recorded zero browser page errors. The preserved receipt SHA-256 is `67c690ee594aead1fd95aeddef1e387a282711b531ae49acb28c1b0268fdc81b`. Playwright's default wait polling had followed requestAnimationFrame, which this controlled test replaces with the manual clock. The cast load is asynchronous. The QA-only repair polls its cast-readiness predicate at 45 ms while retaining the existing 15 s timeout and clock sequence. Repaired harness SHA-256 `e6f52827faaf2ac38d2fba34fae49a1836c57d3434c089d723129f942d11b9bb`. The rerun uses a fresh evidence directory.

## Bounded performance comparison

The second run completed all 32 samples and recorded zero browser page errors. Receipt `performance-v2/performance/performance.json`, SHA-256 `b7cdcb01575f87d5434b14e82c5053a735b936c8493ab4a13bcfbfe956a69cfb`. The harness ran at QA-only successor `cd096526c2342b7c8f4eb9cdb48a16861433705c` in Chromium `151.0.7922.34`. I matched all 61 baseline and 62 current served files to the exact Git blobs in B `84c62e1db61b2fe5ac478c86b396002331c5f73c` and production `e1e17ee0df071a55c2392aa8092db85de3897df5`. Each scenario followed B, current, current, B sequentially. The run contains 12 controlled samples, 16 native samples and four controlled sustained repetitions.

| Native clock | Intervals | Total time | Aggregate intervals/s | Per-run p50 | Per-run p95 range | Over 25 ms | Longest |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Package B | 4,154 | 69.2521 s | 59.98 | 16.7 ms | 18.0–18.6 ms | 1 | 33.3 ms |
| Current | 4,153 | 69.2341 s | 59.98 | 16.7 ms | 18.0–18.6 ms | 1 | 33.3 ms |

The single long interval for each version occurred with the cart and rain. The duck p95 range is 18.2–18.5 ms for both versions. The no-rain cart ranges are 18.2 ms for B and 18.2–18.3 ms for current. With rain and application audio enabled, B ranges from 18.0 to 18.1 ms and current from 18.0 to 18.3 ms. Native frames are requestAnimationFrame intervals. The controlled runs step the animation by 32 ms.

| Clock and scenario | B task | Current task | Task change | B script | Current script | Script change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Native Atlas idle | 0.945 | 0.791 | −0.154 | 0.222 | 0.183 | −0.039 |
| Native duck | 1.617 | 1.756 | +0.138 | 0.516 | 0.570 | +0.054 |
| Native cart | 1.272 | 1.332 | +0.060 | 0.260 | 0.323 | +0.063 |
| Native rain and cart | 0.924 | 0.979 | +0.054 | 0.263 | 0.280 | +0.017 |
| Controlled Atlas idle | 0.0140 | 0.0168 | +0.0028 | <0.001 | <0.001 | <0.001 absolute |
| Controlled duck | 0.1060 | 0.0983 | −0.0078 | <0.001 | <0.001 | <0.001 absolute |
| Controlled cart | 0.0281 | 0.0421 | +0.0140 | <0.001 | <0.001 | <0.001 absolute |
| Controlled sustained | 0.0456 | 0.0481 | +0.0025 | <0.001 | <0.001 | <0.001 absolute |

Values are mean CDP main-thread milliseconds per achieved frame for two repeats per version, with changes calculated before rounding. B uses the existing keepsake and delivery-cart previews. Current uses the two full-story previews. The native story windows sampled 7.8 s of duck and 10.4 s of cart, including the shared entry and current cart's initial reverse. The complete native recordings establish later beats, and sustained controlled runs establish repeated cleanup. In the rain comparison, rendered precipitation and a played cart cue are both confirmed, music is off and the host is muted.

Current adds measured task and script cost in the native story windows. The largest mean task increase is 0.138 ms per frame in the duck. The highest relative script increase is the cart's 0.063 ms from a 0.260 ms baseline, with overlapping single-run values. The frame rate, percentile band and frequency of long intervals are closely matched. This bounded comparison shows added story cost without a material native frame-pacing regression.

The duck's short native heap snapshots rose by 890,528–900,556 bytes in current and fell by 55,552–128,624 bytes in B. GC timing affects those snapshots. Each sustained repeat clears 12 stories in 179.52 simulated seconds. The post-GC increases were 560,148–560,292 bytes for B and 593,220–593,604 for current, a 33,192-byte difference in means. All sustained samples ended with one document and 108 listeners, matching their own starting counts. B DOM nodes went from 2,403 to 2,397 in both repeats. Current went from 2,419 or 2,425 to 2,419. The repeated-run evidence is bounded to these lifecycles, on one host and browser, with two repeats per pair. CDP task and script time measure the page main thread. Hardware utilization, GPU and audio-thread cost, a long-duration heap soak, and human audition are outside these measurements.

## Final delivery documentation audit

The current B/C entries in the campaign, backlog, checkpoints and consolidated closeout match the tested source pins, cast-specific arm decisions, four public outcomes, qualification counts and measured performance. Both date labels refer to the same delivery sequence: November 28 in America/Chicago and November 29 UTC for evidence filenames. The consolidated closeout defines the dedicated Complete and send outcome and keeps a send-only control outside scope. Package D, replay, sandbox Start/Stop, live ETHOS qualification, C21 and main integration remain separate.

- The prototype README's Open and Verify sections still describe the Windows/C19 work as current. Mark the review-host sentence and the 131-test/C20 language as historical. The current B/C checkpoint is the isolated Mac qualification with 193 package tests.
- The historical B qualification paragraph in the campaign README calls eight B cues eight native cases. The evidence is three B native sequences with eight cues and four separate native ceiling cases.
- The new audit summaries describe complete per-frame metadata. The audit retains metadata for every captured original and aggregate 32 ms census counts and replay checks. The intermediate rows held in the census are sampled for screenshot selection and only the selected rows become capture receipt entries. Describe the complete index as an index of retained originals to make the coverage exact.
- Use “sandbox Start/Stop” in the campaign scope summary and “torso lean” for the Pixel paper route. The opposite-arm study's 91 px figure is the tested capsule center-to-seat gap at the established movement limit. The study separately calculates even more generous geometric bounds.

The root coordinator received the wording findings for shared documents. The inspected delivery text carries no runtime or qualification blocker.
