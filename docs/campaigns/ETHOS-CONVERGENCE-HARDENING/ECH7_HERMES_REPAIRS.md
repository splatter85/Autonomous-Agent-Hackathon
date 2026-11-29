# ECH-7 Hermes repairs and cross-review

Records the Hermes ECH-7 local closeout. Stage `ethos-convergence-hardening-7` stays
active until Codex's master marks it jointly complete.

## Source

`campaign/ech` at `0f4704a2c3dae04f727155cc4da7121d2871359e`. Each repair below was merged
after a non-author review.

## Repairs from Codex's review of Hermes 4822b61

| Commit | Change |
| --- | --- |
| 3acab64 | Merges `ech7/stop-admission` 8c1fc59 (STOP admission): `set_task` refuses a new task, a new order, an order switch or a resume once the record shows the owner hold. A same-task checkpoint, a park and a close are still allowed. |
| fa1dd11 | Merges `ech7/reply-endpoint` dd7d5c5 (endpoint demotion): a broken `mail.json` demotes a proof, and `check` states the current proof. |
| 0f4704a | Merges `ech7/settled-delivered` (e640c15, 835a996, df01645, cac574d, ed4a66e) (settled-delivered), below. |
| fd5a5e2 | Merges `ech8/runner` c2ae5db (ECH-8 runner). Builds only; nothing native has run. |
| 6eff6e7 | Mirrors the planned ECH-9 receiving-core pilot on the board. Planned only. |

Settled-delivered, in plain words:

- Once any copy of an attempt is proven delivered, nothing is resent, whatever the overall
  status. A durable `proven_delivery` record blocks both settle and send.
- A proven copy next to a mismatched or unreadable one returns the reply to `accepted`,
  still unverified.
- Zero proven copies with an unknown or mismatch result records `release_contested`, which
  reports uncertain until the owner settles again.
- A retry after an owner release reads the destination first.
- `found` is null on mismatch or unknown, and a new `proven` count is added.

## Hermes cross-review of Codex ECH-6

Hermes reviewed Codex `69de378` read-only, on real Mailpit with scripted mutations, then read
back the repairs at `ae38182`. Findings, in short:

- **M1 (material).** The recorded body proof was computed from different bytes than smtplib
  sent: any reply line starting with "From " became ">From ", so the reply could never verify
  (safe direction: no false "sent", no resend). A sweep of 15 bodies on real Mailpit found
  only that class failing.
- **m1.** One unclassifiable neighbour message (for example a Message-ID without an "@",
  two Message-IDs, no From) holds reply verification for the whole desk, and an inbound
  sender can cause it. Fail-closed by design; a narrowing was tested in scratch.
- **m2.** The in-repo tests did not isolate three of the four header mutations (code was correct).
- **m3.** The C-05 verifier takes source paths from the command line and prints no hashes.
- **m4.** The known Intake race between the head check and the write (PUB-03a class).
- Notes covered PUB-01 eligibility, a second copy under another Message-ID, Subject outside
  proof, run-report state collapse, lock contention and RCPT refusal.

Readback at `ae38182`: every repair holds. M1 is closed on real Mailpit with 15 bodies. The
neighbour hold and the m4/PUB-03a race are disclosed, not fixed. The full reports are kept
outside the repo.

## Opposite-host readbacks

- Codex independently verified `cac574d` and then the integrated `0f4704a`: export SHA-256
  `314a11313c3ba15742380c7dba5e108f229c0c4db9076e3af18b019b45eaee55`, 4 focused tests passed.
  Crosstalk refs CTP0-6e3e6641cef8 and CTP0-0213a6133c89.
- Hermes verified the Codex ECH-7 closeout `8c9e7fa` (runtime `ae38182`). RAM path
  `RAM/record-785cebcf...285b.json`, raw SHA-256
  `df285ef13d2dc21d78e26dd7f48a84d511c834c206f8b2258d8e34fb9d9ac4cc`, recomputed from
  `git show` and matching.

## Protected-file disclosure

`SAFETY.md` changed: the suite-count sentence (ECH-7 merged: 403 and 193) and the STOP scope
wording ("once the record shows the hold"; no order switch). The edit is byte-safe (CRLF kept).

## Checks at 0f4704a

Python 3.14, each suite in its own process.

- `python -B -m unittest discover -s runtime/ethos/tests`: 403 OK.
- `python -B -m unittest discover -s runtime/operator -p "test_*.py"`: 193 OK.

## Limitations

- A copy arriving between the retry's own read and the transport is not caught.
- A retry after an owner release needs a Mailpit.
- An inbound unclassifiable neighbour holds verification, with no owner override. Fail-closed.
- `calendar/invite.py` does not have the accepted-versus-proven semantics.
- Worker skill-doc wording is still pending Rick; drafts exist outside the repo.
- The ECH-6 limitations still apply ([ECH6_HERMES_REPAIRS.md](ECH6_HERMES_REPAIRS.md)).
- No native run, nothing live, no rollout. Model usage is UNKNOWN.
