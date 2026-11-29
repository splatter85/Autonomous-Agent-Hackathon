# Operator skill menu

| Skill | Open when | Procedure |
| --- | --- | --- |
| Director second opinion | A consequential choice could benefit from independent alternatives, assumptions, or pitfalls. Skip routine work. | [Director advice](DIRECTOR_ADVICE.md) |
| Iterative research | An uncertain claim or decision needs evidence beyond the approved local records, and the task permits research. | [Iterative research](ITERATIVE_RESEARCH.md) |

Use the Worker's existing native discovery for additional installed skills. This menu adds no tool, role, or permission.

## Receiving

**Why these skills exist.** Each skill below packages a job this Worker is likely to repeat, so you start at the work instead of rebuilding the steps. Read the skill, run its scripts if it has any, and check the result. If a skill or script breaks, report what happened so the Builder can fix it.

| Skill | Open when | Procedure |
| --- | --- | --- |
| Match the shipment | An approved order carries a packing slip. Run first, so duplicates and revisions are caught by purchase order and shipment ID. | [Match the shipment](receiving/MATCH_SHIPMENT.md) |
| Reconcile and report | The match says there is receiving work: compare the slip with the PO and dock count, and write the report. | [Reconcile and report](receiving/RECONCILE_AND_REPORT.md) |
| Deliver the result | The report is verified: reply in the same thread to the original email sender, or leave a desk drop's report in the output folder. | [Deliver the result](receiving/DELIVER_RESULT.md) |

A shipment order usually uses all three, in this order. Each script works only on desk paths outside `inbox/`, `originals/` and `desk-drop/`, and makes no model call.

## Calendar

| Skill | Open when | Procedure |
| --- | --- | --- |
| Calendar invitations | An approved order is about a meeting or carries a calendar file. Inspect it, then book it, ask the original sender for a new time, or report it. | [Calendar invitations](calendar/CALENDAR_INVITES.md) |

The script works under the same desk path rules, reads the invitation without changing it, and writes only `output/calendar/`.
