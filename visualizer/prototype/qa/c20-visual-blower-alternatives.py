"""Signed isolated render comparison of ordinary, hand-bellows and reachable face-operated party toys."""
import argparse,hashlib,io,json,runpy,subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
B=runpy.run_path(str(HERE/'c20-visual-chrome.py'))
CLOCK=runpy.run_path(str(HERE/'c17-focused-chrome.py'))['CLOCK']
def modified(src,variant):
    def sub(a,b):
        nonlocal src
        assert src.count(a)==1,(a,src.count(a))
        src=src.replace(a,b)
    if variant=='bellows':
        a="node(g,'path',{d:'M-24 -4 L-2 -7 L3 -5 V5 L-2 7 L-24 4Z',fill:'#65b7a4',stroke:'#2e514f','stroke-width':2});"
        sub(a,"""// A short collar and nozzle connect the ribbon to a hand-compressed bellows.
   node(g,'path',{d:'M-22 -4 L0 -4 V4 L-22 4 Z',fill:'#d3ab65',stroke:'#584222','stroke-width':2});
   const folds=node(g,'g',{'data-squeeze-bellows':true});
   node(folds,'path',{d:'M-17 -6 L-24 -10 L-29 -6 L-34 -11 L-40 -6 L-45 -10 L-51 -5 V5 L-45 10 L-40 6 L-34 11 L-29 6 L-24 10 L-17 6Z',fill:'#56bda9',stroke:'#224a46','stroke-width':2});
   node(folds,'path',{d:'M-24 -8 V8 M-34 -8 V8 M-45 -8 V8',fill:'none',stroke:'#b6e6c6','stroke-width':2});
   node(folds,'path',{d:'M-53 -7 H-49 V7 H-53 Z',fill:'#cba665',stroke:'#584222','stroke-width':2});""")
        sub("pose.rightGripAmount=weight;\n   pose.rightArmDepth","pose.rightGripAmount=kind==='blower'?weight*(.48+.52*Math.sin(Math.PI*clamp((t-.24)/.5))):weight;\n   pose.rightArmDepth")
        sub('const shape=`M0 0 Q','''const bellows=prop.querySelector('[data-squeeze-bellows]');
     bellows.setAttribute('transform',`translate(-17 0) scale(${1-.55*open} ${1+.12*open}) translate(17 0)`);
     const shape=`M0 0 Q''')
    elif variant=='pump':
        a="node(g,'path',{d:'M-24 -4 L-2 -7 L3 -5 V5 L-2 7 L-24 4Z',fill:'#65b7a4',stroke:'#2e514f','stroke-width':2});"
        sub(a,"""// The fixed lower jaw rests in the palm. Its outlet turns up to the paper ribbon.
   node(g,'path',{d:'M-12 8 Q-14 13 -8 15 L31 15 Q35 15 35 11 V4 Q35 -2 40 -2 H44 V-7 H39 Q29 -7 29 3 V8Z',fill:'#d3ab65',stroke:'#654a2b','stroke-width':2});
   const folds=node(g,'g',{'data-pump-folds':true});
   node(folds,'path',{d:'M12 8 L8 4 L12 1 L8 -3 L12 -6 L8 -10 L12 -13 H27 L31 -10 L27 -6 L31 -3 L27 1 L31 4 L27 8Z',fill:'#51b7a3',stroke:'#29524a','stroke-width':2});
   node(folds,'path',{d:'M12 4 H27 M12 -3 H27 M12 -10 H27',fill:'none',stroke:'#c1eed2','stroke-width':2});
   const press=node(g,'g',{'data-pump-press':true});
   node(press,'path',{d:'M-14 -16 Q-16 -13 -13 -10 H29 V-15Z',fill:'#d5b172',stroke:'#62492e','stroke-width':2});
   node(press,'path',{d:'M-11 -15 H4',fill:'none',stroke:'#f9deb0','stroke-width':2});""")
        sub("pose.rightGripAmount=weight;\n   pose.rightArmDepth","pose.rightGripAmount=kind==='blower'?weight*(.30+.70*Math.sin(Math.PI*clamp((t-.24)/.5))):weight;\n   pose.rightArmDepth")
        sub("for(const ribbon of prop.querySelectorAll('[data-blower-ribbon]'))ribbon.setAttribute('d',shape);","""const press=prop.querySelector('[data-pump-press]'),folds=prop.querySelector('[data-pump-folds]');
     press.setAttribute('transform',`translate(0 ${open*13})`);
     folds.setAttribute('transform',`translate(0 8) scale(1 ${1-open*13/21}) translate(0 -8)`);
     for(const ribbon of prop.querySelectorAll('[data-blower-ribbon]')){ribbon.setAttribute('d',shape);ribbon.setAttribute('transform','translate(42 -4.5)');}""")
        sub("node(g,'path',{d:'M-5 -7 L-1 -7 L1 6 L-3 7Z',fill:'#f5dcad'});","node(g,'path',{d:'M39 -8 H43 V-1 H39Z',fill:'#f4d6a1'});")
    elif variant=='mouth':
        sub("}else {\n    const salute=","""}else if(kind==='blower'&&context.character==='nexus'){
    const n={x:context.crown.x,y:context.crown.y+150};
    const points=[pixelContact(base,'right'),{x:n.x+20,y:n.y+135,angle:100},{x:n.x-3,y:n.y+48,angle:145},{x:n.x+24,y:n.y-59.4,angle:120}];
    const at=t=>{const v=3*t,j=Math.min(2,Math.floor(v)),u=smoothstep(clamp(v-j)),p=points[j],q=points[j+1];return {x:p.x+(q.x-p.x)*u,y:p.y+(q.y-p.y)*u,angle:p.angle+(q.angle-p.angle)*u};};
    const misses=Array.from({length:73},(_,i)=>context.resolveContact('right',at(i/72)).error);
    if(Math.max(...misses)>2)throw Error('unreachable comparison path '+Math.max(...misses));
    gesturePlan={mouth:at};
   }else {
    const salute=""")
        sub("if(solved?.error<4&&kind!=='fireworks'){","""if(gesturePlan.mouth){
   const k=smoothstep(clamp(t/.23))*(1-smoothstep(clamp((t-.75)/.23)));
   pose.rightContact=gesturePlan.mouth(k);pose.rightGrip='capsule';pose.rightGripAmount=weight;pose.rightArmDepth='front';
  }
  if(solved?.error<4&&kind!=='fireworks'){""")
    return src
