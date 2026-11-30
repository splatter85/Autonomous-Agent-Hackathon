"""Check the judge feeder's import and public-fixture path with no campaign tree."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class PackagedFeedTest(unittest.TestCase):
    def test_public_sample_composes_in_a_standalone_package(self):
        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp) / 'package'
            for name in ('tools/feed.py', 'tools/feed_transport.py', 'tools/desk_feed_state.py',
                         'tools/shown_path.py', 'setup/sample.py'):
                target = package / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)
            case = Path('checks/operator/s3-mail-761-case')
            shutil.copytree(ROOT / case, package / case)
            # An isolated interpreter cannot accidentally import from the checkout.
            script = """
import json, sys
from email import policy
from email.parser import BytesParser
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import feed
slip = 'checks/operator/s3-mail-761-case/mail/packing-slip-SH-OP3-761.csv'
item = {'source': slip, 'compose': 'sample-761', 'label': 'judgesample'}
sender, recipients, raw, mid = feed.build_email(item, 'receiving@agentware.test')
msg = BytesParser(policy=policy.default).parsebytes(raw)
attachment = next(msg.iter_attachments()).get_payload(decode=True)
print(json.dumps({'sender':sender, 'recipients':recipients, 'headers':msg['Message-ID']==mid,
                  'slip':attachment==(feed.REPO / slip).read_bytes()}))
"""
            result = subprocess.run([sys.executable, '-I', '-B', '-c', script, str(package / 'tools')],
                                    cwd=temp, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {
                'sender':'dispatch@kestrel-fasteners.test', 'recipients':['receiving@agentware.test'],
                'headers':True, 'slip':True})


if __name__ == '__main__':
    unittest.main()
