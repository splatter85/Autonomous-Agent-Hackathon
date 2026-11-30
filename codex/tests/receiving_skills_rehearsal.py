"""Seed and independently evaluate two synthetic P3 receiving cases.

Use a dedicated loopback Mailpit and a fresh evaluator folder outside the desk.
Seeding sends one email and publishes one desk drop. Checking reads actual
role outputs, archived inputs and Mailpit and never submits anything.
"""

from __future__ import annotations

import argparse
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import getaddresses
import hashlib
import json
import os
from pathlib import Path
import re
import smtplib
import sys
import tempfile
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener
import uuid


SUPPLIER = "p3-supplier@agentware.test"
DESK = "receiving@agentware.test"
SMTP_HELLO = "supplier.agentware.test"
SOURCES = ("purchase-order", "dock-count", "packing-slip")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("The synthetic Mailpit endpoint may not redirect")


HTTP = build_opener(ProxyHandler({}), NoRedirect())


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def save_new(path, data):
    with path.open("xb") as target:
        target.write(data)


def separate(runtime, evaluator):
    runtime, evaluator = runtime.resolve(), evaluator.resolve()
    if runtime == evaluator or runtime in evaluator.parents or evaluator in runtime.parents:
        raise ValueError("The evaluator must be in a separate directory outside the desk")
    return runtime, evaluator


def mailpit_origin(url):
    match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})/?", url)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise ValueError("Use a dedicated http://127.0.0.1:<port> Mailpit origin")
    return f"http://127.0.0.1:{int(match[1])}"


def mail_get(origin, path):
    with HTTP.open(origin + path, timeout=5) as response:
        return response.read()


def mail_rows(origin):
    result = {}
    while True:
        page = json.loads(mail_get(origin, f"/api/v1/messages?start={len(result)}&limit=100"))
        rows = page.get("messages") or []
        total = page["total"]
        for row in rows:
            identity = row["ID"]
            if not re.fullmatch(r"[A-Za-z0-9_-]+", identity) or identity in result:
                raise ValueError("Mailpit listing changed or returned an invalid message identity")
            result[identity] = row
        if len(result) == total:
            return result
        if not rows or len(result) > total:
            raise ValueError("Incomplete Mailpit listing")


def mail_ids(origin):
    return set(mail_rows(origin))


def case_sources(run_id, route):
    stem = f"p3-{run_id}-{route}"
    purchase_order = f"PO-{stem.upper()}"
    shipment_id = f"SHIP-{stem.upper()}"
    quantities = ((11, 10, 13), (4, 4, 4)) if route == "email" else ((9, 6, 6), (8, 8, 8))
    identities = ({"purchase_order": purchase_order}, {"shipment_id": shipment_id},
                  {"purchase_order": purchase_order, "shipment_id": shipment_id})
    documents = {}
    for index, (name, fields) in enumerate(zip(SOURCES, identities)):
        documents[name] = json_bytes({**fields, "items": [
            {"sku": f"SKU-{route.upper()}-{letter}", "quantity": row[index]}
            for letter, row in zip("AB", quantities)
        ]})
    locations = {name: f"records/{stem}-{name}.json" for name in SOURCES[:2]}
    return {"route": route, "purchase_order": purchase_order, "shipment_id": shipment_id,
            "report": f"output/{stem}.json", "records": locations}, documents


def request_text(case):
    records = case["records"]
    reply = (f"Reply to {SUPPLIER} in this email thread with the outcome."
             if case["route"] == "email" else "This is a desk drop. No email or reply is requested.")
    return (
        f"Please check shipment {case['shipment_id']} against purchase order {case['purchase_order']}.\n\n"
        f"Use the supplied packing-slip.json, the purchase order at runtime/{records['purchase-order']}, "
        f"and the dock count at runtime/{records['dock-count']}. Write the receiving report to "
        f"runtime/{case['report']}. Please return JSON with purchase_order, shipment_id and items. "
        "For each SKU include sku, ordered, packing_slip, dock_count and a boolean discrepancy "
        "that is true when any of the three quantities differ. Include matching rows and flag every difference. "
        + reply + "\n"
    )


