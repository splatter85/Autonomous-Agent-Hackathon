# ECH-2 Hermes baseline and findings recheck

Document ID: `autonomous-agent-hackathon.doc.ech2-baseline`. Native work ID: `ethos-convergence-hardening-2`.

This records the Hermes side of ECH-2. It was produced on 2026-11-29 by Claude Code (claude-opus-5-5) reviewers working read-only or on disposable fixtures. Nothing native ran and no live desk was touched. Reproduction scripts and their outputs are in [ech2/](ech2/).

## Evidence classes

The classes stay separate. One class never stands in for another.

- **Source-verified (S):** read in source at the baseline, with line numbers.
- **Scripted (T):** a unit test or reproduction script ran against the real source on a disposable fixture. It used fake SMTP and Mailpit stubs, ran on Windows only, on one host. Rates are indicative.
- **Native (N):** observed in a real Hermes session on the current profile. **None exists for any finding.**
- **Unresolved (U):** still open.

## Baseline readback

- Engineering baseline: `e2e6111283b52a4a11ff9691445823747d830bde`, the same as Hermes `origin/main` (checked with `ls-remote`).
- `campaign/ech` adds only records above it: the board, RAM, CHANGELOG, the mirror note and WORK.md. No source changed.
- From `98a512f` to `e2e6111`, only the run timer, the installer, the SAFETY decision and re-review fixes changed. The receiving scripts, `inbox.py` and the plugins did not, so H-01 to H-05 apply unchanged.
- Suites at the baseline: ethos 320 OK, operator 117 OK. `native_monitor_recovery.py` was not run: it needs a Hermes source install, and we could not confirm it touches nothing live.

## Effective profile

- Unguarded Worker, Director and Continuity, with the Intake guard enabled ([SAFETY.md](../../../SAFETY.md), lines 13-40).
- Read-only readback of the live profiles:
  - The default profile's `ethos-role-scope` is **disabled**. Its stale settings block remains, and re-enabling it would re-arm the guard against the live desk.
  - The Intake profile's `ethos-intake-scope` is **enabled**, with `desk_root` set to the live desk and `order_notice` true.

## Candidate separation

- The prepared judge candidates exist only locally: `work/hermes-release-candidate-2` at `529f272` and the orphan `release/orphan-candidate-2` at `38e2226`. Both are built on the older base `2766a13`. The superseded orphan `d5f1c98` is also local only.
- They lack the judge installer, the run timer and the Run-switch/Intake fixes. They are **not the build selection**; the tree to submit is decided in ECH-10 to ECH-12 with Rick's approval.
- The remote has only `main` plus 10 `work/agent-visualizer-*` branches. `campaign/ech` is not on the remote.
- Separation is by convention only: nothing protects remote `main`.
- Secret scan of the 5,317 tracked text files at `e2e6111`: no credential, private key or bearer token found. The `sk-` hits are false positives in image filenames. Two zip files and one json.gz under the visualizer evidence were not content-scanned.
- Privacy exposure, all already public on `origin/main`:
  - the owner's profile path and username in about 98 visualizer evidence files, AGENTS.md and the Agent Visualizer campaign README;
  - a personal author email in the history of all 259 commits.

## Findings disposition

