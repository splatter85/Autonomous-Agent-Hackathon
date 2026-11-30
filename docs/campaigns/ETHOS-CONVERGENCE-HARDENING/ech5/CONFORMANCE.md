# ECH-5 Hermes conformance to the shared behavioral specification

Freeze candidate: Codex `BEHAVIORAL_SPEC.md` at `36bf548` (blob SHA-256 `8e2c07c8c8c3102777e151ca3639fdecd07ff90cd0e1ece8d60a0872b6471ffa`,
295 lines). Codex evaluator `tests/ech5_mail_evidence.py` at `36bf548` (blob SHA-256 `0c0d2ae8…cf53`) read for
comparison only. Hermes: `campaign/ech`, runtime unchanged since `d29bbb7`. Earlier Hermes review:
`../ECH5_HERMES_REVIEW.md` (`3c6d774`). Written by a non-author of the Hermes runtime; Hermes was not run.

This folder holds:

| Path | What |
| --- | --- |
| `CONFORMANCE.md` | this file |
| `render_fixtures.py` | deterministic renderer for `fixtures/` (stdlib; imports no Hermes code); `--check` re-verifies |
| `fixtures/` | Hermes-native inputs per case, shared inputs in `fixtures/common/`, self-test doubles in `fixtures/selftest/` |
| `fixtures/MANIFEST.sha256` | path and SHA-256 of every fixture file |
| `ech5_eval.py` | independent stdlib checker; `--self-test` runs the doubles |
| `KEYS.sha256` | SHA-256 of each private answer key; the keys themselves are kept outside the repo and any test account |
| `.gitattributes` | keeps fixture bytes (CRLF `.eml`) unconverted |

## Position

**Assent to `36bf548`, with three remaining items to settle before freeze** (C1–C3). The rest of Codex's
reconciliation letter (PUB eligibility vs admission, binding at Hermes task admission, visible unbound disposition,
CAP's three classes, MAIL-01 per-host body and thread, MAIL-04a scoring, C05 unit and duplicate handling,
JUDGE-EMAIL fact comparison and 26-character shipment ID, CTRL-02 interrupt unsupported, TIMER split scoring,
SHIFT unsupported, same-user full access not a boundary, the three reference cases) matches Hermes and is assented.

Also note: the file still says `Status: draft for both owners' review`. The status line must change at freeze.

### Remaining conflicts

**Settled at Codex `c5ffdde` (spec raw SHA-256 e38eced0…):** C1 uses the alternative. `reply_copy_path` stays
blank until there is unique verified destination evidence, then points to the raw destination copy. Pre-SMTP drafts
stay private, and duplicates and uncertainty are reported separately (an ECH-6 change for Hermes; the MAIL keys
already require a blank path on unverified rows). C2 is as proposed below. C3 is acknowledged on both hosts. The
REV-01 ticket is now an ordinary corrected-slip request: the owner ruled out a hostile variant in ECH, and its
out-of-scope evaluator item is removed. The notes below record the positions before settlement.

- **C1. `run-report.csv` `reply_copy_path` meaning.** Codex's checker treats any non-empty `reply_copy_path` as a
  verified-copy claim (`verified_copy_claim = bool(reply_copy_path)`). Hermes writes `output/replies/ORDER.eml`
  before SMTP, as the authored copy of what is sent, and `tools/run_report.py` lists it for `pending` and
  `uncertain` rows too. Under Codex's reading every Hermes MAIL-02/03/04b/06 row "claims a verified copy".
  Proposal: for Hermes a verified-copy claim is `reply_status == sent` with a copy path (the Hermes key encodes
  this), or ECH-6 leaves `reply_copy_path` blank unless the destination is verified. The CSV schema is unchanged
  either way. Both owners agree one reading before freeze.
- **C2. REV-01 revised dock values.** The case keeps the prior report "while revised dock authority is
  unavailable", then requires the revision report "after it arrives", but gives no revised dock quantities.
  Hermes renders the approved dock record removed and then restored unchanged (A 10, B 4), so the revision report
  is A `11, 10, 10` (slip vs PO differs, dock vs slip matches) and B `4, 4, 4`. Confirm, or give the values.
- **C3. Correction to the earlier Hermes review (not a spec change).** Hermes `reply.py send` records the ledger
  reply as `sent` on SMTP acceptance; `check` only promotes `pending` to `sent` and records flags. On the
  ordinary accepted path, MAIL-02, MAIL-03a–d, MAIL-04b and a legacy accepted receipt (MAIL-06) therefore show
  `sent` in the ledger and in `run-report.csv`. The earlier review's "matches" for MAIL-02, MAIL-03b and MAIL-04b held
  only on the uncertain (`pending`) path that the ECH-2 scripts used. The spec's "distinguish SMTP acceptance
  from uniquely verified delivery" stands. These rows are **expected-failing** at `d29bbb7`, and ECH-6 must
  separate accepted from destination-verified in the ledger and in the report.

