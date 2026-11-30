# DRAFT: One receiving order in three calls

DRAFT. Installed only with the owner's approval. It does not replace [Match the shipment](MATCH_SHIPMENT.md), [Reconcile and report](RECONCILE_AND_REPORT.md) or [Deliver the result](DELIVER_RESULT.md); it runs their scripts for you, in their order, and stops wherever they would stop.

## Purpose

Handle one approved receiving order with three calls: `prepare`, write the prose, `finish`. The script [order_step.py](order_step.py) does the mechanical steps and refuses anything that could lose work or send a wrong reply.

## Needs

A terminal with Python 3.12 or later, the desk scripts at `DESK/operator/receiving/`, and `objectives.py` from the checkout (`--objectives CHECKOUT/runtime/ethos/objectives.py`). Your Worker session is read from the desk's `role-bindings.json`; pass `--session WORKER_SESSION` from your role notes if asked.

## The loop

1. **Prepare.**

   ```sh
   python -B DESK/operator/receiving/order_step.py prepare --root DESK --order 000012 \
     --objectives CHECKOUT/runtime/ethos/objectives.py
   ```

   It admits the task (`task-000012`), reads the purchase order, shipment, slip and route from the order's own labelled lines and its folder, registers the slip, reconciles from the ledger and writes `output/receiving-report-PO.md`. It prints one JSON object: `class`, `po`, `shipment`, `route`, `report`, `register`, `reconcile` (flagged items with their check texts, matching items, data notes) and `needs_judgment`.

   The report is one per purchase order and covers every shipment in the ledger. When an earlier shipment's report is already on disk, a new shipment's order replaces it: `report_state` is `new-shipment`, and the old report, with its prose, is kept at `report_state.backup`. Write the prose again for the whole purchase order (`Shipments compared` lists each shipment and its order).

2. **Write the prose** around the reconciler's section in the report, with your file tools. Keep the section's table rows and Sources lines exactly as written. Use the fixed wording below, filled from the table and the order; add nothing else.

   - Before the section:

     ```
     # Receiving report for {PO}

     Purchase order {PO}. Shipment {SH} against order {N}{ (desk drop)}. {SUPERSEDE}
     ```

     `{SUPERSEDE}` is `No earlier order is superseded by this one; this is the first slip recorded for the shipment.`, or for a revision `This order's slip replaces order {OLD}; the shipment is counted once.`
   - After the last `- Dock count ...` line, when anything is flagged: a `## Flagged items` list with one bullet per flagged item, `The other {k} items ({list}) match across the purchase order, the packing slip and the dock count.`, and a `## What could not be determined` list.
   - One bullet per flag, for example: `- {SKU}: the supplier's slip claims {slip} and the purchase order ordered {po}, but the dock counted {dock} - the shipment is short-received by {n} units against both the slip and the purchase order. Cause of the difference is not known.` For `unreadable`: `- {SKU}: a quantity in {source} could not be read. It is not treated as zero and no figure is supplied; check the source.` For `units differ; not compared`: say the two sides are in different units, are not compared, and the item is flagged for the owner.
   - Wording rules: what the supplier claims is the supplier's and unconfirmed; never suggest a cause ("cause not known"); a request the order left out is left for the owner.

3. **Finish.**

   ```sh
   python -B DESK/operator/receiving/order_step.py finish --root DESK --order 000012 \
     --objectives CHECKOUT/runtime/ethos/objectives.py
   ```

   It verifies the report (recording it in the ledger), sends the email reply once to the sender record's `from` address (a desk drop sends nothing), checks delivery, closes the task with its evidence and names the next waiting order in `next_order`. Take that order next with step 1.

## Stop rules

Read `class` and `reason`; every refusal is in the JSON.

- **Exit 0** (`ready`, `done`): carry on.
- **Exit 2, refused.** Nothing further was done.
  - `no-work`: the order says Work requested: No. Do nothing with it.
  - `incomplete`: wait for Intake's `END OF ORDER`.
  - `held`: the task was not admitted (another task is open, the order is not archived, already closed, owner STOP). Nothing was registered, written or sent. Do not work round it. "Not archived" right after Intake wrote the order is normal: the spool archives it once the folder settles, so run `prepare` again in about 10 seconds.
  - `report-exists`: the report on disk does not verify and differs from a fresh reconciliation. Read it. Rerun `prepare` with `--rebuild` only when its content is stale (a revision, a changed record); the old file is kept under `output/report-backups/`.
  - `report-recorded`: the ledger records that report for this shipment's current order; it is never rebuilt. Ask the Director.
  - `stopped` (from `finish`): the owner's STOP is in force (or unknown). No reply was sent and the task stays open; wait for the owner to start the run again, then run `finish`. A desk drop, or an email whose reply is not possible, sends nothing and still closes under STOP.
  - `not-current`: this order is not the current task (finished already, or another task is open). Never send by hand.
  - `send-refused`, `close-refused`, `session`, `setup`, `refused`, `error`: record what it says as a dependency for the Director; report a script defect to the Builder.
- **Exit 3, needs judgment.** Each point is in `needs_judgment`.
  - From `prepare` before anything was registered (the order is ambiguous, the owner's records are missing, the order and sender record disagree, a purchase order that cannot name a file): use [Ambiguity](../resilience/AMBIGUITY.md), set the task waiting with the dependency, and keep other work moving.
  - From `prepare` after the report is written (a revision, a `reply_to` or Reply-To left out, unreadable quantities, an email with no single From or Message-ID): handle each point in the prose or the review pile, then run `finish`. An email with no single From or Message-ID is worked but never answered: `finish` closes it with `reply_state` `not-possible` and sends nothing.
  - A duplicate, stale or superseded order: follow [Match the shipment](MATCH_SHIPMENT.md) for its status.
  - `report-problems`: fix the report so it verifies, then run `finish` again. Nothing was sent.
  - `reply-uncertain`: the reply is not proven delivered. **Never resend.** Running `finish` again only checks; it never sends a second time. Set the task waiting with a dependency for the Director or the owner, as in [Deliver the result](DELIVER_RESULT.md).
