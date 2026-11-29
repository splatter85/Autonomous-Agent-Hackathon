"""C20 controlled render supplement to the separate native motion recordings."""
import argparse
import hashlib
import io
import json
import math
import runpy
import subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
BASE=runpy.run_path(str(HERE/'c20-visual-chrome.py'))
CLOCK=runpy.run_path(str(HERE/'c17-focused-chrome.py'))['CLOCK']
CHROME=BASE['CHROME']
click,flag,choose=BASE['click'],BASE['flag'],BASE['choose']

def run(dest,url,geometry_only=False,screen_left=None,section='all'):
    dest.mkdir(parents=True,exist_ok=False)
    meta=dict(source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE,text=True).strip(),clock="controlled presentation RAF, 32 ms steps",headed=True,mute=True,errors=[],samples=[],assertions=[])
    with sync_playwright() as d:
        b=d.chromium.launch(executable_path=str(CHROME),headless=False,args=['--mute-audio']+([f'--window-position={screen_left},20','--window-size=900,605'] if screen_left is not None else []))
        try:
            ctx=b.new_context(no_viewport=True) if screen_left is not None else b.new_context(viewport={'width':1600,'height':1000},device_scale_factor=1)
            p=ctx.new_page()
            if screen_left is not None:
                cd=p.context.new_cdp_session(p);wid=cd.send('Browser.getWindowForTarget')['windowId'];cd.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':screen_left,'top':20,'width':900,'height':605}})
            p.add_init_script(CLOCK);p.on('pageerror',lambda e:meta['errors'].append(str(e)))
            p.on('response',lambda r:meta['errors'].append(str(r.status)+' '+r.url) if r.status>=400 else None)
            p.route('**/favicon.ico',lambda route:route.fulfill(status=204))
            p.goto(url,wait_until='networkidle');p.bring_to_front();p.wait_for_function('!!window.pixelPreview',polling=50)
            meta['chrome']=b.version;stage=p.locator('#workstation')
            if screen_left is not None:cd.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':screen_left,'top':20,'width':900,'height':605}})
            if screen_left is not None:meta['nativeWindow']=runpy.run_path(str(HERE/'c20-visual-monitor.py'))['place'](b,screen_left)
            meta['camera']=p.evaluate("()=>({viewport:[innerWidth,innerHeight],devicePixelRatio,screen:[screen.availLeft,screen.availTop,screen.availWidth,screen.availHeight],visible:document.visibilityState,stage:document.querySelector('#workstation').getBoundingClientRect().toJSON(),screenshotScale:'one raster pixel per CSS pixel'})")
            meta['servedHashes']={}
            for name in ('app.js','living-workshop.mjs','cinematic-rig.js','c18-idle.mjs','cast-rig.js','observation-source.json'):
                res=p.request.get(url.rstrip('/')+'/'+name);digest=hashlib.sha256(res.body()).hexdigest()
                assert res.ok and digest==hashlib.sha256((HERE.parent/name).read_bytes()).hexdigest(),name
                meta['servedHashes'][name]=digest
            def advance(ms):p.evaluate('ms=>__advance(ms)',ms)
            def select(c,r):
                click(p,'#reset-preview');flag(p,'#auto-rotate',False);flag(p,'#office-life',False)
                flag(p,'#idle-motion',False);flag(p,'#reduced-motion',False);flag(p,'#long-work',False)
                click(p,f'[data-character="{c}"]');p.wait_for_function('c=>pixelPreview.getMotion().character===c',arg=c,polling=50)
                click(p,f'[data-room="{r}"]');p.wait_for_function('r=>pixelPreview.getMotion().room===r',arg=r,polling=50)
                advance(64)
            def assertion(name,ok,value):
                meta['assertions'].append(dict(name=name,passed=bool(ok),value=value))
            def sequence(label,times,area='face',custom=None):
                tiles=[];pageN=1;old=0;group=[]
                initialFacts=p.evaluate('pixelPreview.getState()') if not custom else None
                def flush():
                    nonlocal tiles,pageN
                    sheet=Image.new('RGB',(327*3,350*math.ceil(len(tiles)/3)),'#172027')
                    for i,im in enumerate(tiles):sheet.paste(im,((i%3)*327,(i//3)*350))
                    sheet.save(dest/f'{label}-{pageN:02}.jpg',quality=87,optimize=True)
                    tiles=[];pageN+=1
                for when in sorted(set(round(t/32)*32 for t in times)):
                    if when>old:advance(when-old)
                    old=when
                    if custom:custom(when)
                    state=p.evaluate("""()=>{let a=pixelPreview,m=a.getMotion(),s=a.getState(),sens=a.getSensory(),z=sens.renderedPose;
                      const w=document.querySelector('#workstation'),r=w.getBoundingClientRect(),neck=a.getAnchors().sceneNeck,
                      fx=[...w.querySelectorAll('[data-office-extra],[data-office-prop],[data-idle-wake],[data-celebration]')].map(e=>e.getBoundingClientRect()).filter(b=>b.width>3&&b.height>3&&b.right>r.left&&b.left<r.right&&b.bottom>r.top&&b.top<r.bottom),
                      actorRect=fx.length?[fx[0].x-r.x,fx[0].y-r.y,fx[0].width,fx[0].height]:null,
                      np=neck?new DOMPoint(neck.x,neck.y).matrixTransform(w.getScreenCTM()):null,rg=a.getAnchors().rightGrip,gp=rg?new DOMPoint(rg.x,rg.y).matrixTransform(w.getScreenCTM()):null;
                      return {cast:m.character,actorRect,grip:gp?[gp.x-r.left,gp.y-r.top]:null,gestureGrip:z.rightGrip??null,gestureAmount:z.rightGripAmount??0,phase:m.phase,behavior:sens.behavior,view:z.view,expression:z.expression,gaze:[z.gazeX,z.gazeY],
                        blink:z.blink,recline:z.recline,neck:np?[np.x-r.left,np.y-r.top]:null,life:a.getLife(),idle:a.getIdle(),
                        holds:Object.fromEntries(Object.entries(m.held).map(([k,v])=>[k,v.side])),queued:s.queued.length,
                        art:[...w.querySelectorAll('[data-office-extra],[data-office-prop],[data-idle-wake],[data-celebration]')].filter(e=>e.getAttribute('display')!=='none').map(e=>({...e.dataset})),
                        facts:['received','completed','dispatched','delivered','reviews'].map(k=>s[k].length),animationMs:sens.animationTime};}""")
                    raw=stage.screenshot(type='jpeg',scale='css',quality=90)
                    src=Image.open(io.BytesIO(raw)).convert('RGB');w,h=src.size
                    tile=Image.new('RGB',(327,350),'#172027');draw=ImageDraw.Draw(tile)
                    draw.text((3,1),f'{label}  {when/1000:.3f}s',fill='white')
                    draw.text((3,16),str(state['phase'])[:47],fill='#b6dada')
                    wide=src.copy();wide.thumbnail((321,125),Image.Resampling.LANCZOS);tile.paste(wide,(0,33))
                    if area=='face' and state['neck']:
                        x,y=state['neck'];x=int(x-161);y=int(y-{'pixel':180,'nexus':133,'aureus':139,'atlas':101}[state['cast']])
                    elif area=='gesture' and state['grip']:
                        gx,gy=state['grip'];x,y=int(gx-161),int(gy-125)
                    elif area=='office' and state['actorRect']:
                        ax,ay,aw,ah=state['actorRect'];x,y=int(ax+aw/2-160),int(ay+ah/2-93)
                    elif area=='office':x,y=int(.22*w),int(.21*h)
                    else:x,y=int(.35*w),int(.59*h)
                    x=min(max(0,x),max(0,w-321));y=min(max(0,y),max(0,h-185))
                    tile.paste(src.crop((x,y,x+321,y+185)),(0,160))
                    state.update(label=label,elapsedMs=when,sheet=f'{label}-{pageN:02}.jpg',tile=len(tiles))
                    meta['samples'].append(state);group.append(state);tiles.append(tile)
                    if len(tiles)==15:flush()
                if tiles:flush()
                if initialFacts is not None:
                    finalFacts=p.evaluate('pixelPreview.getState()')
                    expected=[len(initialFacts[k]) for k in ('received','completed','dispatched','delivered','reviews')]
                    assertion(label+' keeps complete work facts and sampled counts',initialFacts==finalFacts and all(x['facts']==expected for x in group),expected)
                return group
            meta['hatReachStudy']={}
            if geometry_only:
                for c in ('pixel','nexus'):
                    select(c,'conservatory')
                    meta['hatReachStudy'][c]=p.evaluate("""async c=>{
                      const {solveContact,pixelContact}=await import('./motion.js'),a=pixelPreview,base=a.getPose(),n=a.getAnchors().sceneNeck;
                      const crown={x:n.x,y:n.y-(c==='pixel'?227:150)},target={x:crown.x+34,y:crown.y};
                      if(c==='pixel'){
                        const result=[];
                        for(const shiftX of [0,25,65]) for(const angle of [-20,0,20,35,50,70,90]) {
                          const pose={...base,shiftX,lean:0,recline:0};
                          const sol=solveContact('right',{...target,angle},pose);
                          result.push({shiftX,angle,error:sol.error});
                        }
                        return {crown,target,endpointThreshold:4,endpointAngle:35,samples:result};
                      }
                      const reg=(await import('./cast-registration.json',{with:{type:'json'}})).default.characters.nexus;
                      const {instantiateCastRig}=await import('./cast-rig.js');
                      const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
                      svg.setAttribute('viewBox','0 0 1536 865');Object.assign(svg.style,{position:'absolute',left:'-4000px',width:'1536px',height:'865px'});
                      document.body.append(svg);
                      const l=()=>{const g=document.createElementNS(ns,'g');svg.append(g);return g};
                      const rig=instantiateCastRig(c,{chairLayer:l(),bodyLayer:l(),armLayer:l(),idPrefix:'c20-contact-study'});
                      const image=new Image();image.src='../assets/continuation-20261127/cast-and-room/nexus-parts.png';await image.decode();
                      const canvas=document.createElement('canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;
                      const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(image,0,0);
                      const [ix,iy,iw,ih,sx,sy]=reg.atlas.sprites.rightFore;
                      const face=svg.querySelector('[data-cast-part=head]'),fore=svg.querySelector('[data-cast-link=right-fore]');
                      const landmarks={leftEye:[462,124],rightEye:[546,124],nose:[504,158],mouth:[504,192]};
                      const tests=[];
                      for(const [label,dx,dy,endAngle=160] of [['C19 endpoint160',0,0],['C19 outward20',20,0],['C19 outward40',40,0],['up20',0,-20],['out20up20',20,-20],['out40up20',40,-20],...[60,80,100,110,120,130,140,150,170,180,190,200,210,220,240].map(a=>['endpoint'+a,0,0,a])]){
                        rig.setPose(base);const rest=pixelContact(base,'right'),points=[rest,{x:crown.x+170,y:crown.y+330,angle:90},{x:crown.x+220+dx,y:crown.y+100+dy,angle:150},{...target,angle:endAngle}];
                        let peakMiss=0;const overlap={leftEye:0,rightEye:0,nose:0,mouth:0};
                        for(let i=0;i<=72;i++){
                          const v=i/72*3,j=Math.min(2,Math.floor(v)),p=points[j],q=points[j+1],t=v-j,e=t*t*(3-2*t);
                          const r={x:p.x+(q.x-p.x)*e,y:p.y+(q.y-p.y)*e,angle:p.angle+(q.angle-p.angle)*e};
                          const reach=rig.solveDecorativeContact('right',r);peakMiss=Math.max(peakMiss,reach.error);
                          rig.setPose({...base,rightContact:r,rightGrip:'capsule',rightGripAmount:1,rightArmDepth:'front'});
                          for(const [key,xy] of Object.entries(landmarks)){
                            const fp=new DOMPoint(...xy).matrixTransform(face.getScreenCTM()).matrixTransform(fore.getScreenCTM().inverse());
                            const x=Math.round(fp.x-sx),y=Math.round(fp.y-sy);
                            if(x>=0&&x<iw&&y>=0&&y<ih&&ctx.getImageData(ix+x,iy+y,1,1).data[3]>=128)overlap[key]++;
                          }
                        }
                        tests.push({label,dx,dy,endAngle,peakMiss,registeredLandmarksBehindOpaqueForearm:overlap});
                      }
                      svg.remove();return {crown,target,threshold:2,probesPerPath:73,documentedEndpointDegrees:{C19:160,C20:60},tests,scope:'fixed neutral body, registered front-face landmark sample against original forearm alpha, not a full silhouette score'};
                    }""",c)
            if geometry_only:
                print(json.dumps(meta['hatReachStudy']),flush=True)
                return
            if section in ('all','surfaces'):
                for rm_index,rm in enumerate(('bright','study','observatory','conservatory')):
                    contact=[];anchors={}
                    for pair,(desk,tube) in enumerate((ds,ts) for ds in ('original','maple','slate') for ts in ('original','nickel','copper')):
                        c=('pixel','aureus','nexus','atlas')[(rm_index+pair)%4]
                        select(c,rm);before=p.evaluate('pixelPreview.getAnchors()')
                        choose(p,'#desk-style',desk);choose(p,'#tube-style',tube)
                        p.wait_for_function("v=>{let s=document.querySelector('#workstation').dataset;return s.room===v[0]&&s.desk===v[1]&&s.tube===v[2]}",arg=[rm,desk,tube],polling=50)
                        after=p.evaluate('pixelPreview.getAnchors()')
                        assertion(f'{rm} {desk} {tube} anchors stable',before==after,{'cast':c})
                        raw=stage.screenshot(type='jpeg',scale='css',quality=92);im=Image.open(io.BytesIO(raw)).convert('RGB')
                        im.thumbnail((420,237),Image.Resampling.LANCZOS);contact.append((c+' / '+desk+' / '+tube,im))
                    overview=Image.new('RGB',(1260,3*260),'#172027');pen=ImageDraw.Draw(overview)
                    for i,(text,img) in enumerate(contact):
                        x,y=i%3*420,i//3*260;pen.text((x+3,y+2),text,fill='white');overview.paste(img,(x,y+20))
                    overview.save(dest/(rm+'-materials.jpg'),quality=91,optimize=True)
            if section in ('all','idle'):
                for c,wake,startDoze,kind in [('pixel',85,74,'spontaneous'),('nexus',100,88,'alarm'),('atlas',85,67,'bird'),('aureus',109,99,'spontaneous')]:
                    select(c,'observatory')
                    flag(p,'#reduced-motion',True);choose(p,'#outcome','local');click(p,'#play-cycle')
                    for i in range(100):
                        advance(320)
                        if not p.evaluate('pixelPreview.getMotion().busy'):break
                    flag(p,'#reduced-motion',False);flag(p,'#idle-motion',True);advance(32)
                    when=[2000,4800,21600,24480,26880]+list(range(startDoze*1000-480,startDoze*1000+3600,160))+list(range(wake*1000-1900,wake*1000+2700,128))
                    got=sequence(c+'-doze-'+kind,when)
                    assertion(c+' reaches drowsy or dozing',any('doz' in str(x['phase']).lower() or x['blink'] or x['expression']=='sleepy' for x in got),sorted(set(str(x['expression']) for x in got)))
                    if kind!='spontaneous':assertion(c+' wake drawing is visibly present',any(any(a.get('idleWake')==kind for a in x['art']) for x in got),kind)
                    assertion(c+' wake clears decorative drawing',not any(a.get('idleWake') for a in got[-1]['art']),got[-1]['art'])
                    select(c,'conservatory')
                    click(p,'button[data-view=front]')
                    for expr in ('neutral','focused','curious','happy','concerned','sleepy','surprised','delighted','determined','wake'):
                        selector=f'button[data-expression="{expr}"]';disabled=p.locator(selector).is_disabled();click(p,selector)
                        result=sequence(c+'-expression-'+expr,[0,128,256])
                        assertion(c+' expression '+expr,disabled==(c=='aureus') and result[-1]['expression']==('neutral' if c=='aureus' else expr),result[-1]['expression'])
                    for mode,options in [('view',('left','front','right','working','thinking')),('preset',('rest','thinking','working','relaxed'))]:
                        for action in options:
                            click(p,f'button[data-{mode}="{action}"]');result=sequence(c+'-'+mode+'-'+action,range(0,650,128))
                    click(p,'button[data-view=front]')
                    for direction in ('left','right','up','down','center'):
                        choose(p,'#gaze',direction);result=sequence(c+'-gaze-'+direction,[0,128,256])
            if section in ('all','gestures'):
                for c in ('aureus','nexus','atlas','pixel'):
                    select(c,'observatory');flag(p,'#office-life',True)
                    for kind,duration in [('thumbs',2800),('popper',3400),('blower',3800),('desk-pop',4000),('fireworks',4800)]:
                        choose(p,'#life-kind',kind);click(p,'#preview-life')
                        result=sequence(c+'-gesture-'+kind,list(range(0,duration,160))+[duration+320],area='office' if kind=='fireworks' else 'gesture')
                        assertion(c+' '+kind+' actually present',any(s['gestureGrip']=='thumbs-up' for s in result) if kind=='thumbs' else any(any(a.get('celebration')==kind for a in s['art']) for s in result),result[len(result)//2]['life'])
                        assertion(c+' '+kind+' clears',not result[-1]['life']['foreground'] and not result[-1]['art'],result[-1]['life'])
            if section in ('all','office'):
                select('pixel','conservatory');flag(p,'#office-life',True)
                for name,kind,duration in [('passer-one','passer',8700),('passer-two','passer',8700),('coffee','coffee',25200),('birthday','birthday',45000),('desk-pop','desk-pop',5000)]:
                    choose(p,'#life-kind',kind);click(p,'#preview-life')
                    got=sequence(name,list(range(0,duration,160))+[duration],area='office')
                    assertion(name+' visible during sequence',any(s['art'] for s in got),max(len(s['art']) for s in got))
                    assertion(name+' clears on completion',not got[-1]['art'],got[-1]['art'])
            if section in ('all','queue'):
                select('atlas','bright');flag(p,'#long-work',True);choose(p,'#outcome','local');click(p,'#play-cycle')
                for i in range(1100):
                    advance(64)
                    if 'Writing with' in p.evaluate('pixelPreview.getMotion().phase'):break
                arrivals=[0]
                def enqueue(when):
                    if len(arrivals)<=4 and not p.locator('#demo-intake').is_disabled():
                        click(p,'#demo-intake');arrivals.append(when)
                g=sequence('atlas-working-arrivals',range(0,20000,160),area='desk',custom=enqueue)
                assertion('four additional authored arrivals',max(s['queued'] for s in g)==4,arrivals[1:])
                assertion('higher work pace',max(s['idle']['pressure'] for s in g)>.8,max(s['idle']['pressure'] for s in g))
                click(p,'#stop-cycle');click(p,'#reset-preview')
        finally:
            b.close();(dest/'receipt.json').write_text(json.dumps(meta,ensure_ascii=False,indent=1),encoding='utf8')
    print(len(meta['samples']),'renders;',len(meta['assertions']),'checks;',meta['errors'],flush=True)
    if meta['errors'] or any(not x['passed'] for x in meta['assertions']):raise SystemExit(1)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('out',type=Path);a.add_argument('--url',default='http://127.0.0.1:56020/prototype/');a.add_argument('--geometry-only',action='store_true');a.add_argument('--screen-left',type=int);a.add_argument('--section',choices=('all','surfaces','idle','gestures','office','queue'),default='all');v=a.parse_args();run(v.out,v.url,v.geometry_only,v.screen_left,v.section)
