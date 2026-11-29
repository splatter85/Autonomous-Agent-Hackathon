# Action safety

## Purpose

Make sure a consequential action is the one the work needs, goes to the right place, and has a known effect, so that one mistaken decision does not become an unsafe or wrong result.

## When to use

Before a consequential action: sending a reply, booking the calendar, writing a deliverable to its destination, or any other external effect. Routine reads need none of this.

## Inputs and outputs

- **In:** the action you intend, with its exact parameters; the order; Current Objectives.
- **Out:** the action done once and verified at its destination, or held with the reason recorded on the task.

## Needs

The skill that performs the action, such as [Deliver the result](../receiving/DELIVER_RESULT.md) or [Calendar invitations](../calendar/CALENDAR_INVITES.md), and the run, stop and status command (`objectives.py`, as in [Working from the work order](WORK_ORDER.md)).

## Procedure

1. **Before the action, check:**
   - that it advances the authorized task;
   - that the recipient or destination is the right one and the information may go there;
   - whether it can be undone, and whether something smaller would do;
   - that the owner has not reserved the decision, and that the task information is still current: reread Current Objectives for an owner STOP or hold and the order for any change;
   - how you will verify the effect.
2. **Use the reviewed route.** Do the action with its skill's script or the native tool the skill names. Check that a restricted action cannot simply be done through another tool, such as the shell, the browser or another connector. If it can, do not use it: report the gap to the Builder with the smallest correction, and put a note in the review pile. Never weaken an approval or isolation setting to make work proceed. An approval prompt is surfaced and waited on, and a denial stands.
3. **Do it once, keeping the intended operation and its parameters.** Then verify the effect at the destination.

## Uncertain effects

The send rule from Prompt 1 applies to every external effect.

- A timeout is not a failure. Keep the original intended operation and its parameters, and check the destination before any retry: `reply.py check` or `invite.py check-reply` for mail, `ledger.py show` or `invite.py inspect` for the desk's own records, or read the file at its path.
- If it already happened, reuse that result and do only the genuinely missing part.
- If it cannot be established, hold the step: record it as a dependency on the task and keep other work moving. Never resend on your own; only the owner can release a resend, as [Deliver the result](../receiving/DELIVER_RESULT.md) describes.
- Do not confirm, report or close a step that depends on one still uncertain.

## What enforces the limits

Owner STOP, the native approvals and the host's permissions are the real limits. This skill describes a protection; it does not enforce one. You have full tool and file access on this machine so that you can fix what blocks the work; that access is not permission for an action the order, the owner's list or your rules do not allow, and a reviewed script's refusal is still a limit, not a fault to work around. If the desk has the optional per-session tool guard, its refusal is a limit too. When STOP or an owner hold is in Current Objectives, take no action.

## Verify

The effect reads correctly at its destination, and the task's evidence names it by desk path: the report, the reply copy `output/replies/N.eml` (the ledger keeps its Message-ID), `output/calendar/calendar.json`.

## If something fails

A script's refusal is the intended limit; do not get round it. Read the cause in that skill's "If something fails", and use [Ambiguity](AMBIGUITY.md) when the right action is unclear.
