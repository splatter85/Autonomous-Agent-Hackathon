"""Skills snapshot and diff for a Hermes home. Read only: it never writes inside the Hermes home.

    python -B tools/skills_diff.py snapshot --hermes-home H --out snap.json [--allow-live-read]
    python -B tools/skills_diff.py diff before.json after.json

snapshot records, for every file under H/skills (profile "default") and H/profiles/<name>/skills, its path
relative to H, size and sha256, plus a parsed copy of each skills/.usage.json (per skill: created_at,
created_by, patch_count, last_patched_at, patch_generation). Links and junctions are not followed.

diff prints plain markdown: per profile, the skills added, removed and changed (a skill is a folder holding
SKILL.md; other files are listed under "(other files)") with the files behind each change, then the .usage.json
deltas kept apart: created, patched (patch_count, patch_generation, last_patched_at) and reuse. Reuse is shown
only when a usage-type field (use/used/usage/invoked/loaded/applied) changed; otherwise it reads UNKNOWN,
because a created or patched skill is not proof that any role later loaded and applied it. Only paths, sizes and hashes are ever shown, never the contents of a skill file.

The live Hermes home (~/AppData/Local/hermes) is refused unless --allow-live-read is given; even then this
only reads it.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path, PurePosixPath

LIVE_HERMES_HOME = Path.home() / 'AppData' / 'Local' / 'hermes'
USAGE = '.usage.json'
USAGE_FIELDS = ('created_at', 'created_by', 'patch_count', 'last_patched_at', 'patch_generation')
OTHER = '(other files)'
REUSE_FIELD = re.compile(r'(?i)(^|_)(use|uses|used|usage|invoked|invocations|loaded|applied)(_|$)')


class DiffError(Exception):
    pass


def same_place(a: Path, b: Path) -> bool:
    def real(p):
        return os.path.normcase(os.path.realpath(os.path.abspath(p)))
    ra, rb = real(a), real(b)
    return ra == rb or ra.startswith(rb.rstrip('\\/') + os.sep) or rb.startswith(ra.rstrip('\\/') + os.sep)


def skill_roots(home: Path) -> dict:
    """{profile: skills folder}."""
    roots = {}

    def plain_dir(path: Path) -> bool:  # a linked skills root is not followed
        return path.is_dir() and not path.is_symlink() and not _is_junction(str(path))
    if plain_dir(home / 'skills'):
        roots['default'] = home / 'skills'
    profiles = home / 'profiles'
    if profiles.is_dir():
        for folder in sorted(profiles.iterdir()):
            if plain_dir(folder) and plain_dir(folder / 'skills'):
                roots[folder.name] = folder / 'skills'
    return roots


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def parse_usage(path: Path):
    """{skill: {field: value}} from .usage.json, keeping only USAGE_FIELDS; or an error note."""
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        return {'_error': f'unreadable ({type(exc).__name__})'}
    if not isinstance(data, dict):
        return {'_error': 'not a JSON object'}
    if any(field in data for field in USAGE_FIELDS):  # one flat record
        data = {'(file)': data}
    rows = data.get('skills') if isinstance(data.get('skills'), dict) else data
    return {str(name): {f: row[f] for f in sorted(row) if f in USAGE_FIELDS or REUSE_FIELD.search(f)}
            for name, row in sorted(rows.items()) if isinstance(row, dict)}


def snapshot(home: Path, allow_live: bool) -> dict:
    home = home.resolve()
    if same_place(home, LIVE_HERMES_HOME) and not allow_live:
        raise DiffError('refused: that is the live Hermes home; pass --allow-live-read to read it (read only)')
    if not home.is_dir():
        raise DiffError(f'{home} is not a folder')
    profiles = {}
    for profile, root in skill_roots(home).items():
        files, usage = {}, {}
        for folder, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(folder, d))
                             and not _is_junction(os.path.join(folder, d)))
            for name in sorted(names):
                path = Path(folder) / name
                if path.is_symlink() or not path.is_file():
                    continue
                rel = path.relative_to(home).as_posix()
                files[rel] = {'size': path.stat().st_size, 'sha256': sha256_file(path)}
                if name == USAGE:
                    usage[rel] = parse_usage(path)
        profiles[profile] = {'skills_root': root.relative_to(home).as_posix(), 'files': files, 'usage': usage}
    return {'schema': 'agentware.skills-snapshot.v1',
            'taken_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
            'profiles': profiles}


def _is_junction(path: str) -> bool:
    is_junction = getattr(os.path, 'isjunction', None)
    return bool(is_junction and is_junction(path))


def skill_of(rel: str, root: str, skill_dirs: set) -> str:
    """The deepest folder holding SKILL.md that contains REL (relative to the skills root), or OTHER."""
    inner = PurePosixPath(rel).relative_to(root)
    for parent in [*inner.parents][:-1]:
        if parent.as_posix() in skill_dirs:
            return parent.as_posix()
    return OTHER


def skill_dirs(profile: dict) -> set:
    root = profile['skills_root']
    return {PurePosixPath(rel).relative_to(root).parent.as_posix()
            for rel in profile['files'] if PurePosixPath(rel).name == 'SKILL.md'}


def group(profile: dict, dirs: set) -> dict:
    out = {}
    for rel, meta in profile['files'].items():
        out.setdefault(skill_of(rel, profile['skills_root'], dirs), {})[rel] = meta
    return out


def diff(before: dict, after: dict) -> str:
    lines = [f'# Skills diff', '', f'- before: {before.get("taken_utc")}', f'- after: {after.get("taken_utc")}']
    names = sorted(set(before['profiles']) | set(after['profiles']))
    changed_any = reuse_seen = False
    for name in names:
        empty = {'skills_root': '', 'files': {}, 'usage': {}}
        b, a = before['profiles'].get(name, empty), after['profiles'].get(name, empty)
        dirs = skill_dirs(b) | skill_dirs(a)
        gb, ga = group(b, dirs) if b['files'] else {}, group(a, dirs) if a['files'] else {}
        added = sorted(set(ga) - set(gb))
        removed = sorted(set(gb) - set(ga))
        changed = sorted(s for s in set(ga) & set(gb) if ga[s] != gb[s])
        usage = usage_deltas(b['usage'], a['usage'])
        section = [f'', f'## Profile `{name}`' + ('' if name in before['profiles'] else ' (new)')
                   + ('' if name in after['profiles'] else ' (gone)')]
        for title, skills, source in (('Added', added, ga), ('Removed', removed, gb)):
            if skills:
                section += ['', f'### {title}']
                for skill in skills:
                    section.append(f'- `{skill}` ({len(source[skill])} files)')
        if changed:
            section += ['', '### Changed']
            for skill in changed:
                section.append(f'- `{skill}`')
                fb, fa = gb[skill], ga[skill]
                for rel in sorted(set(fa) | set(fb)):
                    if rel not in fb:
                        section.append(f'  - added `{rel}` ({fa[rel]["size"]} B, {fa[rel]["sha256"][:12]})')
                    elif rel not in fa:
                        section.append(f'  - removed `{rel}`')
                    elif fa[rel] != fb[rel]:
                        section.append(f'  - changed `{rel}` ({fb[rel]["size"]} B {fb[rel]["sha256"][:12]} -> '
                                       f'{fa[rel]["size"]} B {fa[rel]["sha256"][:12]})')
        for key, title in (('created', 'Created (usage record)'), ('patched', 'Patched (usage record)'),
                           ('removed', 'Removed (usage record)'), ('reuse', 'Reuse evidence (usage record)')):
            if usage[key]:
                section += ['', f'### {title}'] + [f'- {row}' for row in usage[key]]
        if len(section) > 2:
            lines += section
            changed_any = True
            reuse_seen = reuse_seen or bool(usage['reuse'])
    if not changed_any:
        lines += ['', 'No skill files or usage records changed.']
    lines += ['', '## Reuse or demonstration', '',
              'Shown above per profile, from usage-record fields only.' if reuse_seen else
              'UNKNOWN: no usage record shows a skill being reused. Creation and patching are not use; '
              'whether a skill was loaded and applied needs the run evidence.']
    return '\n'.join(lines) + '\n'


def usage_deltas(before: dict, after: dict) -> dict:
    """{'created': [...], 'patched': [...], 'removed': [...], 'reuse': [...]} from the .usage.json records.
    Creation and patching are what a usage record states; reuse only when a usage-type field changed."""
    out = {'created': [], 'patched': [], 'removed': [], 'reuse': []}
    for path in sorted(set(before) | set(after)):
        b, a = before.get(path, {}), after.get(path, {})
        if path not in before:
            out['created'].append(f'`{path}` appeared')
        elif path not in after:
            out['removed'].append(f'`{path}` disappeared')
        for skill in sorted(set(b) | set(a)):
            rb, ra = b.get(skill), a.get(skill)
            if rb == ra:
                continue
            if not isinstance(ra, dict) or not isinstance(rb, (dict, type(None))):
                out['removed' if ra is None else 'patched'].append(f'`{skill}`: {rb!r} -> {ra!r}')
                continue
            if rb is None:
                out['created'].append(f'`{skill}`: ' + _fields(ra))
                rb = {}
            fields = sorted(set(rb) | set(ra))
            patch = [f'{f} {rb.get(f)!r} -> {ra.get(f)!r}' for f in fields
                     if f in USAGE_FIELDS and f not in ('created_at', 'created_by') and rb.get(f) != ra.get(f) and rb]
            reuse = [f'{f} {rb.get(f)!r} -> {ra.get(f)!r}' for f in fields
                     if f not in USAGE_FIELDS and rb.get(f) != ra.get(f)]
            if patch:
                out['patched'].append(f'`{skill}`: ' + '; '.join(patch))
            if reuse:
                out['reuse'].append(f'`{skill}`: ' + '; '.join(reuse))
    return out


def _fields(row) -> str:
    if not isinstance(row, dict):
        return repr(row)
    return ', '.join(f'{f}={row[f]!r}' for f in sorted(row)) or 'no tracked fields'


def read_snapshot(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise DiffError(f'{path} cannot be read: {exc}') from None
    if not isinstance(data, dict) or data.get('schema') != 'agentware.skills-snapshot.v1':
        raise DiffError(f'{path} is not a skills snapshot')
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    snap = sub.add_parser('snapshot')
    snap.add_argument('--hermes-home', required=True, type=Path)
    snap.add_argument('--out', required=True, type=Path)
    snap.add_argument('--allow-live-read', action='store_true')
    d = sub.add_parser('diff')
    d.add_argument('before', type=Path)
    d.add_argument('after', type=Path)
    args = ap.parse_args(argv)
    try:
        if args.command == 'snapshot':
            if same_place(args.out, args.hermes_home):
                raise DiffError('refused: --out must be outside the Hermes home (this tool never writes there)')
            data = snapshot(args.hermes_home, args.allow_live_read)
            args.out.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
            count = sum(len(p['files']) for p in data['profiles'].values())
            print(f'snapshot: {len(data["profiles"])} profile(s), {count} file(s) -> {args.out}')
        else:
            sys.stdout.write(diff(read_snapshot(args.before), read_snapshot(args.after)))
        return 0
    except DiffError as exc:
        print(f'SKILLS DIFF FAILED: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
