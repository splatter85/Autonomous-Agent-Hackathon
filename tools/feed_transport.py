"""Filesystem identities, SMTP outcomes and atomic drops used by the local job feeder."""
import os
import smtplib
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
from pathlib import Path

# Refuse the pre-existing owner desk and its mail ports before a feed is admitted.
LIVE_DESK = Path.home() / 'source' / 'workspaces' / 'agentware-v15-receiving'
LIVE_HERMES_HOME = Path.home() / 'AppData' / 'Local' / 'hermes'
LIVE_OWNER_HOME = Path.home() / '.ethos-owner'
LIVE_PORTS = (57394, 57395)


class TransportError(Exception):
    pass


def strip_extended(text: str) -> str:
    if text.startswith('\\\\?\\UNC\\'):
        return '\\\\' + text[8:]
    return text[4:] if text.startswith(('\\\\?\\', '\\\\.\\')) else text


def norm(path) -> str:
    """The real location: the extended-length prefix stripped, the deepest existing ancestor resolved through junctions, links and
    8.3 short names (os.path.realpath), the not-yet-existing rest appended, case folded."""
    full = os.path.abspath(strip_extended(str(path)))
    head, rest = full, []
    while not os.path.exists(head):
        parent = os.path.dirname(head)
        if parent == head:
            break
        rest.append(os.path.basename(head))
        head = parent
    real = strip_extended(os.path.realpath(head))
    return os.path.normcase(os.path.join(real, *reversed(rest)))


def inside(child, base) -> bool:
    c, b = norm(child), norm(base).rstrip('\\/')
    return c == b or c.startswith(b + os.sep)


def mail_endpoints(sender_bytes: bytes):
    message = BytesParser(policy=policy.default).parsebytes(sender_bytes, headersonly=True)
    sender = getaddresses([str(message['From'])])[0][1]
    recipients = [a for _, a in getaddresses([str(v) for v in message.get_all('To') or []])]
    return sender, recipients


class SmtpNotSent(TransportError):
    """No connection was made: nothing was sent, so sending may be retried."""


class SmtpUncertain(TransportError):
    """Failed after connecting: the message may have been delivered, so it is never resent."""


def smtp_deliver(host: str, port: int, sender: str, recipients: list, data: bytes) -> dict:
    """Send DATA once to HOST:PORT; returns the refused recipients."""
    where = f'{host}:{port}'
    try:
        client = smtplib.SMTP(host, port, timeout=30, local_hostname='localhost')
    except (OSError, smtplib.SMTPException) as exc:
        raise SmtpNotSent(f'could not connect to {where} ({exc}); nothing was sent') from None
    try:
        with client:
            return client.sendmail(sender, recipients, data)
    except (OSError, smtplib.SMTPException) as exc:
        raise SmtpUncertain(f'{type(exc).__name__}: {exc}') from None


def drop_ready(drop: Path, name: str, files: dict) -> Path:
    """Write {relative path: bytes} as DROP/NAME atomically: built in a .staging folder, then renamed, so the
    watcher (which globs *.ready) never sees a half-copied drop. Refuses an existing NAME."""
    target = drop / name
    if not name.endswith('.ready') or Path(name).name != name:
        raise TransportError(f'a desk drop name must be a plain NAME.ready, not {name!r}')
    if target.exists():
        raise TransportError(f'{target} already exists; nothing is dropped twice')
    staging = drop / (name[:-len('.ready')] + '.staging')
    for rel, data in files.items():
        path = staging / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    staging.rename(target)
    return target
