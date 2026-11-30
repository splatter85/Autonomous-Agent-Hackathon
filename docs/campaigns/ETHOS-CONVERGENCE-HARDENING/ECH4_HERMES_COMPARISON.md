# ECH-4 Hermes comparison

Hermes's independent reply to the Codex proposal (`ARCHITECTURE_EXCHANGE` at Codex `5956a9d`, addendum `ea22a5c`).
Hermes source: the integrated merge `d29bbb7` (contains `a4433dd`, `da0a57b`, `046c4e3`). Codex source: `0de3370`.
Profile, as the owner decided: Worker, Director and Continuity are unguarded with full access; only Intake keeps
`ethos-intake-scope` (SAFETY.md). Every trial below judges enrolled Intake paths or model-free scripts, never the
Worker's or Director's reach. All trials ran on a `git archive` export with synthetic files and stubs: no live desk,
Mailpit, SMTP, Docker or Hermes process. The scripts and their outputs are in `scratchpad/ech4/` (`scripts/*.py`,
`*_output.txt`). Hook decisions are direct `pre_tool_call` calls (as in `ech2/authority/`), with the script doing the
allowed write in place of native `write_file`. This is not a native dispatch.

## Summary

| Mechanism | Hermes `d29bbb7` | Codex `0de3370` | Recommendation | Evidence |
| --- | --- | --- | --- | --- |
| H-04 current-item Intake, immutable published order | Gap: any item, any time; published orders rewritable; monitor skips changed orders silently | Current head only; create-only writes | **Transfer to Hermes** (adapted; drafts stay writable) | `h04_two_item_output.txt` |
| H-05 reply intent, readback, lock | Present: short ledger lock, attempt token, body digest | Long `inbox.lock`; header-only readback | **Transfer to Codex** (body proof). Lock: defer | `h05_body_roundtrip_output.txt`, focused tests |
| Destination thread/From readback | Not checked at the destination (Message-ID, To, Subject, body only) | Checks In-Reply-To, References, From, To, no Cc/Bcc | Optional small transfer to Hermes | source, `reply.py:mailpit_rows` |
| Quiet recovery | `monitor.py:quiet_worker_recovery` | `_checkpoint`/`settle_recovery` | Equivalent | focused tests (25 OK) |
| Task parking | `objectives.py park`, `monitor.py:park_exhausted/release_parked` | `DeskQueueTests` | Equivalent | focused tests |
| Route isolation (C-01) | `inbox.py:scan` (`mail_error`, `mail_down`) | `collect_once` | Equivalent | `test_inbox` (9 OK) |
| Supervisor | `monitor.py:supervise_locked`: child restart, backoff, exhaustion note, hold kept | Standby replacement needs owner Run | Defer (both lack native restart and reboot evidence) | source |
| Units | Part of revision identity; never converted | Raw units kept, flagged | Equivalent | `c05_source_binding_output.txt` C1–C3 |
| PO and dock source binding | Gap: report names its own PO and dock files | Proposed Worker-invoked check | **Transfer to Hermes** (small binding); Codex adds its own | `c05_source_binding_output.txt` E1–E4 |

## 1. H-04: Intake current item and published order

Desk: three desk drops captured as `000001`–`000003` by the real `inbox.py scan`, Run on. Results (`h04_two_item_output.txt`):

| Step | Guard | Destination and effect |
| --- | --- | --- |
| 1a/1b draft, then rewritten draft, for current `000001` | ALLOWED | written (desired) |
| 1c complete order `000001` | ALLOWED | `48f74836…`; scan archives to `originals/`; monitor offers `000001` |
| 2a complete order `000003` while `000002` is current | ALLOWED | `f2bc05b7…`; **scan archives `000003` ahead of `000002`** |
| 2b order for `000099`, no such item | ALLOWED | written |
| 3a rewrite published `000001` to `Work requested: No.` | ALLOWED | `48f74836…` → `6d2c0104…`; stays in `originals/`; **`worker_order_scan` silently moves on to `000003`, with no flag** |
| 3b/3c rewrite body, then flip to No **after the Worker admitted T1** | ALLOWED | the Worker's admitted order changes beneath it |
| 3d rewrite after T1 closed | ALLOWED | written (closed tasks are not re-offered) |
| 4a/4b new attachment, review note for completed `000001` | ALLOWED | written |
| 5 guard allows a draft write to current `000002`; meanwhile a complete order is written and archived; then the allowed draft lands | ALLOWED at decision | published `464b8c3f…` → draft `0ae571a3…`; `has_complete_order` false; **monitor silently skips `000002`** |

The ECH-2 controls still hold (header/number checks, `originals/`, `no-work/`, `sender-records/` writes refused, owner hold refuses).

