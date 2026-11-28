# Prompt 1 review handoff

This is a checkpoint from a fixed copy of the in-progress Prompt 1 runtime, not a review of a later Builder revision. The Builder owns the repairs and live acceptance. No live session identifiers, transcripts or desk records are published here.

## Observed

- An operator-principal gateway submission reached the bound Director, returned an exact acknowledgment, and reconciled against the admission ledger. This verified transport, not peer authentication.
- One synthetic drop was captured by the spool. The automatic Intake wake completed; the order and archive did not appear during the trial. Intake reported it could not verify Builder qualification. Recheck the actual enrollment and authorization, not only the run switch. Verify the existing item at its destination before calling the trial complete.
- In isolated fixtures, a complete, work-requesting order with no Current Objectives task did not wake the Worker. Closing a known task without resupplying fields erased its order and evidence, and repeating the close appended a duplicate. A regression suite on the pinned checkpoint also found management-path failures in status, stop, and dry-run validation. Monitor SHA-256 at that checkpoint: `2bdce136124b355ef16b3a8bf1e63fa51c60da571801496b97b8e3c12acd178e`.

## Acceptance for the repair

Re-run the isolated regressions on the final source. Verify intact order/evidence linkage after close, repeat-close behavior, a Worker wake for a newly complete authorized order, correct monitor status and cooperative stop, and the required companion notice or an explicit missing-capability result. Then verify a real order and receiving output at their destinations. Prompt 2 may prepare sources in parallel; its live installation and functional check depend on the working Prompt 1 handoff.
