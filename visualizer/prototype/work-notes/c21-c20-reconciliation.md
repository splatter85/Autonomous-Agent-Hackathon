# C21 reconciliation of standalone C20 evidence

Windows Splatter, November 29, 2026. The authoritative C20 delivery is `work/agent-visualizer-c20-qualified-20261128` at `119aed1c28cf104459035ccce24920ea83e65137`. Its closeout qualifies the standalone fixture at frozen runtime `49c6163f31981b0e672c352dedc6237a2a72ec69`. Individual recordings, measurements and source-equivalence decisions retain the revisions and scope documented in the [C20 closeout](c20-closeout.md) and [isolation receipt](../evidence/c20/integration/isolated-delivery-boundary.json).

The original recovery branch `work/agent-visualizer-c20-20261128` at `61023edc7abc62b3fa0f98939e329ff407c38f6d` shared that runtime. A separate coordinator committed the pump repair adopted by the qualification team. Its ancillary recovery records retain their authorship, dates, historical instructions and interim decisions. Both remote tips were read back by Git on Splatter.

## Source comparison

Full Git tree comparison against the common frozen runtime found 2,951 distinct changed paths. The four production fixes already appear in the ancestry of the polish pickup `f17219fc8d28c741bf6d2f402f6cd41ac39ac812`. All subsequent C20 deltas fall in evidence, QA helpers, work notes, the campaign and the checkpoint ledger.

| Relationship to frozen source | Paths | Contents |
| --- | ---: | --- |
| Identical change in both branches | 958 | 911 evidence, 44 QA helpers, three work notes |
| Qualified-branch change only | 1,954 | 1,952 evidence and two QA helpers |
| Original-branch change only | 5 | Archive attributes, ignore rules, a local evidence manifest, a touch-glyph helper and an interim handoff |
| Different versions in both branches | 34 | 13 evidence, eight QA helpers, 11 work notes, the campaign and checkpoint ledger |

The [path matrix](../evidence/c21/reconciliation/c20-paths.tsv) records each disposition and the Git blob ID in the frozen, original, qualified, polish and main-at-pickup trees. A blank cell means that path was absent. The [tree audit](../evidence/c21/reconciliation/c20-audit.json) records the exact commits, trees, counts and canonical evidence sizes.

The canonical qualified subtree `visualizer/prototype/evidence/c20` has Git tree ID `a880d041083d26428b9ae38daa5e957dac28c542`. It contains 2,876 regular files with 852,929,412 bytes of Git blob content. Preserve that tree at its original path along with qualified QA helpers and work notes. The existing polish C20 contract and defect-register blobs match the common frozen base, so the qualified versions carry their subsequent history. Preserve current campaign and checkpoint pickups when integrating the historical C20 sections.

## Recovering the original local evidence

The original branch's committed local manifest identifies 1,906 ignored files totaling 561,683,102 bytes. Raw qualified Git bytes matched the manifest SHA-256 and length at 1,901 paths. Five paths were absent from the qualified tree. Each original was found at its named path in the original Splatter worktree and matched its manifest SHA-256 and size. All 2,833 physical evidence files in that directory were accounted for by the two source trees or the manifest. [Local manifest verification](../evidence/c21/reconciliation/original-local-manifest-verification.json)

| Recovered original | Bytes |
| --- | ---: |
| `integration/executed-harness-bytes/c20-audio-qualification.py.txt` | 32,220 |
| `integration/executed-harness-bytes/c20-blower-cue.py.txt` | 6,621 |
| `integration/executed-harness-bytes/c20-touch-glyph.py.txt` | 3,923 |
| `visual/blower-native-stock-a61/nexus/calibrate-frame.jpg` | 104,754 |
| `visual/blower-pump-a61/decoder-adjustment.py` | 1,458 |

The [ancillary ZIP](../evidence/c21/reconciliation/original-c20-ancillary.zip) preserves the five original-only Git blobs, all 34 differing original blobs and the five recovered local files. Each of its 44 members was read back, size-checked and SHA-256-verified. Exact source paths, Git object IDs or original manifest digests, provenance and archive timing conventions are in the [member manifest](../evidence/c21/reconciliation/ancillary-archive-manifest.json). The two archived Git rule filenames use a `.txt` suffix. ZIP SHA-256 is `5df55927c4e48e50e137b5d71c181436d500a64d303c74a7c9e0281c46ee2acf`.

## C21 verification boundary

Verify the target's canonical C20 tree with `git rev-parse HEAD:visualizer/prototype/evidence/c20` and repeat the archive checks against the committed bytes. The coordinator owns the integrated runtime checks, remote main readback and consolidated native board, NAV and exact RAM filing. Package D has a [separate engineering closeout](polish-d-closeout.md). Actual producer and destination evidence, owner visual review, and physical listening and fatigue assessment each retain their own acceptance criteria.
