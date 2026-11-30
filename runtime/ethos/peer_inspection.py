"""Read the enrolled peer's public Hermes snapshot or admission receipt."""
import json
import re
from pathlib import Path

from intake_identity import intake_profile
from local_files import regular_file
from monitor import Gateway


ROLES = ('worker', 'director', 'continuity', 'intake')
ADMISSION = re.compile(r'[0-9a-f]{32}')


def enrolled_peer(root, role):
    path = root / 'role-bindings.json'
    if role not in ROLES or not regular_file(path) or path.stat().st_nlink != 1:
        raise ValueError('an enrolled desk peer is required')
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get('schema') != 'ethos.role-bindings.v1':
        raise ValueError('invalid role bindings')
    roles = data.get('roles')
    if not isinstance(roles, dict) or not isinstance(roles.get(role), dict):
        raise ValueError('peer is not enrolled')
    binding = roles[role]
    profile = intake_profile(root) if role == 'intake' else 'default'
    sid = binding.get('session_id')
    if (not isinstance(sid, str) or not re.fullmatch(r'local-[0-9a-f]{64}', sid)
            or binding.get('profile') != profile
            or sum(isinstance(other, dict) and other.get('session_id') == sid for other in roles.values()) != 1):
        raise ValueError('peer binding does not match its configured profile and session')
    names = ('default', 'main') if profile == 'default' else (profile,)
    if binding.get('route') not in {f'agent:{name}:local:dm:{sid}' for name in names}:
        raise ValueError('peer route does not match its configured session')
    return profile, sid


def peer_status(role, sid, snapshot):
    pending, prompts, requests = (snapshot.get(key) for key in ('pending', 'prompts', 'open_requests'))
    if (type(snapshot.get('running')) is not bool
            or not all(isinstance(values, list) for values in (pending, prompts, requests))):
        raise ValueError('native peer status is incomplete')
    queue = []
    for entry in pending:
        aid = entry.get('admission_id') if isinstance(entry, dict) else None
        if not isinstance(aid, str) or not ADMISSION.fullmatch(aid):
            raise ValueError('native queue identity unavailable')
        queue.append(aid)
    approvals = []
    for prompt in prompts:
        if not isinstance(prompt, dict) or not isinstance(prompt.get('kind'), str):
            raise ValueError('native prompt status is incomplete')
        if prompt['kind'] == 'approval':
            approvals.append({'role': role, 'summary': 'Native approval awaits a decision',
                              'age_seconds': None})
    return {'role': role, 'session_id': sid, 'running': snapshot['running'],
            'pending_admission_ids': queue, 'open_approvals': approvals,
            'open_prompt_count': len(prompts), 'open_request_count': len(requests)}


async def inspect_peer(root, role, admission_id=None):
    if admission_id is not None and not ADMISSION.fullmatch(admission_id):
        raise ValueError('expected the 32 lowercase hexadecimal digits of a native admission ID')
    profile, sid = enrolled_peer(root, role)
    gateway = await Gateway.open(profile)
    try:
        snapshot, error = await gateway.rpc('session.resume', session_id=sid, omit_messages=True)
        if error or not isinstance(snapshot, dict) or snapshot.get('session_id') != sid:
            raise ValueError('native gateway could not confirm the enrolled peer')
        if admission_id is None:
            return peer_status(role, sid, snapshot)
        receipt, error = await gateway.rpc('prompt.receipt', session_id=sid, admission_id=admission_id)
        if (error or not isinstance(receipt, dict)
                or receipt.get('admission_id') != admission_id or not isinstance(receipt.get('ref'), dict)
                or receipt['ref'].get('session_id') != sid):
            raise ValueError('native receipt unavailable for this peer and admission')
        status = receipt.get('status')
        if status not in ('queued', 'started', 'terminal', 'unknown'):
            raise ValueError('unrecognized native receipt status')
        outcome = receipt.get('outcome')
        if outcome is not None and (not isinstance(outcome, str) or not re.fullmatch(r'[a-z_]{1,40}', outcome)):
            raise ValueError('unrecognized native receipt outcome')
        generation = receipt.get('execution_generation')
        if generation is not None and type(generation) is not int:
            raise ValueError('unrecognized native receipt generation')
        return {'role': role, 'session_id': sid, 'admission_id': admission_id, 'status': status,
                'outcome': outcome, 'execution_generation': generation}
    finally:
        await gateway.close()
