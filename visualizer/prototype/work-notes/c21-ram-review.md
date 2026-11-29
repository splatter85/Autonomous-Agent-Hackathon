# Independent review of the C21 RAM read repair

**Decision.** The EUTONOS Git tree-listing cache preserves the source bytes and provenance returned for all 68 paths from the original Package D closeout. The independent read completed on Windows Splatter within the 30-second budget. The [independent result](../evidence/c21/ram-review/gitview-independent-result.json) records the exact input, implementation and harness hashes.

## Reproduction and source review

The historic failure used Visualizer source `f13641fc72c032ce7b12eba3bca5175ee5d7c563`. The repair author's zero-write `Store.plan` baseline reached the Git timeout at 30.096 seconds. Of its 371 attempted Git operations, 265 listed directories and only 12 distinct tree objects were visited before timeout. The same plan completed on the candidate in 13.806 seconds with 156 operations, including exactly 14 directory listings for 14 distinct tree objects. Both measurements left the historical fixture clean.

The reviewer inspected the diff against EUTONOS `f2b123cf60c2182e62647ee3d0ee2a8d3dc91747`, including the `Store.plan` call path and `Hub` request reset. The candidate's Git source blob is `56288e9b30e106085e2863059af830303f5ef354` and the regression-test blob is `93a2c3d337b91eab3026314a60da718753035645`. Successful raw directory listings are keyed by immutable Git tree object ID within one view and one budget window. Actual file size and content still come from Git for each read. `reset_limits()` clears the directory cache; the existing overall 30-second deadline, 512-command bound, 4 MiB buffered-output bound and 15-second per-command cap apply. The existing streaming path serves blob payloads.

## Independent readback

The reviewer selected the 68 original paths directly from the preserved recovery receipt and read them through the candidate's `GitView`. A separate native `git cat-file --batch` call addressed each file as `commit:path`. All 8,654,662 payload bytes and all five provenance fields (path, byte count, Git blob ID, SHA-256 and source commit) matched. After view initialization, the sweep took 13.824 seconds and launched 14 distinct tree listings, 68 file-size queries and 68 blob reads. That timing covers the direct read path; the author's native plan also validates RAM rules and the work record.

Thirteen additional outcomes were independently asserted in the same process.

| Area | Checked behavior |
| --- | --- |
| Content and access | A repeat read re-queried file size and blob bytes. A newly applied excluded root took effect on a warm cache. A missing sibling returned the normal missing result. |
| Deadline, cleanup and budgets | A deliberately elapsed deadline refused a lookup in an already cached tree. A sticky cleanup failure refused a warm lookup and persisted across reset. Setting the command counter to 512 refused the next actual Git command; setting buffered output to 4 MiB refused the next buffered query. |
| Isolation and retries | Reset made all three path-component listings cold. A separate view of the same commit started cold. Two different pinned commits returned their own expected app bytes. A transient first tree read returned its diagnostic, and the next read successfully retried it. |

The disposable reviewer harness is `C:\Users\splat\agent-visualizer-visual-audits\c21-20261129\ram-review\independent-gitview.py` on Splatter. Its SHA-256 is `9289e8c85b4487214337f5ca33a22fa30cf6aed23a75bbb4b648119c604804fe`. The source-byte results compare a specific Windows checkout and commit. Operational RAM capture, exact written-record readback, installation and Git publication have separate receipts.

## Serialized regression retest

The author's isolated read-core and RAM shard finished with 68 passing tests. The reviewer then ran the two new named regressions alone in a fresh native isolation sandbox. Both passed. One exercises sibling tree reuse and reset. The other verifies deadlines and sticky cleanup refusals on cached lookups. The [native test receipt](../evidence/c21/ram-review/independent-cache-tests.json) includes the source-blob pins and exact test output.
