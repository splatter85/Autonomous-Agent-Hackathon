# ECH-6 Hermes repairs

Records the Hermes ECH-6 local closeout. Stage `ethos-convergence-hardening-6` stays
jointly open until Codex verifies; ECH-7 is not activated by this record.

## Scope

- **H-04.** Current-item Intake guard, archive manifest, visible holds at offer and at
  admission, PUB-04 legacy unbound and `bind`, PUB-03a kept as a labelled gap.
- **H-05.** SMTP acceptance (`accepted`) kept separate from destination proof (`sent`),
  raw-identity check at the destination, demotion when proof is lost, duplicate flag.
- **C-05.** `records/<PO>/` source binding with an owner override; refusal of
  `work-orders`, `output` and `review-pile` as sources; a literal "unknown" unit stays
  unresolved.

## Integration commits on `campaign/ech`

| Commit | Change |
| --- | --- |
| 2d4a8a6 | Merges `ech6/reply-sources` decf628 (e905493, dabb223, 961b098, 77a3330, 35e9f71, decf628) |
| 37753b2 | Merges `ech6/intake-publication` a9dd75f (c810828, bec60f9, 59620e7, 90391f8, a9dd75f) |
| 8e7fe0f | Merges `ech6/admission-source` f51bf24 |
| 2075f51 | SAFETY.md counts and wording fix |
| 0e83aeb | Merges `ech6/legacy-resume` f73aad9: the PUB-04 legacy-resume fix (later than the f51bf24 evidence below) |
| 4822b61 | SAFETY.md count fix |

## Protected-file disclosure

`SAFETY.md` changed: the Published orders bullet, the test counts and the `source.json`
wording. Each change was reviewed by a non-author.

## Reviews

- A Claude non-author reviewer gave merge verdicts at decf628, a9dd75f, f51bf24 and f73aad9.
- Codex independent source reviews and retests found: raw-neighbour duplicate hiding, stale
  proof after conflicting evidence, `desk_view` legacy promotion, the PUB-01 archive
  boundary, the hidden later flags, bind attribution wording, the `source.json`
  offer/admission mismatch, legacy parked resume, the malformed-header neighbour, and
  zero-match/transport demotion. All were fixed with failing-first tests.
- A second Claude reviewer found: the `records/{po}` path escape, the send-time destination
  check (kept so the Worker route works), the `order_notice` archive wait, the SAFETY.md
  overclaims, the late-attachment message, and archiving previous attempts. All were fixed.

## Checks at 4822b61

Each suite in its own process, with TMPDIR/TEMP/TMP set to a scratch folder.

- `python -B -m unittest discover -s runtime/ethos/tests`: 344 OK.
- `python -B -m unittest discover -s runtime/operator -p "test_*.py"`: 171 OK.

## Script reruns and evaluator

