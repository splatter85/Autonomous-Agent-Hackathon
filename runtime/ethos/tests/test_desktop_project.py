import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "setup"))
import desktop_project as project


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.desk = Path(temporary.name).resolve()
        self.roles = {role: dict(session_id="local-" + str(i) * 64, cwd=str(self.desk), profile="default")
                      for i, role in enumerate(sorted(project.ROLES), 1)}
        self.bind()

    def bind(self):
        (self.desk / project.BINDINGS).write_text(
            json.dumps(dict(schema="ethos.role-bindings.v1", roles=self.roles)), encoding="utf-8")

    def native(self, behavior="ok"):
        state = {}
        def cli(argv, **_):
            if argv[2] == "show":
                if state:
                    primary = self.desk if behavior != "wrong" else self.desk.parent
                    return subprocess.CompletedProcess(argv, 0,
                        f"{argv[3]}  [project-id]\n  primary: {primary}\n", "")
                return subprocess.CompletedProcess(argv, 1, "", "project: no such project: absent")
            self.assertEqual(argv[2:5], ["create", "Agent Desk", str(self.desk)])
            self.assertNotIn("--use", argv)
            state["created"] = True
            if behavior == "ack":
                raise subprocess.TimeoutExpired(argv, 1)
            return subprocess.CompletedProcess(argv, 0, "", "")
        return Mock(side_effect=cli)

    def test_first_run_and_rerun_reuse_id(self):
        native = self.native()
        self.assertEqual(project.register(self.desk, "hermes", native), "project-id")
        self.assertEqual(project.register(self.desk, "hermes", native), "project-id")
        self.assertEqual([call.args[0][2] for call in native.call_args_list], ["show","create","show","show"])

    def test_failure_to_confirm_create_never_retries_creation(self):
        native = self.native("wrong")
        with self.assertRaisesRegex(ValueError, "different folder"):
            project.register(self.desk, "hermes", native)
        self.assertEqual([call.args[0][2] for call in native.call_args_list], ["show","create","show"])

    def test_timed_out_create_recovers_only_from_readback(self):
        native = self.native("ack")
        self.assertEqual(project.register(self.desk, "hermes", native), "project-id")
        self.assertEqual([call.args[0][2] for call in native.call_args_list], ["show","create","show"])

    def test_split_profile_does_not_touch_native_cli(self):
        self.roles["intake"]["profile"] = "separate-intake"
        self.bind()
        native = Mock()
        with self.assertRaisesRegex(ValueError, "separate Hermes profiles"):
            project.register(self.desk, "hermes", native)
        native.assert_not_called()
