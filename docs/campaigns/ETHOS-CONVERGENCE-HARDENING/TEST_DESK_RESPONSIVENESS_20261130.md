# Test desk responsiveness and Viewer repair

Status: delivered locally after tests, independent review, and one real test-desk job.
Owner request: 2026-11-30. Scope: disposable test desk only.

## Source and delivery boundary

- Test desk: `C:/e8/je1/desk`; Viewer port 8770; Mailpit HTTP port 58126.
- Repair work branch: `fix/test-desk-responsiveness-20261130`, in `C:/e8/desk-fix-20261130`.
- Local integration target: `ech10/launcher-fix`.
- Tested runtime commit: `30b470791e73c1081065abf6a5d4c199fd73dba6`.
- Selected current-design baseline: `8bfd51889d434a0a28f6b95f431df8584aec13b4`, the desktop release selected when the final test build was pinned.
- No push, publication, main merge, or shared release-pointer change was performed by this work.
- The live desk, live Hermes/owner state, answer keys, role prompts, skill instructions, and `role_notes.py` were not changed or accessed outside the authorized scope. Answer keys were never opened.
- Added committed content was checked for the local Windows username: zero matches.
- The lead owned integration. Runtime and Viewer helpers used isolated worktrees; a separate reviewer approved each repair and reconciliation before local integration.

## Correction of the initial design mismatch

The handoff branches shared `d6a35f0` at pickup. The initial repair integration `f741e6d` preserved launcher updates through `944e93b`, including combined receiving presets and the centered layout.

Rick correctly identified that the visible test was behind his newer design. The desktop release pointer had advanced to `cd308284`, with 28 additional Viewer commits. The repair branch was reconciled with that complete lineage, then with subsequent current releases through `36db846`, `103a031`, and the final pinned `8bfd518`. Concurrent launcher reopen commit `b3cb7f3` was preserved through an ancestry-only merge after confirming it was patch-equivalent to the already included upstream change.

The newer clear tubes, fitted pending plate, larger colleagues/copier, removed decorative front tray, gaze, pen grip, idle behavior, sky traffic, writing arm placement, and final pen-angle change are preserved. A fresh QA browser used its default preferences; the user's browser preferences were not accessed or changed.

The final Viewer differs from the pinned design in exactly nine intended repair files, totaling 219 additions and 25 deletions. The 107-file published package and its manifest hash were verified. Activation then compared nine served critical assets directly with immutable Git blobs at the tested runtime commit. The passive browser independently verified five of those files.

The design branch continued to advance during the work. The final actual-runtime check deliberately used one named, reviewed build. Later independent commits remain intact on their own branches.

## Implemented behavior

### Scheduling and idle state

The monitor's normal poll interval is 15 seconds, reduced from 45. Existing early archive-change rescans, admission rules, STOP handling, owner controls, and Intake's one-item-per-turn rule remain intact.

Under the existing serialization lock, `objectives.pause()` refuses a pause while a present current task is not in the waiting state. Owner-hold and expired-timer precedence remain intact. This prevents new open-task idle stalls; it does not silently rewrite a previously persisted inconsistent state.

The uncertain-delivery grace remains 600 seconds. A timed-out prompt may already have been delivered; shortening this guard without terminal transport evidence could create duplicate work.

### Live arrival cues and paper geometry

The adapter retains newly observed received events between covering snapshots. Each event's capture metadata is limited to the allowed capture kind and original receipt timestamp, without message bodies, addresses, or original source identifiers. The tail is bounded by 128 packets, 8,192 snapshot witness memberships, and 1.5 MB, with covering-snapshot trimming and restart handling.

The Viewer validates an entire batch before applying it, retains every fresh cue in the batch, and offers those cues to the existing bounded arrival renderer. Cold attachment, reload, stale recovery, import, repeated packets, and gaps do not replay historical arrivals. Validated transient continuity preserves observed-paper pickup across multiple packets. Unknown routes remain neutral, and existing burst coalescing remains intact.

Shared intake-tray geometry derives the paper angle from its back edge: the previous +9 degrees becomes approximately -8.511705 degrees. Distinct masks retain their clipping and occlusion purposes. The newer design's pending and dispatch plates remain intact.

### Sandbox feeding and STOP

Managed Viewer batches now:

- Admit work only for an enabled Run or legitimate role idle rest; block owner STOP, unknown/off state, and expired/draining timers.
- Require a valid supplier policy instead of silently substituting a sender domain.
- Use per-desk OS submission and feeder locks, a durable active-batch record, and persistent progress.
- Keep Stop epochs separate from Start acknowledgment, so a racing Start cannot erase a newer STOP or revive an old batch.
- Cancel future sends on STOP. An already in-flight delivery may finish; product controls never kill arbitrary process IDs.
- Send only when measured/reserved actionable workload is below two, with at least 15 seconds between actual sends. Independent or unmanaged arrivals may still increase the total queue.
- Reserve capacity for sent-but-not-yet-imported work using a persisted baseline and per-attempt outcomes.
- Preserve uncertainty and delivery deduplication across restart. Malformed active/Stop state and unknown feeder exit fail closed.
- Continue progress accounting after a malformed middle JSONL row.
- Recheck STOP and the batch epoch immediately before SMTP or desk-drop delivery.

Explicit unmanaged command-line schedules retain their existing timing and per-log locking unless pacing options are supplied.

Actual testing exposed three pre-existing archive-integrity-held orders. The capacity correction uses the canonical admission policy to release only confirmed, locally archived held candidates. Inbox/current/unpublished work stays counted; redirected or uncertain qualification fails closed. The held packages, manifests, objectives, and admission rules are unchanged.

