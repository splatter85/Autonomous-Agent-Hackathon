"""Classify captured synthetic sender addresses using local owner settings."""

import json
import re

from .file_scope import safe_path


_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+test\Z", re.ASCII)
_LOCAL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+\Z", re.ASCII)


def synthetic_domain(address):
    if not isinstance(address, str):
        return None
    local, separator, domain = address.casefold().rpartition("@")
    return domain if separator and _LOCAL.fullmatch(local) and _DOMAIN.fullmatch(domain) else None


def sender_policy(runtime):
    path = safe_path(runtime, ("sender-policy.json",))
    try:
        value = json.loads(path.read_bytes())
    except FileNotFoundError:
        return None, frozenset()
    if not isinstance(value, dict) or set(value) != {"internal_domain", "known_external"}:
        raise ValueError("Invalid local sender policy")
    internal, external = value["internal_domain"], value["known_external"]
    if (not isinstance(internal, str) or not _DOMAIN.fullmatch(internal.casefold())
            or not isinstance(external, list) or any(not synthetic_domain(item) for item in external)):
        raise ValueError("Sender policy requires only exact synthetic .test domains and addresses")
    return internal.casefold(), frozenset(item.casefold() for item in external)


def classify(address, configured):
    internal, known = configured
    domain = synthetic_domain(address)
    if domain and domain == internal:
        kind = "internal"
    elif domain and address.casefold() in known:
        kind = "known_external"
    else:
        kind = "unknown"
    return {"sender_kind": kind, "domain_mismatch": kind == "unknown" and internal is not None}