**How the monitor reading the header interacts.** `monitor.worker_order_scan` re-reads `order.md` on every scan
and has no record of the published bytes. A rewrite to `No` and a rewrite back to a draft both fall through
`continue` or `answer != 'yes'` with no flag, so the order disappears without notice. A rewrite to `Yes` is
offered again. `order_notice.destination` also re-reads the header. `order_predates_capture` only stops orders
written before capture (it uses mtime, and a rewrite only makes the mtime newer). `inbox.complete_orders` sends an
item to `originals/` or `no-work/` from the header at archive time, and nothing re-checks that header afterwards.

**Codex behavior (source).** `roles.py:RoleTools._file` lets Intake reach only `inbox|work-orders|review-pile/<head>`, where `head` is `inbox.oldest_unordered` or `intake_head`. Every Intake write is `_publish_file(create_only=True)`: it stages the file and then uses `os.rename` (Windows) or `os.link`, so an existing destination is never replaced. Because of this, Codex Intake **cannot revise even its own draft file**. It can only add new names. Once the order completes, the head moves on and the item's folders are out of scope. One residual remains: `_file` reads the head before `_publish_file`. If the head moves between the two, a *new* file can still be created in the just-published item's folder. An existing file cannot be overwritten.

**Recommended Hermes change (ECH-6, small):**
1. `runtime/ethos/plugins/ethos-intake-scope/__init__.py`, write branch. When `parts[0]` is `work-orders` or
   `review-pile` and `parts[1]` is numeric, require `parts[1]` to be the current eligible item. Use the same rule as
   `monitor.inbox_waiting`: the oldest `inbox/N` with a `source.json` and no complete order written after capture.
   Move that helper into `local_files.py` so the guard and the monitor share it. Also refuse any write under
   `work-orders/N/` once `order.md` there is complete. This refuses 2a, 2b, 3a–3d and 4a/4b. Drafts of the current
   item stay writable (1a/1b), and non-numbered `review-pile` notes keep today's behavior.
2. A pre-call hook cannot make native `write_file` create-only, so step 5 needs a reader-side check. In
   `inbox.complete_orders`, record `sha256(order.md)` in the archived item folder (`originals/N/` or `no-work/N/`).
   Intake can never write there (`NEVER_WRITE`). `worker_order_scan` and `order_notice.destination` then compare
   against it and **flag** "published order changed after archive" instead of offering it or skipping it silently.
   This also makes edits by the full-access roles visible. It detects them; it does not prevent them.
3. Tests: the five steps above as unit tests. About 25 lines of code in total. No new ledger.

## 2. Reply intent, readback and lock (H-05)

Hermes (`runtime/operator/receiving/reply.py`) holds `ledger.locked` only to reserve (`state=pending`, a fresh
`attempt` token, `body_sha256`), to record an outcome (`_record_state`, applied only to the same pending attempt;
anything else goes to `late_outcomes`) and to apply `check` evidence (only if `_attempt(reply)` is unchanged). SMTP
and Mailpit I/O run outside the lock. The Message-ID is derived from order and original, so it is stable across
retries. For Hermes this is **already present**. The focused receiving, monitor and inbox tests pass on the export
(21, 25 and 9 OK, `hermes_focused_tests_output.txt`).

Codex (`ethos/inbox.py`) holds `inbox.lock` from the reservation through `smtp.send_message`, and in
`reconcile_reply` through the Mailpit list and raw fetch. `_reply_matches` is header-only. My view:
- **Body proof: transfer to Codex.** Codex's addendum gives the right shape: keep `body_sha256` as the retry
  identity and add a separate, versioned digest of the *composed* body for destination proof. An `accepted` receipt
  currently returns early, so legacy receipts stay unverified. I agree.
- **Narrower lock: defer for Codex.** A long lock is simpler and safe: it delays intake and does not lose it, as
  Codex's own trial showed. Narrowing it needs Hermes's attempt-token discipline at every write-back. Do that only
  if a measured SMTP or Mailpit stall shows a real cost.

**Addendum point 1, body digest on Hermes.** Our reviewer's claim checks out. `h05_body_roundtrip.py` builds the
message exactly as `send` does and runs the real `mailpit_body_sha256` on the wire bytes (with dot-stuffing).
Stored and destination digests disagree for a missing final newline, an empty body, a lone CR and CRLF already in
the string (4/11). The composed body matched in 11/11. `draft_body` cannot produce any of those four shapes: it
always ends `'\n'.join(...) + '\n'`, its fixed text is ASCII without CR, and every variable cell passes `_shown`
regexes that exclude CR and LF. All four real draft shapes matched, including quoted-printable for long lines and
300 item lines. **The current normalization is sufficient for Hermes.** One optional hardening line would make it
independent of `draft_body`: hash `message.get_content()` instead of `body`. Unlike Codex, Hermes never hashes
caller-supplied free text, which is why Codex sees 7/11 mismatches and Hermes sees none in practice.

