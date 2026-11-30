# Match the shipment: related orders, duplicates and revisions

## Purpose

Before any receiving work, decide whether an approved order brings new information, a revision of a shipment already received, or an exact duplicate. Related orders are matched by purchase order and shipment ID, regardless of case and spacing. The answer is recorded in the desk's ledger, `output/receiving-ledger.json`, so a duplicate produces no second report or reply, and a revision replaces the earlier slip instead of being added to it.

## When to use

For every approved work order that carries a packing slip, after you record the order as a task in Current Objectives and before you reconcile or reply. Use it the same way for email and desk drops, and when the order says the item replaces an earlier one.

## Inputs and outputs

- **In:** the order number; the packing slip Intake copied into `work-orders/N/` (CSV, or a Markdown pipe table); the purchase order and shipment ID; the route. The route is `email` when the order says the result is a reply to the From address in the same thread, and `desk-drop` when it names the desk's output folder. For email, the reply target is the **sender record** `DESK/sender-records/N.json`, written by the model-free capture route rather than by any model. Its form is `{"schema": "ethos.sender-record.v1", "number": "N", "from": "...", "message_id": "<...>", "subject": "..."}`. The record decides. The order only has to agree with it:
  - The order must name the recorded sender address somewhere; prose such as "send it to the From address ..." is fine.
  - Labelled `From:` or `Message-ID:` lines are optional. When present, they must match the record: the address regardless of case, the Message-ID exactly.

  You do not read the captured original, and no other address in the order, such as "please reply to ...", is ever used.
- **Out:** one ledger entry and a JSON result with `status` (`new`, `revision`, `duplicate`, `stale` or `already-registered`), `work` (whether the report must be written or rewritten), `reply` (`send` or `none`), `current` (the order whose slip now stands for this shipment) and any data notes.

## Needs

File reads in the desk, a terminal with Python 3.12 or later, and writes to `output/`. The script is [ledger.py](ledger.py), with [desk.py](desk.py) beside it. `DESK` below is the desk root named in your enrollment notes; the scripts are installed at `DESK/operator/receiving/`.

## Procedure

1. Read the order, not the inbox or the originals. Take the purchase order, shipment ID, slip and route from it. If the order gives no shipment ID but the slip has a shipment column, use the slip's value. If the two disagree, or either is missing, that is an ambiguity about evidence: check the owner's records, then ask the Director, and keep other work moving.
2. Register the order:

   ```sh
   python -B DESK/operator/receiving/ledger.py --root DESK register --order 000003 \
     --slip work-orders/000003/packing-slip.csv --po PO-1 --shipment SH-1 --route email
   ```

   The script takes the sender, Message-ID and subject from the sender record and checks that the order agrees. If you also pass `--sender` or `--message-id`, they must match the record. For a desk drop, use `--route desk-drop` and pass neither.
3. Act on the status:
   - `new`: do [Reconcile and report](RECONCILE_AND_REPORT.md), then [Deliver the result](DELIVER_RESULT.md).
   - `revision`: the ledger now uses this order's slip for the shipment and keeps the earlier one as superseded. Rewrite the report from the ledger and say which order it supersedes, then deliver. An emailed revision gets its own same-thread reply, and the superseded order cannot be sent a new reply. A later order with a fresh Message-ID that genuinely goes back to an earlier slip's lines is also a revision.
   - `duplicate`: the same lines as the shipment's current slip (`duplicate_of`), with every quantity readable and the raw text identical. A slip with an unreadable quantity is never a duplicate. This order gets no reply of its own.
   - If `redelivery_of` is present, the spool verified the same captured sender, original Message-ID and input as an earlier email. It is a no-work, no-reply replay even if a newer slip is current. `order_step prepare` closes the replay without modifying the report or sending anything. Same captured identity with changed or unverified content is held for the Director.
     - With `"work": false`, the current order's report is recorded and still verifies. Close the task with the ledger entry and that report as evidence.
     - With `"work": true`, the current order's work was never finished, for example because of a crash after registration. Finish it for the current order: reconcile, report, and deliver for order `duplicate_of` if its reply was not sent. Then close.
   - `stale`: this information is older than the current slip because it was registered after a later order. Leave the report as it is. Record it in the task's evidence, and add a review-pile note if the order shows the sender expects something.
   - `already-registered`: you registered this order before, perhaps before a restart. Do not repeat anything. Run `ledger.py --root DESK show --order N`, check the report and the reply state, and do only the missing part.
4. If the order says it replaces an earlier item, the ledger still decides by content and the spool's captured arrival times when available. A retry can get a higher order number long after it actually arrived. Different-route corrections with ambiguous arrival timing do not replace the current slip without review. A slip identical to the current one is a duplicate. A different shipment ID is a separate shipment, not a revision. If the order's claim and the ledger disagree in a way that changes the report, ask the Director.

## Verify

`ledger.py --root DESK show --order N` shows the entry with the expected status. `ledger.py --root DESK current --po PO` lists exactly one current slip for each shipment of the purchase order, along with the orders it superseded.

## If something fails

The script prints `{"error": ...}` and exits 2 without changing the ledger. Each error names its cause:

- **The order is incomplete.** Wait for Intake's `END OF ORDER`.
- **No sender record.** The capture route has not confirmed the sender. Do not reply. Record a dependency for the Director; the Worker does not write that file (only the capture route does).
- **The order disagrees with the record.** This covers an order that does not name the recorded sender, a labelled `From:` or `Message-ID:` line that differs, two different labelled lines, or a mismatch with `--sender`. Do not reply. Ask Intake once through the existing route, then record a dependency.
- **A column is unrecognised.** Name it with `--columns slip:qty=HEADER`.
- **A path is refused.** Work from the order folder.

Do not edit the ledger by hand or copy anything out of `inbox/` or `originals/`. If the script itself is wrong, report what happened to the Builder and keep a short note in the lessons if it cost you time.
