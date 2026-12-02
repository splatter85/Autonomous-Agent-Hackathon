# One download, three ways to open Agent Desk

**Owner request, 2026-12-02.** This is the acceptance contract for the next post-contest Windows package, not a claim about the current installed shortcuts. Keep the contest tag and downloads frozen.

| What someone wants | What the launcher should show | What happens |
|---|---|---|
| Do real work | **Real Desk** · Run your own jobs | Offer only harnesses enabled during setup and verified for this desk and Windows user. An enrolled choice can reopen in its current signed state. Never interpret opening the launcher as consent to start jobs. |
| See the desk in action | **Sim** · Watch a sample workday | Open the disconnected simulation. No sign-in, mailbox, provider, network account or live desk. Label the sample data. |
| Inspect the presentations | **Studio** · Preview scenes and animations | Open the Studio Viewer on the same verified release. Do not probe or launch a harness. |

## What is missing now

**Private pilot change (not installed):** `Open Agent Desk.cmd` opens the three choices from the same package. Setup saves only per-user, per-package harness selections, separately from enrollment. Real rechecks the enrolled project/roles at display and on click. Prepared, missing and stale paths show repair. Existing native Codex stays in its own project; no fake Viewer is substituted. Hermes uses its existing qualified recovery/Stop controls; this first increment supports the default guided portable-mailbox desk only. Old custom and Compose shortcuts remain intact. Bundled Python, a clean-VM end-to-end run and public release remain separate work.

The guided setup already offers Hermes, Codex or both. That is **setup-time selection**, not a persistent combined launcher. The installed Splatter shortcuts currently provide Real (bound to its existing Hermes desk), Stop, Sim and Studio. They now point at the same verified release. Opening the old Real shortcut must not be presented as an automatic Codex test. Guided Codex can reopen an already enrolled desk with its saved permissions; the test workspace only reached *prepared*. The released stock-sample Viewer also requires a verified current binding.

## First visit and the next visit

1. First click: show **Try Sim**, **Open Studio**, **Set up a real desk**. Don't block either offline mode on authentication, choosing an AI, mailbox setup, Docker, or starting a real job.
2. **Set up a real desk:** choose **Hermes**, **Codex**, or **both**. Explain the difference and use the user's existing sign-in in the native harness. A visible executable isn't proof of an enrolled or authorized desk. If neither is installed, Sim/Studio still open; offer setup instructions separately.
3. Save a small per-user **enabled harness / desk identity** record only for the results the user actually chose. Keep separate records for two harnesses and distinguish *selected*, *setup incomplete*, *enrolled* and *ready*. No tokens, passwords, session contents, or provider keys in this record. Preserve old signed Stop states, store no new permission grants, and leave legacy Compose mailboxes alone. Sim/Studio do not depend on this record.
4. Next visit: **Real Desk** shows only enabled, installed and **verified** desks as launchable. One choice: name it in the button (e.g., **Open Codex desk**). Two: ask which one; no hidden default or silent switch. Zero: offer **Set up a real desk**. If a previously selected desk needs repair, show it separately with the specific next action, not an active Launch button. Revalidate identity and scope at launch, not solely at setup time. Provide **Manage desks** to change selection.
5. Make **Stop work** discoverable for each active real desk; bind it to the specific desk, never a broadcast stop. Closing Sim or Studio must not stop a live job.

## Lowest-friction VM test

- **No login, no model, no live permissions:** validate the ZIP and manifest, launch the two offline modes, and run the model-free Codex wizard/Viewer fixture tests. This tests the software routes, not a native model. Once packaged, also try both clicks from the actual installed menu, not from the source tree.
- **Smallest real proof:** a separate empty test workspace in the VM, already signed into Codex as that Windows user. First verify reuse of that identity; never copy login files. Confirm the owner-approved scope once and enroll four distinct roles. Keep the desk in standby until the owner signs Start for one synthetic local sample. Verify a real report and exactly one response in the same local thread, signed Stop and relaunch. A healthy mailbox, simulated animation or Ready label cannot replace these checks.
- **Missing dependencies:** fresh guided Hermes and Codex desks use verified portable Mailpit; Docker remains necessary only for original/legacy Compose mailboxes when that mailbox route is used. Current Sim, Studio and the main wizard require Python 3.12+; the wizard needs Tk/pythonw. The optional unsigned native preview can show a first window without this runtime but only links to Python if missing. The installed Dec 2 payload tested below did not include this optional bootstrap.
- **Recommended packaging slice:** provide one native launcher with a private, pinned, redistributable runtime that actually includes Tcl/Tk and pythonw (or implement the necessary setup UI natively). Do not assume the standard embeddable Python ZIP includes Tk. Check component licenses, notices and architecture, package size, and updates. No global PATH or machine Python edits. If size matters more, offer a checkbox to download a pinned runtime with a verified hash, size and offline-retry instructions. This requires connectivity on a blank PC and is **not** a fully offline first install.

## Acceptance matrix: reject false positives

| Environment or event | Pass |
|---|---|
| Clean standard Windows user; no Python, harness or Docker | One click launches an understandable first screen. With bundled runtime, offline modes run with network disconnected; a download-based package explicitly explains when internet is needed. |
| Sim or Studio selected | Only the selected local Viewer starts, from this release. Both keep working with no harness or account. Close/reopen; no stale process, focus stolen from an unrelated window, or cross-desk state. |
| Codex installed but never selected; Hermes enabled | No automatic Codex launch. Setup available by explicit choice. |
| Codex-only signed in; no Hermes or Docker | In an isolated repo, reuse the existing sign-in. A verified enrolled desk opens on its stored profile; an unprepared desk is guided through setup. |
| Both enabled, one uninstalled or stale | Only the verified desk is launchable; repair for the other. Another package/Windows user's state, missing role, moved project or wrong desk ID never enables it. |
| Prepared only / approval outstanding / stopped | Different messages and actions. No silent escalation, fake enrollment, dispatch, or automatic signed Run. |
| Upgrade or repair, including legacy shortcuts | Verify old desktop shortcut identity and save rollback metadata before replacing it. Preserve intentional paths, provider/model, enabled choices, user data and signed Stop. No duplicate mailbox or desk. |
| Native model job | Source-matched actual input, report, exactly one reply, signed Stop and relaunch from the downloaded build, then independent read-only Viewer confirmation. |

For the technical evidence and its limits, see [the offline acceptance run](THREE-MODE-OFFLINE-PILOT-20261202.md). The campaign's native PS-01 to PS-06 stages remain open as documented; this contract and the offline smoke do not close any native stages.
