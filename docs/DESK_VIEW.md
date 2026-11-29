# Desk view

`tools/desk_view.py` shows a receiving desk's live state in the Operator's Workshop viewer. It only reads. It never writes to the desk, Hermes, Mailpit or any running process.

## How to run it

```sh
# Serve the viewer and the live feed (loopback only), then open http://127.0.0.1:8765/
python -B tools/desk_view.py --root "$DESK" --mailpit http://127.0.0.1:PORT --serve

# Serve a release bundle instead of the repository's visualizer/
python -B tools/make_viewer_bundle.py --out release/viewer
python -B tools/desk_view.py --root "$DESK" --serve --viewer release/viewer

# Write one publication (and optionally the summary) to files outside the desk
python -B tools/desk_view.py --root "$DESK" --mailpit http://127.0.0.1:PORT \
  --out C:/elsewhere/observations.json --summary-out C:/elsewhere/desk-summary.json
```

- `--serve` binds `127.0.0.1` (default) or `::1` only. Any other host, including `localhost` and `0.0.0.0`, is refused. Requests must carry a numeric loopback `Host` header, and only GET and HEAD are answered.
- The server serves the viewer folder plus `/observations.json` and `/desk-summary.json`. It also replaces `/prototype/observation-source.json` so the page attaches to this feed. The checked-in file stays `{"enabled": false}`. The feed is rebuilt from the desk at most once a second.
- `--out` and `--summary-out` must be outside the desk. Each file is written atomically. A repeated `--out` to the same file continues that file's run and sequence.
- `--mailpit` must be `http://127.0.0.1:PORT` or `http://[::1]:PORT`. Only the message list is read (`GET /api/v1/messages`), so nothing is marked as read.
- A viewer folder that contains the desk, or lies inside it, is refused.

**STOP and start are not available from the page.** They are signed owner commands. Use `runtime/ethos/owner_controls.py sign-control` or the Worker chat. The page only shows the resulting state, "Stopped by owner".

## What the page shows

| Viewer element | Desk source |
| --- | --- |
| Received | Numbered folder names in `inbox/`, `originals/` and `no-work/` |
| Completed | Order numbers of `closed_tasks` in `current-objectives.json` |
| Activity | `run` and `current_task`. Owner hold: Stopped by owner. Run off: Stopped. Open task: Working on its order. Waiting task: Waiting. No task: Idle. |
| Pending | Complete `Work requested: Yes` orders (`END OF ORDER` last) that are not closed, current or parked |
| Needs review | One opaque ID per file in `review-pile/` (`r-NNNNNN-k`, or `r-desk-k` for unnumbered notes) |
| Dispatched | `t-NNNNNN` for each ledger reply recorded `sent` with a reply Message-ID |
| Delivered | Dispatched replies whose Message-ID is in Mailpit's message list |
| Director, Continuity | Always unavailable. A registered role is not evidence that it is active, and the monitor watches only Intake and the Worker. |

Facts the viewer has no word for go in `/desk-summary.json` (`--summary-out`). The page does not render them. They are:

- run state and who set it
- the current task's number and state
- Worker and Intake execution and last monitor action
- monitor and supervisor state, monitor age, attention and parked counts
- Mailpit total, unread and replies found
- counts of orders, ledger orders, reply states, sender records and parked tasks

A missing or unreadable source leaves its fact out, and the viewer shows it as unavailable. Nothing is guessed. The robots do not act out live work. Live data updates the counters, the work list, the pending stack and the activity label. The work-cycle animation is demonstration only.

## What it never shows

The page never shows email bodies, subjects or addresses. It never shows sender records (only their number is counted) or review-note names or text. It never shows order text, PO or shipment numbers, reply text, task IDs or reasons, session IDs, or anything else inside `originals/`. Folders are listed by name and never opened, except as follows:

- `current-objectives.json`, the receiving ledger and `.monitor/*.json` are parsed for the fields above.
- Order files are read only to check their opening header lines and their last line.

