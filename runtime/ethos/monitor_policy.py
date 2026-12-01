"""Pure wake/assessment policy. It cannot admit a turn or send any native message."""
from dataclasses import dataclass
from typing import Literal

WAKE_ATTEMPTS = 10
INACTIVITY_SECONDS = 600
DRIFT_TOOL_ITEMS = 300


@dataclass(frozen=True)
class Observation:
    role: Literal['worker', 'intake']
    run: bool | None
    owner_hold: bool | None
    current_work: bool | None
    route_verified: bool
    execution: Literal['idle', 'active', 'waiting_reply', 'deliberate_stop', 'unknown']
    pending_head: str | None
    approval_open: bool | None
    turn_end: Literal['completed', 'verified_failure', 'none', 'unclassified', 'interrupted']
    turn_id: str | None
    attempts_started_or_refused: int
    delivery_unknown: bool
    prior_wake_started: bool
    idle_seconds: float | None
    completed_tool_items: int | None
    trigger_id: str | None = None
    pending_known: bool = True
    already_notified: bool = False
    prior_wake_finished: bool = False
    ingest_backlog: int = 0
    desk_revision: int | None = None
    worker_continuation: str | None = None
    native_input_seq: int | None = None
    quiet_recovery_origin: str | None = None
    idle_pause: bool = False  # a role turned Run off with no owner hold: not a STOP
    work_id: str | None = None  # the Worker's current task; its wakes share one count
    retry_in: float = 0.0  # seconds left before a failed turn may be retried
    passed_over: tuple[str, ...] = ()  # older items or orders the monitor parked; the wake names them
    task_waiting: bool = False  # the Worker's current task waits on a dependency while a new order is offered
    timer_draining: bool = False  # the owner's run timer passed its deadline: only work already taken continues
    intake_view_approval: bool | None = None  # visual evidence only; never changes the wake policy
    tracked_active: bool = False  # exact started native admission for this monitor wake


@dataclass(frozen=True)
class Decision:
    action: Literal['wait', 'assess_continuity', 'schedule_existing', 'propose_wake', 'notify_exhausted']
    reason: str
    reference: str | None = None


def stalled(o: Observation) -> bool:
    return o.idle_seconds is not None and o.idle_seconds >= INACTIVITY_SECONDS


# assess_continuity tells the Director and Continuity once per stall (monitor.py); its reference
# names the kind. It never answers an approval, interrupts a turn or wakes the role.
def choose(o: Observation) -> Decision:
    # Only an owner hold stops the desk. A role's idle pause still lets new work wake it.
    if o.owner_hold is not False or (o.run is not True and not (o.run is False and o.idle_pause)):
        return Decision('wait', 'run is off or owner hold is present or unknown')
    if o.run is not True and o.role == 'worker' and o.trigger_id is None:
        return Decision('wait', 'idle pause: the Worker is woken only for new complete work')
    if not o.route_verified:
        return Decision('wait', 'no authenticated route')
    if o.approval_open is not False:
        if o.approval_open is True and stalled(o):
            return Decision('assess_continuity', 'approval open with no progress; never answered by the monitor',
                            'approval')
        return Decision('wait', 'approval is open or unobserved')
    if not o.pending_known or o.delivery_unknown:
        if o.pending_known and o.execution == 'active' and o.tracked_active and stalled(o):
            return Decision('assess_continuity', 'running monitor wake shows no progress; do not interrupt', 'hung')
        return Decision('wait', 'reconcile native input and delivery before any action')
    if o.current_work is not True:
        if o.role == 'intake' and o.ingest_backlog:
            return Decision('wait', f'{o.ingest_backlog} published drop(s) sitting un-ingested; '
                                    'the spool may not be running')
        return Decision('wait', 'no confirmed eligible work')
    if o.execution == 'active':
        if stalled(o):
            return Decision('assess_continuity', 'running turn shows no progress; do not interrupt', 'hung')
        if o.completed_tool_items is not None and o.completed_tool_items >= DRIFT_TOOL_ITEMS:
            return Decision('assess_continuity', 'tool use passed the drift threshold; do not interrupt', 'drift')
        return Decision('wait', 'leave the running role quiet')
    if o.execution != 'idle' or o.turn_end in ('unclassified', 'interrupted'):
        if o.execution in ('idle', 'unknown') and stalled(o):
            return Decision('assess_continuity', 'interrupted or unresolved turn with no progress; do not resume it',
                            'interrupted')
        return Decision('wait', 'leave explicit waits, interruptions and unknown execution quiet')
    if o.pending_head is not None:
        return Decision('schedule_existing', 'use precisely this eligible native queue head', o.pending_head)
    if o.quiet_recovery_origin is not None:
        return Decision('wait', 'exact Worker recovery completed with no new input or continuation', o.turn_id)
    if o.prior_wake_started and not o.prior_wake_finished:
        return Decision('wait', 'a wake for this observation already started and its turn has not ended')
    if o.turn_end in ('completed', 'verified_failure') and o.turn_id:
        reference = o.turn_id
    elif o.turn_end == 'none' and o.trigger_id:
        reference = o.trigger_id
    else:
        return Decision('wait', 'no classified turn end or eligible item identity')
    if o.attempts_started_or_refused >= WAKE_ATTEMPTS:
        if o.already_notified:
            return Decision('wait', 'exhaustion for this identity was already reported', reference)
        return Decision('notify_exhausted', 'notify Director and Continuity once', reference)
    if o.retry_in > 0:
        return Decision('wait', f'backing off {o.retry_in:.0f}s after a failed turn', reference)
    return Decision('propose_wake', 'recheck the same role, controls and pending inputs before admission', reference)
