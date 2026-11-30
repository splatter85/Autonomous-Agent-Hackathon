"""Seed and check one synthetic receiving sample outside the live desk."""

from __future__ import annotations

import argparse
from email import policy
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

from receiving_skills_rehearsal import (
    DESK, SMTP_HELLO, SOURCES, SUPPLIER, archived_files_match, archived_item,
    attachment, case_sources, check_case, header, json_bytes, mail_get, mail_ids,
    mail_rows, mailpit_origin, matching_reply, receiving_email, request_text,
    save_new, send_receiving_email,
)


HOME = Path(__file__).resolve().parents[1] / ".agentware" / "judge-sample"
STOCK_EMAIL_LABEL = "stock-judge-email"
REPLY_FORMAT = (
    "For our shipping log, please reply in plain text with just one line per discrepant SKU. "
    "Use this format with the actual SKU and counts: SKU | ordered quantity | packing slip quantity | dock count quantity. "
    "Leave matching SKUs out."
)
# Mailpit 1.34.0 adds this prefix with reverse DNS disabled on the local SMTP fixture.
MAILPIT_PREFIX = re.compile(
    rb"Return-Path: <" + re.escape(SUPPLIER.encode("ascii")) + rb">\r\n"
    rb"Received: from " + re.escape(SMTP_HELLO.encode("ascii")) + rb" \(unknown \[127\.0\.0\.1\]\)\r\n"
    rb"        by [A-Za-z0-9._-]+ \(Mailpit\) with SMTP\r\n"
    rb"        for <" + re.escape(DESK.encode("ascii")) + rb">; "
    rb"[A-Z][a-z]{2}, [0-9]{1,2} [A-Z][a-z]{2} [0-9]{4} "
    rb"[0-9]{2}:[0-9]{2}:[0-9]{2} [+-][0-9]{4} \([A-Za-z0-9+-]+\)\r\n"
)


def paths():
    runtime, evaluator = HOME / "desk", HOME / "evaluation"
    if not (runtime / "owner-authority.json").is_file():
        raise ValueError("Run Setup.cmd first.")
    checked = (HOME.parent, HOME, runtime, evaluator, runtime / "desk-drop", runtime / "records",
               runtime / "originals", runtime / "output", runtime / "work-orders")
    if any(path.is_symlink() or path.resolve() != path for path in checked):
        raise ValueError("Use ordinary local judge desk paths.")
    return runtime, evaluator


def published_email(origin, identity):
    raw = mail_get(origin, f"/api/v1/message/{identity}/raw")
    return raw, BytesParser(policy=policy.default).parsebytes(raw)


def listed_recipient(row, recipient):
    to = row.get("To")
    if not isinstance(to, list) or len(to) != 1 or not isinstance(to[0], dict):
        return False
    address = to[0].get("Address", to[0].get("Email"))
    return (isinstance(address, str) and address.casefold() == recipient
            and not any(row.get(field) for field in ("Cc", "Bcc")))


def original_matches(received, seeded):
    if received == seeded:
        return True
    prefix = MAILPIT_PREFIX.match(received)
    return prefix is not None and received[prefix.end():] == seeded


def reply_matches_discrepancies(message, rows):
    if message is None or message.get_content_type() != "text/plain":
        return False
    expected = [
        (row["sku"], str(row["ordered"]), str(row["packing_slip"]), str(row["dock_count"]))
        for row in rows if row["discrepancy"]
    ]
    observed = [
        tuple(value.strip() for value in line.split("|"))
        for line in message.get_content().splitlines() if line.strip()
    ]
    return sorted(observed) == sorted(expected)


