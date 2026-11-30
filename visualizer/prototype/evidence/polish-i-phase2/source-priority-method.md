# Source-priority regression: interpretation of retained runs

The private headed ordinary-browser fixture plays an original decoded 117 BPM audio file. It admits a real scheduler-selected Bell performance with amber lighting (seed 122); it does not call the Studio or force a production performance. Each run retains its native recording, screenshots, actual deck identity, source facts and served-file SHA-256 values. It uses fictitious observations and never connects a contest desk.

## Valid defect and repair evidence

`source-priority-before/receipt.json`, active-item row, proves that a current working A to current working B source change left the performance and all eight owned stage/effect groups active. The app SHA-256 was `994e9937c31ad8a1a89c5c0574e19f28dbe7a8804497fa43fbeb00927c5c3dc4`.

`source-priority-after-corrected-fixture/receipt.json` is the complete repaired run: working item replacement, one accepted queue-intake event, and one accepted selected outbound event each remove the entire performance stage immediately. All three checks retain the same actual music deck and the Received 2 / Completed 0 source totals. An intervening same-item source heartbeat retains the active performance. The repaired app SHA-256 is `d0990887ed8c115a49bd207f41dd47ae9da5aa9ec7f9507af96a05e0ade35689`.

The app captures the prior current activity before accepting the next view. A current activity identity/phase change, or an explicit receipt/intake/outbound occurrence from the canonical reducer, clears optional performance ownership. The reducer, source transport, DJ and work-state ownership are unchanged.

## Preserved harness correction

The first driver sent a snapshot plus an event in the queue-intake and outbound cases. The canonical `applyObservationBatch` deliberately suppresses transient presentation cues for multi-packet catch-up. Those two rows in `source-priority-before` therefore document catch-up behavior; they are not evidence that the feed delivered an accepted new-event cue. The first `source-priority-after` run correctly failed its queue-intake expectation for that fixture and remains incomplete. Its successful active-item row is valid.

The corrected driver sends exactly one contiguous event with `recheckpoint:false` in each cue case. It does not alter or bypass the source reducer. The complete corrected after run is the acceptance evidence for these two event paths. All earlier outputs remain intact so the fixture correction is auditable.

Independent review of the root-authored repair is recorded under `worker-review/`; screenshots alone are supporting diagnostics, not a claim of full-duration motion review.
