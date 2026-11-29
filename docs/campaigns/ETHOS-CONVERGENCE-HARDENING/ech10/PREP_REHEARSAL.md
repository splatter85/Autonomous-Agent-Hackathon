# ECH-10/11 assisted rehearsal evidence (prep, Hermes b6004b7)

Status: assisted rehearsal only. Intake and Worker steps were hand-operated, so the uninterrupted demo, the live viewer transitions and the pinned Mailpit 1.27.4 image remain open. Unmeasured setup and model times stay UNKNOWN. Carry this forward to the exact integrated candidate when ECH-10/11 open. Codex accepted this scope (Crosstalk CTP0-c91fa1ab9a6c).

Runbook and shot notes: preserve the order-to-task-to-reply links shown below. Use the Mailpit Headers tab as the thread shot. Keep source timestamps (CSV in UTC, Mailpit in local time). Do not show profile paths in any capture.

Saved by the coordinator from the helper's hand-back; the helper's own write was refused. V = run, S = source-read, UNKNOWN = not measured.

## Same-run handoff (V)
Disposable desk in scratchpad/ech10prep/desk. Real tools ran: inbox watch, sample.py, ledger, reconcile, reply send and check, objectives, run_report, desk_view --serve --mailpit. The Intake and Worker steps were done by hand. Native Mailpit v1.34.0 ran on loopback ports 56272/56273.

Order 000001 lines up everywhere:
- inbox and originals, the sender record and the work order;
- the ledger and the reply .eml files;
- t-000001;
- the run_report row (sent, receipt, copy path);
- /desk-summary.json (repliesFound 1) and /observations.json (dispatched and delivered t-000001);
- the Mailpit In-Reply-To and References headers, which equal the original ID.

All processes were killed afterwards.

## Rough edges for the demo and the judge
1. Under --serve the Run label is view-<epoch>, not desk-view (desk_view.py:668). DESK_VIEW.md:99,113 needs fixing.
2. Mailpit has no thread view (a string scan of its app.js). Show the Headers tab instead.
3. The Work row shows only Received and Completed. Dispatched appears only in the inspect panel, and Delivered only in the JSON.
4. Only the end state was verified. The live phases (Pending, Working, animation) are UNKNOWN, and the Mailpit pin is 1.27.4 rather than the 1.34.0 used here.
5. desk_view stdout is buffered when redirected. Use -u or a fixed --port.
6. The CSV shows UTC times; Mailpit shows local time.
7. run_report, sample.py and Mailpit /api/v1/info print absolute paths that contain the username. Crop or shorten them.
8. After close, the item leaves inbox/.

## Cold setup (mostly S)
Failure order: git clone (long paths), Python 3.12+, packages, Hermes v0.23.4, Docker, enrollment message (missing key), Intake profile key (a designed first-run failure, then rerun).

Measured offline (V): Python probe 111 ms, imports 164 ms, bootstrap checks 196 ms. The ethos suite (403) took 131.8 s and operator (193) 51.7 s; both pass but print ResourceWarning and Proactor noise on stderr. The tree is 1.3 GB and 5558 files, the longest path is 138 characters, and the README still has a `<repository URL>` placeholder. Setup --verify and --dry-run need hermes. Everything else is UNKNOWN.

tzdata gap: setup/enroll.py check_worker_python (lines 243-252) checks only websockets. Fix: also check tzdata, as a warning.

## Ranked gaps
1. No end-to-end cold run with a real key.
2. Live Viewer phases unverified.
3. The shot plan claims things the tools do not show (thread view, Run label, Dispatched in the row).
4. Repository weight, long paths and the placeholder.
5. Usernames and paths on screen.
6. Setup reports missing prerequisites one at a time, and the --verify stderr noise looks like failure.
7. The tzdata check.