def run(out,left,url,refined=False):
    out.mkdir(parents=True,exist_ok=False);src=(HERE.parent/'living-workshop.mjs').read_bytes();app=(HERE.parent/'app.js').read_bytes()
    assert hashlib.sha256(src).hexdigest()=='4b17bd773fcb4974a739fa43fd57ddb1e4ebcc966534571c19a697b1e943578e'
    meta={'source':subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE,text=True).strip(),'baseAppSHA256':hashlib.sha256(app).hexdigest(),'method':'Controlled 32ms browser presentation. Isolated module responses only; stock is exact disk bytes. No production writes. Actual CSS-size stage and native OS display bounds recorded.','cases':{}}
    exact=lambda b:hashlib.sha256(b).hexdigest()
    pics={}
    with sync_playwright() as d:
      b=d.chromium.launch(executable_path=str(B['CHROME']),headless=False,args=['--mute-audio',f'--window-position={left},20','--window-size=900,605'])
      try:
       for variant in (('stock','pump') if refined else ('stock','bellows','mouth')):
        module=src if variant=='stock' else modified(src.decode().replace('\r\n','\n'),variant).encode()
        (out/(variant+'.mjs.txt')).write_bytes(module)
        ctx=b.new_context(no_viewport=True);p=ctx.new_page();p.add_init_script(CLOCK);errs=[];p.on('pageerror',lambda e:errs.append(str(e)))
        p.route('**/living-workshop.mjs',lambda r:r.fulfill(status=200,content_type='text/javascript',body=module))
        cd=ctx.new_cdp_session(p);wid=cd.send('Browser.getWindowForTarget')['windowId']
        cd.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':left,'top':20,'width':900,'height':605}})
        p.goto(url,wait_until='networkidle');p.bring_to_front();p.wait_for_function('!!window.pixelPreview',polling=100)
        verify=runpy.run_path(str(HERE/'c20-visual-monitor.py'))['place'];proof=verify(b,left)
        hashes=p.evaluate("""async()=>{const out={};for(const f of ['app.js','living-workshop.mjs','cinematic-rig.js']){const b=await(await fetch(f)).arrayBuffer();out[f]=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b))).map(x=>x.toString(16).padStart(2,'0')).join('')}return out}""")
        assert hashes['app.js']==exact(app) and hashes['living-workshop.mjs']==exact(module)
        for c in (['nexus'] if variant=='mouth' else ['nexus','aureus','atlas','pixel']):
         click,flag,choose=B['click'],B['flag'],B['choose'];click(p,'#reset-preview');flag(p,'#auto-rotate',False);flag(p,'#idle-motion',False);flag(p,'#office-life',False)
         click(p,f'[data-character="{c}"]');p.wait_for_function('c=>pixelPreview.getMotion().character===c',arg=c,polling=100)
         flag(p,'#reduced-motion',True);choose(p,'#outcome','local');click(p,'#play-cycle')
         for _ in range(140):
          p.evaluate('__advance(320)')
          if not p.evaluate('pixelPreview.getMotion().busy'):break
         flag(p,'#reduced-motion',False);flag(p,'#office-life',True);choose(p,'#life-kind','blower');before=p.evaluate('pixelPreview.getState()');click(p,'#preview-life');p.evaluate('__advance(32)')
         stage=p.locator('#workstation');old=0;rows=[];key=c+'-'+variant;pics[key]={}
         for t in (384,704,928,1120,1472,1856,2240,2560,2816,3200,3520,4032):
          p.evaluate('ms=>__advance(ms)',t-old);old=t
          state=p.evaluate("""()=>{const a=pixelPreview,z=a.getSensory().renderedPose,h=document.querySelector('[data-celebration="blower"]'),s=document.querySelector('#workstation'),r=s.getBoundingClientRect(),b=h?.getBoundingClientRect();const pos=q=>{const v=new DOMPoint(q.x,q.y).matrixTransform(s.getScreenCTM());return [v.x-r.x,v.y-r.y]};return {stage:[r.width,r.height],neck:pos(a.getAnchors().sceneNeck),grip:pos(a.getAnchors().rightGrip),hand:z.rightGrip,amount:z.rightGripAmount,reach:z.rightContact,prop:h?.dataset.handOwned,squeeze:h?.querySelector('[data-pump-press],[data-squeeze-bellows]')?.getAttribute('transform'),bounds:b?[b.x-r.x,b.y-r.y,b.width,b.height]:null,life:a.getLife().foreground}}""")
          im=Image.open(io.BytesIO(stage.screenshot(type='jpeg',quality=94,scale='css'))).convert('RGB')
          nx,ny=state['neck'];gx,gy=state['grip'];cw,ch=310,310
          x=max(0,min(im.width-cw,int(nx-100)));y=max(0,min(im.height-ch,int(ny-122)));view=im.crop((x,y,x+cw,y+ch))
          x=max(0,min(im.width-230,int(gx-83)));y=max(0,min(im.height-90,int(gy-55)));hand=im.crop((x,y,x+230,y+90));pics[key][t]=(view,hand);rows.append(dict(ms=t,**state))
         assert not errs and p.evaluate('pixelPreview.getState()')==before and any(s['prop']=='right' for s in rows) and not rows[-1]['life'],(key,errs,rows[-1])
         meta['cases'][key]={'rows':rows,'window':proof,'sha256':hashes,'factEquality':True}
         (out/'receipt.json').write_text(json.dumps(meta,indent=1));print(key,flush=True)
        ctx.close()
      finally:b.close()
    for c in ('nexus','aureus','atlas','pixel'):
     modes=['stock','pump'] if refined else ['stock','bellows']+(['mouth'] if c=='nexus' else [])
     for name,times in [('handling',(704,928,1472,1856,2816)),('return',(2240,2560,2816,3200,3520))]:
      board=Image.new('RGB',(310*len(modes),424*len(times)),'#19242b');dr=ImageDraw.Draw(board)
      for col,m in enumerate(modes):
       for row,t in enumerate(times):
        x=col*310;y=row*424;view,hand=pics[c+'-'+m][t];dr.text((x+3,y+3),f'{c}  {m}  {t/1000:.3f} s',fill='white');board.paste(view,(x,y+20));board.paste(hand,(x+40,y+330))
      board.save(out/f'{c}-{name}.jpg',quality=91,optimize=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('out',type=Path);a.add_argument('--screen-left',type=int,default=-4250);a.add_argument('--url',default='http://127.0.0.1:56020/prototype/');a.add_argument('--refined',action='store_true');v=a.parse_args();run(v.out,v.screen_left,v.url,v.refined)
