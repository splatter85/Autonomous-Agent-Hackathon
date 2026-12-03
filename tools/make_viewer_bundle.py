"""Build a slim, pinned copy of the Operator's Workshop viewer for release.

  python -B tools/make_viewer_bundle.py [--source visualizer] [--out viewer]

Copies the prototype code reachable from prototype/index.html and prototype/music-setup.html (static
and dynamic imports, JSON imports, stylesheets, scripts, fetch and new URL references) plus only the
asset files that code and its data actually reference. Asset references are found by scanning the
reachable files' string literals: whole paths, bare file names and template or concatenated names
(`pixel-arm-viewer-${side}.png`, `'-parts.png'`). A reference that matches no file fails the build.
Record-keeping fields in JSON data (source, reference, generated, registered, prompt, notes,
provenance) are not references. Tests (*.test.mjs), prototype/evidence, qa, work-notes, fixtures other than the referenced example,
logs, concepts and references are left out unless the reachable code names them.

The copy keeps the folder layout (OUT/prototype, OUT/assets) so the code's '../assets/' paths hold,
sets prototype/observation-source.json enabled for tools/desk_view.py (endpoint /observations.json),
copies the asset provenance files into OUT/provenance, writes OUT/CREDITS.md (rights: TODO-RICK) and
OUT/BUNDLE_MANIFEST.json (source commit and a SHA-256 per file). OUT must not exist or be empty.
Serve it with: python -B tools/desk_view.py --root DESK --serve --viewer OUT
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desk_view  # noqa: E402

ENTRIES = ('index.html', 'music-setup.html')
CODE_EXT = ('.html', '.js', '.mjs', '.css', '.json')
ASSET_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.svg', '.gif', '.wav', '.mp3', '.ogg', '.m4a', '.woff',
             '.woff2', '.ico')
EXCLUDED_PARTS = {'evidence', 'qa', 'work-notes', 'logs', 'node_modules', 'concepts', 'references', 'provenance'}
CODE_REF = re.compile(r'(\.{1,2}/)?[A-Za-z0-9_][A-Za-z0-9_./-]*\.(html|js|mjs|css|json)')
# Repository identity in copied provenance is generalised: the bundle does not name the source account.
SCRUB = [(re.compile(r'("repository"\s*:\s*)"[^"]*"'), r'\1"withheld"'),
         (re.compile(r'https?://(www\.)?github\.com/[^\s"\')<>\]]*', re.I), 'withheld-source-url')]
STRING = re.compile(r"""'([^'\n]{1,400})'|"([^"\n]{1,400})"|`([^`]{1,400})`|url\(\s*([^)'"\s]{1,400})\s*\)""")
# Record-keeping fields in JSON data (where an atlas was cut from, a study it was registered against).
# The code never loads them, so they do not pull images into the bundle.
JSON_METADATA_KEYS = {'source', 'reference', 'generated', 'registered', 'prompt', 'notes', 'provenance'}
PROVENANCE = re.compile(r'(provenance|manifest|generation_records|record|readme)[^/]*\.(json|md|csv)$', re.I)


class BundleError(Exception):
    pass


def strings(text: str):
    for match in STRING.finditer(text):
        yield next(g for g in match.groups() if g is not None)


def json_strings(value, key=None):
    if isinstance(value, dict):
        for inner_key, inner in value.items():
            if inner_key not in JSON_METADATA_KEYS:
                yield from json_strings(inner, inner_key)
    elif isinstance(value, list):
        for inner in value:
            yield from json_strings(inner, key)
    elif isinstance(value, str):
        yield value


def excluded(relative: Path) -> bool:
    return bool(EXCLUDED_PARTS & set(relative.parts)) or relative.name.endswith('.test.mjs')