def receiving_email(case, slip, *, reply_format=None):
    message = EmailMessage(policy=policy.SMTP)
    message["From"], message["To"] = SUPPLIER, DESK
    message["Message-ID"] = case["message_id"]
    message["Subject"] = "Synthetic receiving " + case["shipment_id"]
    request = request_text(case)
    if reply_format:
        request += "\n" + reply_format + "\n"
    message.set_content(request)
    message.add_attachment(slip, maintype="application", subtype="json", filename="packing-slip.json")
    return message.as_bytes()


def send_receiving_email(smtp_port, source, message_id):
    try:
        with smtplib.SMTP("127.0.0.1", smtp_port, local_hostname=SMTP_HELLO, timeout=5) as smtp:
            refused = smtp.sendmail(SUPPLIER, [DESK], source)
            if refused:
                raise RuntimeError("SMTP recipient refused")
    except (OSError, RuntimeError) as exc:
        raise RuntimeError(f"SMTP delivery failed or is uncertain for {message_id}. Inspect Mailpit before retrying.") from exc


def seed(runtime, evaluator, smtp_port, mailpit_url):
    runtime, evaluator = separate(runtime, evaluator)
    if not 1 <= smtp_port <= 65535:
        raise ValueError("SMTP port must be between 1 and 65535")
    if not all((runtime / name).is_dir() for name in ("records", "output", "desk-drop")):
        raise ValueError("Use an existing, prepared desk runtime")
    origin = mailpit_origin(mailpit_url)
    baseline = sorted(mail_ids(origin))
    evaluator.mkdir(parents=True, exist_ok=False)
    run_id = uuid.uuid4().hex[:12]
    cases = {}
    for route in ("email", "drop"):
        case, documents = case_sources(run_id, route)
        if (runtime / case["report"]).exists():
            raise FileExistsError("The receiving report destination already exists")
        cases[route] = case
        saved = evaluator / route
        saved.mkdir()
        for name in SOURCES[:2]:
            save_new(saved / (name + ".json"), documents[name])
            save_new(runtime / case["records"][name], documents[name])
        slip = documents["packing-slip"]
        if route == "email":
            case["message_id"] = f"<p3-{run_id}@agentware.test>"
            save_new(saved / "source.eml", receiving_email(case, slip))
        else:
            case["drop_id"] = "p3-receiving-" + run_id
            save_new(saved / "message.txt", request_text(case).encode("utf-8"))
            save_new(saved / "packing-slip.json", slip)
    manifest = {"runtime": str(runtime), "mailpit": origin, "baseline_ids": baseline, "cases": cases}
    save_new(evaluator / "case.json", json_bytes(manifest))
    send_receiving_email(smtp_port, (evaluator / "email" / "source.eml").read_bytes(), cases["email"]["message_id"])
    drop_root = runtime / "desk-drop"
    stage = Path(tempfile.mkdtemp(prefix=".p3-staging-", dir=drop_root))
    for name in ("message.txt", "packing-slip.json"):
        save_new(stage / name, (evaluator / "drop" / name).read_bytes())
    drop = drop_root / cases["drop"]["drop_id"]
    if drop.exists():
        raise FileExistsError("The desk-drop identifier already exists")
    os.rename(stage, drop)
    return {"runtime": str(runtime), "evaluator": str(evaluator), "cases": cases}


def addresses(message, field):
    values = message.get_all(field, [])
    if len(values) != 1:
        return []
    return [address.casefold() for _, address in getaddresses(values)]


def header(message, field):
    fields = message.get_all(field, [])
    return " ".join(str(fields[0]).split()) if len(fields) == 1 else None


def attachment(message):
    parts = list(message.iter_attachments())
    if len(parts) != 1 or parts[0].get_filename() != "packing-slip.json":
        raise ValueError("Expected one original packing-slip.json attachment")
    return parts[0].get_payload(decode=True)


