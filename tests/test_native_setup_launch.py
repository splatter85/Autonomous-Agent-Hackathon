"""Exercise the Windows launcher probe from disposable extracted folders.

No actual desk, prerequisites, registry, accounts or windows are changed.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_setup_builder as native


@unittest.skipUnless(os.name == "nt", "Windows CMD and inbox compiler are required")
class ExtractedLauncherTests(unittest.TestCase):
    def test_legacy_and_native_probe_do_not_reparse_extraction_folder(self):
        runtime = ROOT / "setup/guided_runtime.py"
        env = dict(os.environ)
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
        good = subprocess.run([sys.executable, "-I", "-B", str(runtime)], env=env,
                              capture_output=True, check=False, timeout=15)
        if good.returncode != 0:
            self.skipTest("This host does not provide the test's 64-bit Python/Tk runtime")
        data, _ = native.build({path: (ROOT / path).read_bytes() for path in native.INPUTS})
        cmd = str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe")
        with tempfile.TemporaryDirectory(prefix="Agent Desk isolated check ") as name:
            parent = Path(name)
            for folder in ("plain", "Desk (Beta) & Bench", "O'Brien ! ready", "Name with %TEMP% sign"):
                transient = parent / folder
                (transient / "setup").mkdir(parents=True)
                batch = "Start Agent Desk Setup.cmd"
                for entry in (batch, "setup/find_python.cmd", "setup/guided_runtime.py"):
                    shutil.copyfile(ROOT / entry, transient / entry)
                fixture = f'"{cmd}" /d /s /c ""{batch}" --check-guided-runtime"'
                fallback = subprocess.run(fixture, cwd=transient, env=env, capture_output=True,
                                          text=True, check=False, timeout=20)
                with self.subTest(folder=folder, route="batch"):
                    self.assertEqual(fallback.returncode, 0, (fallback.stdout, fallback.stderr))
                    self.assertIn("GUI runtime ready", fallback.stdout)

                exe = transient / native.EXE
                exe.write_bytes(data)
                direct_native = subprocess.run([str(exe), "--check-guided-runtime"], cwd=transient,
                                               env=env, check=False, timeout=20)
                routed = subprocess.run(fixture, cwd=transient, env=env, capture_output=True,
                                        text=True, check=False, timeout=20)
                with self.subTest(folder=folder, route="native"):
                    self.assertEqual(routed.returncode, direct_native.returncode,
                                     (routed.stdout, routed.stderr))
                    self.assertIn("GUI runtime " + ("ready" if direct_native.returncode == 0 else "missing"),
                                  routed.stdout)
