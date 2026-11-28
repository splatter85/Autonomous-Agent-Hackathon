"""Check C18's maintained fixture-to-DJ projection with the C16 loopback publisher."""
import argparse
import hashlib
import json
import runpy
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
C16 = runpy.run_path(str(ROOT/'qa/c16-recovery-fixture-chrome.py'))
DJ = 'pixelPreview.dj.getState()'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, type=Path)
    out = parser.parse_args().out
    out.mkdir(parents=True,exist_ok=False)
    fixture = C16['Fixture']()
    fixture.enabled = True
    fixture.publish.set()
    names = ('app.js','automatic-dj.mjs','automatic-dj-core.mjs','observations.js','observation-feed.mjs','observation-source.json')
    def hashes():
        return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in names}
    receipt = {'sourceHashes':hashes(),'authoredFixture':True,'headed':True,'physicalAudioMuted':True,'errors':[],
               'harnessSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    try:
        with ThreadingHTTPServer(('127.0.0.1',0),partial(C16['Handler'],directory=str(ROOT.parent),fixture=fixture)) as http:
            threading.Thread(target=http.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(executable_path=str(C16['CHROME']),headless=False,args=['--mute-audio'])
                    try:
                        receipt['browser'] = browser.version
                        page = browser.new_page()
                        page.on('pageerror',lambda e:receipt['errors'].append(str(e)))
                        fixture.cut = C16['publication'](20,ttl=13)
                        page.goto(f'http://127.0.0.1:{http.server_port}/prototype/')
                        page.wait_for_function("window.pixelPreview && "+DJ+".mode==='replay' && "+DJ+".pressureReason==='workload'")
                        receipt['fresh'] = page.evaluate(DJ)
                        page.wait_for_function(DJ+".target==='ramp'",timeout=14000)
                        assert page.evaluate('pixelPreview.getObservation().workload.pending') == 5
                        receipt['ramp'] = page.evaluate(DJ)
                        # Re-serving identical bytes cannot renew the original expiry.
                        page.wait_for_function("document.querySelector('#source-mode').textContent.includes('Last known') && "+DJ+".mode===null",timeout=9000)
                        receipt['expired'] = page.evaluate(DJ)
                        assert len(fixture.requests)>=4, fixture.requests
                        page.wait_for_function(DJ+".target==='calm'",timeout=11000)
                        receipt['quietAfterGrace'] = page.evaluate(DJ)
                        next_cut = C16['publication'](21,phase='idle',ttl=15)
                        facts = next_cut['packets'][0]['facts']
                        facts['activity'] = {'phase':'idle'}
                        facts['workerQueue']['pending'] = []
                        fixture.cut = next_cut
                        page.wait_for_function(DJ+".mode==='replay' && "+DJ+".pressureReason==='idle'",timeout=7500)
                        receipt['recoveredIdle'] = page.evaluate(DJ)
                        assert page.evaluate(DJ)['volume'] == 0
                        receipt['sourceMode'] = page.locator('#source-mode').inner_text()
                        assert 'fixture' in receipt['sourceMode'].lower() and 'live' not in receipt['sourceMode'].lower()
                    finally:
                        browser.close()
            finally:
                http.shutdown()
    except Exception as error:
        receipt['errors'].append(repr(error))
        raise
    finally:
        receipt['sourceStable'] = hashes()==receipt['sourceHashes']
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    if receipt['errors'] or not receipt['sourceStable']:
        raise SystemExit(1)
    print('Maintained fixture verified for fresh pressure, unrenewed expiry and idle recovery.')

if __name__=='__main__':
    main()