def seed(runtime, evaluator, origin, route="email", smtp_port=21125):
    if mail_ids(origin):
        raise ValueError("Start with an empty Mailpit dedicated to this sample.")
    if route == "email" and not 1 <= smtp_port <= 65535:
        raise ValueError("SMTP port must be between 1 and 65535.")
    case, documents = case_sources("judge-sample", route)
    if (runtime / case["report"]).exists():
        raise FileExistsError("The sample report destination already exists.")
    if route == "email":
        case["message_id"] = "<p3-judge-sample@agentware.test>"
        files = {"source.eml": receiving_email(case, documents["packing-slip"], reply_format=REPLY_FORMAT)}
    else:
        case["drop_id"] = "judge-receiving-sample"
        files = {"message.txt": request_text(case).encode("utf-8"),
                 "packing-slip.json": documents["packing-slip"]}

    evaluator.mkdir(exist_ok=False)
    for name in SOURCES[:2]:
        save_new(evaluator / (name + ".json"), documents[name])
        save_new(runtime / case["records"][name], documents[name])
    for name, data in files.items():
        save_new(evaluator / name, data)
    manifest = {"case": case, "mailpit": origin}
    if route == "email":
        manifest.update(sample_label=STOCK_EMAIL_LABEL,
                        source_sha256=hashlib.sha256(files["source.eml"]).hexdigest())
    save_new(evaluator / "case.json", json_bytes(manifest))

    if route == "email":
        send_receiving_email(smtp_port, files["source.eml"], case["message_id"])
        mailbox = mail_rows(origin)
        if len(mailbox) != 1 or not all(
                listed_recipient(row, DESK)
                and original_matches(published_email(origin, identity)[0], files["source.eml"])
                for identity, row in mailbox.items()):
            raise ValueError("Mailpit did not show exactly the seeded email. Keep the evidence and inspect the fixture.")
        print("Seeded one synthetic email in Mailpit. Let Intake collect it and start the finite objective.")
    else:
        inbox_source = runtime / "desk-drop"
        with tempfile.TemporaryDirectory(prefix=".judge-sample-", dir=inbox_source) as stage:
            completed = Path(stage) / case["drop_id"]
            completed.mkdir()
            for name, data in files.items():
                save_new(completed / name, data)
            completed.rename(inbox_source / case["drop_id"])
        print("Published one synthetic desk drop. Let Intake collect it and start the finite objective.")


def accepted_reply(runtime, archive, origin, parent_id, reply_id, message):
    if archive is None or not reply_id or message is None:
        return False
    receipt = runtime / "records" / "inbox-replies" / (archive.name + ".json")
    if not receipt.is_file():
        return False
    actual = json.loads(receipt.read_bytes())
    expected = {"state": "accepted", "item": archive.name, "mailpit_url": origin,
                "thread": parent_id, "destination": SUPPLIER, "outgoing_message_id": reply_id}
    if not isinstance(actual, dict) or not all(actual.get(key) == value for key, value in expected.items()):
        return False
    proof = actual.get("composed_body")
    if (not isinstance(proof, dict) or type(proof.get("version")) is not int or proof["version"] != 1
            or not isinstance(proof.get("sha256"), str)
            or re.fullmatch(r"[0-9a-f]{64}", proof["sha256"]) is None):
        return False
    if (message.is_multipart() or message.get_content_type() != "text/plain"
            or len(message.get_all("Content-Type", [])) != 1
            or message.get_content_disposition() == "attachment"
            or len(message.get_all("Content-Transfer-Encoding", [])) > 1
            or str(message.get("Content-Transfer-Encoding", "7bit")).strip().casefold()
            not in ("7bit", "8bit", "quoted-printable", "base64")):
        return False
    try:
        payload = message.get_payload(decode=True)
        if payload is None or message.defects or any(getattr(value, "defects", ()) for _, value in message.items()):
            return False
        text = payload.decode(message.get_content_charset() or "ascii", errors="strict")
    except (LookupError, UnicodeError, ValueError):
        return False
    digest = hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    return digest == proof["sha256"]


