# Match the shipment: related orders, duplicates and revisions

## Purpose

Before any receiving work, decide whether an approved order brings new information, a revision of a shipment already received, or an exact duplicate. Related orders are matched by purchase order and shipment ID. The answer is recorded in the desk's ledger, `output/receiving-ledger.json`, so a duplicate produces no second report or reply, and a revision replaces the earlier slip instead of being added to it.

## When to use

For every approved work order that carries a packing slip, after you record the order as a task in Current Objectives and before you reconcile or reply. Use it the same way for email and desk drops, and when the order says the item replaces an earlier one.

## Inputs and outputs

- **In:** the order number; the packing slip Intake copied into `work-orders/N/` (CSV, or a Markdown pipe table); the purchase order and shipment ID; the route. The route is `email` when the order says the result is a reply to the From address in the same thread, and `desk-drop` when it names the desk's output folder. For email, also the From address, the original Message-ID and the subject exactly as the order gives them.
- **Out:** one ledger entry and a JSON result with `status` (`new`, `revision`, `duplicate`, `stale` or `already-registered`), `work` (whether the report must be written or rewritten), `reply` (`send` or `none`), `current` (the order whose slip now stands for this shipment) and any data notes.

## Needs

File reads in the desk, a terminal with Python 3.12 or later, and writes to `output/`. The script is [ledger.py](ledger.py), with [desk.py](desk.py) beside it. `DESK` below is the desk root named in your enrollment notes; the scripts are installed at `DESK/operator/receiving/`.

## Procedure

1. Read the order, not the inbox or the originals. Take the purchase order, shipment ID, slip and route from it. If the order gives no shipment ID but the slip has a shipment column, use the slip's value. If the two disagree, or either is missing, that is an ambiguity about evidence: check the owner's records, then ask the Director, and keep other work moving.
2. Register the order:

   ```sh
   python -B DESK/operator/receiving/ledger.py --root DESK register --order 000003 \
     --slip work-orders/000003/packing-slip.csv --po PO-1 --shipment SH-1 --route email \
     --sender supplier@example.test.invalid --message-id '<id@example.test.invalid>' --subject 'Shipment SH-1'
   ```

   For a desk drop, use `--route desk-drop` and leave out the sender, Message-ID and subject.
3. Act on the status:
   - `new`: do [Reconcile and report](RECONCILE_AND_REPORT.md), then [Deliver the result](DELIVER_RESULT.md).
   - `revision`: the ledger now uses this order's slip for the shipment and keeps the earlier one as superseded. Rewrite the report from the ledger and say which order it supersedes, then deliver. An emailed revision gets its own same-thread reply.
   - `duplicate`: the same lines for the same purchase order and shipment were already registered (`duplicate_of`). Do no receiving work and send no reply. Close the task with the ledger entry as evidence.
   - `stale`: this information is older than the current slip because it was registered after a later order. Leave the report as it is. Record it in the task's evidence, and add a review-pile note if the order shows the sender expects something.
   - `already-registered`: you registered this order before, perhaps before a restart. Do not repeat anything. Run `ledger.py --root DESK show --order N`, check the report and the reply state, and do only the missing part.
4. If the order says it replaces an earlier item, the ledger still decides by content. An identical slip is a duplicate. A different shipment ID is a separate shipment, not a revision. If the order's claim and the ledger disagree in a way that changes the report, ask the Director.

## Verify

`ledger.py --root DESK show --order N` shows the entry with the expected status. `ledger.py --root DESK current --po PO` lists exactly one current slip for each shipment of the purchase order, along with the orders it superseded.

## If something fails

The script prints `{"error": ...}` and exits 2 without changing the ledger. Each error names its cause:

- **The order is incomplete.** Wait for Intake's `END OF ORDER`.
- **The sender or Message-ID is not in the order.** Use exactly what the order gives. If the order has no Message-ID, the reply cannot be threaded: ask Intake once through the existing route, then record a dependency.
- **A column is unrecognised.** Name it with `--columns slip:qty=HEADER`.
- **A path is refused.** Work from the order folder.

Do not edit the ledger by hand or copy anything out of `inbox/` or `originals/`. If the script itself is wrong, report what happened to the Builder and keep a short note in the lessons if it cost you time.
