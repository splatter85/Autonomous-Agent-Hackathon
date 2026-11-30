"""Disposable Windows repair smoke tests; no real desk or harness is started."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "setup"))
import desk_shortcut as shortcut


class ShortcutRecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.checkout = self.home / "Agent Desk source"
        self.desk = self.home / "My Agent Desk"
        self.location = self.desk / ".launch"
        self.options = ["--viewer-current", str(self.checkout / "pinned release"),
                        "--compose-project", "judge-only", "--role-plan", str(self.desk / "roles.json")]
        for path in shortcut.REQUIRED:
            file = self.checkout / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("", encoding="utf-8")
        (self.checkout / "pinned release").mkdir()
        self.desk.mkdir()
        (self.desk / "roles.json").write_text("{}", encoding="utf-8")
        shortcut.install(self.desk, self.checkout, self.options, [])
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0))
        self.report = Mock(return_value=1)

    def run_main(self, args=()):
        return shortcut.main(args, location=self.location, home=self.home, runner=self.runner, report=self.report)

    def read_route(self):
        return json.loads((self.location / shortcut.CONFIG).read_text(encoding="utf-8"))

    def test_same_folder_and_existing_state(self):
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.runner.call_args.args[0][3:], ["--desk", str(self.desk), *self.options])
        self.report.assert_not_called()

    def test_renamed_checkout_rebases_only_checkout_paths_and_keeps_stop(self):
        moved = self.checkout.rename(self.home / "Renamed Folder")
        self.assertEqual(self.run_main(["--stop"]), 0)
        argv = self.runner.call_args.args[0]
        self.assertEqual(self.runner.call_args.kwargs["cwd"], moved)
        self.assertEqual(argv[2], str(moved / shortcut.ENTRY))
        self.assertEqual(argv[-1], "--stop")
        self.assertIn(str(moved / "pinned release"), argv)
        self.assertIn(str(self.desk / "roles.json"), argv)
        self.assertEqual(self.read_route()["checkout"], str(moved))
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.runner.call_count, 2)

    def test_explicit_recovery_outside_scan(self):
        elsewhere = self.home / "Elsewhere" / "My Projects"
        elsewhere.mkdir(parents=True)
        moved = self.checkout.rename(elsewhere / "Relocated")
        self.assertEqual(self.run_main(), 1)
        self.runner.assert_not_called()
        self.assertEqual(self.run_main(["--locate", str(moved)]), 0)

    def test_copy_at_original_path_is_never_launched(self):
        import shutil
        elsewhere = self.home / "Elsewhere" / "My Projects"
        elsewhere.mkdir(parents=True)
        moved = self.checkout.rename(elsewhere / "Relocated")
        shutil.copytree(moved, self.checkout)
        self.assertEqual(self.run_main(), 1)
        self.report.assert_called_once_with(self.location, "CHECKOUT_NOT_FOUND", False)
        self.runner.assert_not_called()

    def test_missing_pinned_path_does_not_start_or_block_stop(self):
        (self.checkout / "pinned release").rmdir()
        self.assertEqual(self.run_main(), 1)
        self.report.assert_called_once_with(self.location, "PINNED_PATH_MISSING", False)
        self.runner.assert_not_called()
        self.assertEqual(self.run_main(["--stop"]), 0)

    def test_broken_manifest_reports_without_launch(self):
        (self.location / shortcut.CONFIG).write_text('{"version": 1}', encoding="utf-8")
        self.assertEqual(self.run_main(["--stop"]), 1)
        self.report.assert_called_once_with(self.location, "SHORTCUT_ROUTE_INVALID", True)
        self.runner.assert_not_called()

    def test_failure_reports_without_fallback_retry(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1)
        self.assertEqual(self.run_main(), 1)
        self.report.assert_called_once_with(self.location, "LAUNCH_FAILED", False)
        self.runner.assert_called_once()

    def test_actual_installed_dispatcher_runs_after_move(self):
        (self.checkout / shortcut.ENTRY).write_text(
            "import sys\nfrom pathlib import Path\n"
            "Path(sys.argv[2], 'ran.txt').write_text(str(Path(__file__).resolve()))\n", encoding="utf-8")
        moved = self.checkout.rename(self.home / "Renamed Live Stub")
        result = subprocess.run([sys.executable, "-I", "-B", str(self.location / shortcut.DISPATCH)],
                                cwd=self.location, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.desk / "ran.txt").read_text(encoding="utf-8"), str(moved / shortcut.ENTRY))

    def test_copy_ready_prompt_is_static_and_scoped(self):
        note = shortcut.prompt("CHECKOUT_NOT_FOUND", True)
        self.assertIn("STOP was not confirmed", note)
        self.assertIn("session IDs", note)
        self.assertNotIn(str(self.desk), note)
