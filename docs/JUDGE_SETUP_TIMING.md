# Judge setup timing (Windows, Hermes route)

Contest target: judge setup under 15 minutes. This page keeps two clocks apart:

- **Clean-machine prerequisites**: installing things and signing in. They happen outside this repository and are only estimated here.
- **Prepared-machine flow**: double-clicking `Start Agent Desk (Hermes).cmd` on a machine that already has the prerequisites. The launcher measures it on every run.

## Clean-machine prerequisites (estimates, not measured)

| Step | Estimate | Notes |
| --- | --- | --- |
| 64-bit Python 3.12+ from python.org | 3 to 5 min (estimate) | Tick "Add python.exe to PATH". |
| Docker Desktop with WSL2 | 15 to 45 min (estimate) | May need a restart. Start Docker Desktop and wait for "engine running". |
| Hermes Agent v0.23.4 by its own instructions | 5 to 10 min (estimate) | Other versions are UNVERIFIED; the launcher stops on them unless `--allow-other-hermes`. |
| Provider sign-in in Hermes (`hermes model`, your own key) | 2 to 5 min (estimate) | Done by the judge in Hermes; never in the launcher, a chat or the repository. |
| Clone or unpack the repository | 1 to 3 min (estimate) | Long paths: `git config --global core.longpaths true`, or a short folder. |

These figures are estimates for planning, not observations.

## Prepared-machine flow (measured by the launcher)

Each run appends one record to `<desk>\.launch\judge-timing.json` and writes `time GROUP/STEP: N s ok|failed` lines to `<desk>\.launch\launch.log`. The groups are:

- `prerequisites`: the checks page (includes installing missing pinned packages and `hermes gateway ensure`).
- `setup`: desk folders, Mailpit image pull (only when missing), Mailpit, shortcuts, the start steps (enrollment, owner key, readback, watcher and monitor, enrollment turns, which include model time), the Viewer, the readiness check. The time the judge spends entering the Intake key is subtracted.
- `judge`: the time the page waited for the judge (Hermes and provider, then the Intake key). This is people time, kept out of the machine time.
- `wall`: start to finish.

`Launch Desk` (the shortcut in the desk folder) also logs `time Mailpit`, `time Hermes gateways`, `time Viewer`, `time Desk (...)` and `time launch total` in the same log.

### Measured results

TODO (integrator): fill in from a real run on a prepared machine. Do not estimate here.

| Run | Machine | First launch: prerequisites / setup / judge / wall | Second launch: wall | Mailpit image pulled? | Notes |
| --- | --- | --- | --- | --- | --- |
| TODO | TODO | TODO | TODO | TODO | TODO |

Second launch: also record that no enrollment message was sent again (`<desk>\.monitor\start-enrollment.json` keeps the same `input_id` per role) and that no second watcher, monitor or Viewer started (`<desk>\.start\*.log`, `.launch\viewer.json`).