def check_email(runtime, evaluator, origin, case, manifest):
    seeded = (evaluator / "source.eml").read_bytes()
    original = BytesParser(policy=policy.default).parsebytes(seeded)
    parent_id = case["message_id"]
    if header(original, "Message-ID") != parent_id:
        raise ValueError("Original message evidence disagrees with the sample manifest.")
    slip = attachment(original)
    mailbox = mail_rows(origin)
    messages = {identity: published_email(origin, identity) for identity in mailbox} if len(mailbox) <= 2 else {}
    arrivals = [identity for identity, (_, message) in messages.items()
                if header(message, "Message-ID") == parent_id]
    replies = [identity for identity, (_, message) in messages.items()
               if header(message, "In-Reply-To") == parent_id]

    archive, intact_original = None, False
    if len(arrivals) == 1:
        identity = arrivals[0]
        raw = messages[identity][0]
        archive = archived_item(runtime, "mailpit:" + identity)
        intact_original = (archive is not None and (archive / "message.eml").is_file()
                           and (archive / "message.eml").read_bytes() == raw
                           and listed_recipient(mailbox[identity], DESK)
                           and original_matches(raw, seeded))

    verified_reply, reply_id, reply_sha256 = None, None, None
    if len(replies) == 1:
        identity = replies[0]
        reply_raw, reply = messages[identity]
        if listed_recipient(mailbox[identity], SUPPLIER) and matching_reply(reply, parent_id):
            verified_reply = reply
            reply_id = header(reply, "Message-ID")
            reply_sha256 = hashlib.sha256(reply_raw).hexdigest()

    checks = {
        "seeded_source_matches_manifest": manifest.get("sample_label") == STOCK_EMAIL_LABEL
            and manifest.get("source_sha256") == hashlib.sha256(seeded).hexdigest(),
        "original_email_preserved_in_mailpit_and_archive": intact_original,
        "archived_attachment_unchanged": archived_files_match(
            archive, "attachments", "attachments", {"packing-slip.json": slip}),
        "one_reply_to_original_sender_in_original_thread": verified_reply is not None,
        "accepted_receipt_matches_mailpit_reply": accepted_reply(runtime, archive, origin, parent_id, reply_id, verified_reply),
        "only_original_and_reply_in_mailpit": len(mailbox) == 2 and len(arrivals) == 1
            and verified_reply is not None and mail_ids(origin) == set(mailbox),
    }
    mail = {"sample_label": manifest.get("sample_label"), "source_sha256": hashlib.sha256(seeded).hexdigest(),
            "message_count": len(mailbox), "original_message_id": parent_id, "reply_message_id": reply_id,
            "reply_raw_sha256": reply_sha256}
    return archive, slip, checks, mail, verified_reply


def check(runtime, evaluator, origin):
    manifest = json.loads((evaluator / "case.json").read_bytes())
    if manifest["mailpit"] != origin:
        raise ValueError("Use the same dedicated Mailpit origin supplied when seeding.")
    case = manifest["case"]
    if case["route"] == "email":
        archive, slip, route_checks, mail, reply = check_email(runtime, evaluator, origin, case, manifest)
    elif case["route"] == "drop":
        archive = archived_item(runtime, "desk-drop:" + case["drop_id"])
        originals = {name: (evaluator / name).read_bytes() for name in ("message.txt", "packing-slip.json")}
        slip = originals["packing-slip.json"]
        mailbox = mail_ids(origin)
        route_checks = {
            "archived_desk_drop_unchanged": archived_files_match(archive, "files", "files", originals),
            "mailbox_still_empty": not mailbox,
        }
        mail = {"message_count": len(mailbox)}
    else:
        raise ValueError("Unknown sample route.")
    observed = check_case(runtime, evaluator, case, slip, archive)
    checks = {**observed["checks"], **route_checks}
    if case["route"] == "email":
        checks["reply_discrepancy_facts_match_sources"] = reply_matches_discrepancies(
            reply, observed["expected"]["items"])
    objectives = runtime / "current-objectives.json"
    closed = json.loads(objectives.read_bytes())["closed"] if objectives.is_file() else []
    checks["sample_order_closed"] = archive is not None and any(
        task["order_id"] == archive.name and task["state"] == "closed" and task["evidence"]
        for task in closed
    )
    print(json.dumps({"checks": checks, "report": case["report"], "sha256": observed["sha256"],
                      "order_number": observed["order_number"], "mailpit": mail}, indent=2))
    return 0 if all(checks.values()) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seed", "check"))
    parser.add_argument("--route", choices=("email", "drop"),
                        help="Seed route (default: email). Check reads the saved route.")
    parser.add_argument("--smtp-port", default=21125, type=int, help="Loopback SMTP port for email seeding")
    parser.add_argument("--mailpit-url", default="http://127.0.0.1:28025")
    args = parser.parse_args()
    if args.action == "check" and args.route:
        parser.error("Check uses the saved route. Supply --route only when seeding.")
    try:
        runtime, evaluator = paths()
        origin = mailpit_origin(args.mailpit_url)
        if args.action == "seed":
            seed(runtime, evaluator, origin, args.route or "email", args.smtp_port)
            return 0
        return check(runtime, evaluator, origin)
    except FileExistsError:
        print("Judge sample already exists or setup was interrupted. Keep its evidence and use a fresh checkout.",
              file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(f"Judge sample: {error}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
