# Prompt 5 · Package for judges (v0.4)

Follow [build order v15](BUILD_ORDER_MINIMAL_V15.md). Package the exact candidate recorded by the Builder after Prompt 4.

As Builder, package the exercised workflow and controls. Use the existing Worker for the sample and demo, and reuse verified run evidence where it applies. Record packaging defects. Bring any protected baseline or prompt change to Rick.

## Setup and sample run

### Windows quick start

Provide one Windows setup path through root `Setup.cmd`, with setup and one sandbox sample described at the top of the README. Use the judge's normal Hermes installation. Resolve paths from the launcher directory, list tested dependencies and configuration, and let the judge supply keys through supported local settings.

Setup should return a clear success or failure. On failure, name the step and the next action.

Keep secrets out of source, console output and traces.

- Describe the job, track, tested Hermes version, dependencies, sample command, and where to verify its output and trace. Include `.env.example` with placeholders. Document the research routes actually tested, optional sign-ins, model/provider and observed run cost. Mark unknown usage or cost as unknown.
- Have an independent person or agent follow only the README from a clean checkout/profile. Verify it is ready in under 15 minutes, run one fresh sandbox sample, and check the actual destination. Record setup time, sample time, preinstalled dependencies and help separately.
- Write AGENT.md with roles, model and tools, what Hermes provides, what this entry implements, and exact tool/permission scope. Provide the track and pitch in `.agentware.toml` if it fits the selected layout. Use an OSI-approved license and retain required third-party notices for the contest release.

## Trace, safety and evaluator results

- Save an actual sanitized trace for each run from the available receipts or logs. Show the trigger, what the agent observed and decided, tool calls and results, verified outputs, and failures or intervention when present.
- In SAFETY.md, explain each claimed control, what enforces it and what the tests showed. Include STOP scope and in-flight effects. Mark unavailable and untested controls.
- Run the official Trap Pack in the sandbox and commit its per-case results, including failures, in `tests/`. Reuse qualified official results from an earlier stage on this candidate.

## Release handoff

- Capture one genuine unattended trigger-to-result run in a video of three minutes or less. Supply the video, exact public commit, trace, verified output and known limits. Keep private rehearsal material out of the release.
- Check the release and Git history for secrets. Get Rick's authorization before publishing the code or video. Confirm the track and get Rick's authorization before submitting the entry through the organizer form. Keep the submission acknowledgment.
