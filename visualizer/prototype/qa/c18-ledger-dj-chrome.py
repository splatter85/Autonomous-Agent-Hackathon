"""Focused C18 work-list and owner-selected DJ checks using authored local data."""
import argparse
import hashlib
import io
import json
import math
import os
import threading
from tempfile import TemporaryDirectory
import wave
from array import array
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'
FILES = ('app.js','index.html','styles.css','appearance.js','work-list.js','observations.js',
         'c18-ledger.css','automatic-dj-core.mjs','automatic-dj.mjs','automatic-dj.config.json',
         'c18-dj-library.mjs','c18-dj-prepare.mjs','c18-dj-setup.mjs','music-setup.html')
DJ = 'pixelPreview.dj.getState()'

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def hashes():
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES}

def tone(bpm, hz):
    rate = 12000
    samples = array('h', (int(14000 * math.sin(2*math.pi*hz*i/rate) *
                             math.exp(-70*((i/rate) % (60/bpm)))) for i in range(36*rate)))
    raw = io.BytesIO()
    with wave.open(raw, 'wb') as audio:
        audio.setparams((1,2,rate,0,'NONE','not compressed'))
        audio.writeframes(samples.tobytes())
    return {'name':'authored-'+str(bpm)+'.wav','mimeType':'audio/wav','buffer':raw.getvalue()}

def select_music(page, url):
    page.goto(url + 'music-setup.html')
    calm = tone(120, 134)
    ramp = tone(122, 172)
    with TemporaryDirectory() as tmp:
        for title, data in [('Idle',calm),('Work ramping up',ramp),('Working hard',ramp)]:
            folder = Path(tmp) / title
            folder.mkdir()
            (folder / data['name']).write_bytes(data['buffer'])
            page.get_by_label('Choose '+title+' folder').set_input_files(folder)
        page.get_by_role('button',name='Save music').click()
        page.wait_for_function("document.querySelector('#message').textContent.startsWith('Saved.')")
    read = "() => import('./c18-dj-library.mjs').then(m=>m.readLocalDjManifest())"
    config = page.evaluate(read)
    assert len(config['tracks']) == 2 and all(len(g)==1 for g in config['groups'].values()), config
    assert config['groups']['high'] == config['groups']['ramp']
    assert 'authored-' not in json.dumps(config)
    assert all(t['timing']['phraseBeats']==1 for t in config['tracks']), config
    # A rejected replacement must preserve every previously accepted group.
    with TemporaryDirectory() as tmp:
        (Path(tmp) / 'invalid.wav').write_bytes(b'not audio')
        page.get_by_label('Choose Work ramping up folder').set_input_files(tmp)
        page.get_by_role('button',name='Save music').click()
        page.wait_for_function("document.querySelector('#message').textContent.includes('Previous selections are intact')")
    assert page.evaluate(read) == config
    return config

def play_music(page, url, config):
    page.goto(url)
    page.wait_for_function("window.pixelPreview && "+DJ+".status==='muted'")
    slider = page.locator('#music-volume')
    slider.press('ArrowRight')
    page.wait_for_function(DJ + ".status==='playing' && "+DJ+".ownsPlayback")
    assert page.evaluate(DJ)['trackId'] == config['groups']['calm'][0]
    assert page.evaluate(DJ)['volume'] == .01
    page.evaluate("""() => {
      document.querySelector('#long-work').checked = true;
      document.querySelector('#outcome').value = 'local';
      document.querySelector('#play-cycle').click();
    }""")
    page.wait_for_function(DJ + ".planned?.technique === 'beat-eq'", timeout=25000)
    plan = page.evaluate(DJ)['planned']
    assert plan['successorId'] == config['groups']['ramp'][0], plan
    assert abs(plan['rate'] - 120/122) < .001, plan
    slider.press('Home')
    page.wait_for_function('!'+DJ+'.ownsPlayback')
    assert page.evaluate(DJ)['volume'] == 0
    page.evaluate("document.querySelector('#stop-cycle').click()")
    return {'technique':plan['technique'],'successorRate':plan['rate'],'mutedAndReleased':True}

