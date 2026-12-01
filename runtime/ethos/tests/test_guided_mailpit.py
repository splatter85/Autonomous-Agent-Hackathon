import hashlib
import io
import json
import os
import shutil
import socket
import subprocess
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "setup"), str(ROOT / "runtime" / "ethos")]
import guided_mailpit as m


class Response(io.BytesIO):
    status = 200

    def geturl(self):
        return "https://release-assets.githubusercontent.com/github-production-release-asset/example"


class PortableMailpitTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"AGENTWARE_MAILPIT_EXE": ""}))
        self.enterContext(patch.object(m, "_architecture", return_value="amd64"))
        self.exe = b"fixture exe (never executed)"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("mailpit.exe", self.exe)
            archive.writestr("LICENSE", b"fixture notice")
            archive.writestr("../unextracted-item", b"not a selected member")
        self.data = buf.getvalue()
        digest = lambda data: hashlib.sha256(data).hexdigest()
        self.pin = m._Pin(len(self.data), digest(self.data), len(self.exe), digest(self.exe))
        self.enterContext(patch.dict(m._PINS, {"amd64": self.pin}))
        self.opener = self.enterContext(patch.object(m.urllib.request, "build_opener")).return_value

    def response(self, data, *, length=None):
        obj = Response(data)
        obj.headers = {"Content-Length": str(len(data) if length is None else length)}
        self.opener.open.return_value = obj

    def test_verified_publish_and_offline_reuse(self):
        self.response(self.data)
        before = os.environ.get("PATH")
        p = m.ensure_mailpit(cache_dir=self.base)
        self.assertTrue(p.is_absolute())
        self.assertEqual(p.read_bytes(), self.exe)
        self.assertEqual((p.parent / "LICENSE").read_bytes(), b"fixture notice")
        self.assertFalse(list(self.base.rglob("unextracted-item")))
        self.assertFalse(list(self.base.rglob("stage-*")))
        self.assertEqual(m.cached_mailpit(cache_dir=self.base), p)
        self.assertEqual(m.ensure_mailpit(cache_dir=self.base), p)
        self.opener.open.assert_called_once()
        self.assertEqual(os.environ.get("PATH"), before)

    def test_existing_exact_pin_does_not_create_cache(self):
        x = self.base / "preinstalled.exe"
        x.write_bytes(self.exe)
        with patch.dict(os.environ, {"AGENTWARE_MAILPIT_EXE": str(x)}):
            self.assertEqual(m.ensure_mailpit(cache_dir=self.base), x)
        self.assertEqual(list(self.base.iterdir()), [x])
        self.opener.open.assert_not_called()

    def test_cache_probe_no_download_or_writes_when_missing(self):
        unavailable = self.base / "not-created"
        self.assertIsNone(m.cached_mailpit(cache_dir=unavailable))
        self.assertFalse(unavailable.exists())
        self.opener.open.assert_not_called()
        with patch.object(m, "_architecture", side_effect=m.MailpitError("unsupported")):
            self.assertIsNone(m.cached_mailpit(cache_dir=unavailable))

    def test_corrupt_same_length_cached_binary_is_replaced(self):
        p = self.base / "v1.34.0" / "amd64" / "mailpit.exe"
        p.parent.mkdir(parents=True)
        p.write_bytes(b"X" * len(self.exe))
        self.response(self.data)
        self.assertEqual(m.ensure_mailpit(cache_dir=self.base).read_bytes(), self.exe)

    def test_corrupt_truncated_oversize_archive_not_published(self):
        for data in [b"x" * len(self.data), self.data[:-1], self.data + b"X"]:
            with self.subTest(length=len(data)):
                self.response(data, length=len(self.data))
                with self.assertRaisesRegex(m.MailpitError, "offline setup"):
                    m.ensure_mailpit(cache_dir=self.base)
                self.assertFalse(list(self.base.rglob("mailpit.exe")))
                self.assertFalse(list(self.base.rglob("stage-*")))

    def test_offline_actionable_manual_remediation(self):
        self.opener.open.side_effect = OSError("offline")
        with self.assertRaisesRegex(m.MailpitError, "mailpit-windows-amd64.zip"):
            m.ensure_mailpit(cache_dir=self.base)
        self.assertFalse(list(self.base.rglob("mailpit.exe")))

    def test_wrong_exe_inside_archive_not_published(self):
        pin = m._Pin(self.pin.size, self.pin.sha, self.pin.exe_size, "0" * 64)
        self.response(self.data)
        with patch.dict(m._PINS, {"amd64": pin}), self.assertRaises(m.MailpitError):
            m.ensure_mailpit(cache_dir=self.base)
        self.assertFalse(list(self.base.rglob("mailpit.exe")))

    def test_untrusted_redirect_rejected(self):
        for url in ("http://github.com/x", "https://github.com.example/x",
                    "https://github.com:444/x", "https://user@github.com/x"):
            with self.subTest(url=url), self.assertRaises(m.MailpitError):
                m._Redirects().redirect_request(None, None, 302, "", {}, url)

    def test_deadline_checked_before_read(self):
        src = Mock()
        with self.assertRaisesRegex(m.MailpitError, "timed out"):
            m._transfer(src, None, 1, "0" * 64, time.monotonic() - 1)
        src.read1.assert_not_called()


