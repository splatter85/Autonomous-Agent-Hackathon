import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "setup"))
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


if __name__ == "__main__":
    unittest.main()
