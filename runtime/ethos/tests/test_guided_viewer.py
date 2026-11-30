"""Only disposable local folders and a read-only loopback server. No real launch, gateway, or browser."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'setup'))
import launch
import desk_view


class GuidedViewerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.desk = self.root / 'desk'
        self.desk.mkdir()
        self.fixed = self.root / 'old' / 'visualizer'
        (self.fixed / 'prototype').mkdir(parents=True)
        files = {}
        for name, data in (('prototype/index.html', b'<head></head>'), ('prototype/observation-source.json', b'{"enabled":false}')):
            (self.fixed / name).write_bytes(data)
            files[name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        (self.fixed / 'viewer-release.json').write_text(json.dumps({'profile':'agent-visualizer.static-release.v1',
            'sourceCommit':'a'*40,'files':files}), encoding='utf-8')
        self.next = self.root / 'new' / 'visualizer'
        shutil.copytree(self.fixed, self.next)
        self.pin = launch.fixed_viewer_manifest(str(self.fixed))
        self.server, _ = desk_view.make_server(self.desk, self.fixed, '127.0.0.1', 0, None)
        self.port = self.server.server_address[1]
        thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval':.01}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        record = launch.record_path(self.desk)
        record.parent.mkdir()
        record.write_text(json.dumps({'pid':os.getpid(),'port':self.port,'started':333,'viewer_current':None,
            'viewer':str(self.fixed),'viewer_manifest':self.pin}), encoding='utf-8')

    def try_reuse(self, **opts):
        if os.name != 'nt': opts.setdefault('owns_listener',lambda *_:True)  # Windows-only launcher
        return launch.ensure_viewer(self.desk, self.port, None, lambda *_:None,
               spawn=lambda *_:self.fail('must not start another server'), started=lambda pid:333, viewer=str(self.next), **opts)

    def test_identical_sealed_paths_need_serving_proof_not_just_the_receipt(self):
        self.assertTrue(launch.serving_fixed_pin(self.port,self.pin))
        self.assertFalse(launch.serving_fixed_pin(self.port,{**self.pin, 'sha256':'0'*64}))
        record = launch.record_path(self.desk).read_bytes()
        self.assertEqual(self.try_reuse(), 'reused')
        with self.assertRaisesRegex(launch.LaunchError, 'release selection'):
            self.try_reuse(served_pin=lambda *_:False)
        with self.assertRaisesRegex(launch.LaunchError, 'listener does not belong'):
            self.try_reuse(owns_listener=lambda *_:False)
        self.assertEqual(record,launch.record_path(self.desk).read_bytes())

    def test_unsealed_checkout_requires_exact_file_list_and_actual_asset_bytes(self):
        (self.next / 'viewer-release.json').unlink()
        names = ['prototype/index.html','prototype/observation-source.json']
        listing = self.next / 'release-files.txt'
        listing.write_text('\n'.join(names))
        with mock.patch.object(launch,'REPO',self.next.parent):
            self.assertEqual(self.try_reuse(),'reused')
            listing.write_text('\n'.join(names+['prototype/extra.js']))
            with self.assertRaises(launch.LaunchError): self.try_reuse()
            listing.write_text('\n'.join(names))
            (self.next / names[0]).write_bytes(b'<head>new</head>')
            with self.assertRaises(launch.LaunchError) as changed: self.try_reuse()
            self.assertIn('--open-preview --port 0',changed.exception.action)

    def test_same_sealed_root_requires_actual_listener_owner_and_release(self):
        for overrides, message in [
            ({'owns_listener': lambda *_:False}, 'listener does not belong'),
            ({'served_pin': lambda *_:False}, 'release selection'),
        ]:
            proof = {'owns_listener':lambda *_:True} | overrides
            with self.assertRaisesRegex(launch.LaunchError, message):
                launch.ensure_viewer(self.desk, self.port, None, lambda *_:None,
                                     viewer=str(self.fixed), started=lambda _:333, **proof)

    def test_copied_receipt_and_same_release_cannot_cross_designated_desk(self):
        other = self.root/'other-desk'
        copied = launch.record_path(other)
        copied.parent.mkdir(parents=True)
        copied.write_bytes(launch.record_path(self.desk).read_bytes())
        self.assertTrue(launch.serving_desk_identity(self.port,self.desk))
        self.assertFalse(launch.serving_desk_identity(self.port,other))
        with self.assertRaisesRegex(launch.LaunchError,'exact desk'):
            launch.ensure_viewer(other,self.port,None,lambda *_:None,viewer=str(self.fixed),
                started=lambda _:333,owns_listener=lambda *_:True)

    def test_new_port_cannot_duplicate_another_recorded_live_viewer(self):
        with self.assertRaisesRegex(launch.LaunchError,'recorded port'):
            launch.ensure_viewer(self.desk,self.port+1,None,lambda *_:None,viewer=str(self.fixed),
                started=lambda _:333,spawn=lambda *_:self.fail('must not create another'))

    def test_fresh_launch_cannot_open_a_port_race_winner(self):
        answers = iter([False, True])
        former = launch.record_path(self.desk)
        former.unlink()
        with self.assertRaisesRegex(launch.LaunchError,'listener does not belong'):
            launch.ensure_viewer(self.desk,self.port,None,lambda *_:None,viewer=str(self.fixed),
                spawn=lambda *_:123,answers=lambda _:next(answers),free=lambda _:True,
                started=lambda _:333,owns_listener=lambda *_:False)
        self.assertEqual(launch.read_record(self.desk)['pid'],123)

    def test_shared_pointer_validates_current_actual_manifest_not_old_record(self):
        current = self.fixed.parent
        pointer = {'release': self.fixed.name, 'commit': self.pin['commit'], 'manifestSha256': self.pin['sha256']}
        (current/'current.json').write_text(json.dumps(pointer), encoding='utf8')
        record = launch.record_path(self.desk)
        data = launch.read_record(self.desk)
        data.update(viewer_current=str(current), viewer=None, viewer_manifest=None)
        record.write_text(json.dumps(data), encoding='utf8')
        opts = dict(viewer_current=str(current), started=lambda _:333, owns_listener=lambda *_:True)
        self.assertEqual(launch.ensure_viewer(self.desk,self.port,None,lambda *_:None, **opts), 'reused')
        next_release = current/'next'
        shutil.copytree(self.fixed, next_release)
        manifest = next_release/'viewer-release.json'
        candidate = json.loads(manifest.read_text(encoding='utf8'))
        candidate['sourceCommit'] = 'b'*40
        manifest.write_text(json.dumps(candidate), encoding='utf8')
        pointer.update(release='next', commit='b'*40, manifestSha256=hashlib.sha256(manifest.read_bytes()).hexdigest())
        (current/'current.json').write_text(json.dumps(pointer), encoding='utf8')
        with self.assertRaisesRegex(launch.LaunchError,'release selection'):
            launch.ensure_viewer(self.desk,self.port,None,lambda *_:None, **opts)

    def test_preview_switch_refuses_control_and_fixed_port(self):
        with self.assertRaises(SystemExit): desk_view.main(['--root',str(self.desk),'--serve','--open-preview','--control','--port','0'])
        with self.assertRaises(SystemExit): desk_view.main(['--root',str(self.desk),'--serve','--open-preview','--port','9876'])

    def test_preview_idle_exit_is_reset_by_a_real_request(self):
        clock=[0]; requests=[]
        class Server:
            def get_request(self): requests.append(clock[0]);return object()
            def handle_request(self):
                clock[0]+=1
                if clock[0]==2: self.get_request()
        opened=[]
        desk_view.serve_open_preview(Server(),'http://127.0.0.1:9999/prototype/',idle_seconds=3,
                                    clock=lambda:clock[0],opener=opened.append)
        self.assertEqual((clock[0],requests,len(opened)),(5,[2],1))

if __name__ == '__main__':
    unittest.main()
