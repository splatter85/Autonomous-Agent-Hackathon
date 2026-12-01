"""Read-only Chromium proof of the copier rig in the real painted Viewer scene.
This deliberately isolates rendering from the dispatcher: run the separate
Studio entry-point regression for registry and dispatch coverage.
No desk/harness is contacted; the entire Viewer is served from this checkout.
"""
import argparse, json, os, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
root = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument('--out', type=Path)
ap.add_argument('--chrome', default=os.environ.get('COPIER_CHROME', r'C:\Program Files\Google\Chrome\Application\chrome.exe'))
opt = ap.parse_args()
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0), partial(Quiet,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with TemporaryDirectory() as tmp, sync_playwright() as pw:
    print("Launching local Chromium", flush=True)
    b=pw.chromium.launch(executable_path=opt.chrome,headless=True,args=['--disable-dev-shm-usage'])
    page=b.new_page(viewport={'width':1536,'height':960},device_scale_factor=1)
    errors=[]
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    print("Loading main Viewer",flush=True)
    page.goto(f'http://127.0.0.1:{server.server_port}/prototype/index.html?sim=1',wait_until='load',timeout=90000)
    print("Viewer load",page.url,errors,flush=True)
    page.wait_for_function("window.pixelPreview && !window.pixelPreview.getIdle().appearanceLoading",timeout=45000)
    page.evaluate("""async()=>{ const {createCopierIncident}=await import('./copier-incident.mjs');
      const layer=id=>document.querySelector('[data-layer="'+id+'"]');
      window.copierProof=createCopierIncident({scene:{officeLayer:layer('office-life'),chairLayer:layer('chair'),
        bodyLayer:layer('robot-body'),armLayer:layer('foreground-arms')}});
      window.sampleCopier=(t,quiet=true)=>copierProof.sample({kind:'copier-incident',id:9,progress:t},{quiet});
    }""")
    svg=page.locator('#workstation')
    def scene_crop():
        return page.evaluate("""()=>{const m=document.querySelector('#workstation').getScreenCTM(),pt=(x,y)=>new DOMPoint(x,y).matrixTransform(m);
           let a=pt(261,211),b=pt(1030,575);return {x:a.x,y:a.y,width:b.x-a.x,height:b.y-a.y};}""")
    phases=[(.185,'Arriving'),(.278,'Press copy'),(.368,'Catch the page'),(.441,'One requested copy'),
            (.481,'Overrun begins'),(.541,'Ducking / chair turns'),(.607,'The last sheets'),(.814,'Leaving')]
    panels=[]
    for idx,(t,title) in enumerate(phases):
        s=page.evaluate('t=>sampleCopier(t)',t)
        # SVG image loads asynchronously after the cast mounts; only wait for
        # the owned assets, not network idle on the production polling loops.
        if idx==0:
            page.evaluate("""async()=>Promise.all([...document.querySelectorAll('[data-copier-incident] image')].map(n=>{
                const im=new Image(); im.src=n.getAttribute('href');return im.decode();
            }))""")
        if idx==1:
            diff=page.evaluate("""()=>{const n=document.querySelector('[data-copier-incident] [data-colleague-grip="right"]'),
            m=document.querySelector('#workstation').getScreenCTM().inverse().multiply(n.getScreenCTM()),tip=new DOMPoint(14,-7).matrixTransform(m);
            const b=copierProof.snapshot().button;return Math.hypot(tip.x-b.x,tip.y-b.y)}""")
            assert diff<1.4, ('button registration',diff)
            ground=page.evaluate("""()=>{
              const svg=document.querySelector('#workstation'), stage=svg.querySelector('[data-copier-incident]');
              const project=(el,x=0,y=0)=>new DOMPoint(x,y)
                .matrixTransform(svg.getScreenCTM().inverse().multiply(el.getScreenCTM()));
              const rig=stage.querySelector('[data-colleague]');
              const soles=[...rig.querySelectorAll('[data-colleague-shoe]')].map(shoe=>project(shoe));
              const shoulder=project(stage.querySelector('[data-colleague-shoulder="right"]')).y,
                    elbow=project(stage.querySelector('[data-colleague-elbow="right"]')).y;
              const copier=svg.querySelector('[data-copier-photo]'), n=key=>Number(copier.getAttribute(key));
              const plinth=project(copier,n('x')+.29*n('width'),n('y')+n('height')*650/667);
              const desk=svg.querySelector('[data-layer="desk-foreground"]');
              const mask=svg.querySelector('clipPath[id$="-desk"] path');
              const covers=[plinth,...soles].every(pt=>mask.isPointInFill(pt));
              const inFront=!!(stage.parentNode.compareDocumentPosition(desk)&Node.DOCUMENT_POSITION_FOLLOWING);
              const falseShadow=!!svg.querySelector('[data-copier-contact-shadow],[data-copier-plinth-shadow]');
              const mappedButton=project(copier,n('x')+.772*n('width'),n('y')+.179*n('height'));
              const b=copierProof.snapshot().button;
              return {soles:soles.map(s=>s.y),plinth:plinth.y,elbow,shoulder,covers,inFront,falseShadow,
                assetGap:Math.hypot(b.x-mappedButton.x,b.y-mappedButton.y),scaled:rig.getCTM().a/stage.getCTM().a};
            }""")
            assert ground['plinth']>530 and all(abs(sole-ground['plinth'])<.05 for sole in ground['soles']), ground
            assert ground['covers'] and ground['inFront'] and not ground['falseShadow'], ground
            assert ground['assetGap']<.05 and ground['elbow']>ground['shoulder']+2, ground
            assert abs(ground['scaled']-1.22*1.44)<.005, ground
        if idx==3:
            transfer=page.evaluate("""()=>{
              const svg=document.querySelector('#workstation'),stage=svg.querySelector('[data-copier-incident]');
              const sweep=(el,x=0,y=0)=>new DOMPoint(x,y)
                .matrixTransform(svg.getScreenCTM().inverse().multiply(el.getScreenCTM()));
              const held=stage.querySelector('[data-copier-held]'), original=stage.querySelector('[data-copier-original]');
              const edge=Math.abs(Number(held.querySelector('path').getAttribute('d').slice(1).split(' ')[0]));
              const paper=sweep(held,edge), hand=sweep(stage.querySelector('[data-colleague-grip="right"]'));
              return {contactGap:Math.hypot(paper.x-hand.x,paper.y-hand.y),oldSheetHidden:original.getAttribute('display')==='none'};
            }""")
            assert transfer['contactGap']<.08 and transfer['oldSheetHidden'], transfer
        if idx==5:
            assert s['sheets']>=8 and s['workerTurn']>.95
            assert page.locator('[data-copier-swivel=seat]').count()==1
            assert not page.evaluate("()=>document.querySelector('[data-copier-swivel] [data-pixel-part=chair-base]')!==null")
        panels.append((title,page.screenshot(clip=scene_crop())))
    page.evaluate('()=>sampleCopier(.545,false)')
    assert page.locator('[data-copier-swivel=seat]').count()==0, 'Seat did not immediately return for work'
    assert page.evaluate("()=>copierProof.snapshot().workerTurn===0")
    page.evaluate('()=>copierProof.dispose()')
    assert page.locator('[data-copier-incident]').count()==0
    assert not errors, errors
    if opt.out:
        import io
        opt.out.parent.mkdir(exist_ok=True,parents=True)
        w,h=516,244
        board=Image.new('RGB',(w*2,(h+26)*4),(32,38,41)); draw=ImageDraw.Draw(board)
        for i,(name,img) in enumerate(panels):
            x,y=i%2*w,i//2*(h+26)
            board.paste(Image.open(io.BytesIO(img)).convert('RGB').resize((w,h),Image.Resampling.LANCZOS),(x,y))
            draw.text((x+10,y+h+5),f'{i+1}. {name}',fill='#fff0cd')
        board.save(opt.out)
    print(json.dumps({'real_viewer_renderer':True,'panels':len(panels),'control_error_px':diff,
        'preempted':True,'cleanup':True,'registry_trigger':'not exercised by this isolated renderer probe'}))
    b.close()
finally:
 server.shutdown();server.server_close()
