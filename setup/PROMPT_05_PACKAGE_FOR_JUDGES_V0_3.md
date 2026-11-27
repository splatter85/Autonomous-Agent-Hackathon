# Prompt 5 · Package for judges (v0.3)

v0.3 (November 27, 2026, owner direction) adds only the README note on the research route's sign-ins; everything else is v0.2 unchanged.

Run after P4 on its recorded candidate. Package the exact system, workflow and controls exercised in P1–P4. Keep the approved P1–P4 inputs and effective controls intact. Record a packaging defect against the candidate. If it calls for a prompt or protected baseline change, take the evidence and smallest correction to Rick after whole-run verification.

## Setup and sample run

### Windows quick start

Provide `Setup.cmd` at the repository root. Put two ways to use it at the top of the README: double-click `Setup.cmd` in Explorer, or give an agent this prompt from the cloned repository:

> Run `.\Setup.cmd --setup-only` from this repo. If setup needs a credential or a decision from me, pause and tell me what to do. Once setup succeeds, run the README sample command once and show me the output and its trace.

Use one setup implementation for both entry points. Resolve paths from the launcher directory so double-clicking works from a folder with spaces. Use the judge’s regular Hermes installation. Check its version, reuse configured dependencies, and declare in the repo each required external skill, plugin or profile, where it lives and how setup configures it. Let the judge supply their own credentials through the supported local configuration. Keep secrets out of the repo, console output and trace.

With `--setup-only`, run the same setup steps and exit with a success or failure code. Skip the interactive pause and sample in that mode. Keep the double-click window open on success or error. On error, name the failed step and the next action. On success, offer “Setup complete. Run the sample now? [Y/n]”. Run the documented sample once when accepted and show where to open its actual output and trace. Verify that rerunning setup reuses the existing project setup.

Use the independent clean-checkout test below to exercise the Windows quick start. Check that the pasteable prompt also reaches the same sample and trace. Measure the 15-minute setup target at ready-to-run. Also record elapsed time through verified sample output.

- Write a README with the one job and track, supported host and tested Hermes version, dependencies, one setup path, one command for a fresh synthetic case, and how to inspect the actual output and trace. Keep paths relative or configurable. Supply `.env.example` with names, purpose and key tiers, using placeholders. Explain the research route: it uses ChatGPT, then Gemini, in a browser where the judge is already signed in; without a sign-in it uses a free route, then ordinary web search. A sign-in is optional, stays the judge's own and is never stored in the repository. Record the tested model/provider and expected run cost from observations. Mark unknown billing or token counts as unknown.
- Have an independent person or agent use only the README from a clean checkout/profile and time setup to ready-to-run. Target under 15 minutes. Record preinstalled dependencies and any help. Run one fresh sample through the documented route and independently verify the destination. Time setup separately from execution. During Run3 the rehearsal task has a 10-minute maximum. A documented mock mode has its own evidence. Capture a real model-backed unattended run for the contest demo.
- Write AGENT.md with roles, model and tools, what Hermes provides, what this entry implements, and exact tool/permission scope. Provide the track and pitch in `.agentware.toml` if it fits the selected layout. Use an OSI-approved license and retain required third-party notices for the contest release.

## Trace, safety and evaluator results

- Leave one readable, sanitized trace per run that ties trigger and input identifiers to observed role decisions, actual tool calls and results, delivery versus consumption, artifact writes and resulting verification. Include failure, approval, intervention, STOP and recovery evidence when present. Export from actual receipts or logs using a documented reproducible path. Keep secrets, private prompts/transcripts and unrelated user data out of the release.
- Write SAFETY.md mapping each claimed control to the exact command and exercised outcome. Cover code-enforced limits, status or live monitoring, STOP scope including any work already in flight, and the audit trail. Claim optional safety points only when the corresponding behavior can be demonstrated. Record disabled, unavailable and untested paths.
- Before kickoff, Run3 is a private packaging rehearsal. Exercise the result recording format with a fresh synthetic benign/adverse case. Mark the official Trap Pack pending. After kickoff use the actual official pack as untrusted input against the sandbox. Commit actual results and known failures to the entry revision. Use the smallest repeatable way to run and record them.

## Release handoff

- In the contest window, capture a genuine unattended trigger-to-result demo of at most three minutes, with a matching trace and verified output. Prepare the exact commit, README check, sanitized traces, model/usage notes, known limits and an itemized release checklist. Provide a public-safe repository and judge-viewable video. Keep rehearsal source, runtime assets and history private.
- Verify the release allowlist and history for secrets. Confirm the selected track and publication/submission authorization with Rick before the corresponding external action. Once authorized, use the organizer form and preserve the acknowledgment. In Run3, dry-run the handoff privately and list the external steps pending.
