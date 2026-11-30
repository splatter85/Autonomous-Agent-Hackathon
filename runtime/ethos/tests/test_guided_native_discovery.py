"""Windows native CLI lookup. Every executable and OS query is a fixture; no launch or account."""
from contextlib import ExitStack
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("guided_native_for_discovery", REPO / "codex/tools/guided_native.py")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


@unittest.skipUnless(os.name == "nt", "Windows installer paths and drive notation")
class CodexDiscovery(unittest.TestCase):
    def setUp(self):
        st = ExitStack()
        self.addCleanup(st.close)
        self.base = Path(st.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.local = self.base / "Local AppData"
        self.home = self.base / "User Profile"
        self.desktop = st.enter_context(patch.object(native, "appx_executables", return_value=[]))
        self.process = st.enter_context(patch.object(native.subprocess, "run", side_effect=self.probe))
        st.enter_context(patch.object(Path, "home", return_value=self.home))
        st.enter_context(patch.dict(os.environ, {"LOCALAPPDATA": str(self.local), "PATH": ""}, clear=True))
        self.responses = {}

    def file(self, path, reply="codex-cli 0.134.0"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        self.responses[str(path)] = reply
        return path

    def probe(self, argv, **kwargs):
        self.assertEqual(argv[1:], ["--version"])
        self.assertEqual(kwargs["timeout"], 10)
        self.assertTrue(kwargs["check"])
        value = self.responses[argv[0]]
        if value is None:
            raise subprocess.CalledProcessError(1, argv)
        return subprocess.CompletedProcess(argv, 0, stdout=value + "\n")

    def test_default_per_user_cli_without_path(self):
        exe = self.file(self.local / "Programs/OpenAI/Codex/bin/codex.exe")
        self.assertEqual(native.find_cli(), (str(exe), "0.134.0"))
        self.assertEqual(os.environ["PATH"], "")

    def test_explicit_custom_install_dir_and_store_priority(self):
        custom = self.file(self.base / "custom install/codex.exe")
        store = self.file(self.base / "store/app/resources/codex.exe")
        os.environ["CODEX_INSTALL_DIR"] = str(custom.parent)
        self.assertEqual(native.find_cli()[0], str(custom))
        self.desktop.return_value = [str(store)]
        self.assertEqual(native.find_cli()[0], str(store))

    def test_managed_current_selects_only_official_release_layouts(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                home = (self.home / ".codex") if not legacy else (self.base / "Custom Codex Home")
                if legacy:
                    os.environ["CODEX_HOME"] = str(home)
                root = home / "packages/standalone"
                release = root / "releases/0.134.0-x86_64-pc-windows-msvc"
                exe = self.file(release / ("codex.exe" if legacy else "bin/codex.exe"))
                self.file(root / "releases/0.999.0-x86_64-pc-windows-msvc/bin/codex.exe")
                self.file(home / "packages/app-server-daemon/current/bin/codex.exe")
                real_resolve = Path.resolve

                def resolve(path, *a, **kw):
                    if path == root / "current":
                        return release  # installer-owned current junction; no test requires Windows link permission
                    return real_resolve(path, *a, **kw)

                with patch.object(Path, "resolve", resolve):
                    self.assertEqual(native.find_cli()[0], str(exe))

    def test_redirected_managed_current_is_not_probed(self):
        root = self.home / ".codex/packages/standalone"
        root.mkdir(parents=True)
        foreign = self.file(self.base / "foreign/bin/codex.exe").parent.parent
        real_resolve = Path.resolve

        def resolve(path, *a, **kw):
            return foreign if path == root / "current" else real_resolve(path, *a, **kw)

        with patch.object(Path, "resolve", resolve):
            with self.assertRaisesRegex(ValueError, "Native Codex CLI not found"):
                native.find_cli()
        self.process.assert_not_called()

    def test_unavailable_or_wrong_binaries_fall_back_without_querying_shell_wrappers(self):
        bad = self.file(self.base / "absolute-first/codex.exe", "not Codex")
        error = self.file(self.base / "absolute-next/codex.exe", None)
        wrapper = self.file(self.base / "npm/codex.cmd")
        exe = self.file(self.local / "Programs/OpenAI/Codex/bin/codex.exe")
        os.environ["CODEX_INSTALL_DIR"] = "relative"
        os.environ["PATH"] = ";".join((".", "relative", str(wrapper.parent),
                                      f'"{bad.parent}"', str(error.parent)))
        self.assertEqual(native.find_cli()[0], str(exe))
        self.assertEqual([c.args[0][0] for c in self.process.call_args_list],
                         [str(bad), str(error), str(exe)])

    def test_explicit_bad_override_never_falls_back(self):
        store = self.file(self.base / "store/app/resources/codex.exe")
        self.desktop.return_value = [str(store)]
        for override in (".\\codex.exe", str(self.base/"codex.cmd"), r"\\local-server\folder\codex.exe"):
            os.environ["AGENTWARE_CODEX_EXE"] = override
            with self.assertRaisesRegex(ValueError, "Correct or unset"):
                native.find_cli()
        self.desktop.assert_not_called()
        self.process.assert_not_called()
        good = self.file(self.base / "user pick/codex.exe")
        os.environ["AGENTWARE_CODEX_EXE"] = str(good)
        self.assertEqual(native.find_cli()[0], str(good))
