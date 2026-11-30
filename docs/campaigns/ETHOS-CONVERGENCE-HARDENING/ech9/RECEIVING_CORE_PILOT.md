# ECH-9 receiving core pilot

Shared file: `runtime/operator/receiving/receiving_core.py`, vendored byte for byte (LF, binary copy; `.gitattributes`
marks it `-text`) from the Codex contest backup
`543f004809425c4cb456328b20e8ed244c6f27ad:operator/skills/receiving/receiving_core.py`, authored by the Codex ECH-9
Sol worker. Interface version 1. Neither entry edits its copy alone; a test pins the hash.

SHA-256 of `receiving_core.py`:
`6b2bc9dcae7a5c72dc7484aead992a74686dcecffd2faa57a78a591a3cc35f25`

## Interface

One pure function and nothing else (no scope, units or wording):

`compare_pair(left, right) -> None | (flag, magnitude)`, with left and right an int or None.
None means the source has no row, never zero; 0 is a present value.

- None: equal, or both missing
- `('over', left - right)` when left > right; `('short', right - left)` when left < right
- `('left-only', None)` / `('right-only', None)` when only that side is present
- ValueError for negatives, bools and any non-int.

Left is the measured side. Call order: slip vs PO (shipped, ordered), dock vs slip (counted, shipped), dock vs PO
(counted, ordered). Never pass an unreadable value in; the adapter keeps those items on `_compare`.

## Hermes adapter (reconcile.py), first slice

`_core_scope` admits an item only when each present source has exactly one row and a readable quantity, and either
every source is wholly unitless (missing rows allowed) or all three rows are present with the unit `each`
(case-insensitive, outer spaces stripped). Unreadable quantities, partial units, UNKNOWN, mixed or other units,
duplicates (including a SKU on two slips) and multi-shipment revisions stay on `_compare` (`_old_checks`).
In scope, `_core_checks` calls `compare_pair` for the three pairs and maps flags to the existing Hermes flags and
texts locally. Report text and JSON are unchanged. Each host keeps its own parsing, wording, state and receipts;
no durable schema or service.

`runtime/operator/test_receiving_core.py` has pure `compare_pair` cases (including bool and negative rejection) and a
shadow-equivalence grid of the old `_compare` path against the core path.

## Open point with Codex

Omitted unit on one side against an explicit unit on the other: Hermes `units_agree` treats it as no conflict,
Codex treats it as unknown_unit. Out of this slice by scope; unresolved.
