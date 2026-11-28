"""Native Chromium rendered visual fixtures. Muted virtual RAF; no live ETHOS.
Creates a new output directory; captures source hashes before and after.
Usage: python qa/living-workshop-browser.py --url URL --out NEW_DIRECTORY
"""
import argparse, hashlib, json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser()
parser.add_argument('--url',default='http://127.0.0.1:55716/prototype/')
parser.add_argument('--out',required=True)
args=parser.parse_args()
root=Path(__file__).resolve().parent.parent
out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
def hashes():
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir() if p.suffix in ['.js','.mjs','.html','.css','.json']}
initial=hashes();results=[];errors=[]
chrome=Path(os.environ.get('PROGRAMFILES','C:/Program Files'))/'Google/Chrome/Application/chrome.exe'
if not chrome.exists():chrome=Path(os.environ['LOCALAPPDATA'])/'ms-playwright/chromium-1248/chrome-win64/chrome.exe'
clock="""(() => {
 let callbacks=[],now=0;
 window.requestAnimationFrame=fn=>{callbacks.push(fn);return callbacks.length;};
 window.__advance=async ms=>{for(let n=0;n<Math.ceil(ms/32);n++){
  now+=32;const frame=callbacks;callbacks=[];for(const cb of frame)cb(now);
  await Promise.resolve();await Promise.resolve();
  if(n%16===0)await new Promise(r=>setTimeout(r,0));
 }};
})();"""
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(chrome),headless=True)
    page=browser.new_page(viewport={'width':1440,'height':1050},device_scale_factor=1)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script(clock)
    page.goto(args.url,wait_until='networkidle');page.wait_for_function('!!window.pixelPreview')
    def advance(ms):page.evaluate('(ms)=>window.__advance(ms)',ms)
    def click(id):page.evaluate('(id)=>document.getElementById(id).click()',id)
    def set_value(id,value):page.evaluate('([id,value])=>document.getElementById(id).value=value',[id,value])
    def reset():click('reset-preview');advance(64)
    def appearance(character,room):
        page.evaluate('(s)=>document.querySelector(s).click()',f'[data-character="{character}"]')
        page.wait_for_function('(c)=>pixelPreview.getMotion().character===c',arg=character,polling=50)
        page.evaluate('(s)=>document.querySelector(s).click()',f'[data-room="{room}"]')
        page.wait_for_function('(r)=>pixelPreview.getMotion().room===r',arg=room,polling=50)
        advance(64)
    def shot(name):page.locator('.stage-column').screenshot(path=str(out/(name+'.png')))
    for char in ['pixel','nexus','atlas','aureus']:
        for room in ['bright','study']:
            reset();appearance(char,room)
            set_value('life-kind','thumbs');click('preview-life');advance(1300)
            shot(char+'-'+room+'-thumbs')
            results.append({'case':char+'-'+room+'-thumbs','life':page.evaluate('pixelPreview.getLife()'),'pose':page.evaluate('pixelPreview.getPose()')})
            advance(2000)
        reset();page.evaluate("document.querySelector('[data-expression=surprised]').click()")
        shot(char+'-surprised')
    appearance('pixel','bright')
    for kind,at in [('hat',3800),('popper',2100),('blower',1900),('fireworks',2400),('desk-pop',2100),('passer',3500),('coffee',8500),('birthday',21000)]:
        reset();set_value('life-kind',kind);click('preview-life');advance(at)
        shot('pixel-bright-'+kind)
        results.append({'case':kind,'life':page.evaluate('pixelPreview.getLife()'),'work':page.evaluate('pixelPreview.getState()')})
        advance(45000)
    appearance('nexus','study');reset();set_value('life-kind','birthday');click('preview-life');advance(21000);shot('nexus-study-birthday')
    reset();appearance('pixel','bright')
    page.evaluate("document.getElementById('long-work').checked=true")
    set_value('outcome','local');click('play-cycle')
    for _ in range(300):
        advance(200)
        if page.evaluate('pixelPreview.getState().phase===\"working\"'):break
    active=page.evaluate('pixelPreview.getState().activeItem')
    for _ in range(5):click('demo-intake');advance(2600)
    assert page.evaluate('pixelPreview.getState().activeItem')==active
    assert page.evaluate('pixelPreview.getState().queued.length')==5
    shot('pixel-five-pending')
    results.append({'case':'five-pending','work':page.evaluate('pixelPreview.getState()')})
    click('stop-cycle');advance(1000);shot('pixel-stopped-five-pending')
    page.evaluate('pixelPreview.dispose()');browser.close()
final=hashes()
receipt={'schemaVersion':1,'kind':'muted-native-chromium-visual-fixture','url':args.url,'browser':str(chrome),'source':initial,'sourceUnchanged':initial==final,'results':results,'errors':errors,'humanListening':False}
(out/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
print(json.dumps({'cases':len(results),'errors':errors,'sourceUnchanged':initial==final,'output':str(out)}))
if errors or initial!=final:raise SystemExit(1)