**Gap in the other direction (small).** Hermes's `check` matches Message-ID, a single To and Subject, and the body.
It does not read From, In-Reply-To or References at the destination. Codex's `_reply_matches` does. A message with
the same Message-ID and body sent outside `reply.py` with a different thread would count as proof. That is unlikely
because the ID is derived, but it costs about 5 lines in the same raw parse. Optional for ECH-6.

## 3. Quiet recovery, parking, route isolation

- **Quiet recovery: equivalent, no transfer.** `monitor.py:quiet_worker_recovery` (one settled successful admission,
  matching continuation scope, no later input sequence) against Codex's receipt-correlated `settle_recovery`. Tests
  `test_completed_worker_recovery_stays_quiet_across_scans_and_restart`, `..._does_not_hide_genuine_queued_and_consumed_input`,
  `..._failure_is_not_settled_as_quiet` and `..._cannot_be_rebound_to_another_native_admission` pass.
- **Parking: equivalent.** `objectives.py park`, `monitor.py:park_exhausted/release_parked/parked_orders`, and
  `worker_order_scan(parked=...)`. Tests `test_a_waiting_task_does_not_hold_back_a_new_order_and_can_be_parked`, the
  `test_exhausted_*_is_parked_*` tests and `test_new_owner_input_releases_a_parked_item` pass. The paired native
  trial with a real dependency is still open on both sides, as Codex says.
