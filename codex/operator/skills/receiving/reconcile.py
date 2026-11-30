"""Compare receiving records or verify a saved JSON report against them."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path


# Direct script and file-path imports both load the trusted sibling module.
compare_pair = run_path(str(Path(__file__).with_name("receiving_core.py")))["compare_pair"]


def unique_fields(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON object fields")
    return result


def read_record_with_bytes(path: Path, *, verify: bool = False) -> tuple[dict, bytes]:
    try:
        raw = path.read_bytes()
        record = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields if verify else None)
    except ValueError as error:
        if verify:
            raise ValueError(f"{path.name}: {error}") from error
        raise
    if not isinstance(record, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return record, raw


def read_record(path: Path, *, verify: bool = False) -> dict:
    record, _ = read_record_with_bytes(path, verify=verify)
    return record


def required_id(record: dict, key: str, label: str) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} needs a nonempty {key}")
    return value


UNIT_OMITTED = object()
SUPPORTED_UNITS = {"each", "case", "pack"}


def measurements(record: dict, label: str) -> dict[str, tuple[int, object]]:
    items = record.get("items")
    if not isinstance(items, list):
        raise ValueError(f"{label} needs an items array")
    result = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"{label} has an item that is not an object")
        sku = required_id(item, "sku", label)
        count = item.get("quantity")
        if sku in result:
            raise ValueError(f"{label} has duplicate SKU {sku}")
        if type(count) is not int or count < 0:
            raise ValueError(f"{label} has an invalid quantity for {sku}")
        result[sku] = (count, item.get("unit", UNIT_OMITTED))
    return result


def add_unit_details(row: dict, source_units: dict[str, object]) -> None:
    reasons = set()
    counts_by_unit: dict[str, set[int]] = {}
    for source, unit in source_units.items():
        count = row[source]
        if count is None:
            reasons.add("missing_quantity")
        elif unit is UNIT_OMITTED or unit is None:
            reasons.add("unknown_unit")
        elif not isinstance(unit, str) or not unit.strip():
            reasons.add("invalid_unit")
        else:
            label = unit.strip().lower()
            if label in SUPPORTED_UNITS:
                counts_by_unit.setdefault(label, set()).add(count)
            else:
                reasons.add("unknown_unit")
    if len(counts_by_unit) > 1:
        reasons.add("incompatible_units")
    if any(len(counts) > 1 for counts in counts_by_unit.values()):
        reasons.add("quantity_mismatch")

    row["units"] = {
        source: None if unit is UNIT_OMITTED else unit
        for source, unit in source_units.items()
    }
    row["comparison_reasons"] = sorted(reasons)
    row["discrepancy"] = bool(reasons)


def compare(purchase_order: dict, packing_slip: dict, dock_count: dict) -> dict:
    po = required_id(purchase_order, "purchase_order", "Purchase order")
    shipment = required_id(packing_slip, "shipment_id", "Packing slip")
    if required_id(packing_slip, "purchase_order", "Packing slip") != po:
        raise ValueError("Packing slip refers to a different purchase order")
    if required_id(dock_count, "shipment_id", "Dock count") != shipment:
        raise ValueError("Dock count refers to a different shipment")
    if purchase_order.get("shipment_id", shipment) != shipment or dock_count.get("purchase_order", po) != po:
        raise ValueError("An optional order or shipment reference conflicts with the packing slip")

    ordered = measurements(purchase_order, "Purchase order")
    shipped = measurements(packing_slip, "Packing slip")
    counted = measurements(dock_count, "Dock count")
    missing = (None, UNIT_OMITTED)
    rows = []
    for sku in sorted(ordered.keys() | shipped.keys() | counted.keys()):
        order_qty, order_unit = ordered.get(sku, missing)
        ship_qty, ship_unit = shipped.get(sku, missing)
        dock_qty, dock_unit = counted.get(sku, missing)
        row = {
            "sku": sku,
            "ordered": order_qty,
            "packing_slip": ship_qty,
            "dock_count": dock_qty,
        }
        units = {"ordered": order_unit, "packing_slip": ship_unit, "dock_count": dock_unit}
        unitless = all(unit is UNIT_OMITTED for unit in units.values())
        explicit_each = tuple(units.values()) == ("each", "each", "each")
        if unitless or explicit_each:
            pairs = (
                compare_pair(ship_qty, order_qty),
                compare_pair(dock_qty, ship_qty),
                compare_pair(dock_qty, order_qty),
            )
            flags = {result[0] for result in pairs if result is not None}
            missing_count = bool(flags & {"left-only", "right-only"})
            counts_differ = bool(flags & {"over", "short"})
            row["discrepancy"] = missing_count or counts_differ
            if explicit_each:
                row["units"] = units
                reasons = []
                if missing_count:
                    reasons.append("missing_quantity")
                if counts_differ:
                    reasons.append("quantity_mismatch")
                row["comparison_reasons"] = reasons
        else:
            row["discrepancy"] = len({order_qty, ship_qty, dock_qty}) > 1
            add_unit_details(row, units)
        rows.append(row)
    return {"purchase_order": po, "shipment_id": shipment, "items": rows}


SOURCE_CLAIM_FIELDS = {"purchase_order_source", "dock_count_source", "packing_slip_source"}


def reject_source_claims(record: dict, label: str) -> None:
    claims = SOURCE_CLAIM_FIELDS.intersection(record)
    if claims:
        names = ", ".join(sorted(claims))
        raise ValueError(f"{label} contains unsupported source claim fields ({names}). "
                         "Supply source paths independently of the report.")


def verify_report(report: dict, expected: dict) -> None:
    reject_source_claims(report, "Saved report")
    missing_fields = expected.keys() - report.keys()
    if missing_fields:
        raise ValueError(f"Saved report is missing required fields: {', '.join(sorted(missing_fields))}")
    for field in ("purchase_order", "shipment_id"):
        if report[field] != expected[field]:
            raise ValueError(f"Saved report {field} does not match the supplied sources")
    if not isinstance(report["items"], list):
        raise ValueError("Saved report needs an items array")

    expected_rows = {row["sku"]: row for row in expected["items"]}
    seen = set()
    for row in report["items"]:
        if not isinstance(row, dict):
            raise ValueError("Saved report has an item that is not an object")
        sku = required_id(row, "sku", "Saved report item")
        if sku in seen:
            raise ValueError(f"Saved report has duplicate SKU {sku}")
        seen.add(sku)
        if sku not in expected_rows:
            raise ValueError(f"Saved report has unexpected SKU {sku}")
        expected_row = expected_rows[sku]
        reject_source_claims(row, f"Saved report row for SKU {sku}")
        if expected_row.keys() - row.keys():
            raise ValueError(f"Saved report is missing required fields for SKU {sku}")
        if {"units", "comparison_reasons"}.intersection(row.keys() - expected_row.keys()):
            raise ValueError(f"Saved report has unexpected unit fields for SKU {sku}")
        for field, expected_value in expected_row.items():
            # Python equality alone conflates JSON booleans, integers and floats.
            actual = json.dumps(row[field], sort_keys=True, allow_nan=False)
            wanted = json.dumps(expected_value, sort_keys=True, allow_nan=False)
            if actual != wanted:
                raise ValueError(f"Saved report {field} for SKU {sku} does not match the comparison")
    missing = expected_rows.keys() - seen
    if missing:
        raise ValueError(f"Saved report is missing SKUs {', '.join(sorted(missing))}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--purchase-order", required=True, type=Path)
    parser.add_argument("--packing-slip", required=True, type=Path)
    parser.add_argument("--dock-count", required=True, type=Path)
    parser.add_argument("--verify-report", type=Path,
                        help="Check a saved JSON report against the supplied approved input paths")
    args = parser.parse_args()
    sources = {"purchase_order": args.purchase_order, "packing_slip": args.packing_slip,
               "dock_count": args.dock_count}
    try:
        if args.verify_report is None:
            result = compare(*(read_record(path) for path in sources.values()))
        else:
            loaded = {name: read_record_with_bytes(path, verify=True) for name, path in sources.items()}
            expected = compare(*(record for record, _ in loaded.values()))
            verify_report(read_record(args.verify_report, verify=True), expected)
            result = {
                "verified": True,
                "report": str(args.verify_report),
                "source_sha256": {name: sha256(raw).hexdigest() for name, (_, raw) in loaded.items()},
            }
    except (OSError, ValueError) as error:
        parser.exit(2, f"Receiving comparison: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
