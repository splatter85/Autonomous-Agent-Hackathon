# Agent Desk — Windows setup preview

Open this folder with your agent and give it this request.

After Python is ready, **Open Agent Desk.cmd** is the reusable launcher: **Real Desk**, **Sim** or **Studio**. Offline modes do not probe any AI accounts. Real Desk only checks the harnesses you enabled in setup; missing or incomplete desks show a repair path.

> Get Agent Desk working. Run the included test shipment and show me the discrepancy report and the reply in the original email thread. Ask me if you need me to sign in or approve the sample.

This is the **post-submission** guided setup. It does not replace the contest ZIP. This native bootstrap preview is **unsigned**, not a production download. Do not bypass Windows security warnings to run an untrusted copy.

1. On Windows 11, choose **Extract All** and keep the folder together. Open **Agent Desk Setup.exe**. The first window needs no Python, Git, Docker, harness, or separate framework installation on a supported Windows 11 system.
2. If Python is missing on x64 Windows, choose **Install Python** and review the single dependency. Setup downloads the pinned Python Software Foundation x64 installer (about 32 MB), verifies its hash and Windows signature, and runs it for this Windows user only with Tcl/Tk. It does not add Python to PATH, update an existing Python, ask for administrator rights, or restart the PC. Use **Official download page** for a manual installation or repair and then **Check again**. Already working 64-bit Python 3.12 or newer is reused.
3. When it says Python is ready, click **Continue**. Pick Hermes, Codex, or both, or open offline Sim or Studio. Both need the checked Python runtime and a supported Windows Viewer engine; neither contacts a harness. Fresh Hermes and Codex desks use the same portable Mailpit executable with separate mailboxes.
4. Use the native harness you're already signed into. Choose each role's model and thinking level. Codex's **Prepared** step does not mean enrollment is complete or the Viewer is live; follow [the native handoff](codex/GUIDED.md). Test from the exact desk, not another open Viewer.
5. **Ask my agent** can copy or save a setup-only prompt even without a harness installed. The prompt returns to this same setup and dependency-review flow; it does not ask your agent to run a different installer. Nothing is shared automatically. Keep the extracted folder for existing shortcut recovery. Do not paste API keys into setup or into the prompt.

The existing **Start Agent Desk Setup.cmd** remains a fallback on prepared devices; it is not the first-click path. See the [guided qualification rules](docs/GUIDED-SETUP-QUALIFICATION.md), and [original contest ZIP instructions](docs/POST-SUBMISSION-INSTALLER.md) separately.
