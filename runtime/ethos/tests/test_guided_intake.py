"""Two independent desks, a retained legacy desk, and unauthorized/cross-desk state: no live processes."""
import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'runtime/ethos'), str(REPO / 'setup')]
import enroll
import intake_identity as identity
from peer_inspection import enrolled_peer
from test_judge_setup import FakeHermes, SIDS


class DeskProfiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a = Path(tmp.name) / 'one' / 'desk'
        self.b = Path(tmp.name) / 'two' / 'desk'
        self.a.mkdir(parents=True)
        self.b.mkdir(parents=True)

    def enrollment(self, desk, resume=False, reuse=False):
        args = argparse.Namespace(desk=desk, dry_run=False, resume=resume, reuse_existing=reuse, role_guard=False)
        return enroll.Enrollment(args)

    def bind(self, desk, profile):
        rows = {}
        for role in enroll.ROLES:
            p = profile if role == 'intake' else 'default'
            cwd = desk if role == 'worker' else desk / 'roles' / role
            rows[role] = dict(session_id=SIDS[role], profile=p, cwd=cwd.as_posix(),
                              title=enroll.TITLES[role], route=f'agent:{p}:local:dm:{SIDS[role]}')
        (desk / 'role-bindings.json').write_text(json.dumps({'schema':'ethos.role-bindings.v1','roles':rows}))

    def check(self, enrollment, fake):
        enrollment.hermes = 'hermes'
        with patch.object(enroll.subprocess, 'run', side_effect=fake), contextlib.redirect_stdout(io.StringIO()):
            enrollment.check_existing_hermes_state()

    def test_two_new_desks_do_not_share_profile_or_default_session_titles(self):
        first, second = self.enrollment(self.a), self.enrollment(self.b)
        self.assertNotEqual(first.intake, second.intake)
        self.assertEqual(first.intake, self.enrollment(self.a / '..' / 'desk').intake)
        for role in ('worker','director','continuity'):
            self.assertNotEqual(first.titles[role], second.titles[role])
        self.assertEqual(first.titles['intake'], identity.TITLE)
        fake = FakeHermes(profiles={identity.LEGACY, first.intake})
        self.check(second, fake)
        self.assertFalse(any(identity.LEGACY in c or first.intake in c for c in fake.calls))

    def test_existing_legacy_retains_original_four_titles_and_intake_peer(self):
        self.bind(self.a, identity.LEGACY)
        prior = self.enrollment(self.a, resume=True)
        self.assertEqual(prior.intake, identity.LEGACY)
        self.assertEqual(prior.titles, enroll.TITLES)
        self.assertEqual(enrolled_peer(self.a, 'intake'), (identity.LEGACY,SIDS['intake']))
        self.check(prior, FakeHermes(profiles={identity.LEGACY}, settings={
            (identity.LEGACY,'plugins.entries.ethos-intake-scope.settings'):{'desk_root':str(self.a),'session_id':SIDS['intake']}}))

    def test_scoped_peer_never_inspects_a_sibling_or_mismatched_routes(self):
        name = identity.new_profile(self.a)
        self.bind(self.a,name)
        self.assertEqual(enrolled_peer(self.a,'intake'),(name,SIDS['intake']))
        (self.b/'role-bindings.json').write_bytes((self.a/'role-bindings.json').read_bytes())
        with self.assertRaises(ValueError):
            identity.intake_profile(self.b)
        (self.a/'role-routes.json').write_text(json.dumps({'roles':{'intake':{'profile':'default'}}}))
        with self.assertRaises(ValueError):
            enrolled_peer(self.a,'intake')

    def test_missing_legacy_profile_is_not_recreated(self):
        self.bind(self.a,identity.LEGACY)
        with self.assertRaisesRegex(enroll.EnrollError,'was not found'):
            self.check(self.enrollment(self.a,resume=True),FakeHermes())

    def test_foreign_owner_beats_receipt_and_explicit_reuse(self):
        new = identity.new_profile(self.a)
        (self.a/identity.RECEIPT).parent.mkdir()
        (self.a/identity.RECEIPT).write_text(json.dumps(identity.receipt_body(self.a)))
        for opts in ((True,False),(False,True)):
            with self.assertRaisesRegex(enroll.EnrollError,'another desk'):
                self.check(self.enrollment(self.a,*opts),FakeHermes(profiles={new},settings={
                    (new,'plugins.entries.ethos-intake-scope.settings'):{'desk_root':str(self.b)}}))
        self.check(self.enrollment(self.a,resume=True),FakeHermes(profiles={new}))
