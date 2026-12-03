# Agent Desk post-submission campaign

Native work ID: `agent-desk-post-submission`. Created 2026-11-30. Delivery target: `post-submission/guided-installer`. Rick authorized merging and pushing this post-contest branch only. Keep `main`, the contest tag, submission and release assets frozen; a branch push is not a GitHub Release. Original PS-01 to PS-03 notes below are historical, not a ban on post-contest branch pushes.

## Goal and boundaries

Ship the Agent Desk Rick wanted: one easy Windows installer, two real harness paths, and a Viewer that makes work understandable and fun to watch without implying activity that did not happen. Keep the frozen `agent-desk-2026` / `d7a4448` submission, its ZIPs and the separate README-only amendment untouched. Do not publish or deploy without Rick's approval. Use synthetic inputs and isolated desks; preserve credentials, owner approval and signed Stop.

## Verified baseline

- Guided package `2618336` opened from its exact archive. On LivingRoom, its Hermes route enrolled a new isolated desk using v0.23.5, completed one real sample, served message/report/reply in the Viewer, and verified signed Stop. That was a fresh desk on a prepared Windows account, not a clean-PC installer matrix.
- The untouched judge ZIP's Hermes gate rejected v0.23.5 by default; its shipped override passed that prerequisite. This is not proof of the untouched ZIP's complete workflow on the new machine.
- An earlier guided ZIP registered Codex's exact native project and verified sign-in, ten model options and pinned Mailpit, reaching Ready for handoff. This is not a verified native Codex job or live Viewer.
- The exact packaged Viewer passed nine rendered print-to-dispatch cycles at three window sizes plus four audio reset checks. A simulated 20-minute timeline reached the tested ambient scenes. Real long-run behavior and owner visual/audio acceptance are still open.

See [LivingRoom install evidence](../../GUIDED-LIVINGROOM-VERIFICATION.md), [qualification checklist](../../GUIDED-SETUP-QUALIFICATION.md), [Viewer reachability](../../GUIDED-VIEWER-FEATURES.md), and [render soak](../../GUIDED-VIEWER-SOAK.md).

See [branch reconciliation](RECONCILIATION.md) for the old worktree inventory, the intentionally deferred branches, and the selected Codex recovery work.

Local Dec 2 checkpoint: [Splatter shared installation, package/Viewer checks and isolated Codex enrollment gate](SPLATTER-ACCEPTANCE-20261202.md). A prepared desk is not a completed job.

Next packaging decision: [one installer, three launcher modes and per-desk harness selection](THREE-MODE-LAUNCHER.md). The [offline pilot](THREE-MODE-OFFLINE-PILOT-20261202.md) records what can be verified on the installed candidate without signing in, and what still requires a genuine VM or Codex test. The [prerequisite and Hermes isolation plan](WINDOWS-PREREQUISITE-AND-HERMES-ISOLATION.md) records the next clean Windows installer acceptance work.

## Hermes unattended recovery

