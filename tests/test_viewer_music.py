import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import viewer_music


class ViewerMusicTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.source = Path(self.temporary.name) / 'source'
        self.library = Path(self.temporary.name) / 'private'
        self.source.mkdir()

    def add_track(self, folder, name, data):
        destination = self.source / folder / name
        destination.parent.mkdir(exist_ok=True)
        destination.write_bytes(data)
        return destination

    def test_one_copy_preserves_workload_and_genre_membership(self):
        self.add_track('Idle', 'first.mp3', b'mono mp3')
        self.add_track('Boy Band', 'same byte contents.mp3', b'mono mp3')
        self.add_track('Country', 'different track.mp3', b'stereo mp3')
        with patch.object(viewer_music, '_validate_mp3') as probe:
            manifest = viewer_music.provision(self.source, self.library)
        first, second = manifest['tracks']
        self.assertEqual(probe.call_count, 2)
        self.assertEqual(manifest['groups']['calm'], [first['id']])
        self.assertEqual(manifest['boy-band']['tracks'], [first['id']])
        self.assertEqual(manifest['country']['tracks'], [second['id']])
        self.assertEqual(manifest['country']['during'], ['calm', 'ramp', 'high'])
        self.assertEqual(len(list((self.library / 'music').iterdir())), 2)

    def test_routes_allow_only_catalogued_files_and_resolve_the_private_override(self):
        self.add_track('Working hard', 'input.mp3', b'available mp3')
        with patch.object(viewer_music, '_validate_mp3'):
            manifest = viewer_music.provision(self.source, self.library)
        track = manifest['tracks'][0]['src']
        private = 'music/local-' + 'A' * 43 + '.mp3'
        (self.library / private).write_bytes(b'unselected file')
        (self.library / 'secret.json').write_text('private', encoding='utf-8')
        with patch.dict('os.environ', {'AGENTWARE_VIEWER_MUSIC_LIBRARY': str(self.library)}):
            self.assertEqual(viewer_music.find_shared_music('/prototype/automatic-dj.config.json'),
                             self.library / 'automatic-dj.config.json')
            self.assertEqual(viewer_music.find_shared_music('/prototype/' + track).read_bytes(), b'available mp3')
            for refused in ('/prototype/' + private, '/prototype/music/', '/prototype/secret.json',
                            '/prototype/music/../' + track, '/prototype/music/%2e%2e/' + track):
                self.assertIsNone(viewer_music.find_shared_music(refused), refused)

    def test_failed_update_preserves_the_previous_manifest(self):
        self.add_track('Idle', 'accepted.mp3', b'accepted track')
        with patch.object(viewer_music, '_validate_mp3'):
            viewer_music.provision(self.source, self.library)
        manifest = self.library / viewer_music.MANIFEST_NAME
        previous = manifest.read_bytes()
        self.add_track('Country', 'empty.mp3', b'')
        with patch.object(viewer_music, '_validate_mp3'), self.assertRaises(ValueError):
            viewer_music.provision(self.source, self.library)
        self.assertEqual(manifest.read_bytes(), previous)


if __name__ == '__main__':
    unittest.main()