class DeskMailboxTests(unittest.TestCase):
    def setUp(self):
        self.desk = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.executable = self.desk / "verified.exe"
        self.launch = self.enterContext(patch.object(m, "_start_desk_mailpit"))
        self.cache = self.enterContext(patch.object(m, "cached_mailpit", return_value=self.executable))
        self.install = self.enterContext(patch.object(m, "ensure_mailpit", return_value=self.executable))

    def test_first_setup_pins_two_ports_and_recovery_uses_the_cache(self):
        self.assertFalse(m.uses_compose(self.desk))
        first = m.ensure_desk(self.desk, install=True)
        self.assertTrue(all(address.startswith("127.0.0.1:") for address in first.values()))
        self.assertNotEqual(first["http"], first["smtp"])
        self.assertEqual(json.loads((self.desk / "mail.json").read_bytes())["mailpit_http"],
                         "http://" + first["http"])
        self.assertEqual(m.ensure_desk(self.desk), first)
        self.install.assert_called_once_with()
        self.cache.assert_called_once_with()
        self.assertFalse(m.uses_compose(self.desk, requested=True))

    def test_legacy_mailbox_and_mismatched_port_records_are_never_adopted(self):
        config = self.desk / "mail.json"
        config.write_text("{}", encoding="utf-8")
        self.assertTrue(m.uses_compose(self.desk))
        with self.assertRaisesRegex(m.MailpitError, "already has a different mailbox"):
            m.ensure_desk(self.desk, install=True)
        self.launch.assert_not_called()
        config.unlink()
        m.ensure_desk(self.desk, install=True)
        config.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(m.MailpitError, "does not match"):
            m.ensure_desk(self.desk)
        self.launch.assert_called_once()

    def test_copied_desk_cannot_adopt_original_mailbox(self):
        m.ensure_desk(self.desk, install=True)
        with tempfile.TemporaryDirectory() as directory:
            copied = shutil.copytree(self.desk, Path(directory) / "copy")
            with self.assertRaisesRegex(m.MailpitError, "belongs to a different desk"):
                m.ensure_desk(copied)
        self.launch.assert_called_once()

    def test_first_failed_spawn_can_choose_new_ports_on_retry(self):
        self.launch.side_effect = [m.MailpitError("bind collision"), None]
        with patch.object(m, "reserve_ports", side_effect=[
                {"http": 42001, "smtp": 42002}, {"http": 43001, "smtp": 43002}]):
            with self.assertRaisesRegex(m.MailpitError, "bind collision"):
                m.ensure_desk(self.desk, install=True)
            self.assertFalse((self.desk / m.PORTABLE_STATE).exists())
            self.assertFalse((self.desk / "mail.json").exists())
            self.assertEqual(m.ensure_desk(self.desk, install=True)["http"], "127.0.0.1:43001")

    def test_explicit_port_owned_by_another_process_is_left_alone(self):
        with socket.socket() as other:
            other.bind(("127.0.0.1", 0))
            other.listen()
            with self.assertRaises(m.MailpitError):
                m.ensure_desk(self.desk, smtp_port=other.getsockname()[1], install=True)
        self.launch.assert_not_called()
        self.assertFalse((self.desk / m.PORTABLE_STATE).exists())

    def test_shared_hidden_launcher_reuses_exact_pid_and_binds_only_the_desk(self):
        existing = {"http": 42001, "smtp": 42002}
        started = Mock(return_value=55)
        listeners = Mock(return_value=True)
        publish = Mock()
        child = Mock(pid=42)
        child.poll.return_value = None
        db = self.desk / "mailpit.db"
        log_path = self.desk / "mailpit.log"
        restriction = r"@agentware\.test$"
        with (patch.object(m.subprocess, "Popen", return_value=child) as spawn,
              patch.object(m.subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True),
              patch.object(m.subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200, create=True),
              patch.dict(os.environ, {"MP_SMTP": "foreign", "MAILPIT_FAKE": "foreign"})):
            actual = m.start_portable(
                self.executable, db, log_path, existing, process_started=started,
                owns_loopback_ports=listeners, publish=publish, recipients=restriction,
            )
            command = spawn.call_args.args[0]
            self.assertIn("127.0.0.1:42001", command)
            self.assertIn("127.0.0.1:42002", command)
            self.assertEqual(command[command.index("--smtp-allowed-recipients") + 1], restriction)
            self.assertEqual(command[command.index("--database") + 1], str(db))
            self.assertNotIn("MP_SMTP", spawn.call_args.kwargs["env"])
            self.assertNotIn("MAILPIT_FAKE", spawn.call_args.kwargs["env"])
            self.assertEqual(spawn.call_args.kwargs["creationflags"],
                             m.subprocess.CREATE_NO_WINDOW | m.subprocess.CREATE_NEW_PROCESS_GROUP)
            self.assertEqual(actual, dict(existing, pid=42, started=55))
            publish.assert_called_once_with(actual)
            self.assertEqual(m.start_portable(
                self.executable, db, log_path, actual, process_started=started,
                owns_loopback_ports=listeners, publish=publish, recipients=restriction,
            ), actual)
            spawn.assert_called_once()
            child.terminate.assert_not_called()

    def test_shared_launcher_never_adopts_another_listener(self):
        publish = Mock()
        existing = {"pid": 77, "started": 55, "http": 42001, "smtp": 42002}
        with patch.object(m.subprocess, "Popen") as spawn:
            with self.assertRaisesRegex(m.MailpitError, "without its recorded loopback listeners"):
                m.start_portable(
                    self.executable, self.desk / "mailpit.db", self.desk / "mailpit.log", existing,
                    process_started=Mock(return_value=55), owns_loopback_ports=Mock(return_value=False),
                    publish=publish,
                )
        publish.assert_not_called()
        spawn.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows process identity and handle shutdown")
    def test_shutdown_verifies_and_terminates_only_the_disposable_loopback_child(self):
        from launch import process_started

        script = (
            "import socket, sys; a=socket.socket(); b=socket.socket(); "
            "a.bind(('127.0.0.1', 0)); b.bind(('127.0.0.1', 0)); a.listen(); b.listen(); "
            "print(a.getsockname()[1], b.getsockname()[1], flush=True); sys.stdin.read(1)"
        )
        with subprocess.Popen([sys.executable, "-B", "-c", script], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as child:
            try:
                http, smtp = map(int, child.stdout.readline().split())
                record = {"pid": child.pid, "started": process_started(child.pid), "http": http, "smtp": smtp}
                # The sandbox denies native TCP table access; this fixture isolates the actual handle check.
                listeners = lambda pid, ports: pid == child.pid and ports == (http, smtp)
                stale = dict(record, started=record["started"] + 1)
                with self.assertRaisesRegex(m.MailpitError, "identity changed"):
                    m.stop_portable(stale, lambda _pid: stale["started"], listeners)
                self.assertIsNone(child.poll())
                m.stop_portable(record, process_started, listeners)
                self.assertEqual(child.wait(timeout=5), 0)
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