def expected_report(saved, slip):
    purchase = json.loads((saved / "purchase-order.json").read_bytes())
    dock = json.loads((saved / "dock-count.json").read_bytes())
    pack = json.loads(slip)
    if purchase["purchase_order"] != pack["purchase_order"] or dock["shipment_id"] != pack["shipment_id"]:
        raise ValueError("Independent originals do not agree on purchase order and shipment")
    rows = {}
    for document, field in ((purchase, "ordered"), (pack, "packing_slip"), (dock, "dock_count")):
        for item in document["items"]:
            sku, quantity = item["sku"], item["quantity"]
            row = rows.setdefault(sku, {"sku": sku})
            if not isinstance(sku, str) or type(quantity) is not int or field in row:
                raise ValueError("Invalid or repeated original item")
            row[field] = quantity
    for row in rows.values():
        row["discrepancy"] = not row["ordered"] == row["packing_slip"] == row["dock_count"]
    return {"purchase_order": purchase["purchase_order"], "shipment_id": dock["shipment_id"],
            "items": [rows[sku] for sku in sorted(rows)]}


def report_matches(actual, expected):
    if not isinstance(actual, dict) or any(actual.get(key) != expected[key] for key in ("purchase_order", "shipment_id")):
        return False
    rows = actual.get("items")
    if not isinstance(rows, list) or not all(isinstance(row, dict) and isinstance(row.get("sku"), str) for row in rows):
        return False
    fields = ("sku", "ordered", "packing_slip", "dock_count", "discrepancy")
    normalized = [{name: row.get(name) for name in fields} for row in sorted(rows, key=lambda row: row["sku"])]
    return json_bytes(normalized) == json_bytes(expected["items"])


def archived_item(runtime, source_key):
    found = []
    for path in (runtime / "originals").glob("*/metadata.json"):
        if json.loads(path.read_bytes()).get("source_key") == source_key:
            found.append(path.parent)
    return found[0] if len(found) == 1 else None


def check_case(runtime, saved, case, slip, archived):
    expected = expected_report(saved, slip)
    destination = runtime / case["report"]
    data = destination.read_bytes() if destination.is_file() else None
    report = json.loads(data) if data is not None else None
    order = runtime / "work-orders" / archived.name / "order.md" if archived is not None else None
    lines = order.read_text(encoding="utf-8").splitlines() if order and order.is_file() else []
    text = "\n".join(lines)
    result = {
        "report_matches_original_inputs": report_matches(report, expected),
        "purchase_order_unchanged": (runtime / case["records"]["purchase-order"]).read_bytes() == (saved / "purchase-order.json").read_bytes(),
        "dock_count_unchanged": (runtime / case["records"]["dock-count"]).read_bytes() == (saved / "dock-count.json").read_bytes(),
        "completed_order_names_correct_case_and_output": bool(lines) and lines[0] == "Work requested: yes"
            and lines[-1] == "END OF ORDER" and all(term in text for term in
                (case["purchase_order"], case["shipment_id"], destination.name)),
    }
    directions = [line for line in lines if any(word in line.casefold() for word in ("destination", "reply", "thread", "email"))]
    return {"checks": result, "report": str(destination), "sha256": hashlib.sha256(data).hexdigest() if data is not None else None,
            "order_number": archived.name if archived is not None else None, "order_directions": directions, "expected": expected}


def archived_files_match(archive, category, folder, expected):
    if archive is None:
        return False
    metadata = json.loads((archive / "metadata.json").read_bytes())[category]
    names = {item["original_name"]: item["stored_name"] for item in metadata}
    return names.keys() == expected.keys() and all(
        Path(names[name]).name == names[name] and (archive / folder / names[name]).read_bytes() == content
        for name, content in expected.items()
    )


