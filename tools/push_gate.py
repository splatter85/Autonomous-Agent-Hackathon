"""Push gate: scan what a push would newly publish, and never print a matched value.

    python -B tools/push_gate.py [--base origin/main] [--head HEAD]

Scans every blob added or changed by the commits in BASE..HEAD (history a push makes reachable) plus every blob
in HEAD's final tree, for:
  secrets      provider keys, tokens, private keys, assigned credential values
  user-path    this machine's user folder (the Windows username is read from the environment, never stored here)
  host-name    this machine's full network name (read at run time, never stored here)
  held-file    files that must stay outside Git: env files, Hermes config/auth, owner keys, answer keys
Prints one line per finding: rule, path, commit (or "tree"), line number. Exit 0 = clean, 1 = findings, 2 = error.
User-folder paths are reported as warnings (new vs already published), since only a history rewrite removes them.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import PurePosixPath

SECRETS = [
    ('openrouter-key', re.compile(rb'sk-or-v1-[0-9a-f]{20,}')),
    ('anthropic-key', re.compile(rb'sk-ant-[A-Za-z0-9_-]{20,}')),
    ('openai-key', re.compile(rb'\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}')),
    ('github-token', re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})')),
    ('aws-key', re.compile(rb'\bAKIA[0-9A-Z]{16}\b')),
    ('slack-token', re.compile(rb'\bxox[abposr]-[A-Za-z0-9-]{10,}')),
    ('google-key', re.compile(rb'\bAIza[0-9A-Za-z_-]{35}\b')),
    ('private-key', re.compile(rb'-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----')),
    ('bearer-token', re.compile(rb'\bBearer\s+[A-Za-z0-9._~+/-]{30,}')),
    # NAME_KEY=value / "api_key": "value" with a long literal value (placeholders and references are skipped below)
    ('assigned-credential', re.compile(
        rb'(?i)\b[A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|PASSWD)\b["\']?\s*[:=]\s*["\']?([A-Za-z0-9_./+=-]{24,})')),
]
PLACEHOLDER = re.compile(rb'(?i)example|placeholder|your[_-]|xxxx|redacted|dummy|fake|test|<|\$\{|\$\(|env\[|environ')

HELD_NAMES = re.compile(r'(?i)(^|/)(\.env(\..+)?|auth\.json|credentials(\.json)?|\.ethos-owner(/|$)|owner[_-]?key[^/]*'
                        r'|id_(rsa|ed25519|ecdsa)|[^/]*\.(pem|pfx|p12|key)|EXPECTED\.json|ech5-keys(/|$))')
HELD_OK = re.compile(r'(?i)\.env\.example$|\.env\.sample$')
HERMES_CONFIG = re.compile(r'(?i)(^|/)\.?hermes/(config\.ya?ml|\.env)$')
MAX_BLOB = 8 * 1024 * 1024


def git(*args: str) -> bytes:
    return subprocess.run(['git', *args], check=True, capture_output=True).stdout


def user_path_pattern() -> re.Pattern[bytes] | None:
    name = os.environ.get('USERNAME') or os.environ.get('USER') or ''
    if len(name) < 3:
        return None
    n = re.escape(name.encode())
    return re.compile(rb'(?i)(?:[a-z]:)?(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+' + n + rb'(?![A-Za-z0-9])')


def host_pattern() -> re.Pattern[bytes] | None:
    """This machine's full network name (e.g. what smtplib announced in EHLO before it was pinned to localhost)."""
    import socket
    try:
        fqdn = socket.getfqdn().strip().lower()
    except OSError:
        return None
    if '.' not in fqdn or fqdn.startswith('localhost') or len(fqdn) < 6:
        return None
    return re.compile(rb'(?i)(?<![A-Za-z0-9.-])' + re.escape(fqdn.encode()) + rb'(?![A-Za-z0-9-])')


