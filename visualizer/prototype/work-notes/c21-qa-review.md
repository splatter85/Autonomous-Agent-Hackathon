# Independent Cinema browser QA review

**The Cinema test now measures the stage after the browser delivers its resize.** The original combined run recorded a 193.48 px discrepancy at the Intake plaque immediately after entering manual Cinema. The production app already observes the stage wrapper and reprojects its physical controls when layout changes. The five-line QA change waits for a fresh resize notification from that wrapper before running the original geometry assertions. The diff preserves all six targets, tolerances and interaction checks.

A separate Cinema-only run on Windows Splatter passed in headless Chromium 147.0.7727.15 at 1440 ? 900. The physical Dispatch opener worked, inspection preserved Cinema, Escape returned focus to the opener, native select-arrow navigation advanced through Intake and Completed, and the ordinary exit restored the former view. The reviewer inspected the captured image. It shows the Dispatch reader below the workstation with zero dispatched records, the demonstration source label and the Exit cinema control. The [review receipt](../evidence/c21/source-qa/independent-cinema.json) identifies the fresh output directory, screenshot and hashes.

The independent run served 65 resources. The [four-cast native probe](../evidence/c21/visual/native-cinema-paints.json) served 67. All distinct resource bytes match both the D runtime `900276b04b60e148d2acfbd8a57165160c999730` and the C21 integration `61d72c5ce4c1074d30b6c722ff61e7a7cbb2ae16`. The QA harness SHA-256 is `40028d5271f71332f38ee8b27cdc6de314f1de1510cf1a99e9c345e6af0e13c2`. The production app SHA-256 is `d943451d4e757f9a74e598814eba9003c113dfa08cf0d4887d081253794929be`.

| Native sample after Cinema activation | Pixel | Sonny | Atlas | C-3PO |
| --- | ---: | ---: | ---: | ---: |
| First resize notification, ms | 6.7 | 14.6 | 14.0 | 15.6 |
| Controls missing their art anchors at that notification | 0/6 | 0/6 | 0/6 | 0/6 |

The reviewer inspected the separate native probe code and recalculated its per-cast results. All six controls still had their previous geometry at the event, microtask and first animation callback in each recorded transition. All six aligned by the first measured resize notification and stayed aligned on both subsequent animation callbacks. This explains the intermittent assertion on unchanged production bytes. These timings describe browser callbacks. The test did not measure when a hardware display presented the frame.
