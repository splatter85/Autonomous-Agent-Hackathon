"""Check the shared normal entry without opening any desk or HTTP listener."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from viewer_current import CONFIG, ENTRY, MANIFEST, POINTER, PROFILE, CurrentViewer


class CurrentViewerTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.viewer = CurrentViewer(self.root)
        self.first = self.release('first', 'a')
        self.second = self.release('second', 'b')
        self.select(self.first)

    def release(self, name, pin):
        repo = self.root / name
        (repo / 'prototype').mkdir(parents=True)
        records = {}
        for relative, body in {
            ENTRY: b'<head><script src="shared.mjs"></script></head><a href="./music-setup.html">Music</a>',
            CONFIG: b'{"enabled":false}',
            'prototype/shared.mjs': f'export default "{name}";'.encode(),
            'prototype/music-setup.html': b'<head></head><a href="./index.html">Back</a>',
            'prototype/test-studio.html': b'<head></head><a href="#catalog-heading">Browse</a>',
        }.items():
            (repo / relative).write_bytes(body)
            records[relative] = {'bytes': len(body), 'sha256': sha256(body).hexdigest()}
        manifest = json.dumps({'profile': PROFILE, 'sourceCommit': pin * 40, 'files': records}).encode()
        (repo / MANIFEST).write_bytes(manifest)
        return {'release': name, 'commit': pin * 40, 'manifestSha256': sha256(manifest).hexdigest()}

    def select(self, pin):
        change = self.root / 'next.json'
        change.write_text(json.dumps(pin), encoding='utf-8')
        change.replace(self.root / POINTER)

    def versioned(self, pin, asset):
        return f'/viewer-runtime/{pin["release"]}/{pin["manifestSha256"]}/prototype/{asset}'

    def test_an_open_page_keeps_its_module_graph_when_the_current_release_changes(self):
        entry, _, headers = self.viewer.response('/prototype/')
        self.assertIn(self.versioned(self.first, '').encode(), entry)
        self.assertEqual(dict(headers)['X-Workshop-Viewer-Commit'], 'a' * 40)
        self.select(self.second)
        current = CurrentViewer(self.root)
        entry, _, headers = current.response('/prototype/')
        self.assertIn(self.versioned(self.second, '').encode(), entry)
        self.assertEqual(dict(headers)['X-Workshop-Viewer-Commit'], 'b' * 40)
        self.assertIn(b'"first"', current.response(self.versioned(self.first, 'shared.mjs'))[0])
        self.assertIn(b'"second"', current.response(self.versioned(self.second, 'shared.mjs'))[0])

    def test_source_settings_are_owned_by_each_caller(self):
        path = self.versioned(self.first, 'observation-source.json')
        self.assertEqual(json.loads(self.viewer.response(path)[0]), {'enabled': False})
        self.assertEqual(self.viewer.response(path, source_config=lambda: b'codex')[0], b'codex')
        self.assertEqual(self.viewer.response(path, source_config=lambda: b'hermes')[0], b'hermes')

    def test_normal_navigation_keeps_stable_workshop_setup_and_studio_addresses(self):
        self.assertIn(b'href="/prototype/music-setup.html"', self.viewer.response('/prototype/')[0])
        self.assertIn(b'href="/prototype/"', self.viewer.response('/prototype/music-setup.html')[0])
        self.assertIn(b'href="/prototype/test-studio.html#catalog-heading"',
                      self.viewer.response('/prototype/test-studio.html')[0])
        self.assertIn(b'href="./music-setup.html"', self.viewer.response(self.versioned(self.first, ''))[0])

    def test_rejected_manifest_or_tampered_payload_is_never_served(self):
        self.select(dict(self.first, manifestSha256='f' * 64))
        with self.assertRaises(ValueError):
            self.viewer.response('/prototype/')
        self.select(self.first)
        (self.root / 'first/prototype/shared.mjs').write_bytes(b'not an allowed asset')
        with self.assertRaises(ValueError):
            self.viewer.response(self.versioned(self.first, 'shared.mjs'))

    def test_archived_paths_remain_allowlisted(self):
        for asset in ('../viewer-release.json', 'notes.txt', 'qa/check.py'):
            with self.subTest(asset=asset), self.assertRaises(FileNotFoundError):
                self.viewer.response(self.versioned(self.first, asset))

    def test_shared_overlay_gets_the_same_path_on_each_release(self):
        config = 'automatic-dj.config.json'
        for pin in (self.first, self.second):
            with self.subTest(pin=pin['commit']):
                def overlay(path):
                    self.assertEqual(path, '/prototype/' + config)
                    return b'[]', 'application/json', (('X-Workshop-Music-Library', 'shared-v1'),)
                body, mime, headers = self.viewer.response(self.versioned(pin, config), shared_music=overlay)
                self.assertEqual((body, mime), (b'[]', 'application/json'))
                self.assertEqual(dict(headers)['X-Workshop-Music-Library'], 'shared-v1')


if __name__ == '__main__':
    unittest.main()
