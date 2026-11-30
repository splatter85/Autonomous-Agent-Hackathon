"""Secret-free, strict per-desk native Hermes route plan."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

SCHEMA = 'agent-desk.hermes-role-plan.v1'
ROLES = ('worker', 'director', 'continuity', 'intake')
PROVIDER = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
MODEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,199}')
MAX_BYTES = 8192
SAVED = Path('.start/hermes-role-plan.json')


def unique_map(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key in Hermes role plan')
        result[key] = value
    return result


def load(path, efforts):
    with Path(path).open('rb') as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Hermes role plan exceeds 8 KiB')
    doc = json.loads(data.decode('utf-8-sig'), object_pairs_hook=unique_map)
    if (not isinstance(doc, dict) or set(doc) != {'schema', 'roles'} or doc['schema'] != SCHEMA
            or not isinstance(doc['roles'], dict) or set(doc['roles']) != set(ROLES)):
        raise ValueError('Hermes role plan must contain exactly worker, director, continuity and intake')
    result = {}
    for role in ROLES:
        row = doc['roles'][role]
        if not isinstance(row, dict) or set(row) != {'provider', 'model', 'reasoning'}:
            raise ValueError(f'incorrect provider/model/reasoning fields for {role}')
        p, m, r = (row[k] for k in ('provider', 'model', 'reasoning'))
        if not (isinstance(p, str) and PROVIDER.fullmatch(p)
                and isinstance(m, str) and MODEL.fullmatch(m)
                and isinstance(r, str) and r in efforts):
            raise ValueError(f'invalid native provider/model/reasoning for {role}')
        result[role] = {'provider': p, 'model': m, 'reasoning': r}
    return result

def select(desk, requested, efforts):
    """Resolve a saved or explicitly chosen route without changing the desk."""
    desk = Path(desk)
    saved = desk / SAVED
    wanted = load(requested, efforts) if requested else None
    if saved.exists():
        existing = load(saved, efforts)
        if wanted is not None and wanted != existing:
            raise ValueError('model choices differ from this desk; choose a new desk rather than repurposing its sessions')
        wanted = existing
    if wanted is not None:
        validate_existing(desk, wanted)
    return wanted


def validate_existing(desk, wanted):
    """Existing role sessions cannot be silently rebound to different selected models."""
    path = desk / 'role-bindings.json'
    if not path.exists():
        return
    try:
        rows = json.loads(path.read_bytes(), object_pairs_hook=unique_map)['roles']
        if not isinstance(rows, dict) or set(rows) != set(ROLES):
            raise ValueError('expected four bound roles')
        for role, spec in wanted.items():
            if any(rows[role].get(k) != v for k, v in spec.items()):
                raise ValueError(f'{role} enrolled route differs from the requested model choices')
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f'{exc}; choose a new desk or use its enrolled choices, not replacement sessions') from None


def remember(desk, settings, efforts):
    """Publish a secret-free snapshot atomically and never replace differing choices."""
    dest = Path(desk) / SAVED
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(dict(schema=SCHEMA, roles=settings), indent=2).encode('utf-8') + b'\n'
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix='.role-plan-', delete=False) as stream:
        scratch = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            try:
                if os.name == "nt":
                    scratch.rename(dest)  # Windows rename refuses to replace an existing destination
                else:
                    os.link(scratch, dest)  # POSIX rename replaces, so use an atomic no-clobber link
            except FileExistsError:
                if load(dest, efforts) != settings:
                    raise ValueError('saved model choices differ; choose a different desk') from None
        finally:
            scratch.unlink(missing_ok=True)
    return dest