Before anything is written or served, every string is checked. Each must be an identifier (`[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}`), a UTC timestamp or one of three fixed texts. Strings containing `@`, `\` or `AGW-CANARY` are refused. No `.env`, auth, key or owner-ledger file is read.

## Publication schema (for Codex or another desk)

Any producer can feed the viewer by serving this JSON as `application/json` (at most 2 MB) on the same numeric loopback origin as the page. It must use the pinned endpoint given in `prototype/observation-source.json`. The full contract is in [RUNTIME_INTERFACE.md](../visualizer/prototype/RUNTIME_INTERFACE.md).

Setup file (`prototype/observation-source.json`, exact keys):

```json
{"enabled": true, "endpoint": "/observations.json", "provenance": "producer", "producer": "hermes-desk-view",
 "version": 2, "scope": {"source": "hermes-desk", "run": "desk-view", "worker": "worker", "queue": "receiving"}}
```

Publication (exact top-level keys):

```json
{
 "profile": "agent-visualizer.observation-publication.v1",
 "provenance": "producer",
 "producer": "hermes-desk-view",
 "generatedAt": "2026-11-29T15:43:58.333Z",
 "expiresAt": "2026-11-29T15:44:58.333Z",
 "recheckpoint": true,
 "version": 2,
 "scope": {"source": "hermes-desk", "run": "desk-view", "worker": "worker", "queue": "receiving"},
 "packets": [{"kind": "snapshot", "seq": 1, "facts": {
   "received": ["000001", "000002"],
   "completed": ["000001"],
   "activity": {"phase": "working", "item": "000002"},
   "workerQueue": {"queueId": "receiving", "pending": [{"submission": "000003", "item": "000003", "revision": 1}]},
   "reviews": ["r-000002-1", "r-desk-1"],
   "dispatched": ["t-000001"],
   "delivered": ["t-000001"]
 }}]
}
```

Rules the reader enforces:

- `producer`, `provenance`, `version` and every `scope` value must equal the setup file.
- `generatedAt` and `expiresAt` are UTC with at most three fractional digits. Expiry comes after generation, at most 5 minutes later. Generation may lead the reader's clock by at most 5 seconds. A new text needs a newer `generatedAt`, and a repeated `generatedAt` must repeat the text exactly.
- Every ID matches `[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}`, and every list has no duplicates. `received`, `completed`, `dispatched` and `delivered` are cumulative: within one `run`, a later snapshot must keep every ID. Use a new `run`, and update the setup, after a reset.
- `seq` rises when the facts change and stays the same when they do not. A repeated `seq` must carry identical facts.
- `activity.phase` is one of `assigned`, `working`, `reviewing`, `waiting`, `waiting.input`, `waiting.approval`, `waiting.dependency`, `completed`, `failed`, `stopped`, `stopped.owner`, `canceled` or `idle`. `idle` and the stopped phases carry `"item": null`.
- Once a queue submission leaves `pending`, it may not return within the run.
- `director` and `continuity` (booleans) may be added only from real evidence that the role is active.
- An omitted fact means unknown. An empty list means known empty.

desk_view.py starts a new run itself if a cumulative fact goes backwards or a submission re-enters the queue. In `--serve` mode, reload the page after that happens.

## Tests

`runtime/operator/test_desk_view.py` builds scratch desks with `objectives.py init` and hostile slip, sender, ledger, monitor and Mailpit fixtures. It covers the following:

- The output contains none of the fixture strings.
- Owner stop, run off, waiting and idle are mapped correctly.
- Missing and corrupt files give unknown values.
- `--out` inside the desk is refused.
- Non-loopback binds and Mailpit addresses are refused.
- The server answers only on loopback, returns only the viewer folder's files and refuses writes.
- The bundle is slim, and a referenced asset that is missing makes it fail.

When node is installed, `desk_view_reader_check.mjs` feeds a changing desk's publications to the viewer's own `observation-feed.mjs`. Every publication must be accepted as current.
