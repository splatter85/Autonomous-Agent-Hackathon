"""Build the Windows bootstrap in a disposable folder; never open a user window."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase, skipUnless

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import native_setup_builder as native


class NativeBuildTests(TestCase):
    def test_pe_rejects_missing_header_or_console_executable(self):
        import struct
        blob = bytearray(320)
        blob[:2] = b"MZ"
        struct.pack_into("<I", blob, 60, 128)
        blob[128:132] = b"PE\0\0"
        struct.pack_into("<H", blob, 152, 0x10b)
        struct.pack_into("<H", blob, 220, 3)
        self.assertFalse(native.gui_pe(blob))
        struct.pack_into("<H", blob, 220, 2)
        self.assertTrue(native.gui_pe(blob))
        blob[:2] = b"NO"
        self.assertFalse(native.gui_pe(blob))

    @skipUnless(os.name == "nt", "requires the Windows inbox managed compiler")
    def test_private_compiler_and_first_window_boundary(self):
        data, meta = native.build({p: (ROOT / p).read_bytes() for p in native.INPUTS})
        self.assertTrue(native.gui_pe(data))
        self.assertIn("unsigned-preview", json.dumps(meta))
        with tempfile.TemporaryDirectory(prefix="Agent Desk Windows fixture ") as scratch:
            folder = Path(scratch)
            assembly = folder / "Native Test Fixture.exe"
            subprocess.run(native.command(native.compiler(),
                           [ROOT / native.SOURCE, ROOT / "tests/native_windows/BootstrapChecks.cs"],
                           assembly, ROOT / native.ICON, ROOT / native.APP_MANIFEST,
                           main="BootstrapChecks"), cwd=folder, capture_output=True, check=True, timeout=20)
            output = subprocess.run([str(assembly), str(folder)], capture_output=True, check=True,
                                    timeout=20, text=True).stdout
            self.assertIn("first-form checks passed", output)
            if os.environ.get("AGENT_DESK_VERIFY_OFFICIAL_PYTHON_ONLY"):
                self.assertIn("Official Python runtime artifact validated; not executed.", output)
