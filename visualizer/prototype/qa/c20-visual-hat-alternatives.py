"""Render actual isolated source-intercept angle candidates. These frames are exploratory, never production evidence."""
import argparse, hashlib, io, json, runpy, subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent;BASE=runpy.run_path(str(HERE/'c20-visual-chrome.py'));CLOCK=runpy.run_path(str(HERE/'c17-focused-chrome.py'))['CLOCK']
click,flag,choose=BASE['click'],BASE['flag'],BASE['choose']
def run(out,url,source_commit=None):
    out.mkdir(parents=True,exist_ok=False);figs={};data={}
    source_path='visualizer/prototype/living-workshop.mjs'
    base_bytes=subprocess.check_output(['git','show',source_commit+':'+source_path],cwd=HERE) if source_commit else (HERE.parent/'living-workshop.mjs').read_bytes()
    base_app=subprocess.check_output(['git','show',source_commit+':visualizer/prototype/app.js'],cwd=HERE) if source_commit else None
    src=base_bytes.decode().replace('\r\n','\n')
    orig='{x:crown.x+34,y:crown.y,angle:160}';assert src.count(orig)==1
    provenance=dict(source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE,text=True).strip(),baseTextSource=source_commit or 'worktree',productionSHA256=hashlib.sha256(base_bytes).hexdigest(),servedHashes={},method='headed Chrome, original-source text substitution ONLY for explicit experimental cells, controlled 32ms clock, seated front camera, muted')
    with sync_playwright() as d:
        browser=d.chromium.launch(executable_path=str(BASE['CHROME']),headless=False,args=['--mute-audio'])
        try:
            for angle in (160,80,60,45,30):
                ctx=browser.new_context(viewport={'width':1600,'height':1000},device_scale_factor=1);p=ctx.new_page();p.add_init_script(CLOCK)
                if base_app is not None:p.route('**/app.js',lambda route:route.fulfill(status=200,content_type='text/javascript',body=base_app))
                if source_commit or angle!=160:
                    calc=src if angle==160 else src.replace(orig,'{x:crown.x+34,y:crown.y,angle:character==="nexus"?'+str(angle)+':160}')
                    p.route('**/living-workshop.mjs',lambda route:route.fulfill(status=200,content_type='text/javascript',body=calc))
                p.goto(url,wait_until='networkidle');p.wait_for_function('!!window.pixelPreview',polling=50)
                provenance['servedHashes'][angle]=p.evaluate("""async()=>{const out={};for(const f of ['app.js','living-workshop.mjs']){const b=await (await fetch(f)).arrayBuffer();out[f]=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b))).map(x=>x.toString(16).padStart(2,'0')).join('')}return out;}""")
                if base_app is not None:
                    assert provenance['servedHashes'][angle]['app.js']==hashlib.sha256(base_app).hexdigest()
                    assert provenance['servedHashes'][angle]['living-workshop.mjs']==hashlib.sha256(calc.encode()).hexdigest()
                flag(p,'#auto-rotate',False);flag(p,'#idle-motion',False);flag(p,'#office-life',False)
                click(p,'[data-character="nexus"]');p.wait_for_function('pixelPreview.getMotion().character==="nexus"',polling=50)
                flag(p,'#reduced-motion',True);choose(p,'#outcome','local');click(p,'#play-cycle')
                for n in range(120):
                    p.evaluate('__advance(320)')
                    if not p.evaluate('pixelPreview.getMotion().busy'):break
                flag(p,'#reduced-motion',False);flag(p,'#office-life',True);choose(p,'#life-kind','hat');click(p,'#preview-life');p.evaluate('__advance(32)')
                stage=p.locator('#workstation');old=0;rows=[];images={}
                for t in [1600,2080,2272,2400,2528,2656,2784,2912,3040,3200,3360,3520,3712,4096,5376,5600,5888,6112,6368,6624]:
                    p.evaluate('m=>__advance(m)',t-old);old=t
                    state=p.evaluate("""()=>{const v=pixelPreview,z=v.getSensory().renderedPose,h=document.querySelector('[data-celebration="hat"]'),s=document.querySelector('#workstation');const box=s.getBoundingClientRect();return {right:z.rightContact,hat:h?.dataset.handOwned,stage:[box.width,box.height],arm:[...s.querySelectorAll('[data-arm][data-link-extension]')].map(g=>[g.dataset.arm,+g.dataset.linkExtension])};}""")
                    buf=stage.screenshot(type='jpeg',quality=94);im=Image.open(io.BytesIO(buf)).convert('RGB');w,h=im.size
                    x=round(538*w/1536);y=round(38*h/865);images[t]=im.crop((x,y,x+430,y+310))
                    rows.append(dict(ms=t,**state))
                assert any(s.get('right') and s.get('hat')=='head' for s in rows),(angle,rows)
                data[angle]=rows;figs[angle]=images;ctx.close()
        finally:browser.close()
    for start,angles in [('large',[160,80,60]),('small',[160,45,30])]:
        for subset,ts in [('approach',[2080,2272,2400,2528,2656]),('contact',[2784,2912,3200,3360,3520]),('reverse',[4096,5376,5600,5888,6368])]:
            board=Image.new('RGB',(430*len(angles),336*len(ts)),'#182127');draw=ImageDraw.Draw(board)
            for col,angle in enumerate(angles):
                for row,t in enumerate(ts):
                    x,y=col*430,row*336;draw.text((x+4,y+4),f"{'SHIPPED' if angle==160 else 'EXPERIMENT'} wrist {angle} deg   {t} ms",fill='white');board.paste(figs[angle][t],(x,y+24))
            board.save(out/(start+'-'+subset+'.jpg'),quality=90,optimize=True)
    (out/'receipt.json').write_text(json.dumps({**provenance,'cases':data},indent=1),encoding='utf8')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('out',type=Path);a.add_argument('--url',default='http://127.0.0.1:56020/prototype/');a.add_argument('--source-commit');v=a.parse_args();run(v.out,v.url,v.source_commit)
