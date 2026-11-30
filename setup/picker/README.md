# Optional Agent Desk role picker for Windows

Double-click **Configure Agent Desk.cmd** in this folder to choose models and thinking settings for each role. This optional configurator uses an existing, secret-free native catalog. It does not discover credentials, start an app, create sessions, start a desk or send a sample. The default live Hermes setup is still **Start Agent Desk (Hermes).cmd** in the package root, where real native setup turns verify the selected route.

- Choose Hermes, Codex, or both where the catalog supplies them. If you select both, answer the Hermes and Codex role dialogs separately. The file write happens only after all selected dialogs are confirmed.
- Cheap, Regular and Expensive fill model and thinking for each role. Unavailable choices are disabled; they are never silently substituted. Each role has its own Model and Thinking dropdowns.
- Hermes: the configurator prints the exact Command Prompt command to hand the saved plan to the root Hermes installer. The installer reads back the four native routes and holds Run off. An isolated Intake profile still enforces the file-only guard. If your route is not already available to that profile, complete sign-in within Hermes itself; never paste secrets into this installer or catalog.
- Codex: the configurator writes selections as data only. This is not a combined installer and the Hermes installer does not enroll Codex. Use the Codex plan only with a separately qualified installer that accepts these choices.
- If PowerShell scripts are blocked by your Windows policy, do not bypass it. Use the root Hermes installer; it accepts an existing role plan via --role-plan. Without a ready native route, the model-free Viewer in the main README can inspect saved evidence, but cannot run new work.

## Input format

Supply a JSON file under 256 KiB, listing only models and efforts verified in the harness. Do not include API keys, tokens, session IDs, prompts, cookies or account records. The catalog has a top-level harnesses object keyed by hermes and/or codex. Each harness has models (array of objects with id and efforts), aliases (cheap, regular and strong mapped to exact model IDs if available), and default (model and effort, a pair offered in models). Hermes also needs the exact lowercase provider name for those models. A provider label is not proof of authentication.

The configurator stores confirmed plans under %LOCALAPPDATA%\AgentDesk\RolePlans unless -OutputDirectory is supplied. Identical choices reuse the same exact files; different choices do not overwrite them.
