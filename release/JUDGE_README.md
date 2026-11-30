# Agent Desk — contest release

Agent Desk is a receiving desk run by four Hermes Agent roles: Intake, Worker, Director and Continuity. Supplier email arrives through a local Mailpit sandbox; physical desk drops enter the same oldest-first queue. The Worker checks the packing slip, purchase order and dock count, writes the receiving report, and sends a reply only when the approved order calls for one.

## Try Agent Desk without a key

Open the extracted package folder in PowerShell. This check runs the same receiving comparison on three bundled synthetic CSVs. It needs Python 3.12 or newer, no network, no Docker, and no credentials:

```powershell
python -B runtime/operator/receiving/reconcile.py --root checks/operator/s3-mail-761-case --po PO-OP3-761 --purchase-order owner-records/purchase-order.csv --dock-count owner-records/dock-count.csv --slip SH-OP3-761=mail/packing-slip-SH-OP3-761.csv
```

Look for 20 washers short on the dock and four extra brackets. To inspect the bundled Viewer without running a model, run `python -m http.server 8765 --bind 127.0.0.1 --directory visualizer`, open `http://127.0.0.1:8765/prototype/`, and choose **Preview → Inspect saved observations → Load synthetic example**. Stop the server with Ctrl+C when done. This checks the receiving calculation and Viewer independently. The synthetic example is not a live Worker run or a calendar booking. The demo video shows the live path. The local checks cost nothing in model usage; live provider costs vary and are not estimated for this build.

[Trap Pack results and coverage](tests/trap-pack/RESULTS.md) · [Native RC4 run receipts](traces/README.md)

## Run live in an existing maintainer sandbox (optional)

1. Use Windows with 64-bit Python 3.12 or newer, a previously configured Hermes Agent v0.23.4 test profile, and local Docker Desktop. The live tests used OpenRouter `deepseek/deepseek-v4.1-flash`. Judges do not need to add a provider key for the preview above.
2. Double-click **Start Agent Desk (Hermes).cmd**. Follow the console's Hermes/provider instructions. The setup checks prerequisites, prepares a desk outside this package, enrolls the four roles, and opens Agent Desk in its own window. READY appears only after the runtime checks pass.
3. Follow the printed signed-start command, then send one sample with the printed `setup/sample.py --desk ...` command. Use its `--check` command after the order closes. For a disposable judge desk, enable its controls with `python -B tools/desk_control.py demo-desk --desk <the desk path printed by setup>`. The Viewer then provides **Send Test Job** and bounded demo arrivals from one to four jobs per minute. Do this only for the isolated judge desk.
4. Open the Work row to inspect the source-backed times and actual local order, report and reply files. Email enters through the tube and prints from the machine front. Physical drops use a courier and side feeder. The same work sheet continues through writing and completion into the completed tube. This physical output animation represents completed work; an email reply is a separately evidenced action.

**Boss’s Calendar** is a read-only view of the desk’s local synthetic bookings (`output/calendar/calendar.json` inside the desk folder). No account or external calendar is connected. On a marked loopback demo desk, select an input rate and **Receiving + calendar** to mix synthetic invites into arrivals. **Send Test Job** remains a single receiving email.

**STOP** in an enabled Viewer, or the generated **Stop Desk** shortcut, signs the existing owner STOP. The hold blocks new admissions; an operation already accepted by a harness or local transport can still finish. Closing the window alone does not stop the desk. Use the generated **Launch Desk** shortcut in this desk folder to reopen the same selection.

In **Scene**, the equipment preset selects matched photographic intake, tube and desk equipment. Independent design choices can be mixed without moving any paper or capsule contact points. **Tube finish** is separate from the shapes.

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

### Optional Codex Viewer connection

This package's setup is for Hermes. An existing, independently enrolled local Codex test desk can use the same exported Viewer with `tools/codex_desk_live.py`. The adapter reads the pinned Codex runtime's native evidence to animate receipts and completed work. It does not enroll Codex roles, arm a desk, send mail, or install credentials. It needs the exact clean Codex bridge checkout, a binding verified for its project, worker and current signed Run, and this package's manifest digest. Run `python -B tools/codex_desk_live.py --help` for the local binding options. The Boss's Calendar demo is supported by the Hermes desk; this adapter does not expose a Codex calendar.

Read `AGENT.md` for role scope, `SAFETY.md` for the actual controls and their limits, and `THIRD_PARTY_NOTICES.md` for the runtime and test-material attribution. Hermes and Mailpit are supplied separately. No model key or commercial soundtrack is included.