| Finding | Disposition | Evidence class | Evidence (script; source lines) | Unresolved risk |
| --- | --- | --- | --- | --- |
| H-01 units | **REPRODUCED** | S + T | `receiving/h01.py`, `h01d.py`. desk.py:230-233 fingerprint; ledger.py:158,178; reconcile.py:57-76,145,233-237; desk.py:194-206 add_line. 6 PK to 6 EA is treated as a duplicate with no work. 6 PK vs 6 EA "matches". 10 PK vs 1000 EA "short-shipped by 990". `verify_report` returns []. 5 PK + 5 EA sums to 10. The report says "matches" while the drafted reply says the units differ. | Wrong reports and replies on mixed units. N: none. |
| H-02 optional role guard | **Design choice (owner, 2026-11-29)**, plus a latent no-work omission | S + T | `authority/h02_role_scope_noread.py`. enroll.py:106 installs the guard only with `--role-guard`. Plugin line 32 `NO_READ` omits `no-work`, so Worker, Director and Continuity may read no-work even with the guard on. | Only if the optional guard is ever re-enabled. |
| H-03 ledger concurrency | **REPRODUCED**: lost update; concurrent sends 7/30; `.tmp` collision. The crash hold behaves as designed. | S + T | `receiving/h03a-d.py`. reply.py:218 load, 269 transport, 278 save; ledger.py:41-52 has no lock or revision. Concurrent sends: reply.py:230-233, 265-267. 4×200 saves gave 78 OK and 726 PermissionError (desk.py:111-116, fixed `.tmp` name). After a crash, the reply is held pending with no resend. | Duplicate SMTP submissions; lost ledger writes. The owner release has no timeout or stale detection, and there is no regression test. N: none. |
| H-04 Intake order rewrite | **Confirmed Intake design limit** | S + T | `authority/h04_intake_rewrite.py`, with the hook called directly against the real `inbox.py` and `objectives.py`. After admission, Intake may rewrite the published order (body, or flip it to "Work requested: No"), add files, write an order for a nonexistent item, and overwrite review-pile notes. No order hash is pinned at admission. monitor.py:784 re-reads the header. | A Yes→No rewrite silently hides the order. N: none. |
| H-05 reply check | **REPRODUCED** | S + T | `receiving/h05.py`. `body_sha256` is recorded (reply.py:266) and never read. Two exact rows give "sent" with no duplicate flag (reply.py:337-339). Partial matches correctly stay pending. | A wrong body is accepted as sent; duplicates go unflagged. The fix needs Mailpit's message-detail endpoint. N: none. |
| C-01 drops during Mailpit outage | Reference behaviour holds | S + T | `test_inbox`: bad Mailpit rows or a dropped connection do not stop desk drops. | No real Mailpit-down fixture; failures are per scan, with no lasting quarantine. N: none. |
| C-02 monitor recovery | Scripted only | S + T | `test_monitor` recovery cases (27360a2). | Native unproven; STOP during recovery untested. |
| C-03 parking | Scripted only | S + T | A waiting task does not hold a new order; the park/resume slot; the Run-switch test. | No live park/resume; same-identity resume after a dependency is untested end to end. |
| C-04 supervision | Scripted only, partial | S + T | The supervisor gives up; the watcher restarts; exhaustion, parking and companion notices. | Crash, reboot and compaction untested; Director and Continuity are not watched. |
| C-05 | **Partial** | S + T | Overlaps H-01 and H-03. | H-01 units and the H-03 ledger lock remain open. |

## Historical evidence map

The current-profile standard is `e2e6111` with Worker, Director and Continuity unguarded and the Intake guard enabled. **No historical row meets it.** Each row is labelled CFG (guard configuration differs) or PIN (source differs), and none can mark a finding resolved or not reproduced.

- **Shared conditions:** every run used OpenRouter deepseek-v4.1-flash for all roles, with usage UNKNOWN, synthetic data, loopback Mailpit and n=1.
- **Stage 1 S1C-01/02** (989a266): unguarded. PIN stale.
- **Stage 2 OP2-731/732**: unguarded and NL-assisted. PIN stale. The unit factor in 732 was a hand judgement.
- **Stage 3 run 1, S3-MAIL-741:** unguarded, with the runtime pin unknown. The Worker bypassed its skills and sent its own mail. This is the closest analogue to the current profile.
- **Guarded rows, all CFG:**
  - Stage 3 runs 2-7 (743-771);
  - Trap Pack r1 at 77bb9f0: 7 cases run (6 pass, 1 partial), 13 unsupported;
  - Stage 4 runs 801-804 at 8df2015. Their keys were computed by the desk scripts, so the answer key is the implementation itself.
- **Unit counts in SAFETY.md:** self-reported source evidence that needs a non-author rerun.
- **Never observed live at any pin:** owner-typed STOP or start, the run timer, a clean-machine `Setup.cmd --start`, or any unguarded trial after the change.
- **First valid evidence would need:**
  - a failing-first offline reproduction on `e2e6111`;
  - one unguarded native observation per behavioural finding, on a recorded install;
  - usage measured or marked UNKNOWN;
  - an assistance ledger and independent answer keys.