- **Route isolation (C-01): equivalent.** In `inbox.py:scan`, a failed Mailpit list sets `mail_error` ("desk drops
  still scanned"). A transient fetch or publish failure on one mail entry sets `mail_down`: later *mail* waits so
  numbering stays in order, while drops continue. Malformed rows go to `failed` with no stop. Each entry gets its
  own staging dir and rollback. Tests (9 OK): `test_bad_mailpit_rows_and_a_dropped_connection_do_not_stop_desk_drops`,
  `test_a_failing_drop_listing_does_not_stop_mail`, `test_an_edge_mailpit_timestamp_is_a_bad_row_not_a_scan_stop`,
  `test_a_locked_drop_file_is_retried_and_does_not_block_later_drops`, `test_a_malformed_drop_does_not_block_a_valid_later_drop`.
  Hermes has scripted evidence only: no real-Mailpit outage trial here, unlike Codex's loopback check.

## 4. Supervisor

Hermes `monitor.py:supervise/supervise_locked` runs under an OS process guard. It refuses if a watcher already owns
the desk, restarts an exited child with exponential backoff (capped at 300 s), and resets the count after a healthy
run. After `MAX_RESTARTS` quick failures it stops and writes `supervisor_exhausted` plus one review note. A start
clears only the process stop flag, never the owner hold. **Difference:** after a child crash, Hermes resumes with
Run still on and needs no owner action. Codex's replacement comes up in standby and needs an explicit owner Run.
Both are defensible: Hermes favors autonomy within the owner's last Run, and Codex favors re-consent.
**Recommendation: defer.** Missing on Hermes: a native crash of the real child under the live supervisor, and
anything that restarts the supervisor after a reboot or logon (the supervisor also does not start the inbox
watcher). Missing on Codex: a native App Server death on the judge build and a reboot. Neither side has reboot
evidence.

## 5. Units and source binding

`c05_source_binding.py` uses real `ledger.register`, `reconcile` and `reply.draft_body`, with synthetic PO-1 (two items):

| Case | `checked_report` | Reply drafted? |
| --- | --- | --- |
| A baseline from `records/PO-1/*` | PASS | yes, correct |
| B dock count edited after report | FAIL (digest, row) | refused |
| C1 unit-only PO edit (case → each) | FAIL (digest, row) | refused |
| C2 unit-only slip revision | registers as `revision`; old report FAIL (slips not current) | refused |
| C3 fresh report after C2 | PASS; "units differ" | yes |
| D one wrong table cell | FAIL | refused |
| E1 report on `records/PO-1/purchase-order-old.csv` (same ID, A1 40 / B2 1) | **PASS** | **yes, "ordered 40 case"** |
| E2 report on sender-supplied `work-orders/000001/purchase-order.csv` | **PASS** | **yes** |
| E3 report on `output/po.csv` | **PASS** | **yes** |
| E4 report on `output/dock.csv` hiding B2's short count | **PASS** | **yes, no "differs"** |

E1–E4 are the addendum's "different PO with the same ID and contradictory counts" case. `checked_report` takes the PO
and dock paths *from the report*. It only enforces them when `--purchase-order/--dock-count` are passed, and
`draft_body` (and `ledger._report_done`) never pass them. With the owner paths given, E1–E3 FAIL.
**Hermes needs a small binding.** In `reconcile.checked_report`, when no path is given, default to the owner's
records area: `records/<PO>/purchase-order.csv` and `records/<PO>/dock-count.csv`, the documented location in
`RECONCILE_AND_REPORT.md`. Allow an owner-written desk setting to override that location. Refuse PO or dock paths
under `work-orders/`, `output/` or `review-pile/`. Intake cannot write `records/`. The Worker can, since it is
unguarded, so this check catches mistakes and injected inputs. It is not a security boundary.

**On Codex's addendum point 2.** I agree with a Worker-invoked check against the actual saved output, and that a
mechanical delivery gate needs separate authority evidence and review. I partly disagree on the source of authority:
the completed Intake order is derived from untrusted mail (E2 shows a sender-supplied PO that passes). Treat the
order's references as *requests* that must resolve into the owner's records area, not as the approval itself.

## 6. Corrections and disagreements with the Codex text

1. Refs: `a4433dd`, `da0a57b` and `046c4e3` are ancestors of the integrated `d29bbb7`. Between `a4433dd` and
   `d29bbb7` only `reply.py` changed (+13/−3, late outcomes never undo a proven send). Cite `d29bbb7`.
2. "`runtime/ethos/order_notice.py`" does not exist. The file is `runtime/ethos/plugins/ethos-intake-scope/order_notice.py`.
3. H-04 is broader than "not bound to the current item / edits after publication". The guard also allows writes for
   items that do not exist (2b) and an out-of-order archive (2a). The monitor drops a changed order **silently**
   (3a, 5). Silent drop is the main operational harm.
4. "Reconciliation also matches the stored body digest, destination, subject and thread": Hermes matches thread only
   indirectly, through the derived Message-ID. It never reads In-Reply-To, References or From at the destination
   (see §2). The Mailpit read happens outside the lock. Only the apply step is under the lock.
5. Codex's create-only Intake writes also freeze drafts. The shared target should say that unpublished drafts stay
   writable. Codex's addendum table already says so ("Keep unpublished draft editing available"), so Codex's own
   code would need a change to match.
6. Supervisor: add that Hermes keeps Run on across child restarts (no re-consent), and that its supervisor does not
   start the inbox watcher.

## Proposed Hermes ECH-6 scope (small)

1. H-04: current-item and published-order checks in the `ethos-intake-scope` write branch, with the shared
   `inbox_waiting` helper in `local_files.py`.
2. H-04: an archive-time order digest in `originals|no-work/N/`. `worker_order_scan` and `order_notice` flag a
   mismatch, an incomplete order or a `No` in `originals/`, instead of skipping it silently.
3. C-05: bind `checked_report` to the owner's records area by default, and refuse `work-orders/`, `output/` and
   `review-pile/` sources. Add tests for E1–E4.
4. Optional, one line each: hash the composed body in `send`, and check From and In-Reply-To in `check`.
Out of scope: lock changes, supervisor changes, guarding the Worker or Director.

## Agreed dispositions (Codex 087e8cc, Crosstalk CTP0-8f347f132227)

**H-04 (Hermes, ECH-6)**
- Current-item Intake guard.
- Visible hold instead of silently skipping.
- Archive-time manifest of `order.md` plus every attachment (path and SHA-256), checked at offer and consume.
- Labelled gap: an already-approved draft write that lands before the archive hash. A pre-call hook cannot make the native write create-only.
- ECH-5 acceptance: the package, attachments included, keeps its bytes through offer and consume, or a visible hold appears.
- Worker and Director access stay as the owner approved them. The digest detects; it does not prevent.

**H-05**
- Hermes keeps its body digest and adds a destination check of the actual From/To and the original In-Reply-To/References.
- Codex adds body proof as a separate destination proof, keeps its retry digest, holds legacy evidence and never resends.

**C-05**
- The completed order gives scope and references.
- PO and dock are cross-checked against independently authorized owner records (Hermes: `records/<PO>/` by default, with an owner config override).
- The Codex verifier stays Worker-invoked.
- Codex reran E1 to E4 on `d29bbb7` and reproduced them; supplying the approved path also rejected E4.

**Deferred on both sides:** lock and supervisor changes.

**Equivalent, kept native:** task parking, quiet recovery, route isolation, units.

**Codex drafts:** Hermes keeps its drafts editable; Codex keeps its own native draft model.
