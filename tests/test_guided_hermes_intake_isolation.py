"""Identity fixtures only: no Hermes process, account, config or provider."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime" / "ethos"))
import intake_identity as identity


class LocalHermesIntakeIdentity(unittest.TestCase):
    def test_fresh_desk_uses_separate_local_profile_and_resumes_its_receipt(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            a, b = root / "desk-a", root / "desk-b"
            one, two = identity.intake_profile(a), identity.intake_profile(b)
            self.assertNotIn(one, {two, identity.LEGACY, "default"})
            self.assertEqual(one, identity.intake_profile(a / "."))
            path = a / identity.RECEIPT
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(identity.receipt_body(a)))
            self.assertEqual(identity.intake_profile(a), one)
            other = b / identity.RECEIPT
            other.parent.mkdir(parents=True)
            other.write_bytes(path.read_bytes())
            with self.assertRaisesRegex(ValueError, "another desk"):
                identity.intake_profile(b)

    def test_legacy_exact_binding_is_preserved_and_wrong_cwd_refused(self):
        with tempfile.TemporaryDirectory() as scratch:
            desk = Path(scratch)
            sid = "local-" + "7" * 64
            row = {"profile": identity.LEGACY, "session_id": sid, "cwd": str(desk / "roles" / "intake"),
                   "route": f"agent:{identity.LEGACY}:local:dm:{sid}"}
            binding = desk / "role-bindings.json"
            binding.write_text(json.dumps({"roles": {"intake": row}}))
            self.assertEqual(identity.intake_profile(desk), identity.LEGACY)
            row["cwd"] = str(desk / "unrelated-role")
            binding.write_text(json.dumps({"roles": {"intake": row}}))
            with self.assertRaisesRegex(ValueError, "working directory"):
                identity.intake_profile(desk)
