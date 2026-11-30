"""Provision the private shared Workshop soundtrack from selected MP3 folders."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path


GROUPS = {'calm': 'Idle', 'ramp': 'Work ramping up', 'high': 'Working hard'}
TAGS = {'country': 'Country', 'boy-band': 'Boy Band', 'k-pop': 'K-Pop'}
MANIFEST_NAME = 'automatic-dj.config.json'
MANIFEST_ROUTE = '/prototype/' + MANIFEST_NAME
MUSIC_ROUTE = re.compile(r'/prototype/(music/local-[A-Za-z0-9_-]{43}\.mp3)\Z')
SHARED_HEADER = ('X-Workshop-Music-Library', 'shared-v1')
MAX_MANIFEST_BYTES = 48 * 1024
MAX_TRACK_BYTES = 20 * 1024 * 1024
MAX_FOLDER_TRACKS = 20
MAX_LIBRARY_TRACKS = 50


def private_library_path() -> Path:
    override = os.environ.get('AGENTWARE_VIEWER_MUSIC_LIBRARY')
    if override:
        return Path(override).expanduser().resolve()
    state = os.environ.get('LOCALAPPDATA') or Path.home() / '.local' / 'share'
    return Path(state) / 'Agentware' / 'Viewer Music'


def _library_file(library: Path, relative: str, max_bytes: int) -> Path | None:
    candidate = library / relative
    try:
        if candidate.resolve() == candidate and candidate.is_file() and 0 < candidate.stat().st_size <= max_bytes:
            return candidate
    except (OSError, RuntimeError):
        pass
    return None


def find_shared_music(path: str, library: Path | None = None) -> Path | None:
    """Resolve only the exact manifest and selected content-addressed audio routes."""
    music = MUSIC_ROUTE.fullmatch(path)
    if path != MANIFEST_ROUTE and not music:
        return None
    try:
        root = (library if library is not None else private_library_path()).resolve()
        manifest = _library_file(root, MANIFEST_NAME, MAX_MANIFEST_BYTES)
        if manifest is None or not music:
            return manifest
        with manifest.open('rb') as stream:
            catalog = json.loads(stream.read(MAX_MANIFEST_BYTES + 1))
        relative = music.group(1)
        if any(track.get('src') == relative for track in catalog['tracks']):
            return _library_file(root, relative, MAX_TRACK_BYTES)
    except (OSError, RuntimeError, ValueError, AttributeError, KeyError, TypeError):
        pass
    return None


def _write_atomic(target: Path, data: bytes) -> None:
    handle, temporary = tempfile.mkstemp(prefix='.workshop-music-', dir=target.parent)
    try:
        with os.fdopen(handle, 'wb') as stream:
            stream.write(data)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _validate_mp3(path: Path, ffprobe: str) -> None:
    result = subprocess.run(
        [ffprobe, '-v', 'error', '-select_streams', 'a', '-show_entries',
         'format=duration,format_name:stream=codec_name,channels', '-of', 'json', str(path)],
        capture_output=True, check=False, timeout=20,
    )
    try:
        metadata = json.loads(result.stdout)
        stream, = metadata['streams']
        format_info = metadata['format']
        # Keep in sync with DJ_AUDIO and isSupportedTrackDuration in automatic-dj-core.mjs.
        if (result.returncode == 0 and format_info['format_name'] == 'mp3' and stream['codec_name'] == 'mp3'
                and stream['channels'] in (1, 2) and 4 <= float(format_info['duration']) <= 360.25):
            return
    except (ValueError, TypeError, KeyError):
        pass
    raise ValueError(f'Use mono or stereo MP3, 4 seconds to 6 minutes with encoder padding: {path.name}')


def _track_id(data: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=')
    return 'local-' + digest.decode('ascii')


def provision(source: Path, library: Path, ffprobe: str = 'ffprobe') -> dict:
    source, library = source.resolve(), library.resolve()
    if not source.is_dir() or source.is_relative_to(library) or library.is_relative_to(source):
        raise ValueError('Choose a source folder and a separate private library folder.')
    media = library / 'music'
    if media.resolve() != media:
        raise ValueError('Shared music storage must not redirect outside the library.')
    media.mkdir(parents=True, exist_ok=True)
    assignments = {}
    tracks = {}
    for group, folder in (GROUPS | TAGS).items():
        selected = assignments[group] = []
        for path in sorted((source / folder).glob('*.mp3'), key=lambda item: item.name.casefold()):
            if path.resolve().parent != source / folder or not path.is_file() or not 0 < path.stat().st_size <= MAX_TRACK_BYTES:
                raise ValueError(f'Use a regular MP3 of up to 20 MiB: {path.name}')
            data = path.read_bytes()
            if not 0 < len(data) <= MAX_TRACK_BYTES:
                raise ValueError(f'MP3 changed size while reading: {path.name}')
            track_id = _track_id(data)
            if track_id not in selected:
                selected.append(track_id)
                if len(selected) > MAX_FOLDER_TRACKS:
                    raise ValueError(f'{folder} contains more than {MAX_FOLDER_TRACKS} distinct tracks.')
            if track_id in tracks:
                continue
            if len(tracks) >= MAX_LIBRARY_TRACKS:
                raise ValueError(f'The library limit is {MAX_LIBRARY_TRACKS} distinct tracks.')
            _validate_mp3(path, ffprobe)
            relative = f'music/{track_id}.mp3'
            existing = _library_file(library, relative, MAX_TRACK_BYTES)
            if existing is None or _track_id(existing.read_bytes()) != track_id:
                _write_atomic(library / relative, data)
            title = ''.join(ch for ch in path.stem if unicodedata.category(ch) not in ('Cc', 'Cf') and ch not in '<>')
            tracks[track_id] = {'id': track_id, 'src': relative, 'label': title.strip()[:100] or 'Selected audio'}
    if not tracks:
        raise ValueError('No MP3s found in the selected workload or genre folders.')
    manifest = {'version': 1, 'groups': {group: assignments[group] for group in GROUPS},
                **{tag: {'tracks': assignments[tag], 'during': list(GROUPS)} for tag in TAGS},
                'tracks': list(tracks.values())}
    _write_atomic(library / MANIFEST_NAME, (json.dumps(manifest, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='parent folder of the workload and genre folders')
    parser.add_argument('--library', type=Path, default=private_library_path(), help='private shared library directory')
    args = parser.parse_args(argv)
    try:
        manifest = provision(args.source, args.library)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f'Could not provision Workshop music: {error}\n')
    counts = manifest['groups'] | {tag: manifest[tag]['tracks'] for tag in TAGS}
    print(f'Ready: {len(manifest["tracks"])} distinct tracks ({", ".join(f"{name}: {len(ids)}" for name, ids in counts.items())}).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
