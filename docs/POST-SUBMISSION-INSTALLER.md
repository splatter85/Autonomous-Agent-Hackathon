# Agent Desk setup: original download vs. guided branch

The judged entry was **Agent Desk (Hermes), Open Track**. The [original release](https://github.com/splatter85/Autonomous-Agent-Hackathon/releases/tag/agent-desk-2026) and its tag (`d7a4448`) are unchanged. The Codex ZIP was an optional alternative, not a second entry. The guided installer is a **post-submission repair**, not the installer distributed with the entry.

## How the two builds came about

When Hermes was falling behind schedule, Rick started a parallel Codex build as a backup. Both builds used the same prompts. The installers diverged during the parallel work. Hermes ran Mailpit in Docker, while Codex ran the Windows executable. Hermes remained the judged entry, and Codex shipped as the optional alternative.

## Run the original contest download

**Hermes (official entry):** Download `Agent-Desk-Hermes-Windows.zip`, choose **Extract All**, and keep the folder intact. Open Docker Desktop and wait until its engine is running. Use an installed 64-bit Python 3.12+ and a Hermes installation that can already send a normal chat through your provider. Do not send anyone a key.

1. Open the extracted folder containing **Start Agent Desk (Hermes).cmd**. On the tested Hermes v0.23.4, double-click that file.
2. On a newer Hermes version, if the frozen setup stops at the exact-version check, type `cmd` in that folder’s Explorer address bar, press Enter, then run:
   ```cmd
   "Start Agent Desk (Hermes).cmd" --allow-other-hermes
   ```
   This is an option **already present in the submitted ZIP**. It relaxes only the version check. It neither downgrades Hermes nor proves compatibility. If Docker still fails, run `docker info` in that same terminal and check the **Server** response. If the server is healthy but setup disagrees, stop there and use the diagnostic prompt below. Do not remove readiness or STOP checks.
3. Wait for **READY**, follow the signed start and sample instructions printed by setup, then open the completed work and run the printed sample check. If **Send Test Job / 1x–4x** are missing, the original Viewer shows these only on desks explicitly enabled for demos; see the **Run live** section of the ZIP’s README. Do not mark a production desk for demos.
4. **Where is Intake?** In the frozen Hermes build, Worker, Director and Continuity use the default Hermes profile; Intake uses the separate `agentware-v15-work-intake` profile so its restricted tools do not affect your other chats. Switch profiles in Hermes to see it. If setup says Intake belongs to another desk, do not overwrite it.

**Codex (optional alternative):** Download and extract **only** `Agent-Desk-Codex-Windows-Optional.zip`. Open that **exact extracted folder** as a local project in your signed-in Codex desktop app and keep the app running. Follow `JUDGES-START-HERE.md` beside the ZIP’s top-level **Setup.cmd**. It expects native Codex, Python, and portable Mailpit **v1.34.0** (`mailpit.exe` beside `Setup.cmd`, on PATH, or at `AGENTWARE_MAILPIT_EXE`); the frozen ZIP does not include Mailpit.

- If native Codex discovery fails, paste the supplied **PASTE-INTO-CODEX.txt** into a chat in that local project. The frozen installer accepts **AGENTWARE_CODEX_EXE** for the native CLI in the current PowerShell session, not the desktop GUI executable. Do not change global PATH, account settings, or credentials.
- **READY TO HAND OFF** means prerequisites passed, **not** that roles are enrolled or work has completed. Follow the generated `.agentware/judge-sample/judge-prompt.txt`, review its permission request, and approve the signed start and one synthetic sample only if you want to run it. Verify the four native roles, the correct report, and one same-thread Mailpit reply.

## What went wrong

We shipped a strict Hermes v0.23.4 version check and a generic Docker failure message. A newer patch release (v0.23.5) was refused before the desk could demonstrate whether it worked. We tested on prepared machines, and we did not catch the first-run experience in time. The original role picker was a separate preview rather than the installer's default route. On Codex, a healthy installed app could still fail CLI discovery; a prepared folder or a visible Viewer was never proof of a working sample.

The [guided branch launcher](../README.md#install-on-windows) puts harness choice and model setup at the front, explains missing prerequisites, and keeps the frozen downloads separate. New guided Hermes desks use your existing signed-in profile for all four roles. Each Intake has its own chat and a desk-only file tool. It can read captured inbox text, list desk folders and write work orders or review notes. It cannot open a terminal or send mail. This is a Hermes tool boundary, not a Windows sandbox. Existing desks keep their original profiles, mailbox and identities. Find your Intake by its exact profile and chat title in role-bindings.json. Fresh desks on both harnesses use the same verified Windows Mailpit executable. Each desk keeps its own loopback ports, mailbox and database. On the combined installer, a blocked harness can be skipped so the other can continue. It does not promise that every provider supports every thinking effort or that a newly opened Viewer is serving the right desk.

## Recover an enrolled Hermes desk

The guided setup supervises both the monitor and inbox watcher. Either can restart independently, with up to five minutes between attempts during a repeated process failure. Use `monitor.py --status` and the desk's `.start/monitor.log` to see retry state. A deliberate inbox process stop persists until `inbox.py --root DESK resume` or an explicit foreground inbox start.

After Windows restarts, run the following from the same guided package, as the same Windows user. Use the existing desk path. Setup records the portable mailbox’s endpoints in that desk. For a legacy Compose desk, use its original Compose project. For a desk-drop-only desk, pass `--no-mailpit`.

```powershell
python -B setup/launch.py --desk "C:/path/to/enrolled-desk" --recover
```

This reattaches an already qualified desk to its original Hermes roles, preserves signed STOP and deliberate process stops, and skips the Viewer, enrollment and new Start. It requires the installed Python and Hermes. Portable mail desks use the verified executable cached by Setup. Legacy Compose mailboxes still use their original Docker engine and data volume. It exits unsuccessfully if the dependencies or desk cannot be checked. To use it after a user logon, point an explicitly configured Windows logon task at the command with the same package paths and retry on failure. Setup does not register that task. Logon-task operation, a real reboot, multi-day provider outages and a long native soak require separate qualification.

An actual approval, an unresolved submission, or a Worker task exhausted without progress can still need an operator. Recovery keeps the original request and approval state. It does not approve, interrupt, or blindly repeat work.

## Ask your agent for help

Open a chat **in the exact extracted folder** and paste this; no secrets or screenshots of account settings are needed:

> Diagnose Agent Desk setup in this folder. Read the root README and the launcher's first failing step. Identify whether this is the frozen Hermes ZIP, optional Codex ZIP, or post-submission guided branch. Use the existing signed-in harness; never read, copy, or request credentials. Check Python, the native harness and the dedicated Mailpit endpoints. Check Docker’s server for a frozen or legacy Compose mailbox. In Codex, verify the exact local project. Locate all four roles, including Intake; report their actual enrollment state without editing another desk. Verify the Viewer points to this desk and matches its expected release. Preserve any STOP or approval hold; do not reinstall, enroll, start work, resend a job, or send outside the local sandbox without asking me first. Give me the failed step, what you verified, and the smallest next action.

## Verification scope

| Route | Evidence | Not established by that evidence |
| --- | --- | --- |
| Hermes, frozen ZIP | v0.23.4 was the contest baseline. An in-place repair on Windows with Hermes v0.23.5 and Docker 29.10.1 reached READY; four roles enrolled and one sample produced a receiving report and threaded local reply. | The untouched ZIP’s **default** path does not accept v0.23.5. The version flag alone was not an end-to-end test on a clean Windows PC. |
| Codex, optional frozen ZIP | The packaged verification records four native roles, one synthetic email, the reviewed report and one threaded reply on an already signed-in prepared setup. It required an explicit CLI path. | A new machine, fresh sign-in, or a double-click that only reaches **READY TO HAND OFF** is not a verified live job. |
| Post-submission guided setup | See the [branch acceptance record](GUIDED-SETUP-QUALIFICATION.md) for the checks actually run and any remaining manual steps. | Earlier contest runs and passing unit/GUI checks cannot certify a new installation, a particular provider, or both harnesses live together. |

To independently accept a new installation, extract the **actual distributed package** to a new folder. Record its version, harness, four enrolled roles, owner-approved one-sample result, report/reply, and the exact desk/Viewer used. Count install time and any manual prerequisite, sign-in, approval or handoff. A printed READY, a static preview, and a report left over from another run do not pass that test.