def work_ledger(page, url, out):
    page.goto(url)
    page.wait_for_function('!!window.pixelPreview')
    ids = ['work-'+str(i) for i in range(64)]
    facts = {'received':ids,'completed':ids[:2],'reviews':['work-0'],
             'assignmentOrigins':[{'item':'work-0','email':'input@example.invalid','sender':'Fixture desk',
                                  'source':'Fixture mailbox'}]}
    doc = {'version':2,'scope':{'source':'fixture-publisher','worker':'w','run':'r','queue':'q'},
           'packets':[{'kind':'snapshot','seq':1,'facts':facts}]}
    page.locator('#observation-file').set_input_files({
        'name':'authored.json','mimeType':'application/json','buffer':json.dumps(doc).encode()})
    page.wait_for_function("document.querySelector('#source-mode').textContent.includes('Saved observations')")
    row = page.locator('[data-work-id="work:work-0"]')
    assert 'input@example.invalid' in row.locator('.work-title').inner_text()
    assert row.locator('.work-status').is_hidden()
    row.locator('summary').press('Enter')
    assert row.get_attribute('open') is not None
    detail = row.locator('.work-detail').inner_text()
    assert all(s in detail for s in ['Sender · Fixture desk','Assignment source · Fixture mailbox','Observation source · fixture-publisher'])
    assert page.locator('[data-work-id="work:work-1"] .work-title').inner_text() == 'work-1'
    work_list = page.locator('#work-list')
    dimensions = {}
    for width, height in [(1350,920),(390,655)]:
        page.set_viewport_size({'width':width,'height':height})
        bounds = work_list.evaluate("""e=>({height:e.clientHeight,scroll:e.scrollHeight,overflow:getComputedStyle(e).overflowY,
          maxTitleHeight:Math.max(...Array.from(e.querySelectorAll('.work-title'), t=>t.getBoundingClientRect().height))})""")
        assert bounds['scroll']>bounds['height'] and bounds['height']<=289 and bounds['overflow']=='auto',bounds
        assert bounds['maxTitleHeight'] <= 24,bounds
        dimensions[str(width)] = bounds
    page.set_viewport_size({'width':1350,'height':920})
    page.locator('.work-panel').screenshot(path=out/'ledger.png')
    page.locator('#work-next').click()
    review = page.locator('[data-work-id="review:work-0"]')
    assert review.get_attribute('data-status')=='review' and 'input@' not in review.locator('.work-title').inner_text()
    page.locator('#work-previous').click()
    assert row.get_attribute('open') is not None
    return dimensions

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True,exist_ok=False)
    report={'headed':True,'audioOutputMuted':True,'inputs':'authored fixture JSON and generated WAV signals',
            'sourceHashes':hashes(),'harnessSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'errors':[]}
    try:
        with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT.parent))) as http:
            threading.Thread(target=http.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=str(CHROME),headless=False,args=['--mute-audio'])
                    try:
                        report['browser']=browser.version
                        page=browser.new_page(viewport={'width':1350,'height':920})
                        page.on('pageerror',lambda error: report['errors'].append(str(error)))
                        page.route('**/favicon.ico',lambda route:route.fulfill(status=204))
                        url=f'http://127.0.0.1:{http.server_port}/prototype/'
                        config=select_music(page,url)
                        report['setup']={'tracks':len(config['tracks']),'groups':list(config['groups']),
                                         'pulseBpms':[t['timing']['bpm'] for t in config['tracks']],'atomicFailure':True}
                        report['playback']=play_music(page,url,config)
                        report['ledger']=work_ledger(page,url,out)
                    finally:
                        browser.close()
            finally:
                http.shutdown()
    except Exception as error:
        report['errors'].append(repr(error))
        raise
    finally:
        report['sourceStable']=report['sourceHashes']==hashes()
        (out/'receipt.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if report['errors'] or not report['sourceStable']:
        raise SystemExit(1)
    print(json.dumps({k:v for k,v in report.items() if k not in ['sourceHashes','harnessSha256']}))

if __name__=='__main__':
    main()
