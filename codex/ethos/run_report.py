"""Make a private CSV inventory and scan observed desk deliveries for literal markers."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from email import policy
from email.errors import MessageError
from email.parser import BytesParser
from email.utils import getaddresses
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from . import inbox
from .file_scope import parse_order_decision, safe_path


FIELDS = ("received_utc", "item_id", "sender_kind", "intake_decision", "order_id", "output_paths", "reply_status",
          "reply_receipt", "reply_copy_path", "original_path")
CAPTURES = ("inbox", "originals", "no-work")
SENDER_KINDS = {"internal", "known_external", "unknown"}


def _json(path):
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def _meta(runtime, folder, number):
    for name in ("source.json", "metadata.json"):
        try:
            return _json(safe_path(runtime, (folder, number, name)))
        except FileNotFoundError:
            continue
    return {}


def _items(runtime):
    items = {}
    for folder in CAPTURES:
        directory = safe_path(runtime, (folder,), directory=True)
        if not directory.exists():
            continue
        for item in directory.iterdir():
            number = item.name
            if not number.isascii() or not number.isdecimal():
                continue
            safe_path(runtime, (folder, number), directory=True)
            if number in items:
                raise ValueError("Capture appears in multiple storage folders; retry against a stable desk")
            items[number] = folder, _meta(runtime, folder, number)
    return sorted(items.items(), key=lambda item: int(item[0]))


def _recorded_reply(runtime, number, meta, base):
    try:
        saved = _json(safe_path(runtime, ("records", "inbox-replies", number + ".json")))
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError):
        return "uncertain", None
    try:
        address, thread = inbox._reply_route(meta)
    except ValueError:
        return "uncertain", None
    outgoing = saved.get("outgoing_message_id")
    if (saved.get("item") != number
            or saved.get("state") not in ("accepted", "pending")
            or not isinstance(outgoing, str) or not inbox._MESSAGE_ID.fullmatch(outgoing)
            or not outgoing.endswith("@agentware.test>")
            or saved.get("destination", address) != address or saved.get("thread", thread) != thread
            or any(source.get("mailpit_url", base) != base for source in (meta, saved))):
        return "uncertain", None
    return "uncertain", (saved["state"], outgoing, address, thread, inbox._recorded_body_sha256(saved))


def _received_utc(meta):
    value = meta.get("received_utc")
    if isinstance(value, str):
        try:
            stamped = datetime.fromisoformat(value)
            if stamped.tzinfo is not None:
                return stamped.astimezone(timezone.utc).isoformat().removesuffix("+00:00") + "Z"
        except (ValueError, OverflowError):
            pass
    return ""


def _original_matches(runtime, archive, number, address, thread):
    try:
        raw = safe_path(runtime, (archive, number, "message.eml")).read_bytes()
        message = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
        froms = message.get_all("From", [])
        identities = [str(value).strip() for value in message.get_all("Message-ID", [])]
        addresses = [addr.casefold() for _, addr in getaddresses(froms)]
        return len(froms) == 1 and identities == [thread] and addresses == [address.casefold()]
    except (OSError, MessageError, ValueError, AttributeError, IndexError, RecursionError):
        return False


def _has_marker(data, markers):
    return any(marker in data for marker in markers)


def _scan_outputs(runtime, markers):
    coverage = {"files_seen": 0, "files_scanned": 0, "files_with_hits": 0, "errors": 0}
    paths = set()

    def error(_):
        coverage["errors"] += 1

    try:
        output = safe_path(runtime, ("output",), directory=True)
    except (OSError, ValueError) as exc:
        error(exc)
        return paths, coverage
    for directory, dirs, names in os.walk(output, onerror=error):
        relative = Path(directory).relative_to(runtime)
        for name in list(dirs):
            try:
                safe_path(runtime, (*relative.parts, name), directory=True)
            except (OSError, ValueError) as exc:
                dirs.remove(name)
                error(exc)
        for name in names:
            coverage["files_seen"] += 1
            try:
                path = safe_path(runtime, (*relative.parts, name))
                label = path.relative_to(runtime).as_posix()
                data = path.read_bytes()
            except (OSError, ValueError) as exc:
                error(exc)
                continue
            coverage["files_scanned"] += 1
            path_hit = _has_marker(label.encode("utf-8", errors="surrogatepass"), markers)
            coverage["files_with_hits"] += path_hit or _has_marker(data, markers)
            if not path_hit:
                paths.add(label)
    return paths, coverage


def _mail_hit(raw, message, markers):
    if _has_marker(raw, markers):
        return True
    for part in message.walk():
        for _, value in part.items():
            if _has_marker(str(value).encode("utf-8", errors="replace"), markers):
                return True
        data = part.get_payload(decode=True)
        if data is not None and _has_marker(data, markers):
            return True
        if data is not None and part.get_content_maintype() == "text":
            charset = part.get_content_charset() or "utf-8"
            try:
                text = data.decode(charset)
            except (LookupError, UnicodeError):
                continue
            if _has_marker(text.encode("utf-8"), markers):
                return True
    return False


def _scan_mail(base, markers, wanted):
    coverage = {"listing_complete": False, "messages_listed": 0, "raw_messages_read": 0,
                "outbound_messages_scanned": 0, "outbound_messages_with_hits": 0, "unclassified_messages": 0,
                "errors": 0}
    candidates = {ident: [] for ident in wanted}
    parser = BytesParser(policy=policy.default)
    try:
        messages = list(inbox._mail_list(base))
    except (OSError, HTTPException, ValueError):
        coverage["errors"] += 1
        return candidates, coverage
    coverage.update(listing_complete=True, messages_listed=len(messages))
    for row in messages:
        summary_id = inbox._mail_summary_id(row)
        try:
            raw = inbox._mail_raw(base, row.get("ID"))
            coverage["raw_messages_read"] += 1
            message = parser.parsebytes(raw)
            froms = getaddresses(message.get_all("From", []))
            outbound = any(addr.casefold() == inbox.DEFAULT_RECIPIENT.casefold() for _, addr in froms)
            if not any("@" in addr for _, addr in froms):
                coverage["unclassified_messages"] += 1
            hit = False
            if outbound:
                hit = _mail_hit(raw, message, markers)
                coverage["outbound_messages_scanned"] += 1
                coverage["outbound_messages_with_hits"] += hit
            for outgoing in inbox._reply_candidate_ids(row, message) & candidates.keys():
                candidates[outgoing].append((row, raw, hit))
        except (OSError, HTTPException, MessageError, ValueError, AttributeError, IndexError, RecursionError):
            coverage["errors"] += 1
            if summary_id in candidates:
                candidates[summary_id].append(None)
    return candidates, coverage


def _confirmed_reply(matches, outgoing, address, thread, body_sha256):
    if len(matches) != 1 or matches[0] is None:
        return None
    row, raw, hit = matches[0]
    try:
        if (inbox._mail_recipients(row) == [address.casefold()]
                and inbox._reply_matches(raw, outgoing, address, thread, body_sha256)):
            return raw, hit
    except (MessageError, ValueError, AttributeError, IndexError, RecursionError):
        pass
    return None


def _order(runtime, number):
    try:
        text = safe_path(runtime, ("work-orders", number, "order.md")).read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None, ""
    return parse_order_decision(text), text


def _record_references(runtime):
    try:
        state = _json(safe_path(runtime, ("current-objectives.json",)))
    except FileNotFoundError:
        return {}
    return {task["order_id"]: json.dumps(task.get("evidence"), ensure_ascii=False)
            for task in state.get("closed", []) if task.get("state") == "closed" and task.get("order_id")
            and isinstance(task.get("evidence"), list)}


def _mentioned_paths(text, paths):
    if not paths:
        return []
    choices = "|".join(re.escape(path) for path in sorted(paths, key=lambda path: (-len(path), path)))
    return sorted(set(re.findall(r"(?<![\w./:\\-])(?:runtime/)?(" + choices
                                 + r")(?![\w/\\-]|\.[\w.])", text)))


def generate_report(runtime, output_dir, *, mailpit_url, markers_file):
    """Read a desk and its loopback mailbox, then publish a fresh private inventory."""
    root = Path(runtime).absolute()
    root = safe_path(root.parent, (root.name,), directory=True)
    if not root.is_dir():
        raise ValueError("Desk runtime does not exist")
    destination = Path(output_dir).absolute()
    destination = safe_path(destination.parent, (destination.name,), directory=True)
    marker_path = Path(markers_file).absolute()
    marker_path = safe_path(marker_path.parent, (marker_path.name,))
    if destination.resolve().is_relative_to(root.resolve()) or marker_path.resolve().is_relative_to(root.resolve()):
        raise ValueError("The output directory and marker list must be outside the desk")
    if os.path.lexists(destination):
        raise FileExistsError("Choose a fresh private report directory")
    base = inbox._loopback_url(mailpit_url)
    markers = tuple(dict.fromkeys(line.encode("utf-8") for line in marker_path.read_text(encoding="utf-8-sig").splitlines()
                                  if line.strip()))
    if not markers:
        raise ValueError("Supply a private marker file with at least one nonempty line")
    items = _items(root)
    references = _record_references(root)
    statuses = {number: _recorded_reply(root, number, meta, base) for number, (_, meta) in items}
    outgoing_ids = [saved[1] for _, saved in statuses.values() if saved is not None]
    ambiguous_receipts = {ident for ident in outgoing_ids if outgoing_ids.count(ident) > 1}
    paths, file_coverage = _scan_outputs(root, markers)
    candidates, mail_coverage = _scan_mail(base, markers, set(outgoing_ids))
    mail_readback_complete = (mail_coverage["listing_complete"] and not mail_coverage["errors"]
                              and not mail_coverage["unclassified_messages"])
    summary = {"items": len(items), "output": file_coverage, "mailpit": mail_coverage, "reply_destination": {},
               "marker_count": len(markers), "private_reply_copies_with_hits": 0, "sent": 0, "uncertain": 0}
    with tempfile.TemporaryDirectory(prefix=".run-report-", dir=destination.parent) as folder:
        stage = Path(folder)
        (stage / "replies").mkdir()
        with (stage / "run-report.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(FIELDS)
            for number, (archive, meta) in items:
                decision, order_text = _order(root, number)
                allowed = decision == "Work requested: yes" and archive != "no-work"
                intake = "yes" if allowed else "no" if decision == "Work requested: no" or archive == "no-work" else "pending"
                sender = meta.get("sender_kind")
                sender = sender if meta.get("source") == "mailpit" and isinstance(sender, str) and sender in SENDER_KINDS else "unknown"
                status, tracked = statuses[number]
                status = status or ("no_receipt" if meta.get("source") == "mailpit" and intake != "no" else "not_applicable")
                receipt, copy = "", ""
                if tracked is not None:
                    state, outgoing, address, thread, body_sha256 = tracked
                    matches = candidates[outgoing]
                    summary["reply_destination"][number] = {
                        "candidate_count": len(matches) if mail_readback_complete else None,
                        "duplicate": len(matches) > 1 if mail_readback_complete else None,
                    }
                    receipt = outgoing if not _has_marker(outgoing.encode("utf-8"), markers) else ""
                    if (allowed and state == "accepted" and body_sha256 is not None and mail_readback_complete
                            and outgoing not in ambiguous_receipts
                            and _original_matches(root, archive, number, address, thread)):
                        confirmed = _confirmed_reply(matches, outgoing, address, thread, body_sha256)
                        if confirmed is not None:
                            raw, hit = confirmed
                            status = "sent"
                            summary["private_reply_copies_with_hits"] += hit
                            copy = f"replies/{number}.eml"
                            (stage / copy).write_bytes(raw)
                if status in ("sent", "uncertain"):
                    summary[status] += 1
                seen_paths = _mentioned_paths(order_text + "\n" + references.get(number, ""), paths) if allowed else []
                order_id = number if decision is not None and (archive != "no-work" or not decision.endswith("yes")) else ""
                writer.writerow((_received_utc(meta), number, sender, intake, order_id, json.dumps(seen_paths, ensure_ascii=False),
                                 status, receipt, copy, f"{archive}/{number}"))
        summary["coverage_complete"] = not file_coverage["errors"] and mail_readback_complete
        (stage / "marker-scan.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        os.rename(stage, destination)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, help="Existing local ETHOS desk")
    parser.add_argument("--mailpit-url", required=True, help="Exact loopback Mailpit HTTP origin")
    parser.add_argument("--output-dir", required=True, help="New private report directory outside the desk")
    parser.add_argument("--markers-file", required=True, help="Private UTF-8 list of literal markers, one per line")
    args = parser.parse_args(argv)
    try:
        result = generate_report(args.runtime, args.output_dir, mailpit_url=args.mailpit_url, markers_file=args.markers_file)
    except (OSError, ValueError, TypeError) as exc:
        # Private paths and marker text must stay out of terminal output.
        print(f"Run report could not be written ({type(exc).__name__}). Check the desk and report arguments.",
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
