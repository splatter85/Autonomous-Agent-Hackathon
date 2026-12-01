# Guided installer: how to tell if it actually works

**Scope:** Windows, post-submission branch only. The original contest tag and ZIP are unchanged. A clean install means the *actual distributed ZIP*, extracted by a normal Windows user who never developed this repo. A green unit test, pre-existing report, working checkout, screenshot, or older signed run isn't that.

## Release gates

| Gate | What counts as a pass |
| --- | --- |
| Exact artifact | Build from one pinned branch commit. The new ZIP has one root setup, the guided quick start, both harness payloads, and the same-commit Viewer. Reopen the ZIP, hash every member, check independent SHA-256. Do not replace the official contest artifact. |
| First click | Double-click from an extracted directory **with spaces**. One intelligible setup window. Missing Python/Tk, portable Mailpit, or the *native* Codex CLI must lead to a specific action. No silent exit, unrelated login window, or blanket request for credentials. |
| Prerequisite recovery | On a Windows machine without Docker, try an empty Mailpit cache, an unavailable download, and a verified cached copy. Retry should work in the same wizard. For existing Compose desks, verify that the original mailbox is reopened. Do not downgrade a newer Hermes patch purely because its version differs. Fail clearly if required capabilities actually do not work. |
| Native identity | With the matching harness already signed in, confirm four distinct enrolled roles: Intake, Worker, Director, Continuity. Locate Intake in its actual profile/project. No second agent's credentials, shared database edits, or fallback to a fabricated account. Stale bindings must not be silently reused. |
| Model routing | On Hermes-only, Codex-only and Both, confirm each enabled harness gets its own selection. Exercise Custom and a supported price preset. Inspect the four selected native model/effort readbacks, not just the GUI state. Unsupported choices must be unavailable or produce an actionable hold, not false success. |
| Real local work | With owner's permission on an isolated test desk, sign Run and introduce one uniquely marked local synthetic receiving order. Match input, work order, report and exactly one same-thread local reply by identifier. A handoff prompt, independent network sample or old completed file does not count. |
| Correct Viewer | For a route **advertising a live Viewer**, verify the serving source commit and Viewer manifest agree with the ZIP; verify the actual selected desk/feed. Open **both** input and output from the completed row. A static Viewer page/HTTP 200 is insufficient. Confirm 1×–4× rate labels on an eligible feed; sending a batch count is not a speed setting. Check the calendar only on a route advertising it; use a distinct synthetic invite. Guided Codex does not automatically bind a live Viewer; record this limitation instead of substituting a Hermes or simulated feed. |
| Reopen / isolation | After an approved sample, sign STOP; relaunch from the created shortcut. Verify the same desk/roles and hold, no duplicate jobs/mail, no unexpected second Viewer, and no changes to a different active desk. If another desk owns the port/profile, require a specific remedy, not a force-kill. |
| Proof to retain | Record ZIP SHA, source commit, Windows/harness version, path with user portion redacted, result per route, timestamps and synthetic order IDs. Separate time spent installing/signing in from time from first click to completed work. Never publish native IDs, machine secrets, account data or credentials. |

## Repeatable, read-only package checks

From a development checkout with Python 3.12+ and Git:

```powershell
$sha = (git rev-parse HEAD).Trim()
python -B tools/build_guided_release.py --build "$env:TEMP/Agent-Desk-Guided-$($sha.Substring(0,12)).zip" --commit $sha
```

The output directory must exist and the ZIP must be new, outside the checkout. The builder selects **committed** files only, using the contest runtime rules, the canonical Viewer release list, and an explicit supplementary allow-list. It fails if a required committed file is absent, refuses to build the frozen contest tag, scans selected content, and verifies the written ZIP before publication. It never runs a harness or downloads credentials, dependencies, or app data.

On the receiving side, use the expected commit and SHA-256 from the release receipt, *not* values learned solely from the ZIP. Run the verifier from the development checkout, or use `Get-FileHash -Algorithm SHA256` to check a downloaded ZIP. Do not paste angle-bracket placeholders literally:

```text
python -B tools/build_guided_release.py --verify PATH-TO-ZIP --commit FULL-GUIDED-COMMIT --sha256 EXPECTED-ZIP-SHA256
python -B -m unittest discover -s tests -p test_guided_release_qualification.py
```

## Acceptance record and limits

* **Frozen Hermes entry:** [documented evidence and limitations](POST-SUBMISSION-INSTALLER.md). One repaired Windows installation completing a job does not establish that the untouched default installer works with every newer Hermes.
* **Optional frozen Codex:** its historical receipt passed a synthetic signed-in run after an explicit native CLI override. It did not exercise first sign-in or an Explorer double-click on a new PC. No historical receipt is fresh proof for this ZIP.
* **Packaging tests, November 30:** Two tests built real synthetic Git commits and ZIPs on Windows. They verified committed material only (excluding working-tree changes), pinned Viewer identity, create-only output, and rejection of stale commit/hash, altered bytes, missing launcher, unknown files, case collisions and parent-path entries. No production accounts, processes or mailboxes were used.
* **New guided ZIP:** use the build receipt for artifact identity. The release checker and its synthetic tests do not click the actual Windows wizard, start portable Mailpit, accept OS prompts, authorize model use, start desks, or send mail. **New clean Windows end-to-end results: not established here.** Record distinct Hermes-only, Codex-only and Both results before calling those routes verified. Use an isolated machine/profile to complete this checklist; do not run it against someone's active desk.
