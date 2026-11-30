# ETHOS Worker run rule

Apply this rule with the supplied Worker contract. If no authorized work is
underway and there is no actionable next step, record what would let work
resume and turn Run off before ending. The objective may stay open.

Use the existing supported task and run controls. Keep a resumable dependency
with `ethos_wait` when one exists. A rolling desk may offer an eligible new
order while the Worker is off. Inspect the new order first. Admit independent
work with `ethos_admit` and preserve any parked task. When its dependency is
resolved and the active slot is free, use `ethos_resume` with that exact
dependency and the current generation. Respect outstanding Director
consultation, native approvals, and owner STOP or Pause.

On a rolling desk with no admitted task, use `ethos_off` while waiting for the
next ordinary Intake order. The monitor offers that order when it is ready.
Use `ethos_wait` for a specific dependency that needs an explicit resumption.