### Launcher readiness

Readiness distinguishes resting between orders, owner STOP, setup/off, timer expiration/draining, and legacy open-task pause. It requires actual monitor/inbox guard ownership, a running monitor cycle, readable verified owner controls, and no monitor-stop marker. It does not trust a PID or timestamp alone, and it handles malformed monitor metadata conservatively.

## Verification

| Check | Result |
| --- | --- |
| Original integrated Python gate | 337 passed in 96.463 seconds |
| Held-capacity follow-up | 51 passed independently: 23 controls plus 28 feeder tests |
| Final launcher suite | 52 passed |
| Final Viewer suite at the pinned design | 419 passed, zero failures or skips |
| Independent review | Approved runtime, launcher, arrival/geometry, feeding, held-capacity correction, and all design merges |
| Independent final pen-pose checks | 48 focused Node tests passed |
| Headed synthetic fixture | Both email and desk-drop arrivals, preset variants, aligned tray, and quiet reload passed |
| Actual managed SMTP job | One send, one fresh arrival, one wake per role, and one closed task with report/reply evidence |

These are overlapping test groups, not an additive count of unique tests. Existing Python ResourceWarnings did not fail the gate. The native Hermes recovery harness expectations were updated but were not executed against a verified native Hermes source.

## Actual test-desk result

The initial runtime activation at 06:37 UTC verified isolated test paths and exact process creation identities. It restarted one test monitor supervisor/watcher and the exact test Viewer without signing owner Start/STOP controls.

After the design correction, the final Viewer restart at 08:56:55 UTC used commit `30b4707` and only the identified test Viewer. It did not restart the monitor or sign owner controls. The old waiting feeder was separately stopped through an identity-bound Win32 process handle after confirming zero delivery attempts.

Exactly one managed SMTP job had been acknowledged at 08:23:12 UTC. Its durable batch, `batch-20261130T082312Z-2e176dab`, had waited because the initial capacity calculation counted the three held orders. Recovery preserved the same schedule, generated jobs, original log, and epoch. No second work request or job regeneration occurred.

After the passive Viewer synchronized, the same batch resumed at 08:57:47 UTC. Its original capacity row remains in the log. It recorded exactly one pending/sent attempt and then finished. The generated PO `PO-G7B52F4-01` was independently matched to item `000132`.

| Event | UTC time | Seconds after capture |
| --- | --- | ---: |
| Source mail capture | 08:57:47.960 | 0 |
| Fresh email arrival animation | 08:57:50.412 | 2.452 |
| Intake wake recorded | 08:58:03.491 | 15.531 |
| Worker wake recorded | 08:58:24.167 | 36.207 |
| Viewer shows the active working item | 08:58:52.083 | 64.123 |
| Viewer records completion | 08:59:17.798 | 89.838 |

Wake timestamps are monitor submission records. The later native receipts independently show one attempt per role, both started and terminal/completed, with no delivery uncertainty. Viewer working/completion times are observation times, not claims about exact execution start or finish.

Received rose from 131 to 132 and Completed from 108 to 109. At the final backend check, the inbox was empty, there was no current task, and canonical actionable workload was zero. Task `order-000132` was closed with evidence for:

- `output/receiving-report-PO-G7B52F4-01.md`
- `output/replies/000132.eml`
- `output/receiving-ledger.json`

The reply-sent count rose from 46 to 47. The actual browser captured the current-design email capsule and working paper. The arrival played exactly once; the initial historical snapshot stayed quiet.

### Remaining holds and measurement limits

Orders `000030`, `000065`, and `000080` remain archive-integrity-held. They may still appear in the Viewer's header-based Pending count of three. They are not actionable backlog, and the feeder now correctly permits unrelated valid work. Their source packages were not repaired, deleted, suppressed, or rebound.

This was one real managed SMTP job plus focused tests and synthetic fixture coverage. It was not a repeated ten-minute throughput benchmark. Faster polling reduces scheduling delay; it does not make a long model turn sustain a new job every 15 seconds. Backpressure bounds the managed input rate.

The passive browser recorded zero application page errors and the successful item outcome. Its page closed at 08:59:52.544, after completion had already been recorded, and the observer exited with code 1 before its final teardown screenshot. The cause of that browser/context closure is unknown. The preserved report distinguishes incomplete observer teardown from the completed item; backend records independently confirm the result. No rerun was needed or performed.

## Evidence and commits

Machine-local evidence is under `C:/e8/desk-repair-runtime-evidence/`, including:

- `source-provenance.json` and `current-viewer-activation.json`.
- The original managed-job receipt, follow-up snapshots, and `actual-job-result.json`.
- `browser/final-current-design/runtime-report.json`, baseline, email-arrival, and working screenshots.

The final synthetic fixture is under `C:/e8/viewer-36db846-merge-evidence/`; later imported pose changes were separately reviewed and tested, and the final actual working screenshot covers the pinned pose. An earlier comparison screenshot taken from a moving upstream worktree is not treated as a pinned baseline.

Principal local repair commits:

- `3084be8`: shorter polling and open-task pause refusal.
- `06ecc91`: truthful launcher readiness.
- `f0a31e4`: live receipt events, multi-packet cues, and shared intake geometry.
- `ddd3f4d`: durable test controls, cancellation, and bounded feeding.
- `f77db15`: capacity release for canonically held local archives.
- `69b9330`, `e65b4ea`, `016a136`, `f376658`, and `30b4707`: preservation of current design and concurrent launcher ancestry.

The tested code is locally integrated. Native closeout records and this evidence note accompany the work branch. Publication and repair of the three held source packages remain outside this delivery.
