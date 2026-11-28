"""Focused assembled F1/F4 visuals through the public workshop controls."""
import argparse
import io
import hashlib
import subprocess
import json
import runpy
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE / 'c17-focused-chrome.py'))
PROTOTYPE = HERE.parent

def run(output, focus=False, props_only=False):
    output.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(BASE['Quiet'], directory=str(PROTOTYPE.parent)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    records, errors = [], []
    names=['app.js','index.html','styles.css','scene.js','scene-finishing.js','environment.js',
           'scene-calibration.json','living-workshop.mjs','cast-rig.js','cinematic-rig.js']
    runtime={name:hashlib.sha256((PROTOTYPE/name).read_bytes()).hexdigest() for name in names}
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=PROTOTYPE,text=True).strip()
    chrome=None
    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch(executable_path=str(BASE['CHROME']), headless=False, args=['--mute-audio'])
            chrome=browser.version
            page = browser.new_page(viewport={'width': 1440, 'height': 1040}, device_scale_factor=1)
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('response', lambda response: errors.append(f'{response.status} {response.url}') if response.status >= 400 else None)
            page.route('**/favicon.ico', lambda route: route.fulfill(status=204))
            page.add_init_script(BASE['CLOCK'])
            page.goto(f'http://127.0.0.1:{server.server_port}/prototype/', wait_until='networkidle')
            page.wait_for_function('!!window.pixelPreview')
            stage = page.locator('#workstation')
            def advance(ms):
                page.evaluate('ms=>window.__advance(ms)', ms)
            def shot(name):
                stage.screenshot(path=output/(name+'.jpg'), type='jpeg', quality=91)
                records.append({'capture': name+'.jpg', 'room': stage.get_attribute('data-room'),
                                'desk': stage.get_attribute('data-desk'), 'tube': stage.get_attribute('data-tube')})
            def wait_appearance(key, value):
                page.wait_for_function('([k,v])=>document.querySelector("#workstation").dataset[k]===v',
                                       arg=[key, value], polling=50)
            def load_pixels():
                page.evaluate("""async()=>{for(const p of document.querySelectorAll('[data-environment-plate]')){
                  if(p.getAttribute('display')==='none')continue;
                  const im=new Image();im.src=p.getAttribute('href');await im.decode();
                  if(im.naturalWidth!==1536)throw Error('Unexpected registered width: '+im.src);
                }}""")
            def preview(kind):
                page.locator('#life-kind').select_option(kind)
                page.locator('#preview-life').click(force=True)
                advance(32)
            advance(64)
            anchors = page.evaluate('pixelPreview.getAnchors()')
            choices = [('observatory','slate','nickel'),('conservatory','maple','copper'),
                       ('study','maple','nickel'),('bright','original','original')]
            for room, desk, tube in ([] if focus or props_only else choices):
                page.locator(f'.room-picker button[data-room="{room}"]').click(force=True)
                wait_appearance('room', room)
                page.locator('#desk-style').select_option(desk)
                wait_appearance('desk', desk)
                page.locator('#tube-style').select_option(tube)
                wait_appearance('tube', tube)
                load_pixels()
                assert anchors == page.evaluate('pixelPreview.getAnchors()'), (room, desk, tube)
                shot(f'{room}-{desk}-{tube}')
            page.locator('.room-picker button[data-room="observatory"]').click(force=True)
            wait_appearance('room','observatory')
            page.locator('#desk-style').select_option('slate'); wait_appearance('desk','slate')
            page.locator('#tube-style').select_option('nickel'); wait_appearance('tube','nickel')
            page.locator('#animation-lab').evaluate('e=>e.open=true')
            page.locator('.sensory-settings').evaluate('e=>e.open=true')
            page.locator('#office-life').set_checked(True, force=True)
            page.locator('.office-preview').evaluate('e=>e.open=true')
            page.locator('#reduced-motion').set_checked(False, force=True)
            def decorated_prop(kind, length, at):
                preview(kind)
                advance(at)
                prop=stage.locator(f'[data-celebration="{kind}"]')
                assert prop.count()==1 and prop.get_attribute('display')=='inline',kind
                assert prop.get_attribute('data-hand-owned') in ('right','head'),kind
                shot('aureus-'+kind)
                advance(length-at+160)
                assert not stage.locator('[data-celebration]').count(),kind
            if props_only:
                page.locator('#character-toggle').click(force=True)
                page.locator('button[data-character="aureus"]').click(force=True)
                page.wait_for_function('pixelPreview.getMotion().character==="aureus"',polling=50)
                advance(64)
                decorated_prop('popper',3400,1870)
                decorated_prop('blower',3800,1760)
                browser.close()
                assert not errors,errors
                return
            for cast in ('nexus','atlas','aureus'):
                page.locator('#character-toggle').click(force=True)
                page.locator(f'button[data-character="{cast}"]').click(force=True)
                page.wait_for_function('c=>pixelPreview.getMotion().character===c',arg=cast,polling=50)
                advance(64)
                preview('thumbs')
                advance(1000)
                pose = page.evaluate('pixelPreview.getSensory().renderedPose')
                assert pose['rightGrip']=='thumbs-up', (cast, pose['rightGrip'])
                digits=page.locator(f'[data-cast="{cast}"] [data-articulated-digits="right"][display="inline"]')
                assert digits.count()==1 and digits.locator('[data-digit]').count()>=3, cast
                # Project the photographed opposed fingertip and its registered
                # basal joint through the rendered transform. The tip must clear
                # the clenched hand on the viewer's upper-left at stage scale.
                delta=page.evaluate('(cast)=>{const g=cast==="aureus"?document.querySelector("[data-cast-thumb] g"):document.querySelector(`[data-cast="${cast}"] [data-articulated-digits="right"] [data-digit="1"]`);const [root,tip]={aureus:[[365,649],[326,695]],nexus:[[623,838],[594,903]],atlas:[[671,681],[656,793]]}[cast];const m=g.getScreenCTM(),a=new DOMPoint(...root).matrixTransform(m),b=new DOMPoint(...tip).matrixTransform(m);return {dx:b.x-a.x,dy:b.y-a.y}}',cast)
                assert delta['dx'] < -3 and delta['dy'] < -3,(cast,delta)
                records.append({'cast':cast,'opposedTipOffsetCSSPixels':delta})
                shot(cast+'-salute')
                advance(3500)
                assert page.evaluate('pixelPreview.getLife().foreground') is None
            preview('fireworks')
            frames = []
            for index in range(31):
                advance(160)
                image = Image.open(io.BytesIO(stage.screenshot(type='jpeg', quality=89))).convert('RGB')
                image.thumbnail((768,433), Image.Resampling.LANCZOS)
                frames.append(image.copy())
                if index==13:
                    assert stage.locator('[data-firework-burst]').count()==3
                    shot('observatory-fireworks')
            frames[0].save(output/'observatory-fireworks.webp',save_all=True,append_images=frames[1:],
                           duration=160,loop=0,quality=82,method=4)
            assert not stage.locator('[data-firework-burst]').count()
            with Image.open(output/'observatory-fireworks.webp') as animation:
                records.append({'animation':'observatory-fireworks.webp','sampledFrames':len(frames),'encodedFrames':animation.n_frames,'frame_ms':160})
            if focus:
                for kind, length, at in [('hat',8200,4100),('popper',3400,1750),('blower',3800,1760)]:
                    decorated_prop(kind,length,at)
                preview('coffee'); advance(7400)
                assert stage.locator('[data-office-prop="copier"]').count()==1
                shot('observatory-coffee')
                advance(16000)
                assert not stage.locator('[data-office-extra]').count()
                preview('birthday'); advance(10800)
                assert stage.locator('[data-office-prop="birthday-banner"]').get_attribute('display')=='inline'
                shot('birthday-setup')
                advance(21400); shot('birthday-teardown')
                advance(10400)
                assert not stage.locator('[data-office-extra],[data-office-prop]').count()
            if not focus:
                preview('passer'); advance(1700); shot('rolling-colleague')
                advance(8000)
                preview('passer'); advance(1700)
                assert stage.locator('[data-office-extra="walking"]').count()==1
                shot('walking-colleague')
            page.locator('#office-life').set_checked(False, force=True)
            assert not stage.locator('[data-office-extra]').count()
            browser.close()
        assert not errors, errors
    finally:
        server.shutdown(); server.server_close()
        (output/'receipt.json').write_text(json.dumps({'muted':True,'headed':True,'chrome':chrome,'baseCommit':head,'runtimeSHA256':runtime,'errors':errors,'captures':records},indent=2),encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--salutes-fireworks',action='store_true')
    parser.add_argument('--party-props',action='store_true')
    args=parser.parse_args()
    run(args.out,args.salutes_fireworks,args.party_props)
