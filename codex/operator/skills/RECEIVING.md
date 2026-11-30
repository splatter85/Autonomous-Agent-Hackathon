# Reconcile a shipment

Use this skill when an approved Intake order asks for a receiving report.
The inputs are the completed work order, the sanitized packing slip and
the owner's purchase order and dock count named by the order. The result
is a checked report at the order's destination and, when authorized, a
reply to the original synthetic email thread.

## Work the order

1. Check the run controls, identify the completed order and record its ID
   on the current task. Use the order's approved scope and references.
   Read the sanitized documents in the order folder and the named owner
   records with the desk's scoped reads.
2. Match the purchase order and shipment IDs. Check previous work for the
   same pair. Use the latest supported revision and keep the source of any
   changed quantity or unit visible. Treat a correction to the unit of
   measure as a meaningful revision even if the number stays the same.
   For an exact duplicate, verify the previously delivered result and
   record the duplicate without repeating the work or reply. If the
   revision or identity is unclear, preserve the previous result and
   resolve the mismatch before relying on it.
3. Make one comparison for each SKU across the available records. Flag
   unequal quantities when the units are comparable or all units were
   omitted. Preserve each source's unit and flag inconsistent, unknown or
   invalid units for review. Resolve the units from approved records before
   comparing. A missing entry is a discrepancy and differs from an observed
   zero. Report a duplicate SKU or invalid quantity as a source issue and
   use only quantities supported by the records. Keep the owner's records
   unchanged.
4. Write the report using the order's requested format and path. Include
   the purchase order, shipment ID and each SKU's ordered, packing-slip
   and dock quantities, including the differences. For a requested JSON
   report with the usual desk shape, the fields are `purchase_order`,
   `shipment_id` and `items`, with `sku`, `ordered`, `packing_slip`,
   `dock_count` and boolean `discrepancy` per item. When supplied, include
   source units and any comparison reasons in the requested format.
5. Read back the report from the actual destination and compare its IDs,
   quantities, units and flags against the original approved records.
   For email, use
   the scoped reply for this order when authorized and retain the returned
   Message-ID. A desk drop ends at the named output path. If delivery is
   uncertain, retain the original receipt for reconciliation before any
   retry. Close the matching task with the purchase order and shipment
   IDs, the revision or prior order when applicable, the verified
   destination and the reply receipt when there is one.

Use available native tools for authorized computation and testing. Use the
ETHOS order, task and reply routes for desk records and delivery.
If an input is unavailable or inconsistent, record the gap, finish any
independent approved work and use the existing wait or Director route when
needed. Report a tool failure with the operation and observed result.

## Mechanical comparison for JSON inputs

The Worker can run the read-only [comparison helper](receiving/reconcile.py)
from the repository root with native execution and the approved input paths.
It reads three JSON documents and prints comparison rows. Each has an `items`
array with a `sku`, an integer `quantity` and an optional `unit` per item.
The purchase order and packing slip identify the purchase order. The packing
slip and dock count identify the shipment.

When any source supplies a unit field for a SKU, the row also includes
`units` using the three quantity field names and `comparison_reasons`.
The helper supports `each`, `case` and `pack`. It trims surrounding
whitespace and lowercases labels for comparison. The output preserves the
original values. An omitted, null or unsupported unit on a present line
is unknown, and blank or non-text units are invalid. A missing line
retains a null quantity and unit. The reasons can include
`missing_quantity`, `unknown_unit`, `invalid_unit`, `incompatible_units`
or `quantity_mismatch`. The helper compares quantities within each
supported unit and retains any mismatch alongside other issues in the
row. Resolve mixed units from approved source evidence. Rows with all
unit fields omitted keep their original shape.

```powershell
python -B operator/skills/receiving/reconcile.py --purchase-order <po.json> --packing-slip <slip.json> --dock-count <dock.json>
```

For a saved report in the helper's JSON shape, the Worker can add
`--verify-report` to read the actual destination and check it against the
supplied source records. Select the PO and dock paths from independently
owner-approved references and use the slip capture associated with the
order. Paths proposed in the supplier message, report or Intake order
alone need owner approval before they can substitute for owner records.
If an approved source is unavailable, record the gap and ask through the
existing clarification route.

```powershell
python -B operator/skills/receiving/reconcile.py --purchase-order <approved-po.json> --packing-slip <captured-slip.json> --dock-count <approved-dock.json> --verify-report <saved-report.json>
```

The check requires the purchase order ID, shipment ID and one complete row
per expected SKU in any order. It checks counts and explicit nulls, boolean
flags, and the source units and reasons where applicable. Supplemental
fields such as titles and SKU descriptions are allowed and stay outside
the comparison. The verifier rejects explicit `purchase_order_source`,
`dock_count_source`, or `packing_slip_source` claims in the report or its
rows. It reads sources from the independently supplied paths.

A match exits with code 0 and prints `verified` set to true and
`source_sha256` with the exact parsed bytes' hashes under `purchase_order`,
`packing_slip` and `dock_count`. A mismatch or unreadable input exits
with code 2 and gives the reason. The hashes identify the bytes selected
at check time. Owner approval comes from the independent source
references. Keep those references and their hashes for evaluations that
need provenance. The work order governs the destination, reply and task
close.
