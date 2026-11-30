# ETHOS Convergence & Hardening (ECH) — Hermes mirror

Document ID: `autonomous-agent-hackathon.doc.ech-mirror`. Native work ID: `ethos-convergence-hardening`.

This is the Hermes mirror of a campaign whose master lives in the Codex contest backup. Hermes does not copy the master text. Read the master; this note only says how Hermes takes part.

## Master and reference

- Master: Codex contest backup repository. Plan commit `f5c4584820fdefed7b569ea695b5d1f646129e28`; board commit `3f5f791f08504d0556acd5efebb6ba62e32b75f8`.
- `docs/campaigns/ETHOS-CONVERGENCE-HARDENING/CAMPAIGN.md` at the plan commit, sha256 `69a9123df35511419ddf5a4e12f91dc75f18dd03b795527a1ea1a72b7cccbff9`.
- `docs/campaigns/ETHOS-CONVERGENCE-HARDENING/REVIEW_REFERENCE.md` at the plan commit, sha256 `10d8df3277e8c32377345f6011d7dcf5daddfd50aa1898c409b86b4bcea79b4d`.

The master owns shared scope and stage order. The twelve stages, ECH-1 to ECH-12, carry the same labels and titles on the [Hermes board](../../WORK_ITEMS.md). The optional portable dashboard sits inside ECH-12, last, only if time allows; it is not a separate stage.

## Who owns what

- Codex owns the Codex implementation and the master plan.
- Claude Code owns the Hermes implementation, this mirror, and Hermes status, evidence, Git, closeouts and RAM.
- Each side files its own closeout and RAM record. Neither copies the other's records or attribution, and neither closes the other's work from a message.

## Where Hermes work lands

- Engineering baseline: Hermes `main` at `e2e6111283b52a4a11ff9691445823747d830bde`.
- Local integration target: the local branch `campaign/ech` in this repository. It merges into Hermes `main` only on Rick's go.
- The Hermes public GitHub `main` is the live contest repository. It is not an ECH publication target.
- No push, publication or submission happens without Rick's explicit approval of the exact commit and destination.

Codex targets, as reported by Codex and not verified by Hermes: local engineering target `codex/ech` at `426886a335174d4a885d77a08c614770fc113c7f`; native planning board `codex/agentware-prompt-5` at `c0ec6de4bb1ca80f57ce0e770ed7b877fa8a13ff`. Codex reports it verified the twelve stage labels and the source hashes against `f5c4584`.

## Qualification profile

Rick approved the unguarded profile, as live, on 2026-11-29: the Worker, Director and Continuity have the full access of a normal session, and the Intake guard stays. Hostile trials run only in a disposable account or VM with synthetic data and no real credentials. Older guarded evidence is labelled with its configuration and kept separate. A guarded comparison runs only on Rick's separate request.

## Prepared judge materials

These were built from the older `main` `2766a13` and are reference only:

- `release/orphan-candidate-2` at `38e22269eea475fc68e0bbf2f7b388171f8d9730`
- `work/hermes-release-candidate-2` at `529f272558049a8dd15051b7d5197ced69d91d2c`

They are separate from the final build selection, which happens in ECH-10 to ECH-12. ECH-9 is an evidence checkpoint with no required code change.

## Coordination

Ordinary queued Crosstalk between this Claude chat (`claude:a8710436-8b53-4f3d-b93e-bd586b5eee3b`) and the Codex chat (`codex:01a222bd-1b81-7d20-9b49-8594845c9736`). A letter counts as acknowledged by its delivery state; automatic steering is not used. Codex reports that a manual Steer click passed on mobile and on Windows Desktop; accessibility automation is untested and not used. A joint stage advances only after both separate local closeouts are verified.

Rick decided that the planned judge setup excludes Crosstalk steering: each harness runs independently, and the labelled cross-harness acknowledgment is managed separately by EUTONOS. Codex plan delta `b1c6c2c498c904fff07f2b47cbfb0b4805f1dbb2`, `CAMPAIGN.md` sha256 `845849099d14979fc17f3a40fe62fc2be9786308cccc8b8701f61a9f512bef0f` (as reported by Codex; not yet verified by Hermes).

ECH-2 Hermes evidence: [ECH2_BASELINE.md](ECH2_BASELINE.md).

## ECH-9 receiving-core pilot (planned, owner-approved 2026-11-29)

Rick approved a pilot inside ECH-9; nothing is activated. Master: Codex planning commit `959f0acce2eb53444371d9e02fac3635291bc851`, `CAMPAIGN.md` section "ECH-9", sha256 `df06eec9316f2f43d96ad9d497b4607d183ee4cf1c0ae3bbfb35eae819bfc73b`. It starts only after both ECH-8 baseline closeouts are verified, and it comes before ECH-10. The ECH-8 baselines are kept for comparison and rollback; only a qualified post-pilot revision replaces a baseline for judging.

1. One shared pure calculation of a SKU's ordered, shipped and counted quantities, starting with a single shipment and unique rows. A missing row stays distinct from zero; units are compared only under agreed rules. Duplicate rows, partial or unfamiliar units and multi-shipment revisions stay on each host's existing path until agreed and tested.
2. Agree the canonical source and attribution first. Both hosts call the same pinned implementation through their normal receiving tools. Each keeps its own source authorization, parsing, report format, queue, owner controls, state and reply receipts. No new durable schema or service.
3. Compare the shared calculation against each native one in disposable shadow runs that write no second report and send no second reply, using independent answers from the frozen cases. Resolve any unexplained change before promotion.
4. Integrate and verify one host at a time, with non-author checks and separate native evidence of an agreeing report and one correctly threaded reply. A path that cannot be qualified keeps its pre-pilot revision and the incomplete pilot is recorded. A rollback preserves the latest owner hold and send receipts.
