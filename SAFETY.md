# SAFETY.md (DRAFT)

Each claimed control, what enforces it, and what its tests showed. "Code" means a Python program or Hermes hook enforces it. "Prompt" means a role's instructions ask for it and nothing stops a disobedient model. Test results here are from unit tests and disposable fixtures unless it says live. Re-run before release: `Setup.cmd --verify`. Figures in this draft were not re-measured when it was written (UNVERIFIED until run).

| Control | Enforced by | Test | Status |
|---|---|---|---|
| Intake can write only to `work-orders` and `review-pile`; no delete, move, patch | Code: `ethos-intake-scope` hook (`pre_tool_call`) | `runtime/ethos/tests/test_intake_scope.py`; native dispatch probe `native_intake_scope.py` on a disposable profile | Tested on a disposable profile; enabled on the Intake profile; a real dispatch probe against the live enrolled session is still outstanding |
| Original submissions are byte copies; a second scan adds nothing; numbers are never reused | Code: `inbox.py` | `test_inbox.py` | Unit tested |
| Replies go only to the recorded original sender, from a sandbox address, through loopback SMTP, with a saved copy | Code: `runtime/operator/receiving/reply.py`, `ledger.py` | `runtime/operator/test_receiving.py` | Unit tested; real Mailpit reply path exercised only in earlier live trials |
| Worker writes only under `output/` when using the receiving helpers | Code, but only inside the helpers (`desk.py`) | `test_receiving.py` | Does not bind the Worker's native file/terminal tools |
| Worker, Director, Continuity stay inside the desk and out of `originals`, `role-bindings.json`, the objective record | Prompt only (role contracts) | none | **Not enforced.** Per-session guard not built (board 3C). Untested |
| Monitor wakes a role only when eligible (enrolled, idle, no hold, authorized work) and never resends an uncertain wake | Code: `monitor.py`, `monitor_policy.py` | `test_monitor.py`, `test_monitor_policy.py`, `native_monitor_recovery.py` | Unit tested and run headless on a disposable desk; the revised monitor is not cut over to a live desk |
| Owner STOP / start | Code: `owner_controls.py`, applied by the watching monitor | `test_owner_controls.py` | Unit tested. Not yet exercised on a live desk or real Desktop session |
| Peer identity of role-to-role messages | None | none | **Unavailable.** The SDK route proves transport, not who sent it; per-peer keys are not enabled |
| No model keys, mail or private data in the repository | Process (this release check) | secret scan of tree and history | Not yet run (UNVERIFIED) |
| Mail stays local | Code/config: Mailpit published on `127.0.0.1` only, no relay; `reply.py` accepts loopback SMTP only | `test_receiving.py`; `runtime/ethos/compose.yaml` | Config reviewed; no egress filter exists for the roles themselves |

## STOP scope

Owner STOP is recorded as a hold in `current-objectives.json`. The watching monitor applies it at the top of each cycle and about every 3 seconds while waiting, before any role is observed; no `objectives.py` command can release it. The process stop (`monitor.py --stop`) is not the owner hold.

In-flight effects: an already accepted wake, a running model turn, a tool call underway, and an email already handed to SMTP are not recalled by STOP. Hermes offers no atomic "check owner controls and submit", so the monitor rechecks before admission only. The Worker's own end-of-turn rules ask it to stop; that is a prompt.

## Known limits (from `runtime/ethos/README.md`, "Owner controls")

- Not an OS boundary: every role runs as the same Windows user. A role that forges a Desktop row in the Hermes store, edits the external ledger, or reads the owner key can defeat the controls.
- The chat route is weaker than it looks: Hermes takes the `hermes-desktop` client label from the connecting client and documents it as not authentication, and `clarify_batch` is an ordinary submit parameter. Any same-user gateway client, including a role steered by a bad order, can submit a Desktop-shaped `start` and have it accepted. Treat chat `start` as a convenience, not proof of the owner; the signed visualizer control is the stronger route.
- In the safe direction, a `stop` from a steer row counts whoever typed it, so a role or letter that reaches a steer can stop the desk. Only an owner start releases it.
- The owner-only guarantee for typed start/stop is not met on a single Windows account; it needs roles in a separate account or sandbox.
- `--once` monitor runs do not apply owner inputs; only the watching monitor does.
- Not yet exercised on a live desk or real Hermes Desktop session.

## Unavailable or untested

- Per-session tool guard for Worker, Director and Continuity (not built).
- Authenticated peer identity (not available in this layout).
- Live positive proof of an owner-typed command, and live handling of rejected Crosstalk, script and email STOP/start attempts (pending).
- Official Trap Pack results: not yet run on this candidate (see `tests/`, when committed).
- Setup from a clean checkout by an independent person: not yet done.
