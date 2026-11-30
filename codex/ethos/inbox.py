"""Local synthetic intake collection; this module does not classify incoming work.

Publish a desk drop by atomically renaming a completed directory into
``desk-drop``. The directory and its regular files must not be modified after
publication. ``once`` and ``watch`` collect it alongside Mailpit messages.
Visible loose files and invalid items stay at their source with a collector
disposition in ``review-pile/collector``. Publish corrected drops under new names.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from email import policy
from email.errors import MessageError
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import getaddresses
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import smtplib
import stat
import sys
import tempfile
import time
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener
import uuid

from .file_scope import order_decision
from .senders import classify, sender_policy, synthetic_domain


DEFAULT_RECIPIENT = "receiving@agentware.test"
_NUMBER = re.compile(r"[0-9]+\Z")
_ADDRESS = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@agentware\.test\Z", re.I)
_MESSAGE_ID = re.compile(r"<[^\s<>@]+@[^\s<>@]+>\Z")
_MAILPIT_ID = re.compile(r"[A-Za-z0-9_-]+\Z")
_BODY_PROOF_VERSION = 1
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ARCHIVES = ("originals", "no-work")
_DIRS = ("desk-drop", "inbox", *_ARCHIVES, "work-orders", "review-pile", "records", "output", "notes")
_COLLECTOR_STATUS_FILE = ".inbox-mailpit.json"
_MAX_CAPTURE_BYTES = 50 * 1024 * 1024


class _InvalidSource(ValueError):
    """One published source cannot be captured without losing evidence."""


def prepare(runtime):
    root = Path(runtime).resolve()
    root.mkdir(parents=True, exist_ok=True)
    for name in _DIRS:
        (root / name).mkdir(exist_ok=True)
    (root / "records" / "inbox-replies").mkdir(exist_ok=True)
    return root


def _item_number(number):
    number = str(number)
    if not _NUMBER.fullmatch(number):
        raise ValueError("Item number must contain digits only")
    return number


def _numbered(path):
    if not path.exists():
        return []
    return sorted((p.name for p in path.iterdir() if p.is_dir() and _NUMBER.fullmatch(p.name)), key=int)


def inbox_items(runtime):
    return _numbered(Path(runtime) / "inbox")


def _order(runtime, number):
    decision = order_decision(runtime, _item_number(number))
    return decision is not None, decision == "Work requested: yes"


def work_orders(runtime):
    root = Path(runtime)
    return [n for n in _numbered(root / "work-orders") if all(_order(root, n))]


def oldest_unordered(runtime, *, is_held=None):
    """Select the next eligible Intake item after completed originals are archived."""
    for number in inbox_items(runtime):
        if _order(runtime, number)[0]:
            # A complete decision still occupies this place until the collector moves it.
            return None
        if is_held is None or not is_held(number):
            return number
    return None


def _metadata(root, number):
    number = _item_number(number)
    for folder in ("inbox", *_ARCHIVES):
        path = root / folder / number / "metadata.json"
        if not path.is_file() and folder == "no-work":
            path = path.with_name("source.json")
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError("No such captured item")


def source_meta(runtime, number):
    """Return routing facts only; never return message bodies or attachments."""
    meta = _metadata(Path(runtime), number)
    address, message_id = meta.get("from_address", ""), meta.get("message_id", "")
    return {"source": meta.get("source"),
            "from_address": address if _ADDRESS.fullmatch(address) else None,
            "message_id": message_id if _MESSAGE_ID.fullmatch(message_id) else None,
            "reply_to_mismatch": bool(meta.get("reply_to_mismatch"))}


def _atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


@contextmanager
def _lock(root, name="inbox.lock"):
    """One local collector/reply mutation per runtime; OS releases lock on exit."""
    path = root / "records" / name
    with path.open("a+b") as stream:
        stream.seek(0)
        if not stream.read(1):
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _loopback_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "::1", "localhost"}
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment or not parsed.port):
        raise ValueError("Mailpit URL must be an HTTP loopback origin with explicit port")
    # Avoid DNS and proxies even for the localhost spelling.
    host = "[::1]" if parsed.hostname == "::1" else "127.0.0.1"
    return f"http://{host}:{parsed.port}"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Mailpit redirects are not supported")


_HTTP = build_opener(ProxyHandler({}), _NoRedirect())


def _read_url(url, *, limit=None):
    with _HTTP.open(url, timeout=5) as response:
        if limit is None:
            return response.read()
        data = response.read(limit + 1)
        if len(data) <= limit and response.length:
            raise HTTPException("Incomplete Mailpit response")
        return data


def _mail_list(base):
    start = 0
    while True:
        page = json.loads(_read_url(f"{base}/api/v1/messages?start={start}&limit=100"))
        if not isinstance(page, dict):
            raise ValueError("Invalid Mailpit message list")
        entries, total = page.get("messages"), page.get("total")
        if entries is None:
            entries = []
        if (not isinstance(entries, list) or not all(isinstance(item, dict) for item in entries)
                or type(total) is not int or total < start + len(entries)
                or not entries and start < total):
            raise ValueError("Invalid Mailpit message list")
        yield from entries
        start += len(entries)
        if start == total:
            return


def _mail_recipients(item):
    result = []
    for key in ("To", "Cc", "Bcc"):
        recipients = item.get(key)
        if recipients is None:
            continue
        if not isinstance(recipients, list):
            raise ValueError("Invalid Mailpit recipients")
        for entry in recipients:
            address = entry.get("Address", entry.get("Email")) if isinstance(entry, dict) else None
            if not isinstance(address, str):
                raise ValueError("Invalid Mailpit recipient")
            result.append(address.casefold())
    return result


def _mail_raw(base, ident, *, limit=None):
    if not isinstance(ident, str) or not _MAILPIT_ID.fullmatch(ident):
        raise ValueError("Invalid Mailpit message ID")
    url = base + "/api/v1/message/" + quote(ident, safe="") + "/raw"
    return _read_url(url) if limit is None else _read_url(url, limit=limit)


def _source_keys(root):
    keys = set()
    for folder in ("inbox", *_ARCHIVES):
        for number in _numbered(root / folder):
            keys.add(_metadata(root, number)["source_key"])
    return keys


def _outgoing_ids(root):
    result = set()
    for path in (root / "records" / "inbox-replies").glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        result.add(data["outgoing_message_id"])
    return result


def _next_number(root):
    numbers = [int(n) for folder in ("inbox", *_ARCHIVES, "work-orders") for n in _numbered(root / folder)]
    return str(max(numbers, default=0) + 1).zfill(6)


def _disposition_path(root, key):
    ident = hashlib.sha256(key.encode("utf-8", errors="surrogatepass")).hexdigest()
    return root / "review-pile" / "collector" / f"{ident}.json"


def _hold_source(root, key, reason):
    _atomic_json(_disposition_path(root, key), {
        "source_key": key, "state": "held-at-source", "reason": reason,
        "recorded_at": time.time(),
    })


def _safe_name(name, index):
    # The original is retained only as metadata, never used as a path.
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name or "attachment")[:100].strip(". ") or "attachment"
    return f"{index:03d}-{name}"


def _publish(root, source_key, build):
    number = _next_number(root)
    stage = Path(tempfile.mkdtemp(prefix=".capture-", dir=root / "inbox"))
    try:
        meta = build(stage)
        meta["source_key"] = source_key
        _atomic_json(stage / "metadata.json", meta)
        os.rename(stage, root / "inbox" / number)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return number


def _mail_item(stage, raw, recipient, base, configured=(None, ()), received_utc=None):
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        from_headers = msg.get_all("From", [])
        froms = getaddresses(from_headers)
        if len(from_headers) != 1 or len(froms) != 1 or not froms[0][1]:
            raise _InvalidSource("Mail has no single valid From address")
        from_address = froms[0][1]
        reply = [addr.casefold() for _, addr in getaddresses(msg.get_all("Reply-To", []))]
        msgid = str(msg.get("Message-ID", "")).strip()
        subject = str(msg.get("Subject", ""))
        decoded = list(_mail_attachments(msg))
    except _InvalidSource:
        raise
    except (MessageError, ValueError, AttributeError, IndexError, RecursionError) as exc:
        raise _InvalidSource("Malformed MIME message") from exc
    (stage / "message.eml").write_bytes(raw)
    attachments = []
    for filename, payload in decoded:
        stored = _safe_name(filename, len(attachments) + 1)
        directory = stage / "attachments"
        directory.mkdir(exist_ok=True)
        (directory / stored).write_bytes(payload)
        attachments.append({"original_name": filename, "stored_name": stored})
    return {"source": "mailpit", "from_address": from_address, "message_id": msgid,
            "reply_to_mismatch": bool(reply and reply != [from_address.casefold()]),
            "recipient": recipient, "mailpit_url": base, "subject": subject,
            "attachments": attachments, "received_utc": received_utc, **classify(from_address, configured)}


def _mail_attachments(msg):
    for part in msg.walk():
        if part.defects or any(getattr(header, "defects", ()) for _, header in part.items()):
            raise _InvalidSource("Malformed MIME headers or message")
        if part.get_content_disposition() != "attachment" and not part.get_filename():
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            raise _InvalidSource("Unsupported forwarded or multipart attachment")
        if part.defects:
            raise _InvalidSource("Malformed attachment encoding")
        yield part.get_filename() or "attachment", payload


def _drop_stat(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise _InvalidSource("Desk drop contains a link or reparse point")
    return info


def _raise_walk_error(error):
    raise error


def _drop_item(stage, source):
    if not stat.S_ISDIR(_drop_stat(source).st_mode):
        raise _InvalidSource("Publish desk-drop items as completed directories, not loose files")
    files = []
    size = 0
    for directory, dirs, names in os.walk(source, onerror=_raise_walk_error):
        for name in dirs:
            _drop_stat(Path(directory) / name)
        for name in names:
            path = Path(directory) / name
            info = _drop_stat(path)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise _InvalidSource("Desk drop contains a non-regular or multiply linked file")
            size += info.st_size
            if size > _MAX_CAPTURE_BYTES:
                raise _InvalidSource("Desk drop exceeds the 50 MiB capture limit")
            files.append(path)
    if not files:
        raise _InvalidSource("Desk drop is empty")
    dest = stage / "files"
    dest.mkdir()
    metadata = []
    for index, path in enumerate(sorted(files), 1):
        original = path.relative_to(source).as_posix()
        stored = _safe_name(path.name, index)
        shutil.copyfile(path, dest / stored)
        metadata.append({"original_name": original, "stored_name": stored})
    return {"source": "desk-drop", "files": metadata}


def _archive(root):
    for number in inbox_items(root):
        complete, requested = _order(root, number)
        if complete:
            if any(os.path.lexists(root / folder / number) for folder in _ARCHIVES):
                raise RuntimeError("Archive already exists; inspect before proceeding")
            item = root / "inbox" / number
            if not requested:
                _copy_source_metadata(item)
            os.rename(item, root / ("originals" if requested else "no-work") / number)


def _copy_source_metadata(item):
    data = (item / "metadata.json").read_bytes()
    fd, temporary = tempfile.mkstemp(prefix=".source-", dir=item)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, item / "source.json")
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _collector_status(root):
    try:
        saved = json.loads((root / _COLLECTOR_STATUS_FILE).read_bytes())
    except FileNotFoundError:
        return {"mailpit": {"state": "unobserved"}, "last_attempt": "unobserved"}
    if "last_attempt" not in saved:
        return {"mailpit": saved, "last_attempt": "completed"}
    return {"mailpit": saved["mailpit"], "last_attempt": saved["last_attempt"]}


def collect_once(runtime, mailpit_url, recipient=DEFAULT_RECIPIENT, *, include_health=False):
    """Capture eligible inputs; existing callers receive the list of item numbers."""
    root = prepare(runtime)
    if not _ADDRESS.fullmatch(recipient):
        raise ValueError("Recipient must be a synthetic agentware.test address")
    base = _loopback_url(mailpit_url)
    with _lock(root):
        previous = _collector_status(root)
        try:
            captured, health = _capture_sources(root, base, recipient)
            completed = {"mailpit": health, "last_attempt": "completed"}
            if completed != previous:
                _atomic_json(root / _COLLECTOR_STATUS_FILE, completed)
        except Exception:
            failed = {**previous, "last_attempt": "local-failure"}
            if failed != previous:
                try:
                    _atomic_json(root / _COLLECTOR_STATUS_FILE, failed)
                except Exception:
                    # Failure to save status must leave the original exception intact.
                    pass
            raise
        return {"captured": captured, "mailpit": health} if include_health else captured


def _capture_sources(root, base, recipient):
    """Run one capture pass while the caller holds the collector lock."""
    configured = sender_policy(root)
    _archive(root)
    seen, outgoing = _source_keys(root), _outgoing_ids(root)
    rows = []
    listing_failed = False
    try:
        # Keep rows already yielded when a later listing page fails.
        rows.extend(_mail_list(base))
    except (OSError, HTTPException, ValueError):
        listing_failed = True

    entries = []
    for item in rows:
        ident = item.get("ID")
        identified = isinstance(ident, str) and _MAILPIT_ID.fullmatch(ident)
        if identified:
            key = "mailpit:" + ident
        else:
            digest = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()
            key = "mailpit-row:" + digest
        if key in seen or _disposition_path(root, key).exists():
            continue
        try:
            recipients = _mail_recipients(item)
        except ValueError:
            _hold_source(root, key, "Invalid Mailpit recipient metadata")
            continue
        message_id = item.get("MessageID")
        if recipient.casefold() not in recipients:
            continue
        if isinstance(message_id, str) and (message_id in outgoing or f"<{message_id}>" in outgoing):
            continue
        if not identified:
            _hold_source(root, key, "Invalid Mailpit storage identity")
            continue
        try:
            stamp = datetime.fromisoformat(item.get("Created", "").replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError("Missing timezone")
            received = stamp.timestamp()
        except (AttributeError, ValueError, OverflowError):
            _hold_source(root, key, "Invalid Mailpit received time")
            continue
        entries.append((received, "mail", key, ident))
    for path in (root / "desk-drop").iterdir():
        if path.name.startswith("."):
            continue
        key = "desk-drop:" + path.name
        if key not in seen and not _disposition_path(root, key).exists():
            entries.append((path.lstat().st_mtime, "drop", key, path))
    captured = []
    raw_fetch_failures = 0
    for timestamp, kind, key, value in sorted(entries, key=lambda e: (e[0], e[2])):
        if key in seen or _disposition_path(root, key).exists():
            continue
        try:
            if kind == "mail":
                try:
                    raw = _mail_raw(base, value, limit=_MAX_CAPTURE_BYTES)
                except (OSError, HTTPException, ValueError):
                    raw_fetch_failures += 1
                    continue
                if len(raw) > _MAX_CAPTURE_BYTES:
                    raise _InvalidSource("Raw mail exceeds the 50 MiB capture limit")
                try:
                    msg = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
                    ident = str(msg.get("Message-ID", "")).strip()
                except (MessageError, ValueError, AttributeError, IndexError, RecursionError) as exc:
                    raise _InvalidSource("Malformed message headers") from exc
                if ident in outgoing:
                    continue
                received_utc = datetime.fromtimestamp(timestamp, timezone.utc).isoformat().replace("+00:00", "Z")
                number = _publish(root, key, lambda stage: _mail_item(
                    stage, raw, recipient, base, configured, received_utc))
            else:
                received_utc = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                number = _publish(root, key, lambda stage: {
                    **_drop_item(stage, value), "received_utc": received_utc, "sender_kind": "unknown",
                })
        except _InvalidSource as exc:
            _hold_source(root, key, str(exc))
            continue
        captured.append(number)
        seen.add(key)

    state = "available"
    if listing_failed:
        state = "degraded" if rows else "unavailable"
    elif raw_fetch_failures:
        state = "degraded"
    health = {"state": state, "listing_failed": listing_failed,
              "raw_fetch_failures": raw_fetch_failures}
    return captured, health


def _reply_route(meta):
    address, msgid = meta.get("from_address"), meta.get("message_id")
    allowed = isinstance(address, str) and (_ADDRESS.fullmatch(address)
        or (synthetic_domain(address) and meta.get("sender_kind") in ("internal", "known_external")))
    if (meta.get("source") != "mailpit" or not allowed
            or not isinstance(msgid, str) or not _MESSAGE_ID.fullmatch(msgid)):
        raise ValueError("Reply requires a synthetic From address and valid original Message-ID")
    return address, msgid


def _reply_path(root, number):
    return root / "records" / "inbox-replies" / (number + ".json")


def send_reply(runtime, number, text, *, smtp_port):
    root = prepare(runtime)
    number = _item_number(number)
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Reply text must be nonempty")
    if not isinstance(smtp_port, int) or isinstance(smtp_port, bool) or not 1 <= smtp_port <= 65535:
        raise ValueError("A valid local SMTP port is required")
    with _lock(root):
        meta = _metadata(root, number)
        address, msgid = _reply_route(meta)
        receipt = _reply_path(root, number)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if receipt.exists():
            prior = json.loads(receipt.read_bytes())
            if (prior.get("state") != "not-sent" or prior.get("destination") != address
                    or prior.get("thread") != msgid or prior.get("body_sha256") != digest
                    or not _MESSAGE_ID.fullmatch(prior.get("outgoing_message_id", ""))):
                raise RuntimeError("Reply already accepted, differs or is uncertain; reconcile before retry")
            outgoing = prior["outgoing_message_id"]
        else:
            outgoing = f"<{uuid.uuid4().hex}@agentware.test>"
        pending = {"state": "pending", "item": number, "outgoing_message_id": outgoing,
                   "destination": address, "thread": msgid, "body_sha256": digest}
        if "mailpit_url" in meta:
            pending["mailpit_url"] = _loopback_url(meta["mailpit_url"])
        message = EmailMessage()
        message["From"] = DEFAULT_RECIPIENT
        message["To"] = address
        message["Message-ID"] = outgoing
        message["In-Reply-To"] = msgid
        message["References"] = msgid
        subject = meta.get("subject", "").replace("\r", " ").replace("\n", " ")
        message["Subject"] = subject if subject.lower().startswith("re:") else "Re: " + subject
        message.set_content(text)
        # Submit the same CRLF MIME bytes used to compute the body proof.
        wire = message.as_bytes(policy=message.policy.clone(linesep="\r\n"))
        composed = _plain_body_sha256(BytesParser(policy=policy.default).parsebytes(wire))
        pending["composed_body"] = {"version": _BODY_PROOF_VERSION, "sha256": composed}
        _atomic_json(receipt, pending)
        try:
            smtp = smtplib.SMTP("127.0.0.1", smtp_port, timeout=5)
        except OSError:
            _atomic_json(receipt, {**pending, "state": "not-sent"})
            raise
        with smtp:
            smtp.sendmail(DEFAULT_RECIPIENT, [address], wire)
            _atomic_json(receipt, {**pending, "state": "accepted"})
        return {"state": "accepted", "message_id": outgoing}


def _original_on_mailpit(root, number, base, meta):
    # Older captures did not retain the origin. Require an exact copy of the
    # original under its Mailpit storage ID before trusting the supplied origin.
    key = meta.get("source_key")
    if not isinstance(key, str):
        return False
    source, _, ident = key.partition(":")
    if source != "mailpit" or not ident:
        return False
    raw = _mail_raw(base, ident)
    for folder in ("inbox", *_ARCHIVES):
        captured = root / folder / number / "message.eml"
        if captured.is_file():
            return raw == captured.read_bytes()
    return False


def _plain_body_sha256(message):
    """Hash one decoded plain-text MIME body with transport CRLF normalized to LF."""
    if (message.is_multipart() or message.get_content_type() != "text/plain"
            or len(message.get_all("Content-Type", [])) != 1
            or message.get_content_disposition() == "attachment"
            or len(message.get_all("Content-Transfer-Encoding", [])) > 1
            or str(message.get("Content-Transfer-Encoding", "7bit")).strip().casefold()
            not in ("7bit", "8bit", "quoted-printable", "base64")):
        raise ValueError("Expected one plain-text reply body")
    payload = message.get_payload(decode=True)
    if payload is None or message.defects or any(getattr(value, "defects", ()) for _, value in message.items()):
        raise ValueError("Invalid reply MIME data")
    try:
        body = payload.decode(message.get_content_charset() or "ascii")
    except LookupError as exc:
        raise ValueError("Invalid reply body encoding") from exc
    return hashlib.sha256(body.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def _recorded_body_sha256(receipt):
    proof = receipt.get("composed_body")
    if isinstance(proof, dict) and type(proof.get("version")) is int and proof["version"] == _BODY_PROOF_VERSION:
        digest = proof.get("sha256")
        if isinstance(digest, str) and _SHA256.fullmatch(digest):
            return digest
    return None


def _mail_summary_id(row):
    value = row.get("MessageID")
    return f"<{value.strip('<>')}>" if isinstance(value, str) else None


def _reply_candidate_ids(row, message):
    identities = message.get_all("Message-ID", [])
    message_id = str(identities[0]).strip() if len(identities) == 1 else ""
    froms = message.get_all("From", [])
    if (message.defects or any(getattr(value, "defects", ()) for _, value in message.items())
            or not _MESSAGE_ID.fullmatch(message_id)
            or len(froms) != 1 or not any("@" in address for _, address in getaddresses(froms))):
        raise ValueError("Malformed or unclassifiable Mailpit message headers")
    # A summary can name an extra candidate, but cannot replace the raw identity.
    return {_mail_summary_id(row), message_id}


def _reply_matches(raw, outgoing, address, thread, body_sha256):
    message = BytesParser(policy=policy.default).parsebytes(raw)
    expected = {"Message-ID": outgoing, "In-Reply-To": thread, "References": thread}
    if any([str(v).strip() for v in message.get_all(header, [])] != [value]
           for header, value in expected.items()):
        return False
    for header, mailbox in (("From", DEFAULT_RECIPIENT), ("To", address)):
        fields = message.get_all(header, [])
        if len(fields) != 1:
            return False
        mailboxes = getaddresses(fields)
        if len(mailboxes) != 1 or mailboxes[0][1].casefold() != mailbox.casefold():
            return False
    return (not any(key in message for key in ("Cc", "Bcc", "Resent-To", "Resent-Cc", "Resent-Bcc"))
            and _plain_body_sha256(message) == body_sha256)


def reconcile_reply(runtime, number, *, mailpit_url):
    """Check destination proof separately from SMTP state without submitting mail."""
    root, number = prepare(runtime), _item_number(number)
    base = _loopback_url(mailpit_url)
    with _lock(root):
        receipt = _reply_path(root, number)
        data = json.loads(receipt.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Invalid reply receipt")
        state, outgoing = data.get("state"), data.get("outgoing_message_id")
        if (state not in ("accepted", "pending", "not-sent") or data.get("item") != number
                or not isinstance(outgoing, str) or not _MESSAGE_ID.fullmatch(outgoing)
                or not outgoing.endswith("@agentware.test>")):
            raise ValueError("Invalid reply receipt")
        result = {"state": state, "message_id": outgoing, "destination_verified": False,
                  "destination_candidate_count": None, "destination_duplicate": None}
        if state == "not-sent":
            return result
        body_sha256 = _recorded_body_sha256(data)
        if body_sha256 is None:
            return {**result, "reason": "Receipt lacks a supported composed reply body proof"}
        try:
            meta = _metadata(root, number)
            address, thread = _reply_route(meta)
        except (OSError, ValueError, AttributeError):
            return {**result, "reason": "Original reply routing could not be verified"}
        if data.get("destination", address) != address or data.get("thread", thread) != thread:
            return {**result, "reason": "Receipt does not match the original destination or thread"}
        origins = [item["mailpit_url"] for item in (meta, data) if "mailpit_url" in item]
        if any(origin != base for origin in origins):
            return {**result, "reason": "Mailpit origin does not match the captured message"}
        try:
            if not origins and not _original_on_mailpit(root, number, base, meta):
                return {**result, "reason": "Mailpit origin could not be verified against the original message"}
            matches = []
            parser = BytesParser(policy=policy.default)
            for row in _mail_list(base):
                raw = _mail_raw(base, row.get("ID"), limit=_MAX_CAPTURE_BYTES)
                if len(raw) > _MAX_CAPTURE_BYTES:
                    raise ValueError("Mailpit message is too large for reply verification")
                if outgoing in _reply_candidate_ids(row, parser.parsebytes(raw)):
                    matches.append((row, raw))
            count = len(matches)
            result.update(destination_candidate_count=count, destination_duplicate=count > 1)
            if count != 1:
                return {**result, "reason": "Mailpit did not return exactly one candidate for the outbound Message-ID"}
            found, raw = matches[0]
            if (_mail_recipients(found) != [address.casefold()]
                    or not _reply_matches(raw, outgoing, address, thread, body_sha256)):
                return {**result, "reason": "Mailpit message does not match the reply destination, thread or body"}
        except (OSError, HTTPException, MessageError, ValueError, AttributeError, IndexError, RecursionError):
            return {**result, "reason": "Mailpit evidence is unavailable or invalid"}
        if state == "pending":
            _atomic_json(receipt, {**data, "state": "accepted"})
        return {**result, "state": "accepted", "destination_verified": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("watch", "once", "status", "stop"))
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--mailpit-url", default="http://127.0.0.1:8025")
    parser.add_argument("--recipient", default=DEFAULT_RECIPIENT)
    args = parser.parse_args(argv)
    root = prepare(args.runtime)
    stop = root / "records" / "inbox-stop"
    if args.action == "stop":
        stop.touch()
        print(json.dumps({"stop_requested": True}))
    elif args.action == "status":
        try:
            with _lock(root, "inbox-watch.lock"):
                watching = False
        except OSError:
            watching = True
        print(json.dumps({"inbox": inbox_items(root), "work_orders": work_orders(root),
                          "oldest_unordered": oldest_unordered(root), "stop_requested": stop.exists(),
                          "watching": watching, **_collector_status(root)}))
    elif args.action == "once":
        result = collect_once(root, args.mailpit_url, args.recipient, include_health=True)
        print(json.dumps(result))
        return 0 if result["mailpit"]["state"] == "available" else 1
    else:
        _loopback_url(args.mailpit_url)
        with _lock(root, "inbox-watch.lock"):
            if stop.exists():
                stop.unlink()
            previous_health = None
            while not stop.exists():
                try:
                    result = collect_once(root, args.mailpit_url, args.recipient, include_health=True)
                except (OSError, HTTPException, ValueError, RuntimeError) as exc:
                    print(f"inbox collector: {exc}", file=sys.stderr, flush=True)
                else:
                    health = result["mailpit"]
                    if health != previous_health and (previous_health is not None or health["state"] != "available"):
                        print(f"inbox collector: Mailpit {json.dumps(health)}", file=sys.stderr, flush=True)
                    previous_health = health
                time.sleep(2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
