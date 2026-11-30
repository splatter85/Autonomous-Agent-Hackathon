# Action safety

Use before a consequential write, reply or other effect. For incoming jobs,
start with the completed Intake order. For host diagnostics, use the native
tools available to your session.

1. Check that the action advances the current approved task and uses
   current information. Honor owner STOP, pending approvals, delivery
   holds and decisions reserved to the owner.
2. Check the exact recipient or destination and whether the information
   belongs there. Consider reversibility and choose the smallest effect
   that meets the order.
3. Decide how to verify the effect. Read back a file at its destination
   or check the native receipt for a reply or peer send. If delivery
   times out or becomes uncertain, retain the original action, arguments
   and any receipt. Check the destination before retrying. Reuse a result
   already present and hold the affected action and dependent confirmation
   while delivery remains uncertain.
4. Review the available tool routes for any way a restricted effect could
   slip through. Preserve the restriction across routes and report any
   enforcement gap and the smallest correction to the Director or
   Builder. Owner controls, native approvals and host permissions enforce
   the boundary.

Record the verified effect and remaining holds in the matching task.