def _within(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def resolve_code(source: Path, base: Path, value: str) -> Path | None:
    """The code or data file a relative reference names, None for a non-reference string.
    A reference to a missing, excluded or out-of-tree file is a BundleError, never a silent drop."""
    value = value.split('?')[0].split('#')[0]
    if not CODE_REF.fullmatch(value):
        return None
    target = (base / value).resolve()
    if not _within(target, source) or not target.is_file() or excluded(target.relative_to(source)):
        raise BundleError(f'code reference {value!r} names a missing or excluded file')
    return target


def asset_matches(source: Path, base: Path, value: str, files: list[Path]) -> list[Path]:
    """Files under the visualizer that this string can name, or [] when it names an asset that is missing."""
    value = value.split('?')[0].split('#')[0]
    if '${' in value:
        pattern = '[^/]*'.join(re.escape(part) for part in re.split(r'\$\{[^}]*\}', value.lstrip('./')))
        regex = re.compile(r'(^|/)' + pattern + '$')
        return [f for f in files if regex.search(f.relative_to(source).as_posix())]
    if value.startswith(('-', '_')):  # the tail of a concatenated name, e.g. character + '-parts.png'
        return [f for f in files if f.name.endswith(value)]
    if '/' not in value:
        return [f for f in files if f.name == value]
    candidates = [(base / value), source / 'prototype' / value, source / 'assets' / value, source / value]
    for candidate in candidates:
        candidate = candidate.resolve()
        if _within(candidate, source) and candidate.is_file():
            return [candidate]
    return []


def scan(source: Path) -> tuple[list[Path], list[Path]]:
    proto = source / 'prototype'
    queue = [proto / name for name in ENTRIES if (proto / name).is_file()]
    if not queue:
        raise BundleError(f'no prototype/index.html under {source}')
    code, assets, missing = set(), set(), []
    pool = [f for f in source.rglob('*') if f.is_file() and f.suffix.lower() in ASSET_EXT
            and not excluded(f.relative_to(source))]
    # A bare extension is not an asset reference. Where the runtime builds URLs
    # from enum names, use the same reviewed asset list as the shipped Viewer;
    # never copy every file of that extension from the checkout.
    declared = source / 'release-files.txt'
    suffixes = set()
    if declared.is_file():
        pool_by_name = {f.relative_to(source).as_posix(): f for f in pool}
        for line in declared.read_text(encoding='utf-8').splitlines():
            if not line.startswith('assets/'):
                continue
            rel = PurePosixPath(line)
            candidate = pool_by_name.get(line)
            if (rel.as_posix() != line or '..' in rel.parts or candidate is None
                    or not _within(candidate.resolve(), source)):
                raise BundleError(f'missing or excluded release asset: {line}')
            suffixes.add(candidate.suffix.lower())
            assets.add(candidate.resolve())
    while queue:
        path = queue.pop().resolve()
        if path in code:
            continue
        code.add(path)
        text = path.read_text(encoding='utf-8')
        values = json_strings(json.loads(text)) if path.suffix == '.json' else strings(text)
        for value in values:
            value = value.strip()
            try:
                target = resolve_code(source, path.parent, value)
            except BundleError as error:
                missing.append(f'{path.relative_to(source).as_posix()}: {error}')
                continue
            if target:
                if target not in code:
                    queue.append(target)
                continue
            if not value.split('?')[0].lower().endswith(ASSET_EXT) or '://' in value or value.startswith('data:'):
                continue
            if value == '/favicon.ico':  # served by desk_view.py, not copied from source
                continue
            if value.lower() in ASSET_EXT and value.lower() in suffixes:
                continue
            found = asset_matches(source, path.parent, value, pool)
            if not found:
                missing.append(f'{path.relative_to(source).as_posix()}: {value}')
            assets.update(f.resolve() for f in found)
    if missing:
        raise BundleError('referenced file(s) missing or excluded:\n  ' + '\n  '.join(sorted(set(missing))))
    return sorted(code), sorted(assets)


def provenance_files(source: Path, assets: list[Path]) -> list[Path]:
    folders = {a.parent for a in assets}
    picked = {f for folder in folders for f in folder.iterdir() if f.is_file() and PROVENANCE.search(f.name)}
    for extra in (source / 'assets' / 'ASSET_MANIFEST_20261127.json', source / 'assets' / 'README.md',
                  source / 'ASSET_REGISTER.md'):
        if extra.is_file():
            picked.add(extra.resolve())
    return sorted(picked)


def source_commit(source: Path) -> dict:
    def git(*args):
        try:
            return subprocess.run(['git', '-C', str(source), *args], capture_output=True, text=True,
                                  timeout=20, check=True).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return None
    return {'commit': git('rev-parse', 'HEAD'),
            'dirty_viewer_paths': bool(git('status', '--porcelain', '--', '.'))}


CREDITS = """# Credits and image provenance

The images in `assets/` are AI-generated. Their generation and recovery records are copied into
`provenance/` (the asset manifest, per-folder records and the asset register). The source repository's
name and URLs are replaced with "withheld"; nothing else is changed.

Rights statement: TODO-RICK. The owner has not yet stated the licence or terms for these images.
Do not publish this folder until that statement replaces this line.

The visualizer team recorded an open question about the character names and likenesses of two robots
(shown as C-3PO and Sonny); neither permission nor organizer clearance is asserted here. TODO-RICK.

The code in `prototype/` is the project's own source at the commit recorded in `BUNDLE_MANIFEST.json`.
The page uses no network assets and no sampled recordings; music, if any, is chosen by the viewer
from local files and stays in the browser.

Images included ({count}):

{listing}
"""


def build(source: Path, out: Path) -> dict:
    source, out = source.resolve(), out.resolve()
    if _within(out, source) or _within(source, out):
        raise BundleError('--out must be outside the source visualizer folder')
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise BundleError(f'--out exists and is not empty: {out}')
    code, assets = scan(source)
    provenance = provenance_files(source, assets)
    copies = [(f, out / f.relative_to(source)) for f in code + assets]
    copies += [(f, out / 'provenance' / f.relative_to(source)) for f in provenance]
    for src, dst in copies:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    for src in provenance:
        dst = out / 'provenance' / src.relative_to(source)
        text = dst.read_text(encoding='utf-8')
        for pattern, replacement in SCRUB:
            text = pattern.sub(replacement, text)
        dst.write_text(text, encoding='utf-8', newline='')
    setup = out / 'prototype' / 'observation-source.json'
    setup.write_text(json.dumps(desk_view.source_settings(desk_view.DEFAULT_RUN)) + '\n', encoding='utf-8')
    images = [a for a in assets if a.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg')]
    listing = '\n'.join(f'- `{a.relative_to(source).as_posix()}`' for a in images)
    (out / 'CREDITS.md').write_text(CREDITS.format(count=len(images), listing=listing), encoding='utf-8')
    files = sorted(p for p in out.rglob('*') if p.is_file())
    manifest = {'bundle': 'operators-workshop-viewer', 'source': source_commit(source),
                'observation_source': desk_view.source_settings(desk_view.DEFAULT_RUN),
                'serve': 'python -B tools/desk_view.py --root DESK --serve --viewer <this folder>',
                'files': {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    (out / 'BUNDLE_MANIFEST.json').write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf-8')
    files = sorted(p for p in out.rglob('*') if p.is_file())
    return {'out': str(out), 'files': len(files), 'bytes': sum(p.stat().st_size for p in files),
            'code': len(code), 'assets': len(assets), 'provenance': len(provenance)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', default=str(Path(__file__).resolve().parents[1] / 'visualizer'))
    parser.add_argument('--out', default='viewer')
    args = parser.parse_args(argv)
    try:
        result = build(Path(args.source), Path(args.out))
    except BundleError as error:
        print(f'bundle failed: {error}', file=sys.stderr)
        return 1
    print(f'bundle {result["out"]}: {result["files"]} files, {result["bytes"]} bytes '
          f'({result["bytes"] / 1_048_576:.1f} MiB); {result["code"]} code, {result["assets"]} assets, '
          f'{result["provenance"]} provenance')
    return 0


if __name__ == '__main__':
    sys.exit(main())
