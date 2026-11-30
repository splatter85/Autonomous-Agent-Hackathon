"""Local Intake identity. Fresh desks never share an Intake profile; bound legacy desks stay put."""
import hashlib
import json
import os
import re
from pathlib import Path

LEGACY = 'agentware-v15-work-intake'
TITLE = 'ETHOS Work Intake (v15)'
RECEIPT = Path('.start/intake-profile.json')
SID = re.compile(r'local-[0-9a-f]{64}')


def path_key(path):
    return os.path.normcase(str(Path(path).resolve()))


def new_profile(desk):
    # Short enough for Hermes profile slugs; case and slash variants agree on Windows.
    return 'desk-intake-' + hashlib.sha256(path_key(desk).encode('utf-8')).hexdigest()[:16]


def _json(path):
    if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
        raise ValueError(f'redirected identity file: {path.name}')
    with path.open('rb') as stream:
        data = stream.read(64 * 1024 + 1)
    if len(data) > 64 * 1024:
        raise ValueError(f'oversized identity file: {path.name}')
    return json.loads(data)


def receipt_body(desk):
    return {'schema': 'agent-desk.intake-profile.v1', 'desk': path_key(desk), 'profile': new_profile(desk)}


def owns_created_profile(desk):
    path = desk / RECEIPT
    try:
        data = _json(path)
    except FileNotFoundError:
        return False
    if data != receipt_body(desk):
        raise ValueError('Intake ownership record belongs to another desk or is invalid')
    return True


def intake_profile(desk):
    """Return the actual enrolled profile or the deterministic new one. Never infer one from a machine-wide profile."""
    desk = Path(desk).resolve()
    expected = new_profile(desk)
    names = set()
    if owns_created_profile(desk):
        names.add(expected)
    for filename in ('role-bindings.json', 'role-routes.json'):
        try:
            doc = _json(desk / filename)
        except FileNotFoundError:
            continue
        try:
            row = doc['roles']['intake']
            profile = row['profile']
            if profile not in (expected, LEGACY):
                raise ValueError('unexpected Intake profile for this desk')
            if filename == 'role-bindings.json':
                sid = row.get('session_id')
                if not isinstance(sid, str) or not SID.fullmatch(sid) or not isinstance(row.get('cwd'), str) or path_key(row['cwd']) != path_key(desk / 'roles/intake'):
                    raise ValueError('Intake session ID or enrolled working directory does not match this desk')
                if 'route' in row and row['route'] != f'agent:{profile}:local:dm:{sid}':
                    raise ValueError('Intake session route does not match the enrolled profile')
            names.add(profile)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f'{filename} has no valid Intake identity') from exc
    if len(names) > 1:
        raise ValueError('Intake binding, route plan or creation receipt disagree; no profiles will be changed')
    return next(iter(names), expected)
