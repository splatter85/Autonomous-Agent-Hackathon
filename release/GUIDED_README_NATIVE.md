# Agent Desk for Windows

**First time? Extract the whole ZIP, open the extracted folder, and double-click `Agent Desk Setup.exe`.** Keep the files together in a folder you plan to keep. You don’t need to open a terminal or ask an AI to get started. This is an unsigned private preview; use a copy you trust and don’t bypass Windows security controls.

1. Setup checks for 64-bit Python 3.12+ with Tcl/Tk. If it says **ready**, choose **Continue**.
2. If Python is missing on standard x64 Windows, **Install Python** offers a verified per-user Python and Tk install. It does not require administrator access or change PATH. For an existing partial installation or manual installation, choose **Official download page**, then **Check again**. No sign-in is required for this check.
3. To explore without an AI account, choose **Open Agent Desk** and open **Sim** or **Studio**. To configure a real desk, choose **Hermes**, **Codex**, or both.

## What opens after setup?

Double-click **Open Agent Desk.cmd** in this same folder.

- **Sim** plays a fictional workday. **Studio** lets you choose individual scenes. Neither signs in to Hermes or Codex, starts a real desk, or spends model credits.
- **Real Desk** uses the Hermes or Codex desk you chose during setup. **Manage desks** changes that choice or returns you to setup. Selecting both configures two separate desks, each with its own local mailbox.
- Sign in only in the harness you already use. A fresh desk uses portable Mailpit, not Docker. Keep any older Docker/Compose desk and its mailbox separate.

## If something stops

Use the action named on screen, then **Check again**. If you closed setup, reopen it from this same folder. You can try Sim or Studio before finishing a real desk. If you moved or extracted a second copy and the launcher no longer lists your desk, reopen the previous folder or use **Manage desks** in the intended copy. A blank selection is not a reason to delete work, create replacement roles, or send the sample twice.

**Want help from an agent?** Use **Ask my agent**, or open a chat in the extracted folder and paste:

> Read the README in this folder and help me get Agent Desk set up using its included installer. Use my existing sign-in; do not read or copy credentials. Show me the first blocker and what to click. Ask before installing dependencies, changing another desk, starting live work, or sending a sample.

## When you want to try a real job

Hermes: choose your model settings for the four roles and follow the readiness screen. Use **Launch Desk** to reopen and **Stop Desk** to stop new work; closing the Viewer is not Stop. Codex: **Prepared** does not mean enrolled. Follow [the Codex project handoff](codex/GUIDED.md) in the included local project. Once you choose to run one synthetic shipment, verify the receiving report and the reply in the original **local** email thread. A real harness run can use model credits.

[What has been tested](docs/GUIDED-SETUP-QUALIFICATION.md) · [Original contest download and legacy setup](docs/POST-SUBMISSION-INSTALLER.md)
