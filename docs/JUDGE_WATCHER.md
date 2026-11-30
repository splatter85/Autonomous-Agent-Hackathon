# Judge watcher guide

For an agent (Codex or Claude) watching a human run the [judge route](../README.md#judge-route-combined-repository) on a clean PC. The watcher is an observer. It produces evidence about how the route went, not a better run.

## Rules

- **Observe only.** After the trigger (the sample email) the watcher never steers, repairs, approves, wakes a role, resends, signs, or edits a file. It may report that a check failed.
- Before the trigger it also changes nothing for the human; it only reads and times.
- **Keys and folders.** Never read, print or copy a key, `.ethos-owner`, Hermes auth/config or email bodies. Touch no folder except the desk (read only), the out folder `C:\aw-diag` and your own notes.
- A person who asks the watcher for help is told it only observes; the request is logged (see below).

## Record during the run

Wall-clock time (local, with date and zone) when each step starts and ends:

1. Setup (`Setup.cmd --start --desk C:\aw-desk`) to READY
2. Sign Run
3. `sample.py` send, then `sample.py --check` results
4. `monitor.py --status` (the human runs it; it creates `.monitor` in the desk if missing, so the watcher never does)
5. `run_report.py`
6. `desk_view.py`
7. Stop commands

Also record each time the human needed help: **what** they were stuck on and **why** (unclear step, error, missing prerequisite). Note any failed check by its step, exit code and category (python, packages, hermes, docker, enrollment, model-key, mailpit, other), not by pasting log text. Save command output to log files with timestamps where the human can (for example `Setup.cmd --start --desk C:\aw-desk > C:\aw-logs\setup.log 2>&1`; name them `setup`, `check` so `diagnose.py` can time them).

## At the end

Run, with notes that match what you saw:

```
python -B setup\diagnose.py --desk C:\aw-desk --out C:\aw-diag --setup-log C:\aw-logs\setup.log ^
  --route native --observed "watched setup to stop" [--assisted "what help, why"] [--watched-trigger-to-result]
```

- `--route` is `native`, `assisted` or `scripted`, as you saw it. Default is UNKNOWN.
- `--observed` says what you covered. `--assisted` records any help given (repeat it per event).
- Add `--watched-trigger-to-result` only if you positively watched the whole span from the trigger to the saved report, reply and close. Without it `unattended` is UNKNOWN; empty assisted notes never mean unattended.
- diagnose.py reads the desk and never starts, stops, sends or writes into it. It copies no raw desk file: `start-report.json` and `monitor-status.json` are allowlisted subsets (no key path, readback or reply text), and `run-report.csv` is the run_report tool's fixed columns. It scans each captured `message.eml` locally for the purchase order id only and outputs no body text. It reports one threaded reply as true or false only when `run_report.py` and `sample.py --check` prove it, else UNKNOWN. Failures show a category, phase, exit code and the log's sha256, never log text. Its self-check fails if the user name or home path appears; if it fails, do not copy the folder, and say so.
- Exit codes: **0** the bundle was written (it may be mostly UNKNOWN; that is an answer, not a failure); **2** bad arguments (for example `--out` inside the desk); **3** the privacy self-check removed a file, so do not copy the folder; **1** an unexpected Python error (report it, trust no bundle).
- `unattended` is False for an assisted or scripted route, UNKNOWN for an unknown route, and for a native route true only with `--watched-trigger-to-result` and no assistance. `report_saved_utc` and the trigger-to-report time come from a recorded timestamp only; the report file time is a hint (`report_file_mtime_utc_hint`) and feeds no figure.

## Your report

Short, in the common shape, UNKNOWN where you did not see it:

- **source**: commit, harness `hermes`, attempt id (from diagnostics.json)
- **route_observed / observation / unattended**
- **timings**: your wall-clock step times and the diagnostics timings
- **outcome**: report present, ledger reply state, `one_threaded_reply`, Mailpit total (separate fields)
- **help needed**: each moment, what and why
- **failures**: step, category, exit code

Tell Rick to copy `C:\aw-diag` and your report back. Do not include keys, paths under the user profile or log text.
