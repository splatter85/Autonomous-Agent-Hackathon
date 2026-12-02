# Agent Desk · guided Windows setup

Open this folder with your agent and give it this request.

**Just want to see the desk?** Open **Open Agent Desk.cmd**, then choose **Sim** (a sample workday) or **Studio** (scenes and animations). Both run locally with no AI account. Use **Manage desks** to opt into Hermes, Codex or both. Next time, **Real Desk** offers only your selected, verified enrolled options for this copy. A missing or incomplete desk shows a repair instruction rather than starting jobs. Legacy Compose installations keep their original shortcut.

> Get Agent Desk working. Run the included test shipment and show me the discrepancy report and the reply in the original email thread. Ask me if you need me to sign in or approve the sample.

**This is the post-submission installer, not the frozen contest entry.** The ZIP contains the setup files for both harnesses. You do not need a second ZIP.

## Install on Windows

1. In Explorer, right-click the ZIP, choose **Extract All**, and open the extracted folder. Don't run Setup from inside the ZIP. Extract it somewhere you plan to keep it: the Hermes desktop shortcuts depend on that folder. Moving the original folder on the same drive can recover automatically; deleting or replacing it with a new extraction requires shortcut repair.
2. Double-click **Start Agent Desk Setup.cmd** in that folder. Choose Hermes, Codex, or both. If setup offers an official prerequisite page, finish that install and return to the wizard. Use a 64-bit Python 3.12+ installation with Tcl/Tk. The current ZIP still uses your installed Python; it is not a self-contained Windows installer.
3. Use the harness you are already signed into. Select the model and requested thinking level for each role. If you pick both harnesses, complete the two selections separately. Never paste an API key into the wizard or a repair prompt.
4. Follow the route-specific result. Fresh Hermes and Codex desks use the same portable Mailpit executable with separate mailboxes. Hermes needs its native gateway. Codex needs the exact project open locally and a working, signed-in Codex CLI; if it asks you to hand a prompt to Codex, that is **not** a running desk yet. Your harness may ask for consent. Do not approve unrelated actions.
5. For **Hermes**, reopen with the generated **Launch Desk** shortcut. **Stop Desk** stops new work; closing the Viewer does not. For **Codex**, follow [the native project handoff and sample check](codex/GUIDED.md). For an enrolled Codex desk, reopen the wizard and choose **Reopen with saved permissions**. **Open verified sample Viewer** accepts the independent stock-sample binding and its release pins. In either case, proof is a fresh local job and its output, not an app window.

**Try one Hermes job:** On your isolated test desk, authorize the signed Run shown by setup, then use the single sample command it prints. After the job completes, use its matching `--check` command and open the input and output in the Work drawer. Don't send a second sample just because the first one hasn't appeared yet.

**Can't find Intake?** It is a fourth role, not the Worker. On Hermes it may be in a dedicated profile rather than the default sidebar. Use the specific location shown for your desk; don't delete or overwrite another desk's profile to make it appear.

**Stuck?** Use the suggested action and **Check again**. **Ask my agent** gives you a setup-only prompt you can copy or save, including if you haven't installed a harness. Nothing is sent automatically. **Open offline Sim** in the wizard uses the same packaged Viewer and does not touch either harness. It still needs the Python/Windows prerequisites above.

**Looking for the original?** [Original ZIP instructions, what went wrong, and an agent repair prompt](docs/POST-SUBMISSION-INSTALLER.md). [Qualification checklist and limits](docs/GUIDED-SETUP-QUALIFICATION.md).

[Viewer feature and timing checks](docs/GUIDED-VIEWER-FEATURES.md) | [What actually passed on LivingRoom](docs/GUIDED-LIVINGROOM-VERIFICATION.md)