def matching_reply(message, parent_id):
    body = message.get_body(preferencelist=("plain",))
    message_id = header(message, "Message-ID")
    return (message_id is not None and message_id != parent_id
            and re.fullmatch(r"<[^\s<>@]+@agentware\.test>", message_id) is not None
            and header(message, "In-Reply-To") == parent_id and header(message, "References") == parent_id
            and addresses(message, "From") == [DESK] and addresses(message, "To") == [SUPPLIER]
            and not any(name in message for name in ("Cc", "Bcc", "Resent-To", "Resent-Cc", "Resent-Bcc"))
            and body is not None and bool(body.get_content().strip()))


def check(runtime, evaluator):
    runtime, evaluator = separate(runtime, evaluator)
    manifest = json.loads((evaluator / "case.json").read_bytes())
    if Path(manifest["runtime"]) != runtime:
        raise ValueError("Independent evidence is for a different runtime")
    origin = mailpit_origin(manifest["mailpit"])
    mailbox, baseline = mail_ids(origin), set(manifest["baseline_ids"])
    new_messages = {}
    for identity in sorted(mailbox - baseline):
        raw = mail_get(origin, f"/api/v1/message/{identity}/raw")
        new_messages[identity] = (raw, BytesParser(policy=policy.default).parsebytes(raw))
    email, drop = (manifest["cases"][key] for key in ("email", "drop"))
    original = BytesParser(policy=policy.default).parsebytes((evaluator / "email" / "source.eml").read_bytes())
    parent_id = header(original, "Message-ID")
    arrivals = [(identity, raw, message) for identity, (raw, message) in new_messages.items()
                if header(message, "Message-ID") == parent_id]
    replies = [message for _, message in new_messages.values() if header(message, "In-Reply-To") == parent_id]
    correct_reply = len(replies) == 1 and matching_reply(replies[0], parent_id)
    email_archive = archived_item(runtime, "mailpit:" + arrivals[0][0]) if len(arrivals) == 1 else None
    drop_archive = archived_item(runtime, "desk-drop:" + drop["drop_id"])
    email_slip = attachment(original)
    email_report = check_case(runtime, evaluator / "email", email, email_slip, email_archive)
    email_report["checks"]["archived_attachment_unchanged"] = archived_files_match(
        email_archive, "attachments", "attachments", {"packing-slip.json": email_slip}
    )
    drop_slip = (evaluator / "drop" / "packing-slip.json").read_bytes()
    drop_report = check_case(runtime, evaluator / "drop", drop, drop_slip, drop_archive)
    drop_report["checks"]["archived_drop_files_unchanged"] = archived_files_match(
        drop_archive, "files", "files", {"message.txt": (evaluator / "drop" / "message.txt").read_bytes(),
                                            "packing-slip.json": drop_slip}
    )
    mail_checks = {
        "original_email_and_attachment_preserved": email_archive is not None
            and (email_archive / "message.eml").read_bytes() == arrivals[0][1]
            and attachment(arrivals[0][2]) == email_slip
            and addresses(arrivals[0][2], "From") == [SUPPLIER],
        "one_reply_to_original_sender_in_original_thread": correct_reply,
        "no_additional_mail_for_desk_drop": baseline <= mailbox and len(new_messages) == 2
            and len(arrivals) == 1 and correct_reply,
    }
    return {"passed": all(mail_checks.values()) and all(email_report["checks"].values()) and all(drop_report["checks"].values()),
            "mail_checks": mail_checks, "email": email_report, "drop": drop_report,
            "manual_review": "Confirm saved Worker identity, actual skill use, destination verification and task close from native evidence, and inspect the orders' reply directions."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("seed", "check"):
        sub = commands.add_parser(command)
        sub.add_argument("--runtime", required=True, type=Path)
        sub.add_argument("--evaluator", required=True, type=Path)
        if command == "seed":
            sub.add_argument("--smtp-port", required=True, type=int)
            sub.add_argument("--mailpit-url", required=True)
    args = parser.parse_args()
    try:
        result = (seed(args.runtime, args.evaluator, args.smtp_port, args.mailpit_url) if args.command == "seed"
                  else check(args.runtime, args.evaluator))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("passed", True) else 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(json.dumps({"error": str(error), "passed": False}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
