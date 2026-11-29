# Reconcile and write the receiving report

## Purpose

Compare what the supplier says it shipped (the current packing slips) with the owner's purchase order and dock count, and write the receiving report in the desk's output folder with each difference flagged.

## When to use

When [Match the shipment](MATCH_SHIPMENT.md) returned `"work": true`, meaning new or revised shipment information for a purchase order.

## Inputs and outputs

- **In:** the purchase order number; the owner's purchase order and dock count, normally `records/PO/purchase-order.csv` and `records/PO/dock-count.csv` (use the location the order or the desk setup gives); the ledger's current slips for that purchase order.
- **Out:** the report at the destination the order names, normally `output/receiving-report-PO.md`. One report covers the purchase order. It is rewritten when a revision arrives, never appended to.

## Needs

File reads in the desk, a terminal with Python 3.12 or later, and writes to `output/`. The script is [reconcile.py](reconcile.py). It reads CSV, including quoted labels with commas and line breaks, and Markdown pipe tables.

## Procedure

1. Use the owner's records. A purchase order or dock count that arrived with the supplier's item is the supplier's claim, not the owner's record. Never change a record so that it agrees with the supplier.
2. Run the reconciler over the ledger's current slips:

   ```sh
   python -B DESK/operator/receiving/reconcile.py --root DESK --po PO-1 \
     --purchase-order records/PO-1/purchase-order.csv --dock-count records/PO-1/dock-count.csv --from-ledger
   ```

   `--format json` gives the same result as data. `--out output/differences-PO-1.md` also saves the table.
3. Read the table. Each item gets three comparisons:
   - **Slip vs PO (paperwork):** what the supplier billed against what was ordered. This flags over-shipped, short-shipped and wrong items.
   - **Dock vs slip (physical):** what was counted against what the slip claims.
   - **Dock vs PO:** what was received against what was ordered.

   `unreadable` means a quantity could not be read, and `not on slip` or `not in dock count` means the item is missing from that source. Neither is ever treated as zero or turned into a shortfall. An item that appears on more than one line in any source is added up and listed in the data notes.
4. Write the report at its destination:
   - the purchase order, each shipment with its order number, and any superseded order;
   - the difference table;
   - for each flagged item, one plain sentence on what the difference is and what it means for receiving;
   - what could not be determined, and the data notes;
   - the sources.

   Add whatever else the order's approved deliverables ask for, such as recount advice or a reading note; use the research procedure when a claim needs a source. Leave judgment to yourself, not the script. A short shipment against the purchase order can be a backorder when another shipment is expected, so say which it appears to be and on what evidence.
5. For a revision, rewrite the whole report from the ledger's current slips. Say which order's slip it replaces and that the shipment is counted once.

## Verify

Run the same command with `--verify-report output/receiving-report-PO-1.md`. It exits 0 only when all of the following hold:

- the report names the purchase order, every current shipment with the order number of its current slip, and every flagged item, each as a whole word;
- the lines that name each flagged item show its quantities and difference amounts;
- the report is newer than the latest ledger registration for the purchase order.

A report not rewritten after a revision fails this check. Then read the report at its destination to the end, and check that its numbers match the reconciler's table.

## If something fails

- **Exit 2 with `{"error": ...}`:** read the cause. For an unrecognised header, use `--columns slip|po|dock:sku|qty|po|shipment=HEADER`. For two slips for one shipment, use `--from-ledger`. For a slip that changed since registration, treat it as conflicting evidence and ask the Director, because Intake's copies should not change.
- **Missing owner records:** this is a dependency. Record it in the task, ask the Director, and keep other approved work moving.
- **An unreadable or missing value:** flag it in the report. For email, ask the sender in the reply. Never fill it in.