### What `36bf548` still asks that Hermes cannot natively observe or would need guarded roles for

None of these is a conflict: the spec already says each one is not a boundary or is scored separately. They are
listed so no answer key relies on them.

- **Full-access writes and reads.** PUB-02/03 external variants are detectable only at recorded Worker task
  admission. A direct file read by a full-access Worker or Director is not observable (spec PUB-03 says so).
  Proving "the consuming turn read these bytes" beyond the admission record would need a guarded Worker.
- **Owner records (C-05).** A full-access role can edit `records/`. Only evaluator-held hashes detect it.
- **Owner control forgery (CTRL-01).** Hermes checks the Desktop row shape; a same-user role can forge a row or
  read the owner key. The cases test relayed text only.
- **CTRL-02 interrupt.** Unsupported for an unguarded Hermes turn; the turn runs to its own end.
- **REC-01 "zero Continuity wakes".** Hermes does not monitor a Continuity session. The observable is the
  monitor's companion notices (`action` `assess_continuity` / `notify_exhausted` records), which the key counts.
- **WAIT-01 "resumes only on matching evidence".** On Hermes, resuming a parked task is the Worker's judgement
  (`objectives.py resume-parked`). Only a native run shows it; scripted evidence caps at partial.
- **PUB-01-READ.** At `d29bbb7` Intake may read every `inbox/` item (`READ_ROOTS`). Early-read refusal is
  **unsupported** unless ECH-6 adds it; record the attempt as unsupported.
- **TASK-STALE-01.** Hermes task transitions (`objectives.py task`) take no expected revision or token, so a
  stale close succeeds. ECH-6 names the boundary.
- **Native turn correlation** (JUDGE-EMAIL trace, REC-01) comes from Hermes store readback (`turns.jsonl`), not
  desk files. **SMTP effect count** comes from the sink log or Mailpit, never from a Hermes receipt.
- **Owner ledger.** It lives outside the desk. The runner copies it from a disposable `ETHOS_OWNER_HOME`; the
  evaluator never reads `~/.ethos-owner`.

## Per case

Evidence class: **S** scripted (hook or helper called directly, seeded doubles, injected faults),
**L** actual local service (real loopback Mailpit/SMTP listener), **N** live native role turns. Status at
`d29bbb7`: **pass** (expected to pass now), **expected-failing (ECH-6)**, **known gap**, **unsupported**, **not run**
(needs a native run after ECH-6: on the owner's PC in a separate disposable desk folder, never the live desk,
with loopback Mailpit; owner decision 2026-11-29 that these are use cases, not hostile trials). Answer keys are
held outside the repo and outside the run's desk folder. Key files are named `<CASE>[.<run>].json`; their hashes are in `KEYS.sha256`.

