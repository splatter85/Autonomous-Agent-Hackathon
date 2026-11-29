"""Supplement the native contact views with full-stage office staging, wake prop details and blink."""
from pathlib import Path
import io,json,hashlib,runpy,sys
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
H=Path(__file__).parent;B=runpy.run_path(str(H/'c20-visual-chrome.py'));CLOCK=runpy.run_path(str(H/'c17-focused-chrome.py'))['CLOCK']
click,flag,choose=B['click'],B['flag'],B['choose']
out=Path(sys.argv[1]);url=sys.argv[2];out.mkdir(parents=True,exist_ok=False)
rows=[]
with sync_playwright() as d:
 b=d.chromium.launch(executable_path=str(B['CHROME']),headless=False,args=['--mute-audio'])
 try:
  ctx=b.new_context(viewport={'width':1600,'height':1000},device_scale_factor=1);p=ctx.new_page();p.add_init_script(CLOCK);p.goto(url,wait_until='networkidle');p.bring_to_front();p.wait_for_function('!!pixelPreview.sound',polling=100)
  bounds=runpy.run_path(str(H/'c20-visual-monitor.py'))['place'](b,-1950)
  served={name:hashlib.sha256(p.request.get(url+name).body()).hexdigest() for name in ('app.js','living-workshop.mjs','cinematic-rig.js')}
  assert served['living-workshop.mjs']=='4b17bd773fcb4974a739fa43fd57ddb1e4ebcc966534571c19a697b1e943578e'
  def select(c):
   click(p,'#reset-preview');flag(p,'#auto-rotate',False);flag(p,'#office-life',False);flag(p,'#idle-motion',False);flag(p,'#reduced-motion',False)
   click(p,f'button[data-character="{c}"]');p.wait_for_function('c=>pixelPreview.getMotion().character===c',arg=c,polling=100)
   click(p,'button[data-room="conservatory"]');p.wait_for_function("pixelPreview.getMotion().room==='conservatory'",polling=100)
   p.evaluate('__advance(64)');p.locator('#workstation').evaluate("e=>e.scrollIntoView({block:'center'})")
  def snaps(name,ts,focus='background'):
   stage=p.locator('#workstation');old=0;tiles=[]
   for t in ts:
    p.evaluate('m=>__advance(m)',t-old);old=t
    state=p.evaluate("""()=>{const a=pixelPreview,r=document.querySelector('#workstation').getBoundingClientRect();const q=[...document.querySelectorAll('[data-office-prop],[data-idle-wake],[data-office-extra]')].map(e=>{const b=e.getBoundingClientRect();return {kind:e.dataset.officeProp??e.dataset.idleWake??e.dataset.officeExtra,box:[b.x-r.left,b.y-r.top,b.width,b.height],display:getComputedStyle(e).display}});return {stage:[r.width,r.height],art:q,blink:a.getSensory().renderedPose.blink,phase:a.getMotion().phase,character:a.getMotion().character,life:a.getLife(),counter:a.getState().received.length}}""")
    buf=stage.screenshot(type='jpeg',quality=93,scale='css');im=Image.open(io.BytesIO(buf)).convert('RGB');w,h=im.size
    (out/(name+f'-{t:05d}.jpg')).write_bytes(buf)
    if focus=='wake':
     e=next((r for r in state['art'] if r['kind'] in ('alarm','bird') and r['display']!='none' and r['box'][2]>0),None)
     x,y=(int(e['box'][0]+e['box'][2]/2),int(e['box'][1]+e['box'][3]/2)) if e else (int(w*.51),int(h*.32))
    elif focus=='blink':x,y=int(w*.50),int(h*({'atlas':.42,'pixel':.31,'nexus':.24,'aureus':.23}[state['character']]))
    else:
     x,y=(int(w*.64),int(h*.50)) if name=='birthday' and t>=11000 else (int(w*.34),int(h*.53))
    sx=max(0,min(w-350,x-175));sy=max(0,min(h-190,y-95))
    tile=Image.new('RGB',(355,353),'#19232c');dr=ImageDraw.Draw(tile);dr.text((3,2),f'{name} {t/1000:.3f}s {state["phase"]}',fill='white');wide=im.copy();wide.thumbnail((347,136));tile.paste(wide,(0,21));tile.paste(im.crop((sx,sy,sx+350,sy+190)),(0,159));tiles.append(tile)
    rows.append(dict(case=name,ms=t,full=name+f'-{t:05d}.jpg',cropCSSpx=[sx,sy,350,190],**state))
   board=Image.new('RGB',(3*355,353*((len(tiles)+2)//3)),'#19232c')
   for i,tile in enumerate(tiles):board.paste(tile,(i%3*355,i//3*353))
   board.save(out/(name+'-board.jpg'),quality=91,optimize=True)
  select('pixel');flag(p,'#office-life',True)
  for i,(kind,ts) in enumerate([('birthday',[1800,7520,11008,14400,21120,31840,36256,39744,43168]),('coffee',[1600,4416,7808,13600,20992,24416]),('passer',[640,2080,3776,4896,6336,8000]),('passer',[640,2080,3776,4896,6336,8000])]):
   choose(p,'#life-kind',kind);click(p,'#preview-life');snaps(kind+('-'+str(i) if kind=='passer' else ''),ts)
  for c in ('aureus','nexus','atlas','pixel'):
   select(c);click(p,'button[data-view="front"]');click(p,'#blink');snaps(c+'-blink',[0,64,160,224,320,544],'blink')
  for c,kind,ts in [('atlas','bird',[82880,83840,84352,85056,85568,87232]),('nexus','alarm',[97920,98912,99520,100160,100672,102240])]:
   select(c);flag(p,'#reduced-motion',True);choose(p,'#outcome','local');click(p,'#play-cycle')
   for i in range(140):
    p.evaluate('__advance(320)')
    if not p.evaluate('pixelPreview.getMotion().busy'):break
   flag(p,'#reduced-motion',False);flag(p,'#idle-motion',True);p.evaluate('__advance(32)');snaps(c+'-'+kind,ts,'wake')
 finally:b.close()
(out/'receipt.json').write_text(json.dumps({'source':'a61fc64e13aa12c3a1a85e660ff3d617aae1cc92','served':served,'window':bounds,'clock':'controlled 32ms presentation, fixed 1600x1000 DPR1','rows':rows},indent=1));print(len(rows),'full cropped-and-context frames')
