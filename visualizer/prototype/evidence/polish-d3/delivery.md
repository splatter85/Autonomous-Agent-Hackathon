# Package D — published engineering delivery

Package D is engineering-qualified on Windows Splatter. [Closeout](../../work-notes/polish-d-closeout.md), [qualification/evidence](README.md), [publication](publication.json), [native filing](native-filing.json) and [final readback](delivery-verification.json).

| Checkpoint | Exact value |
| --- | --- |
| Branch | `work/agent-visualizer-polish-small-20261128` |
| Frozen tested production | `900276b04b60e148d2acfbd8a57165160c999730` |
| Published qualified payload, verified by remote readback | `f13641fc72c032ce7b12eba3bca5175ee5d7c563` |
| Native checkpoint | `closeout-cli-6c82fb72553a200e53dcae88` |
| RAM memory / revision | `closeout-52607aeceee8cee568be` / 1 |
| RAM actual-byte SHA-256 | `0041a39f0fe3673448828f9e879fca4829740fac068b6153395097460e3761c1` |

The verified records checkpoint `60567bd05ac78b3dfac2e4167a1648d8ebd318f3` adds these delivery receipts and the native board/RAM record; its records-only descendant reconciles the concurrent main update. It changes no tested production bytes. The final published branch ref is independently checked after that commit; the completion report identifies it exactly.

Native parent `agent-visualizer` remains active with unknown overall progress. All 28 other native items match the pickup. The RAM file is 7,721 bytes and was read independently through the native show command, hashed from disk, and verified by a non-author reviewer. Ten paths were requested; nine immutable source entries were stored, with the mutable board filed separately.

The original native operation filed its board checkpoint but the full 68-path RAM plan reached the native Git read budget. Its supported recovery and a read-only diagnostic retained that failure. A supported amendment with the same CLI-issued session and bounded source/index references completed and superseded the initial operation. No workflow guard or production file changed. The full qualified evidence and original attempts remain preserved.

All 151 prior untracked files match their original hashes, and the concurrent Builder HEAD remains unchanged at readback. Main matched the pickup at the prepublication check, then independently advanced to `a28d5b5c0bc4cb03d7c67466aa3ca62173675122` for the Trap Pack results merge. Package D production is not an ancestor of that main ref. This delivery made no main or Builder writes; both timestamped observations are retained in the readback receipt. The isolated Splatter preview at `http://127.0.0.1:8813/prototype/` returned HTTP 200 with exact qualified app/module hashes.

Actual ETHOS producer/destination qualification, owner visual/listening/fatigue acceptance, and any C21/main integration remain separate. This delivery does not authorize or start those successors.
