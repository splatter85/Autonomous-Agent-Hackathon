# Imported observations

The workshop can settle a sanitized JSON export into counters, review entries, independent role signs and a worker activity label. The included example is authored test data. The adapter reads the supplied object in memory. Its view describes the end of that export. C21 below records a bounded actual Hermes source-to-screen check; full source coverage, consistent-cut and restart-history qualification remain open.

## C21 actual destination and entry ownership

C21 checked the real Hermes receiving desk on Windows Splatter: six historical inputs join their work orders, receiving ledger and closed Worker tasks; four effective report tables recompute from owner-authoritative inputs; three independent destination receipts occur exactly once. The [qualification](work-notes/c21-ethos-qualification.md) and [independent review](work-notes/c21-ethos-review.md) preserve source pins, read-only checks, the known duplicate-route ledger discrepancy and Builder's two PASS/two PARTIAL report grades. Recalculation used disposable copies because the source verifier can write its ledger.

These destination facts do not provide a joined observation watermark, maintained heartbeat or complete source/run/worker/queue binding. Upstream `2766a13ae79be767aee4ee53823f7bfcdc59641e` subsequently supplied `tools/desk_view.py`. Its real loopback feed and actual browser projection/recovery are checked in the [adapter qualification](work-notes/c21-adapter-qualification.md). The initial missing-publisher finding is historical. Full AV16 qualification remains blocked on coverage, consistent source cuts and restart history; canonical `observation-source.json` remains disabled. Do not manufacture freshness or sequence numbers from a viewer poll, mistake a missing desk file for an empty queue, or infer dispatch from delivery. Unknown and last-known facets retain their existing meanings.

The canonical viewer and observation schema stay in this repository. Each entry owns a small read-only adapter from its own files and receipts to this contract. Animation, camera and input behavior remain shared viewer code. The [distribution contract](../RUNTIME_DISTRIBUTION.md) supplies commit-pinned release copies without runtime repository links. Keep adapter code/state outside the managed viewer copy; only its observation configuration is explicitly entry-owned. Qualify each adapter's supported facets, consistent cut, restart/freshness rules and destination trace separately.

## What the original inspected sources establish

Inspection used the tracked APL tree at `ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9`. No Hermes session, private runtime store or running contest workload was opened.

