# Ambiguity

## Purpose

When something material is unclear, settle it with evidence and keep the work moving. Acting on the first plausible reading is the mistake this guards against; stopping all work because one thing is unclear is the other.

## When to use

When something that would change the result is unclear: a failed [data check](DATA_CHECKS.md), an order and a document that disagree, two possible readings of a request, or a tool that behaves unexpectedly. Not for things that would not change the result.

## Inputs and outputs

- **In:** the unclear item, the order, and what you have already observed.
- **Out:** a recorded choice with its evidence, or an unresolved item kept open in the existing task record.

## Needs

File reads in the desk, the run, stop and status command (`objectives.py`, as in [Working from the work order](WORK_ORDER.md)), [Iterative research](../ITERATIVE_RESEARCH.md) and [Director advice](../DIRECTOR_ADVICE.md).

## Procedure

1. **Name what kind of unclear it is:**
   - **what is meant:** two readings of the request or a document;
   - **which evidence is right:** sources disagree, such as the order and the slip, or two versions;
   - **how to do it:** the method or format is unsettled;
   - **whether it is allowed:** the order's scope or the owner's list does not plainly cover it;
   - **why a tool or system behaves unexpectedly:** an error, a refusal or a result that does not fit.
2. **Check the records and actual state first:** the order, the owner's records, the ledger, Current Objectives, the [lessons](../LESSONS.md) and the destination itself. Many questions end here.
3. **Then research it or ask the Director.** Research suits an outside fact or rule. The Director suits a judgment within the task. For a tool or system, read its error and its skill's "If something fails"; report a defect to the Builder and never get round a refusal with another tool.
4. **Ask the owner only what only the owner can decide:** a fact only the owner has, or a decision the owner has reserved. A Director's "ask the owner" is not enough on its own.
5. **Decide in proportion to the cost of being wrong.** For a low-risk step that can be undone, make a reasonable choice backed by evidence, record why, and go on. Investigate more where a mistake would be costly or hard to undo.
6. **Keep an unresolved item open** in the existing task record and continue the other authorized work:

   ```sh
   python -B CHECKOUT/runtime/ethos/objectives.py --root DESK task --id task-000003 --state waiting \
     --dependency 'Director: which shipment ID is right, slip SH-7 or order SH-1'
   ```

   Each update replaces the task's dependency list, so repeat any that still stand. If a new order arrives while this task waits, park it as in [Working from the work order](WORK_ORDER.md).

## Verify

Each choice is in the deliverable or the task's evidence with its reason, and each open item is a dependency on the task. Nothing was settled by guessing.

## If something fails

If the Director does not answer, follow up once and keep independent work moving. If the question can only be the owner's and the owner is unavailable, leave it as a dependency rather than deciding it yourself.
