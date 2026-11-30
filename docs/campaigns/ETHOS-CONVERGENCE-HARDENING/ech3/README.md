# ECH-3 evidence

Outputs from the receiving repairs on `ech3/receiving-repairs` (see
[ECH3_REPAIRS.md](../ECH3_REPAIRS.md)). Home paths are replaced with `<user>`.

| File | Defect | What it shows |
| --- | --- | --- |
| `h01_failing_first.txt` | H-01 units | New unit tests failing on 292ac18 before the fix |
| `h03_failing_first.txt` | H-03 ledger lock, send reservation | Concurrent-send and lost-registration tests failing on 292ac18 |
| `h05_failing_first.txt` | H-05 reply body check | Body-hash and unreadable-body tests failing on 292ac18 |
| `attempt_token_failing_first.txt` | Per-attempt token | Late outcome and stale check evidence tests failing on f8202ec |
| `late_outcome_failing_first.txt` | Late SMTP outcomes | Late success, late refusal and stale evidence failing on f8202ec code |
| `review_nits_failing_first.txt` | Review fixes | A late refusal undoing a proven send; dry run re-check, failing before 046c4e3 |
| `ech2_repros_after_fix.txt` | H-01, H-03, H-05 | The ECH-2 scripted reproductions re-run on the fixed source |
| `h03b_after_fix_30.txt` | H-03b | 30 concurrent-send trials: 0 with a second submission (7 of 30 before) |
| `operator_suite_final.txt` | All | Operator suite, 136 OK |
| `ethos_suite_final.txt` | All | ethos suite, 320 OK |