def new_blobs(base: str, head: str) -> dict[str, tuple[str, str]]:
    """blob id -> (path, first commit that adds it) for every blob added/modified in base..head."""
    out: dict[str, tuple[str, str]] = {}
    commit = ''
    raw = git('log', '--format=%x00%H', '--raw', '--no-abbrev', '--no-renames', f'{base}..{head}')
    for line in raw.decode('utf-8', 'replace').splitlines():
        if line.startswith('\x00'):
            commit = line[1:9]
        elif line.startswith(':'):
            meta, _, path = line.partition('\t')
            parts = meta.split()
            if len(parts) >= 5 and parts[4][0] in 'AM' and parts[3].strip('0'):
                out.setdefault(parts[3], (path, commit))
    return out


def tree_blobs(head: str) -> dict[str, tuple[str, str]]:
    out: dict[str, tuple[str, str]] = {}
    for line in git('ls-tree', '-r', '--full-tree', head).decode('utf-8', 'replace').splitlines():
        meta, _, path = line.partition('\t')
        mode, kind, sha = meta.split()
        if kind == 'blob':
            out.setdefault(sha, (path, 'tree'))
    return out


def read_blobs(shas: list[str]):
    proc = subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert proc.stdin and proc.stdout
    for sha in shas:
        proc.stdin.write(sha.encode() + b'\n')
        proc.stdin.flush()
        header = proc.stdout.readline().split()
        size = int(header[2])
        data = proc.stdout.read(size)
        proc.stdout.read(1)
        yield sha, data if size <= MAX_BLOB else data[:MAX_BLOB]
    proc.stdin.close()
    proc.wait()


def scan(data: bytes, user: re.Pattern[bytes] | None, host: re.Pattern[bytes] | None = None) -> list[tuple[str, int]]:
    hits: list[tuple[str, int]] = []
    local = ([('user-path', user)] if user else []) + ([('host-name', host)] if host else [])
    if b'\x00' in data[:8192]:          # binary: only machine identity is meaningful (e.g. embedded metadata)
        rules = local
    else:
        rules = SECRETS + local
    for name, pattern in rules:
        for m in pattern.finditer(data):
            if name == 'assigned-credential' and PLACEHOLDER.search(m.group(0)):
                continue
            hits.append((name, data.count(b'\n', 0, m.start()) + 1))
    return hits


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--base', default='origin/main')
    ap.add_argument('--head', default='HEAD')
    args = ap.parse_args(argv)
    try:
        history = new_blobs(args.base, args.head)
        tree = tree_blobs(args.head)
    except subprocess.CalledProcessError as exc:
        print(f'push gate: git failed: {exc}', file=sys.stderr)
        return 2
    targets = {**tree, **history}       # history wins: name the commit that introduced it
    user = user_path_pattern()
    host = host_pattern()
    findings: list[str] = []
    for sha, (path, where) in sorted(targets.items(), key=lambda kv: kv[1]):
        posix = str(PurePosixPath(path))
        if (HELD_NAMES.search(posix) and not HELD_OK.search(posix)) or HERMES_CONFIG.search(posix):
            findings.append(f'held-file  {path}  {where}')
    user_new: dict[str, int] = {}       # path -> hits newly published by this push
    user_old = 0                        # hits in tree blobs BASE already publishes
    for sha, data in read_blobs(list(targets)):
        path, where = targets[sha]
        for rule, line in scan(data, user, host):
            if rule != 'user-path':
                findings.append(f'{rule}  {path}:{line}  {where}')
            elif where == 'tree':
                user_old += 1
            else:
                user_new[path] = user_new.get(path, 0) + 1
    print(f'push gate: {args.base}..{args.head}: {len(history)} new blobs in history, {len(tree)} in the final tree'
          f'{"" if user else "; user-path check skipped (no username in the environment)"}')
    for f in findings:
        print(f)
    if user_new or user_old:
        # A warning, not a block: removing a path from pushed-to history needs a rewrite. New files must not add one.
        print(f'warning  user-folder paths: {sum(user_new.values())} newly published in {len(user_new)} file(s); '
              f'{user_old} already published by {args.base}')
        for path, count in sorted(user_new.items()):
            print(f'warning  user-path  {path}  x{count}')
    print('push gate: ' + ('CLEAN' if not findings else f'BLOCKED: {len(findings)} finding(s); values not shown'))
    return 1 if findings else 0


if __name__ == '__main__':
    raise SystemExit(main())