| Source in APL | Verified interface or artifact | Limit for this display |
| --- | --- | --- |
| [Run3 intake manifest](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/rehearsal_packets/RUN3_INTAKE_20261127/MANIFEST.json) | `packet`, `created_utc`, `versions` and `members` identify a rehearsal input package. Member records contain `path`, `source`, `bytes` and `sha256`. | The entries inventory files. A member count gives no received-work or review count. |
| [Intake contract](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/ETHOS_CONTEST/contracts/INTAKE_RULES_V1.md) | The design numbers incoming items, uses one numbered work-order folder per item and writes `END OF ORDER` on a complete **order**. It expects a separate review note for each bad part. | The marker identifies a finished intake document. It does not establish completed deliverables. One item can have multiple review notes. The contract supplies no queue snapshot watermark or durable ID per note. |
| [Codex continuity monitor](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/ETHOS/Scripts/continuity_monitor.py) and [host control](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/ETHOS/Scripts/ethos_control.py) | Tracked code requests `thread/turns/list` per `threadId`, uses `nextCursor` for pagination and distinguishes queued notifications from matching persisted messages. Host control separately reads native Goal status. | These scripts contain active control paths and were inspected as source only. A page cursor, notification, role session, native Goal and finished role turn each have different meanings from a workshop event or result. |
| [Hermes interface audit](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/evaluation/HERMES_INTERFACE_AUDIT_20261119.md) | The November 19 source audit of Hermes `2bd378ed1b8d6bf2192cb26e0a55ff3091e6bd19` records logical conversation identity, physical transcript lineage, execution generation, session resume and transcript/pending-prompt replay. It also reports turn/session outcomes from `on_session_end` and the advertised `event-replay-v1` capability. | This historical audit supplies no joined watermark for accepted items, verified outcomes, unresolved entries, result transfers and role activity in the actual contest entry. A raw turn-completed flag cannot supply the Completed counter. |
| [Progress Desk specification](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/gui/EXPERIENCE.md), [rehearsal register](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/results/PRACTICE_BUILD_REGISTER.md) and [setup decisions](https://github.com/splatter85/Autonomous-Profit-Lab/blob/ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9/docs/contests/AGENTWARE-2026/ETHOS_CONTEST/SETUP_DECISIONS.md) | These locate the proposed GUI, separate practice build history and the private Run3 context. | They identify sources to qualify. The APL preview and its playback fixtures do not identify a verified contest submission checkout or authorize a live attachment. |

For a real exporter, qualify the actual contest entry revision, its normal launch path, run/worker/queue binding and exact item, review and transfer identities. Trace independent receipts for activity, accepted work, success, dispatch, delivery and queue closure. Establish each field's coverage and source watermark through attachment, a duplicate and a reconnect. A source with only a static complete cut can supply a snapshot. A source with unrelated feeds and no common watermark cannot supply ordered deltas in this format. Leave each unsupported fact unavailable.

## Version 1 export

The [example JSON](fixtures/observations-example.json) ends at sequence 20 with one item received, one completed, one transfer observed at dispatch and delivery, and two unresolved review entries. The worker is explicitly idle while both roles are active.

- `version` is 1. `scope` contains the sanitized identities `source`, `run`, `worker` and `queue`. Received and Completed cover the same worker and run. The queue can span tasks. An envelope binds every packet to this exact scope. Import each scope separately. A producer restart that reuses sequence numbers or resets cumulative counters requires a new scope.
- `packets` is an array in observation order. An event's stable occurrence identity is its scope and immutable source sequence. An integer assigned by a reader as packets arrive is insufficient. Repeated delivery of an observation preserves its original sequence. Item IDs, unresolved-entry IDs and transfer IDs are separate. A transfer ID remains the same from dispatch through delivery.
- A `snapshot` has `seq` and `facts`. Each supplied fact is authoritative at that inclusive watermark. A list is complete within its scope. Empty lists mean known empty, while an omitted or null field is unavailable. Previously known values survive an unavailable field with `stale` quality. Snapshot reconciliation emits no gestures.
- An `event` has `seq`, `type` and the fields in the table below. After a snapshot, deltas must be contiguous. Older or repeated events do not replay. A gap preserves prior facts as stale and requires a snapshot covering the highest observed sequence. A `disconnect` packet has only `kind` and explicitly marks the stream stale. Silence alone changes nothing.
- An identifier starts with an ASCII letter or digit, followed by letters, digits, periods, underscores, colons or hyphens, up to 128 characters. The format accepts the listed fields and activity vocabulary. The exporter supplies opaque sanitized IDs. Input validation cannot establish that an identifier is anonymous.

| Snapshot fact | Accepted representation | Event |
| --- | --- | --- |
| `received`, `completed` | Complete cumulative distinct item IDs, or an authoritative `{"total": 48}` | `received` or `completed` with `item`. An item delta makes a total-only value stale until an authoritative total refreshes it. Its distinctness against the old total is unknown. |
| `reviews` | All currently unresolved review entry IDs | `review.open` or `review.closed` with `review`. Open/close membership by entry identity. An authoritative complete snapshot can remove absent entries. |
| `dispatched`, `delivered` | Complete cumulative IDs of transfers evidenced at **that** stage | `dispatched` or `delivered` with `transfer` and `item`. Completion and delivery never add a dispatch fact. |
| `director`, `continuity` | Independent source booleans | `role` with `role` and boolean `active`. A registered or available role is insufficient evidence. |
| `activity` | `{"phase": "working", "item": "paper-a"}` | `activity` with the same object as `value`. Use `item: null` for an uncorrelated observation or for confirmed idle. Other item events leave this fact alone. |

Activity phases are `assigned`, `working`, `reviewing`, `waiting`, `waiting.input`, `waiting.approval`, `waiting.dependency`, `completed`, `failed`, `stopped`, `stopped.owner`, `canceled` and `idle`. Intake flags, destinations, approvals, private document text and commands are outside this export's vocabulary. An importer cannot infer review membership or an intake lamp from an activity label.

## Browser and reducer API

```js
import {importObservations} from './observations.js';

const view = importObservations(JSON.parse(fileText));
```

`importObservations` returns a settled copy after validating and reducing the supplied export. Render `received`, `completed` and `reviewCount` as nullable numbers. `reviews`, `dispatched` and `delivered` are nullable ID lists. `director` and `continuity` are nullable booleans. `activity` is a readable label and `activeItem` is nullable. The scope and latest applied cursor travel with the result. The `asOf` map gives the last authoritative sequence for each field, including stale values.

`quality` carries `current`, `stale` or `unavailable` for each field, including `reviews` for the review count. Show unknown values as unavailable. Label preserved values last known. Illuminate a role only when its own value is true and current. `availability` summarizes whether any current or last-known facts are present. A current field is current **at the export position**. A mixed-coverage view still needs the field-specific labels.

For incremental tests or a scoped producer, `createObservationState(scope)`, `applyObservation(previous, packet)` and `observationView(state)` expose the same logic. An accepted new incremental outgoing observation for the currently selected item can return a one-shot `state.cue`, with complete outbound observation history. Package E also supports the separately bounded received occurrence cue documented below. The first evidenced dispatch or delivery for a transfer can do this once. Both histories count reported facts. A delivery-only producer that can establish zero separately reported dispatches can supply an empty dispatch-observation list. Unknown dispatch coverage stays unavailable. Snapshots, stale input, repeated events and settled imports are quiet. Character and room selection have no path into this reducer.

Run `node --test observations.test.mjs` in this directory.

## C16 bounded replay and version 2 Worker queue

`importObservationText(text)` checks the 2,000,000 UTF-8 byte limit before parsing. File import and pasted input use that shared entry point. Each export and its retained witness history support at most 2,048 packet positions, 2,048 distinct namespaced work/review/transfer/submission identities and 16,384 cumulative snapshot memberships. A capacity or contradiction error rejects the incoming batch as a unit. The last accepted display stays visible. The work list pages through retained facts in groups of 50, with row expansion retained across pages. Each expanded row shows up to 20 details and the exact count of any remaining details.

`applyObservationBatch(previous, packets)` validates retained packets against their originating evidence sequence even after the display cursor advances. Matching repeats and validated historical packets are quiet. A conflicting same-sequence event or cut is rejected, including after unrelated events. `recheckpointObservation(previous, snapshot)` is an explicit covering resynchronization against a source already selected by the caller. It establishes a replay floor. A later packet older than the floor needs a covering resynchronization and cannot qualify as verified history. Ordinary saved-file import does not silently compact away an unvalidated contradiction.

Version 2 adds one optional Worker queue facet to the same scoped envelope. Version 1 continues to reject queue-specific fields and event types. A complete version 2 snapshot can supply `workerQueue: {queueId, pending: [{submission, item, revision}]}`. The ordered pending list supplies identity and revision coverage. An empty list asserts no pending work in the covered queue. A missing facet is unobserved or last known. Its count is independent of the cumulative Received and Completed counters and the separately evidenced Worker activity.

- `queue.enter`, `queue.leave` and `queue.claim` use the original sequence and carry `queueKind: "worker"`, `queueId`, `submission`, `item` and `revision`.
- Entry of a new submission adds one pending item. An evidenced revision of the same pending submission updates it in place. A leave or claim removes the matching pending entry. Current-work admission, completion and role activity still need their own evidence.
- Saved-file views settle from the accepted facts. Any demonstration inputs retain their demonstration identity. Attachment, heartbeat, freshness, producer semantics and actual receiving/destination qualification still depend on the Builder's authorized AV16 handoff.

## C16 maintained publication reader

The workshop ships with [observation source setup](observation-source.json) disabled. Enable it for one authorized publisher on the same numeric loopback origin as the workshop. The operator pins the producer identity and exact observation scope in that setup file. The [authored fixture](fixtures/maintained-observation-fixture.json) has provenance `fixture` and historical timestamps. Actual ETHOS use requires the Builder-owned handoff and an independent destination trace. [Builder dependency](work-notes/c16-builder-handoff.md)

An enabled setup object contains these exact fields.

```json
{"enabled":true,"endpoint":"/prototype/fixtures/maintained-observation-fixture.json","provenance":"fixture","producer":"fixture-publisher","version":2,"scope":{"source":"fixture-source","run":"fixture-run","worker":"fixture-worker","queue":"fixture-review"}}
```

The disabled object is `{"enabled":false}`. The fixed endpoint is a root-relative path without query, fragment or encoded components. The reader performs only same-origin GET, omits credentials and referrer, rejects redirects and bypasses caches. Use a server that returns `application/json` and publishes each completed response atomically. The browser checks the configured identity and scope. Authority to bind an actual producer belongs to the operator and Builder.

The exact publication envelope includes `profile: "agent-visualizer.observation-publication.v1"`, `provenance` (`fixture` or `producer`), `producer`, `version`, `scope`, `generatedAt`, `expiresAt`, `recheckpoint` and `packets`. Use original UTC timestamps with whole seconds or up to three fractional digits. Expiry must follow generation by at most five minutes, and generation may lead the reader's clock by at most five seconds. A repeated generation timestamp must preserve the same decoded JSON text. Only the producer can issue a new heartbeat. A long-running producer should publish before the prior expiry and after any material evidence change.

The first usable publication supplies a baseline snapshot. HTTP error, timeout, rejection or expiry preserves previously accepted facts as last known. A valid batch with a late sequence gap can advance its contiguous prefix and settle those accepted facts as last known. Follow a disconnect with a covering snapshot that refreshes each supported facet. Set `recheckpoint` to true only when the first packet is a newer covering snapshot intended to establish a retained replay floor. The reader validates the checkpoint and entire accompanying batch before exposing it. Later publications replay only at or above that floor. Pending, roles, results, review and transfers retain their original evidence semantics. Unknown facets remain unavailable or last known. The maintained reader settles observations without playing catch-up animation or claiming a delivery.

Polling is sequential with one two-second wait between completed requests and a four-second request deadline. The reader enforces the 2 MB body limit while streaming. It rejects changes to the configured producer, scope, packet version or provenance. Use a newly authorized setup for a new source scope. The checked-in fixture intentionally expires. The focused tests inject its authored clock without changing its identity [maintained feed tests](observation-feed.test.mjs).

The first response starts with a snapshot. A new response must cover the reader's highest required evidence watermark before its generation and expiry are accepted. Later publication of an older cut cannot refresh the retained display, even when its claims are consistent. After a gap, the source must publish a snapshot at or above the highest observed sequence to refresh facts.

## C18 optional assignment origin in version 2

An authored version 2 snapshot may include the complete `facts.assignmentOrigins` list for its position. Each record has a sanitized work `item` ID and at least one explicitly supplied `email`, `sender` or assignment `source`. Only include values the producer has authority to display. Email is a single address token, up to 254 characters. Sender and source labels allow up to 120 characters. Values must be nonempty, trimmed and single line. Control/format characters, angle brackets and duplicate work IDs are rejected. The facet uses the same 2,048 distinct identity and 16,384 retained snapshot membership budgets, plus the existing 2 MB input cap. A work ID also present in a receipt counts once in the work namespace. Version 1 rejects the facet.

```json
{"kind":"snapshot","seq":5,"facts":{"received":["paper-7"],"completed":[],"reviews":[],"assignmentOrigins":[{"item":"paper-7","email":"desk@example.invalid","source":"Fixture mailbox"}]}}
```

A newer complete list replaces the prior origin facts. An empty list clears them. Omission from a later snapshot or a disconnect marks retained origins as last known. Matching repeats at the same sequence compare independent of list order. Conflicting origin records at the same cut reject the entire input. Gaps and older snapshots follow normal replay rules. Attribution metadata can label an independently evidenced work row. A metadata-only ID, an identically named review, a queue or an observation publisher cannot establish the sender or create a work item. The UI labels the publisher separately and can show an unknown sender alongside a known assignment source. Demo data, imported observations and maintained fixtures retain their original source labels. Actual producer adoption and destination qualification remain AV16 dependencies.


## P40 read-only physical navigation

The physical status controls open source-specific projections in the existing Work panel without changing the observation interface or acceptance rules. `projectStatusWorkPage({observation,demoState},facet,pageIndex)` supports intake, completed, dispatch, review, director and continuity. It selects typed accepted identities before the existing bounded paging and detail formatting.

The Pending plaque opens Intake: the pending Worker queue and cumulative Received count retain separate values, quality and watermarks. Completion remains independent of dispatch and delivery. Dispatch rows use transfer identity; an unnamed work binding is explicitly unavailable, and delivery-only evidence does not add dispatch membership. Reviews remain slip identities, including when their text matches another namespace. Each role retains its own accepted boolean, quality and field position; the panel creates no role work rows or invented history. Aggregate-only counts do not create individual work records.

## Optional local work records

An authorized version 2 producer may add `workRecords` to its same-origin publication envelope. It is a complete list of at most 128 allowlisted records for the Work panel. Each record has `item` (the original ASCII-digit order number), `receivedAt` and `completedAt` (original persisted UTC text or `null`), and Boolean `complete`, `input`, and `output`. `complete` requires a native work close. A closed assignment can have an unavailable completion time. `output` requires both closure and independently verified report bytes. The producer withholds a link when it cannot verify its destination. Omission from a new heartbeat clears the list. These records do not contribute to observation totals, ordering, motion or replay events.

The current Work row derives `/work-artifacts/<item>/input` and `/work-artifacts/<item>/output` from Boolean availability. Producers that opt in must implement those exact read-only routes on the authorized numeric loopback origin. Stale and reconnecting rows can show last-known UTC evidence with the links withheld. Demo, fixture and saved-export modes never load these routes. The renderer accepts neither producer-supplied URLs nor filesystem paths.

All views retain source/run/worker/queue provenance and distinguish authored demonstration, saved observations and a maintained fixture or producer. User inspection changes only presentation and focus. Actual ETHOS producer qualification, authorized attachment and independent destination evidence remain required under AV16. [D2 source projection review](work-notes/polish-d2-projection.md).

## AV20 / Package E optional original capture evidence

A version 2 `received` event may include `capture` with exactly `source` and `receivedAt`:

```json
{"kind":"event","seq":31,"type":"received","item":"000030","capture":{"source":"desk-drop","receivedAt":"2026-11-29T16:22:31.123456+00:00"}}
```

This example is authored syntax, not an observed receipt. The producer copies the route and recorded UTC time verbatim from its authoritative capture record, after checking the item's identity. In the verified Hermes contract, those fields are `source` and `received_utc` in `source.json`, which may reside in `inbox/{item}/`, `originals/{item}/` or `no-work/{item}/`; the record number must match the directory and item. Other entries must establish their own authoritative equivalent. A source field without a persisted timestamp is insufficient for this facet. Supported source literals are `mailpit` and `desk-drop`. The original UTC timestamp accepts `Z` or `+00:00` and one to nine fractional digits; its exact text is preserved. Invalid fields, timestamps or conflicting same-sequence evidence reject the batch. Version 1, snapshots and unrelated event types do not accept this occurrence facet.

Mailpit's capture time comes from its Created field; the Hermes desk-drop time is the ready directory's filesystem mtime recorded at capture, a producer proxy rather than an independently attested delivery time. Preserve the recorded string without normalization, never copy source_id, and order by accepted sequence rather than timestamp. A later capture may carry an earlier timestamp.

Route is independent of assignment origin, receiving-ledger labels, work acceptance, review and destination. The historical C21 item 000029 demonstrates why the original capture wins over a conflicting duplicate ledger label. No route is inferred from sender, filename, current clock or a later disposition. A received event without capture is valid and stays unknown. An unavailable source does not assert an empty queue or idle Worker.

The maintained reader emits new receipt occurrences from a validated, contiguous batch against a current named received set. A cold attachment, covering jump, reconnect or repeated heartbeat settles quietly. The receiving queue presents up to six arrivals and coalesces overflow. A known email enters the machine through the tube. For an observed order, a single page then prints from the front onto the intake tray. A desk drop uses the walking courier. An unknown route displays a neutral receipt.

The live reader retains intermediate worker cuts within each accepted poll, so a quick order can keep its page from the tray to the mat and output tube. Working evidence moves the pen. A newly completed item authorizes packing the report even when no email reply was requested. SMTP dispatch and delivery counters still require their own transfer evidence. Source times and links remain available in Work. Owner Stop and loss of source continuity clear pending choreography.

Existing v1 and v2 packets without this facet remain accepted. Older strict viewer pins reject unknown fields, so an adapter must omit `capture` until it deliberately targets this Package E contract. Neither entry adapter was rewritten or deployed by Package E. The snapshot-only Hermes publisher at the Package E closeout supplied no incremental arrival occurrences. The contest adapter now retains bounded receipt events between covering snapshots. Adapter-owner coordination and its exact delivery receipts are recorded in [the Package E closeout](work-notes/polish-e-closeout.md). Full AV16 source qualification remains separate.
