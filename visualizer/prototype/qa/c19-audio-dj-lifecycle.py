"""Run the existing generated DJ probe in visible Chrome with physical output muted."""
import hashlib
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root / 'qa' / 'automatic-dj-browser.py'
text = source.read_text(encoding='utf-8')
before = "headless=True,\n      ignore_default_args=['--mute-audio',"
after = "headless=False, args=['--mute-audio'],\n      ignore_default_args=["
assert text.count(before) == 1
disposal_point = '    assert not errors\n    print(json.dumps'
disposal_check = """    for page in (a,b):
        page.evaluate("dj.dispose()")
        assert page.evaluate("!dj.getState().ownsPlayback && !dj.getState().planned && dj.getState().context==='none'")
    assert not errors
    print(json.dumps"""
assert text.count(disposal_point) == 1
text = text.replace(disposal_point,disposal_check)
captured = ('automatic-dj.mjs','automatic-dj-core.mjs','automatic-dj.config.json','automatic-dj.test.mjs')
source_hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in captured}
os.environ['DJ_PROOF_ROOT'] = str(root)
os.environ['DJ_PROOF_CHROME'] = str(Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe')
out = io.StringIO()
with redirect_stdout(out):
    exec(compile(text.replace(before,after), str(source), 'exec'), {'__file__': str(source)})
receipt = json.loads(out.getvalue())
receipt.update({'headed': True, 'outputMuted': True, 'disposedBoth': True, 'sourceStable': source_hashes == receipt['sha256'], 'harnessSha256': hashlib.sha256(source.read_bytes()).hexdigest()})
(root / 'evidence/c19/audio/dj-lifecycle.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
assert receipt['sourceStable'], receipt
print(json.dumps(receipt))