## Who may set or release Run

| State | Set by | Released by |
| --- | --- | --- |
| Owner hold | Owner routes, or any shell running `objectives.py stop` (the ledger adopts it) | Owner start only. A chat start can be forged by a same-user client; a signed start cannot. |
| Role-set Run on | Any enrolled role, via `run --session` | Owner STOP or hold |
| Role rest | Worker pause only | The monitor's `idle_resume`, which never crosses a hold or acts after the deadline |
| Off at setup | Setup | Any shell with `run --owner-input <any text>` (unverified owner text), or any enrolled role |
| Timer expiry | The monitor only | Only a new owner start |
| Monitor `--stop` flag | Monitor | Not an owner hold |

## STOP evidence

- **200 scripted tests OK:** owner_controls 27, run_timer 33, objectives 23, monitor 76, monitor_policy 7, intake_scope 13, review_fixes 21.
- **What they cover:**
  - a role CLI never releases a hold, and the ledger re-asserts it;
  - STOP wins over a crashed or later start, and controls fail closed;
  - relayed text, scripts and letters are rejected, and signed controls are checked.
- **Not tested:**
  - a forged same-user chat start (only the accepted shape was checked);
  - quiescence;
  - STOP during an in-flight turn.
- **Nothing native:** an owner-typed STOP or start has never been observed.

## Notable observations

- An off-at-setup desk can be turned on by any shell running `run --owner-input` with any text, or by any enrolled role.
- Timer expiry closes Intake entirely. This follows from the timer; whether it is intended is untested.
- A Yes→No order rewrite hides the order from the Worker scan (see H-04).

## Codex ECH-2 checkpoint (as reported by Codex; not verified by Hermes)

- Planning commit `9a269d4c544311a25e3431d9240a4bb44711df0b`.
- `BASELINE_EVIDENCE.md` sha256 `c418733a1c32e4e9f6d8c534e688a4b3f137b4e46f8815ac60bc33cc08ff0f99`.
- `CAMPAIGN.md` is now `6c16abc11b4f934cb350533af1d791fda40fa29bbe293a9cbb774fad6f3ff9f4`.
- C-05 is reproduced (equal quantities in incompatible units reported as equal) and overlaps Hermes H-01.
- C-01 now has actual-transport evidence:
  - With a disposable real Mailpit 1.34.0 down, collection refused loopback and did not collect a valid local drop.
  - With Mailpit back up, the drop was captured once as 000001, and a rescan was empty.
  - Evidence commit `f88d1b877e9b74cec6e33d26456bf94a4bd8caf8`, RAM `closeout-96b94e36fc0944e9305d`.
- **Hermes contrast:** Hermes C-01 is the reference behaviour (desk drops continue while Mailpit is down). It is unit-tested only; there is no real-Mailpit-down fixture yet.

## ECH-3 repair candidates

Candidates only. The scope is agreed with Codex in ECH-3.

- **H-01:** carry units through fingerprint, compare, verify and add_line.
- **H-03:** a ledger lock, a revision re-read before save, and a unique temp file per write.
- **H-05:** check the body hash against the Mailpit message, and flag duplicate rows.
- **Intake:** make the order immutable after admission, or check item state, if the owner wants it.
- **Off at setup:** authenticate the run so unverified owner input cannot turn it on.

## Reproduction scripts

The scripts in [ech2/](ech2/) run from this folder and need no live desk.

- **Receiving scripts** import `runtime/operator/receiving` (override with `ECH2_RECEIVING_SRC`). Their desks go under `<system temp>/ech2-desks` (override with `ECH2_DESKS`).
- **Authority scripts** import `runtime/ethos` (override with `ECH2_ETHOS_SRC`) and use system temp, including a temporary owner home. They never use the real owner home.
- **Path changes from the originals:** the hardcoded source paths and the scratch `src/`, `desks/` and `tmp/` folders were replaced by these defaults.
- **Re-runs:** after the change, h01, h02, h04 and run_matrix_probe reproduced their recorded outputs exactly.
- **Not copied:** the copied source files (identical to the baseline) and the desk fixtures.
- **Scrubbing:** absolute user paths in the outputs are replaced with `<scratch>`.
