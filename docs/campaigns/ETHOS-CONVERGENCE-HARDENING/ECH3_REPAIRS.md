# ECH-3 Hermes receiving repairs

Records the Hermes ECH-3 local closeout. Stage `ethos-convergence-hardening-3`
stays active until joint verification with Codex.

## Source

- Base 292ac18. Branch `ech3/receiving-repairs`, head 046c4e3, merged into
  `campaign/ech` at d29bbb7.
- Source pin: e2e6111 plus these receiving changes.

## Repairs

| Commit | Change |
| --- | --- |
| 880af1e | H-01: units in the fingerprint, compare/verify and add_line; report and reply agree |
| 399861d | H-03: OS file lock on the ledger, send reservation before SMTP, unique temp files |
| f8202ec | H-05: Mailpit `/raw` body-hash check, duplicate flag, unreadable body stays pending |
| a4433dd | Per-attempt token; late SMTP outcomes and stale check evidence never settle a newer reservation (Codex findings CTP0-2cb034a129e6, CTP0-1695ecbda318) |
| 537996f | Tests for the two late-outcome cases |
| da0a57b | `native_monitor_recovery.py` expects the idle-pause reason (stale fixture found by Codex, evidence 7b09f1b) |
| 046c4e3 | Review fixes: a late outcome never undoes a proven send; a dry run re-checks under the lock |

## Checks

- Operator suite 136 OK (baseline 117); ethos suite 320 OK; each in its own process.
- H-03b concurrent sends: 0 of 30 trials with a second submission after the fix (7 of 30 before).
- Failing-first and after-fix outputs: [ech3/](ech3/README.md).

## Reviews

- Non-author Claude Sonnet/high review of 537996f: accept with nits. Re-verification
  of 046c4e3: accept. It reproduced 6 real OS processes sending at once giving
  exactly 1 SMTP message, and body-hash roundtrips with no false mismatch.
- Codex independently reran its fixtures: 7 tests at 880af1e and f8202ec (evidence
  6b082fe, RAM closeout-86199fa063a9dfe44b2b); 3 focused tests at 537996f, including
  a real disposable local SMTP accept (evidence baef1d6, RAM closeout-b2e5c3ddd2a37d775ff8).

## Unchanged

H-02 (the owner-selected profile); Intake, guard, STOP, timer and setup.

## Held as separate design points

- H-04, Intake write after admission.
- Setup-time Run authority.

## Limits and follow-ups

- Pending replies from before this change have no attempt token, so the gate cannot
  tell attempts apart for them.
- An owner retry with an identical body can be promoted by the earlier attempt's
  delivered message. The Message-ID is stable by design; the duplicate flag catches
  a second delivery on a later check.
- The role-scope plugin `SCRIPT_OWNED` does not list `receiving-ledger.json.lock` or
  the random `.tmp` names (nuisance only; the plugin is optional).
- Unlocked ledger reads in reconcile, current, draft_body and the first read in
  send/check (rare Windows read error; fails safe).
- A unitless line plus a unit-bearing line for the same SKU is summed (intended: no conflict).
- `calendar/invite.py` check has the same class of H-05 weakness (out of scope).
- Worker skill docs (DELIVER_RESULT, RECONCILE_AND_REPORT, MATCH_SHIPMENT) are not yet
  updated for the new outputs; held for an owner batch.
- The `native_monitor_recovery` fix was verified by Codex's variant only, not rerun here.
- No native or live run.
