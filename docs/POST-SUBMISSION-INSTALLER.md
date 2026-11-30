# Agent Desk setup follow-up (after submission)

The Agentware entry, the `agent-desk-2026` tag (`d7a4448`), and the original judge ZIP have not changed. This branch is a post-deadline setup improvement, not part of the original judged entry.

## Using the original judge ZIP

Open Docker Desktop and wait for the engine. In the extracted ZIP folder, open Command Prompt and run:

```cmd
"Start Agent Desk (Hermes).cmd" --allow-other-hermes
```

That flag was already in the submission. It bypasses only the exact version check; Docker, matching native Hermes access, role enrollment, and readiness are still checked. The README's model-free Viewer path can inspect saved work without a live harness; it does not run new jobs.

## What we missed

- We tested the original installer on Hermes v0.23.4 and made the version pin a hard stop. A fresh Windows test after submitting surfaced the lockout on v0.23.5. We should have treated a newer patch as unverified and tested actual gateway and job behavior.
- The Docker preflight collapsed different CLI failures into one generic error. On the test PC, Docker 29.10.1 answered as the normal Windows user; the repaired check now shows Docker's actual diagnostic when the command fails.
- The first-run console did not offer the guided Docker and model selection flow we intended. The submitted role picker was a separate preview, not connected to the no-argument setup entry point.
- On a PC with an existing Agent Desk, the fixed Intake profile name can prevent a second desk from enrolling. That safeguard protects the existing profile; the wizard does not overwrite it or claim to support multiple live desks in one Hermes home.

## What was verified

On LivingRoom, the in-place launcher repair reached READY with Hermes v0.23.5 and Docker 29.10.1. It enrolled all four actual Hermes roles and opened the Viewer. The included sample order was captured, passed through Intake and Worker, produced a receiving report and test reply, and closed the task. This verifies the compatibility repair on that PC; it is not proof of every Windows/provider combination or of the unmodified ZIP's default path.

Work Intake still lives in its dedicated Hermes profile, `agentware-v15-work-intake`, not the default Hermes sidebar. The profile separation protects the Intake guard's scope.