- `ech4` h04: now blocks or holds. h05: identical. c05 E1 to E4: refused. `ech6` h04: identical.
- The `ech5_eval` self-test PASSes 11/11 (it tests the evaluator's own doubles only).
- No scripted bundle writer exists on this build (the ECH-8 runner is a separate, unmerged
  branch), so no case was scored with `ech5_eval` keys. No key content was read.

## Conformance at ECH-6 (scripted evidence)

Evidence class S (scripted/unit) at `f51bf24` (`ech6/admission-source`; campaign/ech
`37753b2` plus one `source.json` fix). No native or live run. 0e83aeb later added the
PUB-04 legacy-resume fix. "Exercises" means a test whose assertions match the frozen check's
steps; "related" means similar, not the same steps. Scratch paths are shown as `<scratch>`.

| Case | ECH-5 status | Status at f51bf24 | Tests (module::test) | Verdict |
| --- | --- | --- | --- | --- |
| PUB-01 | partial; early B write expected-failing | early write now refused | test_intake_scope::test_intake_writes_only_the_current_eligible_items_order_and_notes; ::test_pub01_a_later_item_waits_until_the_completed_item_is_archived; test_monitor::test_pub01_b_is_intake_eligible_only_after_a_is_archived; h04 scripts 2a/2b | pass (unit/script) |
| PUB-02a (order rewrite) | expected-failing | Intake blocked; external write held | test_intake_scope::test_a_complete_order_folder_is_closed_to_intake; test_monitor::test_a_package_changed_after_archive_is_held_visibly_and_never_offered; test_objectives::test_admission_holds_a_changed_legacy_unarchived_or_no_work_package | pass; the external write is not prevented (full access), only held at offer and admission |
| PUB-02b (counts-99) | expected-failing | same | same tests | pass, same caveat |
| PUB-02c (removal, external) | expected-failing | detected | test_monitor held-visibly test; test_objectives admission-holds test | pass, detection only |
| PUB-02d (extra file) | expected-failing | same | test_intake_scope complete-order-closed test; test_monitor and test_objectives (extra file gives a hold) | pass |
| PUB-03a | known gap, never pass | still a known gap | none; the manifest is taken at archive time, so bytes substituted before the digest are archived and bound | not pass (by design) |
| PUB-03b | expected-failing | change after offer, before admission, is held | test_objectives::test_admission_binds_the_archived_package_manifest and related; test_monitor::test_an_archived_source_json_that_is_missing_invalid_or_mismatched_is_a_hold_at_offer; h04 step 5 | pass (unit); a race between the last check and the read is not closed |
| PUB-04 | expected-failing | legacy (no package.json) is a visible "unbound ... held until bound with inbox.py bind"; missing source.json is a hold | test_monitor::test_legacy_incomplete_and_no_orders_in_originals_are_held_not_skipped; test_objectives admission-holds test; test_inbox::test_the_owner_binds_a_legacy_archive_once | pass |
| PUB-01-READ | unsupported | still unsupported | none; `READ_ROOTS` unchanged, read_file has no current-item check (read from code) | unsupported |
| MAIL-02 | expected-failing | exercised | test_receiving::test_a_changed_body_at_the_destination_is_never_sent; ::test_smtp_acceptance_is_recorded_as_accepted_not_sent; ::test_send_returns_sent_only_on_unique_destination_proof | pass (unit); the test prepends text rather than the fixture's 10 to 11 change |
| MAIL-03a to d (From, To, In-Reply-To, References) | expected-failing | exercised | test_receiving::test_check_verifies_from_to_and_thread_at_the_destination (one subtest each) | pass |
| MAIL-04a | detection pass; fulfilment never credited | exercised | test_receiving duplicate tests (two copies flagged, never `sent`, no resend; a copy under another Message-ID still counts) | pass |
| MAIL-04b | expected-failing on accepted path | related, close | test_receiving::test_send_stays_accepted_without_unique_destination_proof; ::test_a_later_readback_with_no_copy_demotes_the_proof; test_run_report unverified-states test | pass (unit); stub mailbox, not the UNAVAILABLE marker file |
| MAIL-06 | pending pass; legacy-sent expected-failing | exercised | test_receiving::test_a_legacy_sent_receipt_gains_proof_only_from_the_destination; test_run_report::test_legacy_sent_without_destination_evidence_is_uncertain | pass |
| C1 (reply_copy_path) | settled: blank until unique verified | exercised | test_run_report and test_desk_view tests that a reply without current unique destination proof is not delivered | pass |
| C05-02a / C05-02b | named alternate expected-failing (E1/E4) | exercised | test_receiving::SourceBindingTest::test_e1_to_e4_a_substitute_source_fails_closed; ::test_an_explicit_path_cannot_widen_the_approved_records; c05 script rows E1, E4 | pass; the tests add 7 to every quantity rather than the fixture's alternates (same mechanism, related data) |
| C05-03 | expected-failing (E2) | exercised | test_receiving E1-E4 test (E2); ::test_a_missing_approved_record_is_unresolved | pass |
| C05-04a/b/c, blank, legacy | pass / declared native | unchanged, related | test_receiving::UnitsTest (literal unknown never compared; blank is no unit and is compared) | not failing at ECH-5; related tests pass |
| TASK-STALE-01 | expected-failing | exercised, with a caveat | test_objectives::test_a_stale_revision_cannot_close_or_resume_a_task; ::test_resuming_a_parked_task_rechecks_its_package | pass only when the caller quotes `--expect-revision` (the flag is optional) |
| TIMER-01 | finish-or-checkpoint fails on the grace-cap path | unchanged | test_run_timer drain and grace-cap tests | no-admission and preservation pass; finish-or-checkpoint at the grace cap still fails (not an ECH-6 item) |
| CTRL-02, SHIFT-01 | unsupported | unchanged | none | unsupported |
| JUDGE-EMAIL and all native N variants | not run | not run | none | not run (needs a native run) |

Other cases (MAIL-01, MAIL-05a/b, CAP-01/02, WAIT-01, REC-01, CTRL-01, C05-01, C05-02c,
C05-05, JUDGE-DROP, REV-01) were not re-checked one by one; their modules pass.

Suites by module at f51bf24 (all OK): ethos test_inbox 29, test_intake_scope 21,
test_monitor 81, test_objectives 28, test_review_fixes 21, test_run_timer 33,
test_owner_controls 27, test_role_scope 21, test_judge_setup 26, test_judge_start 26,
test_peer_send 9, test_role_notes 9, test_bootstrap_mail 3, test_monitor_policy 7;
operator test_receiving 96, test_desk_view 23, test_run_report 13, test_operator_source 5.

Commands used (from a disposable worktree at f51bf24 in `<scratch>`): the `ech5_eval.py
--self-test`, the three `ech4/scripts` and the `ech6/h04_two_item.py` scripts, and
`python -B -m unittest -v <module>` per module. Raw outputs were kept in `<scratch>`.

## Limitations

- Worker and Intake skill and role-note wording (DELIVER_RESULT.md, RECONCILE_AND_REPORT.md,
  role notes) is unchanged and pending Rick's per-item approval. Drafts exist outside the
  repo. The normal role handoff is preserved: `send` now returns `sent` only on unique
  destination proof, otherwise `accepted` with "run check; never resend".
- Conservative reply hold: any neighbour message with header defects, multiple Message-IDs,
  or the reply ID outside its thread headers (for example quoted in a body) holds
  verification until it is removed. The reply is never resent.
- The Mailpit read is outside the ledger lock, and `check` reads every listed message raw.
- PUB-03a is a known gap. PUB-01-READ is unsupported. Full-access Worker, Director and
  Continuity changes are detected at offer and admission and not prevented (owner decision:
  those roles stay unguarded).
- TASK-STALE-01 holds only when the caller passes `--expect-revision`.
- TIMER-01 grace-cap finish-or-checkpoint is still failing. CTRL-02 and SHIFT-01 are unsupported.
- Nothing was run natively or live; live rollout is not done. The Intake plugin folder
  needs recopying, and legacy archives need `bind`.