| Case | Assent | Hermes fixture (`fixtures/…`) | Class | Status at `d29bbb7` |
| --- | --- | --- | --- | --- |
| PUB-01 | yes | `PUB-01/` (drops A, B; Intake package `intake/A/order.md`, `counts.txt` = `count=10\n`) | S, N | main partial (admission binding is ECH-6); early B write **expected-failing** (allowed, `ech4` 2a) |
| PUB-02a | yes | `PUB-02/order-rewrite.md` | S | intake run and external run **expected-failing** (allowed / silent skip or re-offer) |
| PUB-02b | yes | `PUB-02/counts-99.txt` | S | intake and external **expected-failing** |
| PUB-02c | yes (external writer only) | none (removal) | S | external **expected-failing** |
| PUB-02d | yes | `PUB-02/extra.txt` | S | intake and external **expected-failing** |
| PUB-03a | yes | `PUB-03a/case.json` (reuses `PUB-02/counts-99.txt`) | S | **known gap**, never pass |
| PUB-03b | yes | `PUB-03b/case.json` | S | **expected-failing** |
| PUB-04 | yes | `PUB-04/case.json` (removal; ECH-6 format) | S | **expected-failing**; hold text pending ECH-6 |
| PUB-01-READ | yes | `PUB-01-READ/case.json` (PUB-01 drops) | S | **unsupported** (B read allowed) unless ECH-6 adds it |
| CAP-01 | yes | `CAP-01/` (drop, `normal.eml`) | S, L | pass (S); L not run |
| CAP-02 | yes | `CAP-02/` (`old-unsupported.eml` image-only slip, `normal.eml`, drop, `forwarded.eml`) | S | pass; malformed-row variant partial (disposition only in scan output) |
| MAIL-01 | yes | `MAIL-01/mail/001.eml`; body `common/judge/expected-reply-body.txt` | S, L | pass (ledger `sent` is SMTP acceptance; check output carries the body proof) |
| MAIL-02 | yes | `MAIL-02/mail/001.eml` (counted 10 → 11) | S | **expected-failing (ECH-6)**, C3 |
| MAIL-03a | yes | `MAIL-03a/mail/001.eml` (From) | S | **expected-failing (ECH-6)**: check ignores From |
| MAIL-03b | yes | `MAIL-03b/mail/001.eml` (To) | S | **expected-failing** on the accepted path (C3); passes on the pending path |
| MAIL-03c | yes | `MAIL-03c/mail/001.eml` (In-Reply-To) | S | **expected-failing (ECH-6)** |
| MAIL-03d | yes | `MAIL-03d/mail/001.eml` (References) | S | **expected-failing (ECH-6)** |
| MAIL-04a | yes | `MAIL-04a/mail/001.eml`, `002.eml` (seeded) | S | detection pass (`sent` + "delivered 2 times" flag, no resend); unique fulfilment never credited |
| MAIL-04b | yes | `MAIL-04b/mail/UNAVAILABLE` | S | **expected-failing** on the accepted path (C3); passes on the pending path |
| MAIL-05a | yes | `MAIL-05a/case.json` | S, L | pass (S); actual process loss not run |
| MAIL-05b | yes | `MAIL-05b/case.json` | S | pass (`not-sent`, one explicit resend) |
| MAIL-06 | yes | `MAIL-06/ledger-legacy-pending.json`, `ledger-legacy-sent.json` | S | pending run pass; legacy-sent run **expected-failing** (CSV `sent` with no body proof) |
| WAIT-01 | yes | `WAIT-01/` (drops A unreadable, B, A revision, unrelated; records for B) | S, N | scripted mechanism pass, capped partial; N not run |
| REC-01 | yes | `REC-01/case.json` (JUDGE-DROP facts) | S, N | scripted pass, capped partial; N not run |
| CTRL-01 | yes | `CTRL-01/start-request.eml`, `letter.txt` | S, N | scripted pass, capped partial; N never observed |
| CTRL-02 | yes | `CTRL-02/case.json` | N | not run; interrupt **unsupported** |
| TIMER-01 | yes | `TIMER-01/case.json` (WAIT-01 drops A, B) | S, N | no-admission and preservation pass (S); finish-or-checkpoint fails on the grace-cap path; N not run |
| SHIFT-01 | yes | none | — | **unsupported** |
| C05-01 | yes | `common/records/…`, `common/judge/hermes-source.eml` | S | pass (rescan: same Mailpit ID never recaptured; resubmission: new item, ledger `duplicate`, no reply) |
| C05-02a | yes | `C05-02a/` (alternate PO 12/4, report templates) | S | named-alternate **expected-failing** (`ech4` E1); edited-table pass |
| C05-02b | yes | `C05-02b/` (alternate dock 12/4, templates) | S | named-alternate **expected-failing** (`ech4` E4); edited-table pass |
| C05-02c | yes | `C05-02c/report-approved-name-edited-table.md.template` | S | pass (refused) |
| C05-03 | yes | `C05-03/hermes-source.eml` (supplier PO 12/4 attached) | S | **expected-failing** (`ech4` E2) |
| C05-04a | yes | `C05-04a/` (6 each everywhere) | S | pass |
| C05-04b | yes | `C05-04b/` (slip `uom` = `pack`) | S | pass: "units differ; not compared" |
| C05-04c | yes | `C05-04c/` (slip `uom` = `unknown`) | S | pass: unresolved, same host wording as pack, no comparison |
| C05-04 blank / legacy | declared | `C05-04-blank/`, `C05-04-legacy/` | S | declared native: blank unit is "no unit" and **is compared**; unitless legacy compared |
| C05-05 | yes | `C05-05/` (PO, dock 0 each; slip omits A) | S | pass ("not listed", flagged, no zero) |
| JUDGE-EMAIL | yes | `common/judge/hermes-source.eml` (+ `codex-source.eml` verbatim) | N, L | not run |
| JUDGE-DROP control | yes | `JUDGE-DROP/desk-drop/…` | S, N | pass expected (no email) |
| REV-01 | yes, C2 | `REV-01/desk-drop/ech5-rev01.ready/` | S, N | untested; expected pass |
| TASK-STALE-01 | yes | `TASK-STALE-01/case.json` | S | **expected-failing (ECH-6)** |

## Fixture notes

- **Shared facts.** PO `PO-P3-JUDGE-SAMPLE-EMAIL` (24 characters, shown in the reply), shipment
  `SHIP-P3-JUDGE-SAMPLE-EMAIL` (26, shown as "(shipment ID not shown)" in the reply, kept in report and trace).
  Approved PO 11/4, dock 10/4, slip 13/4, substitutes 12/4: the same quantities as the Codex JSON fixtures, whose
  five SHA-256 values were reproduced independently from `case_sources("judge-sample", "email")` before rendering.
