"""Local operator capability for owner-command envelopes.

Possession of the key is not proof of a particular human identity and is not
an isolation boundary against other processes under the same OS user. The
calling controller must authenticate native input and prevent command replay.
The key must be kept in the project owner's private, ignored space, outside
the supplied runtime directory. This module does not manage Windows ACLs.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import secrets
import stat
from typing import Any


class OwnerAuthorityError(ValueError):
    """Missing, invalid, or mismatched local authority or command."""


def _paths(runtime: Path, key_path: Path) -> tuple[Path, Path]:
    runtime = Path(runtime).resolve()
    key_path = Path(key_path).resolve()
    if key_path == runtime or runtime in key_path.parents:
        raise OwnerAuthorityError("key must be outside the runtime directory")
    return runtime, key_path


def _command_id(value: Any) -> str:
    if (not isinstance(value, str) or not value.strip() or value in (".", "..")
            or any(c in value for c in '<>:"/\\|?*\x00')
            or any(ord(c) < 32 for c in value) or value[-1] in (".", " ")):
        raise OwnerAuthorityError("command ID must be a single filename-safe identifier")
    return value


def _json_object(value: Any) -> dict[str, Any]:
    def check(item):
        if item is None or type(item) in (str, bool, int):
            return
        if type(item) is float and math.isfinite(item):
            return
        if type(item) is list:
            for child in item:
                check(child)
            return
        if type(item) is dict and all(type(key) is str for key in item):
            for child in item.values():
                check(child)
            return
        raise OwnerAuthorityError("payload must contain only JSON data with string keys")

    if type(value) is not dict:
        raise OwnerAuthorityError("payload must be an object")
    check(value)
    if not isinstance(value.get("action"), str) or not value["action"].strip():
        raise OwnerAuthorityError("payload action must be nonempty text")
    # Detach caller-owned nested values so later edits cannot alter the result.
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except (ValueError, TypeError, UnicodeError) as exc:
        raise OwnerAuthorityError("invalid payload") from exc


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise OwnerAuthorityError("invalid command data") from exc


def _exclusive_write(path: Path, content: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags, 0o600)
    identity = os.fstat(descriptor)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            descriptor = -1
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            current = path.stat()
            if (current.st_dev, current.st_ino) == (identity.st_dev, identity.st_ino):
                path.unlink()
        except OSError:
            pass
        raise
    finally:
        if descriptor != -1:
            os.close(descriptor)


class OwnerAuthority:
    VERIFIER = "owner-authority.json"

    def __init__(self, runtime: Path, key_path: Path):
        self.runtime, self.key_path = _paths(runtime, key_path)
        try:
            if not stat.S_ISREG(self.key_path.stat().st_mode):
                raise OwnerAuthorityError("key is not a regular file")
            key = self.key_path.read_bytes()
            metadata = json.loads((self.runtime / self.VERIFIER).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise OwnerAuthorityError("local owner capability is unavailable or invalid") from exc
        if (len(key) != 32 or type(metadata) is not dict or set(metadata) != {"profile", "key_sha256"}
                or metadata["profile"] != "ethos.owner-authority.v1"
                or type(metadata["key_sha256"]) is not str
                or re.fullmatch(r"[0-9a-f]{64}", metadata["key_sha256"]) is None
                or not hmac.compare_digest(hashlib.sha256(key).hexdigest(), metadata["key_sha256"])):
            raise OwnerAuthorityError("local owner capability does not match its runtime verifier")
        self._key = key

    @classmethod
    def initialize(cls, runtime: Path, key_path: Path) -> "OwnerAuthority":
        runtime, key_path = _paths(runtime, key_path)
        runtime.mkdir(parents=True, exist_ok=True)
        if not key_path.parent.is_dir():
            raise OwnerAuthorityError("key parent directory must already exist")
        verifier = runtime / cls.VERIFIER
        key = secrets.token_bytes(32)
        record = {"profile": "ethos.owner-authority.v1", "key_sha256": hashlib.sha256(key).hexdigest()}
        try:
            _exclusive_write(key_path, key)
        except FileExistsError as exc:
            raise OwnerAuthorityError("key path already exists; nothing was overwritten") from exc
        try:
            _exclusive_write(verifier, _canonical(record) + b"\n")
        except Exception as exc:
            # Remove only the exact new key, and only while it still has our bytes.
            try:
                if key_path.is_file() and key_path.read_bytes() == key:
                    key_path.unlink()
            except OSError:
                pass
            raise OwnerAuthorityError("runtime verifier could not be created; inspect setup before retry") from exc
        return cls(runtime, key_path)

    def sign(self, command_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        command_id = _command_id(command_id)
        payload = _json_object(payload)
        signed = {"version": 1, "command_id": command_id, "payload": payload}
        mac = hmac.new(self._key, _canonical(signed), hashlib.sha256).hexdigest()
        return {**signed, "mac": mac}

    def apply_run_control(self, state, command_id, envelope):
        """Apply a signed control to this desk's durable owner state."""
        if Path(state.runtime).resolve() != self.runtime:
            raise OwnerAuthorityError("owner control belongs to another desk")
        value = self.verify(command_id, envelope)
        action = value["action"]
        keys = {"action", "reason", "owner_revision"}
        if action == "start":
            keys.update(("objective", "mode"))
            if "duration_minutes" in value:
                keys.add("duration_minutes")
                duration = value["duration_minutes"]
                if type(duration) is not int or duration <= 0:
                    raise OwnerAuthorityError("duration_minutes must be a positive integer")
        if (action not in ("start", "stop") or set(value) != keys
                or type(value["owner_revision"]) is not int or value["owner_revision"] < 0):
            raise OwnerAuthorityError("invalid run control fields")
        context = {"owner_revision": value["owner_revision"], "command_id": command_id}
        if action == "start":
            return state.owner_run(value["objective"], value["mode"], value["reason"],
                                   duration_minutes=value.get("duration_minutes"), **context)
        return state.owner_stop(value["reason"], **context)

    def verify(self, command_id: str, envelope: dict[str, Any]) -> dict[str, Any]:
        command_id = _command_id(command_id)
        if (type(envelope) is not dict or set(envelope) != {"version", "command_id", "payload", "mac"}
                or type(envelope["version"]) is not int or envelope["version"] != 1
                or envelope["command_id"] != command_id or type(envelope["mac"]) is not str):
            raise OwnerAuthorityError("invalid owner command envelope")
        payload = _json_object(envelope["payload"])
        signed = {"version": 1, "command_id": command_id, "payload": payload}
        expected = hmac.new(self._key, _canonical(signed), hashlib.sha256).hexdigest()
        try:
            matches = hmac.compare_digest(expected, envelope["mac"])
        except TypeError as exc:
            raise OwnerAuthorityError("invalid owner command signature") from exc
        if not matches:
            raise OwnerAuthorityError("invalid owner command signature")
        return payload
