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

- `--serve` binds `127.0.0.1` (default) or `::1` only. Any other host, including `localhost` and `0.0.0.0`, is refused. Requests must carry a numeric loopback `Host` header, and only GET and HEAD are answered. Each connection has a 10-second socket timeout.
- What is served, and nothing else:
  - `/` redirects to `/prototype/`.
  - `/observations.json` and `/desk-summary.json` are built from the desk at most once a second.
  - `/prototype/observation-source.json` is replaced so the page attaches to this feed. The checked-in file stays `{"enabled": false}`.
  - Files under the viewer's `prototype/` and `assets/` folders with a web extension (`.html .js .mjs .css .json`, images, audio, fonts).
  - Never served: dotfiles, `*.test.mjs`, anything under `evidence/`, `qa/`, `work-notes/`, `logs/`, `concepts/`, `references/` or `provenance/`, Markdown, scripts, and the files at the top of the visualizer folder (prompts, notes). This applies to the default `visualizer/` folder and to a bundle alike.
- `--out` and `--summary-out` must be outside the desk. Each file is written atomically. A repeated `--out` to the same file continues that file's run and sequence, including a restart run (`desk-view-rN`).
- `--mailpit` must be `http://127.0.0.1:PORT` or `http://[::1]:PORT`. Only the message list is read (`GET /api/v1/messages`), so nothing is marked as read. The request ignores proxy settings, refuses redirects and has a 1.5-second budget overall. A slow or unreachable Mailpit leaves Delivered unknown and does not hold the feed past the viewer's 4-second deadline.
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

- run state and who set it (`run.setBy` is one of `owner`, `role`, `monitor`, `timer`, `setup`, `local-operator`, `other`, `unknown`)
- the owner run timer, `runTimer`: `state` is one of `none`, `running`, `draining`, `expired` (`unknown` when the record cannot be read) and `minutesRemaining` is a whole number while running or draining (0 once the deadline has passed), otherwise null. No run id, deadline text or reason is published. Setting a timer is a signed owner command, never a page control.
- the current task's number and state
- Worker and Intake execution and last monitor action
- monitor and supervisor state, monitor age, attention and parked counts
- Mailpit total, unread and replies found
- counts of orders, ledger orders, reply states, sender records and parked tasks

Each source is read separately: the item folders, the objectives record, the orders, the review pile, the ledger, Mailpit and the monitor files. A source that is missing, malformed, the wrong JSON type, larger than its size limit or reached through a symlink or junction leaves only its own facts out, and the viewer shows them as unavailable. If a step fails unexpectedly, the summary names it under `unreadable`, and the feed and `--out` still answer. Nothing is guessed. The robots do not act out live work. Live data updates the counters, the work list, the pending stack and the activity label. The work-cycle animation is demonstration only.

## What it never shows

The page never shows email bodies, subjects or addresses. It never shows sender records (only their number is counted) or review-note names or text. It never shows order text, PO or shipment numbers, reply text, task IDs or reasons, session IDs, or anything else inside `originals/`. Folders are listed by name and never opened, except as follows:

- `current-objectives.json`, the receiving ledger and `.monitor/*.json` are parsed for the fields above, if each is a regular file of at most 4 MB.
- Order files are read only to check their first 8 header lines (256 bytes each) and their last line (the final 4 KB). Order files over 2 MB count as unreadable.
- No symlink or junction is followed. A linked folder or file inside the desk is skipped as if absent.

IDs that can appear:

- Item IDs are desk numbers of 6 to 9 digits, taken from folder names in `inbox/`, `originals/`, `no-work/` and `work-orders/`, or from order paths in the objectives record.
- `r-NNNNNN-k`: a review note whose name starts with a number that is also one of those item or order folders. Any other note becomes `r-desk-k`, so a note named `4111111111111111-card.md` publishes as `r-desk-1`.
- `t-NNNNNN`: a ledger order number that is also an item or order folder. Other ledger numbers are only counted (`ledgerUnmatched`).
- Fixed words: the scope (`hermes-desk`, the run, `worker`, `receiving`), activity phases and summary state words.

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
- The run timer summary (`runTimer`) maps none, running, draining and expired, and a STOP shows no timer.
- Missing and corrupt files give unknown values.
- `--out` inside the desk is refused.
- Non-loopback binds and Mailpit addresses are refused.
- The server answers only on loopback, returns only the viewer folder's files and refuses writes.
- Wrong-typed JSON, `Infinity`, over-long numbers, a failing step, and junctions or symlinks pointing out of the desk leave only their own facts out.
- A Mailpit that redirects, sits behind an environment proxy or answers slowly is not trusted.
- The bundle is slim. A referenced asset, module or JSON file that is missing or in an excluded folder makes it fail, and copied provenance does not name the source repository.

When node is installed, `desk_view_reader_check.mjs` feeds a changing desk's publications to the viewer's own `observation-feed.mjs`. Every publication must be accepted as current.
