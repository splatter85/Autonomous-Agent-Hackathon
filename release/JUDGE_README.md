# Agent Desk — contest release

Agent Desk is a receiving desk run by four Hermes Agent roles: Intake, Worker, Director and Continuity. Supplier email arrives through a local Mailpit sandbox; physical desk drops enter the same oldest-first queue. The Worker checks the packing slip, purchase order and dock count, writes the receiving report, and sends a reply only when the approved order calls for one.

## Start the judge version

1. Use a Windows PC with 64-bit Python 3.12 or newer, Hermes Agent v0.23.4 and Docker Desktop running. The tested provider is OpenRouter with `deepseek/deepseek-v4.1-flash`. Enter your own provider key through Hermes, never in this package.
2. Double-click **Start Agent Desk (Hermes).cmd**. Follow the console's Hermes/provider instructions. The setup checks prerequisites, prepares a desk outside this package, enrolls the four roles, and opens Agent Desk in its own window. READY appears only after the runtime checks pass.
3. Follow the printed signed-start command, then send one sample with the printed `setup/sample.py --desk ...` command. Use its `--check` command after the order closes. For a disposable judge desk, enable its controls with `python -B tools/desk_control.py demo-desk --desk <the desk path printed by setup>`. The Viewer then provides **Send Test Job** and bounded demo arrivals from one to four jobs per minute. Do this only for the isolated judge desk.
4. Open the Work row to inspect the source-backed times and actual local order, report and reply files. Email enters through the tube and prints from the machine front. Physical drops use a courier and side feeder. The same work sheet continues through writing and completion into the completed tube. This physical output animation represents completed work; an email reply is a separately evidenced action.

**Boss’s Calendar** is a read-only view of the desk’s local synthetic bookings (`output/calendar/calendar.json` inside the desk folder). No account or external calendar is connected. On a marked loopback demo desk, select an input rate and **Receiving + calendar** to mix synthetic invites into arrivals. **Send Test Job** remains a single receiving email.

**STOP** in an enabled Viewer, or the generated **Stop Desk** shortcut, signs the existing owner STOP. The live owner hold takes priority over queued work. Closing the window alone does not stop the desk. Use the generated **Launch Desk** shortcut in this desk folder to reopen the same selection.

## Exact release identity

`contest-release.json` records the full source commit and a SHA-256 for every packaged file. `visualizer/viewer-release.json` records the same commit and the canonical Viewer payload. The ordinary judge launcher serves that fixed `visualizer/` export. The recording must use this same package and source commit.

The release has no Git history, development boards, private campaign/evaluator files, credentials or existing desk records. Source files are copied byte-for-byte from the recorded commit. The Viewer is built by the existing immutable exporter; its disabled on-disk source template is overlaid with the authorized desk feed only by the loopback adapter.

## A separate qualification desk on a machine that already has a desk

Use a distinct desk, a distinct Mailpit project, an unused Viewer port, and an isolated Hermes home/profile and owner-key location. Do not enroll a new desk against another desk's Intake profile. The launcher refuses the protected live desk and conflicting release selections; it does not move or stop another desk.

From this package folder, a qualified operator can select the isolated path explicitly:

```powershell
python -B setup/judge.py --desk C:/agentdesk-qa --compose-project agentdesk-qa --port 8788 --viewer ./visualizer
```

The printed retry command and generated shortcuts retain the chosen mailbox, port and Viewer. For provider changes, use `--provider NAME --model MODEL`; an untested Hermes version requires `--allow-other-hermes` and remains unverified.

## Evidence and limits

The release handoff supplied with this build names the exact tests, isolated real-job evidence and any remaining acceptance limits. Prior prepared-PC timing is documented in `docs/JUDGE_SETUP_TIMING.md`; it is not a clean-machine setup guarantee. `Setup.cmd --verify` is the full development-checkout verification command and is not the minimal package's acceptance command.

Read `AGENT.md` for role scope, `SAFETY.md` for the actual controls and their limits, and `THIRD_PARTY_NOTICES.md` for the runtime and test-material attribution. Hermes and Mailpit are supplied separately. No model key or commercial soundtrack is included.