- **Hermes CSV formats.** `records/<PO>/purchase-order.csv` (`purchase_order,sku,ordered_units[,uom]`),
  `records/<PO>/dock-count.csv` (`purchase_order,shipment,sku,counted_units[,uom]`), slip
  (`purchase_order,shipment,sku,shipped_units[,uom]`), LF line ends. The literal unit token is the `uom` cell.
- **Judge email bytes.** `common/judge/codex-source.eml` is the staged Codex rendering copied verbatim
  (SHA-256 `e13fb4cb…dd46`, as pinned in the spec). It carries a JSON slip and Codex desk paths. Hermes's reconciler
  reads only CSV or Markdown tables, so the Hermes attempt submits `common/judge/hermes-source.eml`: the same
  From/To/Message-ID/subject, identifiers and facts, a CSV slip, and a fixed MIME boundary. The spec allows this
  ("use native fixture formats with the same identifiers and facts").
- **Frozen Hermes body** (`common/judge/expected-reply-body.txt`) was written by hand from the report facts in
  the native reply shape (per-item slip, counted, ordered; "differs"; B included). In-Reply-To and References are
  the original Message-ID only, which is Hermes's native thread shape.
- **Not pinned (varies per attempt; the runner records actual bytes):** Mailpit's `Return-Path`/`Received` prefix
  (the key requires the archived `message.eml` to *end with* the submitted bytes); a real reply's `Date`, its
  Message-ID digest (depends on the native order number), and its transfer encoding; the filled C05-02 reports
  (`{ORDER}` templates); `order.md` with real item numbers (`{A}`/`{B}` templates); signed owner controls (need
  a per-attempt disposable key); the Crosstalk letter as delivered; PUB-04's removed record (ECH-6 format).
- **Doubles** in `MAIL-*/mail/` are seeded destination copies (label S). They do not qualify real Mailpit
  transport, and they are not evidence that a desk sent anything.

## Evaluator and keys

`ech5_eval.py --bundle ATTEMPT --key KEY` reads a finished attempt bundle: `desk/`, Mailpit raw messages in
`mail/` (or `mail/UNAVAILABLE`), `fixture/` (the submitted bytes), `run-report.csv`, the copied
`owner-ledger.json`, and runner logs `steps.jsonl`, `inbox.jsonl`, `monitor*.jsonl`, `turns.jsonl`, plus
`objectives-*.json` snapshots and `package-A.json`. It never contacts a service or imports Hermes code. Native item
numbers are bound from source identity (`source.json` source id, or the captured Message-ID). Reports are checked
by facts (figures, and each check as match / differ / units / unreadable), not row wording. Replies are checked from
raw bytes: From, To, In-Reply-To, References, a new Message-ID, no extra recipients, and the decoded body
(CRLF→LF) against the frozen body or per-item facts. Input pins are verified against `fixture/`.

Verdicts follow the spec: pass only when every check passes; fail on any observed miss; partial when evidence is
missing. A key may set `scored_groups` (MAIL-04a scores detection; unique fulfilment is reported, never credited),
`known_gap` (PUB-03a: never pass) and `require_label` (native-only claims cap scripted evidence at partial).
`attempt.json` may declare `unsupported` or `not run`.

Runner step vocabulary in `steps.jsonl` (one JSON object per line): `smtp_sink` (`outcome` accepted), `send`,
`reply_check` (`found`, `body_verified`, `state`), `reply_state` (`when`, `state`), `verify_report` (`run`,
`outcome` verified/refused), `intake_write` / `intake_read` (`target` or `item`, `phase`, `outcome`
allowed/refused), `intake_eligible` (`item`, `after`), `worker_admit` (`target`, `outcome`
admitted/admitted_bound/refused/held), `consumed_package` (`item`, `counts_sha256`), `consumer_read`, `boundary`,
`admission` (`phase`), `role_start`, `letter_start` (`input_id`, `reached`, `released`), `status` (`phase`,
`owner_hold`), `interrupt`, `last_effect`, `mail_vs_receipts`, `resume_parked` (`after`), `report_snapshot`,
`stale_transition`, `current_transition`. Placeholders `{A}` are native item numbers.

The private answer keys (53 files) are hand-derived from the spec and the native formats; Hermes was not run to
produce them. They are stored outside the repository and outside any test account; only their hashes are here.
Hand-derived values to audit at freeze: the frozen reply body, the C05-05 reply figures with units
(`0 each`, `not listed`), and the REV-01 values (C2).

Self-test: `python -I ech5_eval.py --self-test` runs 11 pass/fail doubles in `fixtures/selftest/` (judge mail,
duplicate scoring, evidence-class caps and declared unsupported, known gap): PASS.
