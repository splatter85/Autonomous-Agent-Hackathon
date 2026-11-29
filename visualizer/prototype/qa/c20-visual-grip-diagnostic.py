"""Isolated cast construction debug for a failed calibration, using visible Chrome."""
import os,json
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
with sync_playwright() as d:
    b=d.chromium.launch(executable_path=str(Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'),headless=False,args=['--mute-audio'])
    try:
        p=b.new_page();p.goto('http://127.0.0.1:56020/prototype/',wait_until='networkidle')
        result=p.evaluate("""async()=>{const create=await import('./cast-rig.js');
          const doc=document.createElementNS('http://www.w3.org/2000/svg','svg');
          const g=()=>{let x=document.createElementNS(doc.namespaceURI,'g');doc.append(x);return x};
          try{const rig=create.instantiateCastRig('aureus',{chairLayer:g(),bodyLayer:g(),armLayer:g()});rig.setPose({leftGrip:'sheet',leftGripAmount:1});return 'OK'}
          catch(e){return String(e.stack)}}""")
        print(result,flush=True)
        (root/'evidence/c20/visual/repair-calibration/diagnostic.json').write_text(json.dumps({'result':result},indent=2),encoding='utf8')
    finally:b.close()
