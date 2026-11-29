# Independent desk-view adapter review

The adapter at `2766a13ae79be767aee4ee53823f7bfcdc59641e` provides a loopback publication endpoint and a one-shot exporter. The reviewed adapter and reader can exchange valid v2 snapshots. The actual desk has yet to establish that every published fact is authoritative at one inclusive source revision. Package D's viewer engineering and the independently verified C21 historical desk receipts retain their earlier outcomes.

## What reached the canonical viewer

Four disposable synthetic desk fixtures used the exact upstream adapter and canonical reader blobs. Each fixture was read once and its unchanged facts were published twice, 100 simulated seconds apart. The reader accepted both publications in all four cases. The second used the same sequence and a fresh 60-second expiry. The fetch and clock were simulated. No live desk, endpoint or Mailpit was accessed.

| Fixture input | Reader result |
| --- | --- |
| Only one of the three intake folders exists. The enabled objectives record has a malformed current task, malformed closed tasks, and no parked-task list. One complete Yes order exists. The ledger's order and shipment collections are malformed. | Activity was current Idle. Received and Completed were current zero, Dispatched was current empty, and the order was current Pending, revision 1. |
| Objectives explicitly report no tasks. One order is present, but its order document is unreadable. | The summary counted one unreadable order. Pending was current empty. |
| An enabled current task names an order with an unrecognized task state. | Activity was current Working on that order. |
| The desk is empty. | The publication was accepted and every observation facet was unavailable. |

These results reproduce the difference between valid transport and authoritative facts. The adapter reads each source in succession. Its sequence reflects a change in projected facts, and its default server scope uses process start time. The unchanged reader correctly trusts the producer's assertions about coverage. See `tools/desk_view.py` lines 218–279, 297–337, 364–392, 469–488 and 637–644. The corresponding contract is at `visualizer/prototype/RUNTIME_INTERFACE.md` lines 30–41 and 69 in C21 source `22ddd4b7f257e2e5a4b9d08b360d6a77866e1172`.

## Historical meaning and privacy

The six closed Stage 4 tasks identify six historical order registrations. Four effective reports recompute from owner-authoritative inputs across the revision and duplicate cases. Those counts answer different questions. The mapping from closure to Completed still needs an authoritative item identity and success rule. Review IDs assigned by within-group position and queue revisions fixed at 1 have separate continuity limits. See `tools/desk_view.py` lines 235–294 and the C21 Stage 4 receipts listed in the JSON companion.

The adapter requires a sent ledger receipt with a message ID for dispatch, then checks whether Mailpit lists that ID for delivery. Set membership cannot establish exactly one matching destination message with the expected recipient and subject. An incomplete or truncated listing can also appear complete. C21 independently verified three historical destination receipts. That evidence remains specific to those receipts. See `tools/desk_view.py` lines 185–215 and 297–338.

Raw message IDs, mail addresses, subjects, order bodies and review filenames are excluded from the mapped output. The identifier checks enforce syntax. Opaque run/order values and reviewed static viewer files are still required when sharing. Director and Continuity remain unavailable. A manually imported saved historical export accepts only `version`, `scope` and `packets`, while `--out` emits a full publication envelope. See `tools/desk_view.py` lines 364–400, 410–425 and 609–621, and `observations.js` line 708.

The companion JSON includes exact blob identities, disposable fixture inputs and all canonical reader results. Full AV16 qualification remains open for source scope, consistent coverage, freshness, stable identity and independently traced outcome semantics.