The post-submission runtime supervises both the monitor and inbox watcher, backs off through repeated process failures, and reattaches a qualified desk headlessly using its saved role identities and permissions. A signed STOP survives downtime, and an unresolved native submission stays held under its original request ID. An open approval still needs an authorized decision. See [the recovery runbook](../../POST-SUBMISSION-INSTALLER.md#recover-an-enrolled-hermes-desk).

A disposable Windows fixture captured one desk drop, lost its supervisor, and relaunched both children with the same single capture and the owner hold intact. The inbox paused and resumed independently. The offline Hermes admission-store check observed zero extra wakes after restarting the monitor. Simulated outages and signed-control regressions exercise a three-day gap. Native provider outages, automatic Windows logon recovery, and a multi-day model-backed soak remain open. This work does not close a PS stage.

## Remaining work in order

Start PS-01 first. PS-02 and PS-04 can begin independently; PS-03 depends on a real Codex run and its evidence. PS-05 qualifies the integrated scope before any PS-06 action.

### PS-01 · Finish the native Codex run

**Starting point:** The exact new ZIP opened the wizard. An earlier guided ZIP reached Codex handoff with the exact native project, existing sign-in, and verified Mailpit. No native job is proven for the guided release.

**Done when:** From the release ZIP, enroll all four roles with approved scopes; confirm the selected model and effort per role; sign Run, send one synthetic shipment, verify the report and exactly one reply, then verify signed Stop and relaunch. Keep handoff a distinct state.

### PS-02 · Qualify setup and upgrades on clean Windows

**Starting point:** Hermes v0.23.5 passed on a new isolated desk on LivingRoom; the PC already had its prerequisites. A truly clean Windows user or VM has not run the complete setup.

**Done when:** Run Hermes-only, Codex-only and both from the extracted ZIP with no dev checkout or inherited environment. Cover missing Python, fresh desks without Docker, legacy Compose desks with a stopped engine, Hermes absent/stopped/current/newer/unsupported, Codex Store install off PATH, project confirmation, missing Mailpit and interrupted or repeated setup. Verify clear recovery, no credential copies, no duplicate desks, and no unsupported hard version lock. Verify an existing desk upgrades to a pinned Viewer without disrupting work, or explicitly report that only read-only preview is safe.

### PS-03 · Connect Codex to the live Viewer

**Starting point:** The Hermes Viewer opened the input, report and reply from a real completed sample. The guided Codex path has no portable, verified live Viewer binding.

**Done when:** Use the real Codex observation source and a new desk-specific binding with source and Viewer pins, exact project, freshness and current signed Run. Confirm input and output links throughout restart and Stop; stale/cross-desk bindings must fail closed. If safe parity is not possible, label Codex clearly as headless and keep its report/reply path independent.

### PS-04 · Finish the Viewer and demo experience

**Starting point:** Exact packaged Viewer passed nine rendered print-to-dispatch runs at three sizes and audio reset checks. Simulated 20-minute coverage exercised eight cameos, six celebrations and four desk moments; not a live visual soak or owner acceptance.

**Done when:** Run a real 20-minute idle/busy/hold/resume soak and save clips for the important beats. Demo shows email, courier, calendar, review and rare scenes; live animations follow work and never fabricate results. Verify room/track gates, DJ, background cadence, normal window placement and pause/resume. If K-pop is wanted, use an approved tagged track, not a fallback. Get Rick’s visual/audio sign-off.

### PS-05 · Prove and package the release someone actually downloads

**Starting point:** 2618336 was verified as a 403-file ZIP; its actual launcher opened, and the exact Hermes path ran one isolated job with Viewer links and signed Stop. Do not carry that proof to a later commit.

**Done when:** Build the immutable candidate; verify archive contents and hashes, then have a second operator follow only the packaged quick-start from download through output and Stop. Save commit, SHA, environment, elapsed time, and separate pass/fail receipts for every route. Block broad readiness wording if any claimed route fails.

### PS-06 · Publish separately and tell the story

**Starting point:** The README-only setup amendment and guided work already have separate local branches. The contest entry remains unchanged.

**Done when:** After Rick approves the exact release and destination, publish a clearly labeled post-submission preview or release. Keep the official tag, assets and contest submission unchanged. The walkthrough, dashboard tour and buzzer-beater write-up are optional follow-ons, not blockers for a working installer.

## Gate we missed

The code review did not replace trying the exact delivered archive on a clean environment. The release gate is download, install, real synthetic job, actual output, and signed Stop. Record approval and cleanup. A green unit suite, READY screen, handoff, rendered simulation, or successful prepared-machine run is evidence only for the step it actually exercised.

## Pre-viewing checkpoint

- PS-01: the exact 2618336 extraction on LivingRoom reached Ready for handoff. It verified the local Codex project, existing sign-in, four Luna Medium selections and portable Mailpit; no roles enrolled and no input was sent. Rick chose Hermes Full parity for the next Codex build: native Full for Worker, Director and Continuity, with Intake still operating through scoped reads and writes. The exact 2618336 archive predates this choice and does not implement parity. Rebuild the private candidate and verify the four exact roles before a separate owner-signed Start for one synthetic localhost email.
- PS-02: fifteen process-isolated cases passed against the exact ZIP. A separate clean, offline Windows Sandbox also verified the exact launcher's missing-Python exit and guidance. Neither establishes a clean native install with real signed-in harnesses. The branch adds off-PATH official Windows discovery, a missing-window-launcher explanation and a safeguard against replacing shortcuts before Viewer verification. See [review](PS-02-REVIEW.md).
- PS-03: a read-only stock-sample Codex Viewer adapter is implemented with explicit release, project and signed-run binding. The recovered-order port and its Viewer share the same native receipt contract. The real Codex sample and independent binding are prerequisites for native acceptance. Do not market it as automatic or general support.
- PS-04: do not start the 20-minute watch in this pass. PS-05 and PS-06 remain outside this pass. No release or contest changes.
