"""C20 C18-room qualification and native Chrome recording. Run on Splatter."""
import argparse
import hashlib
import itertools
import json
import math
import multiprocessing
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(os.environ.get('C20_VISUAL_SOURCE_ROOT',Path(__file__).resolve().parents[1])).resolve()
CHROME = Path(os.environ["PROGRAMFILES"]) / "Google/Chrome/Application/chrome.exe"
CAST = ("aureus", "nexus", "atlas", "pixel")
OUTCOMES = ("dispatch", "local", "review", "split")
ROOMS = ("observatory", "conservatory")
DESKS = ("original", "maple", "slate")
TUBES = ("original", "nickel", "copper")
SIZE = dict(width=1600, height=1000)

def matrix():
    rows = []
    for r, c, o, reduced in itertools.product(range(2), range(4), range(4), range(2)):
        k = c * 8 + o * 2 + reduced
        rows.append(dict(robot=CAST[c], room=ROOMS[r], outcome=OUTCOMES[o], reduced=bool(reduced),
                         desk=DESKS[(k + r) % 3], tube=TUBES[(k // 3 + r) % 3],
                         record=not reduced and r == (c + o) % 2))
    return rows

def key(row):
    return "-".join([row['robot'],row['room'],row['outcome'],'reduced' if row['reduced'] else 'normal'])

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def flag(p, selector, value):
    p.locator(selector).evaluate("(e,v)=>{if(e.checked!==v){e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));}}",value)

def click(p, selector):
    p.locator(selector).first.evaluate("e=>e.click()")

def choose(p, selector, value):
    p.locator(selector).evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}));}",value)

# This synthetic transport stamp sits in the top-left of the captured viewport,
# outside the SVG. It keys native encoder frames to same-render telemetry even
# if the recorder duplicates or drops a frame. It changes no application clock.
STAMP = """() => {
 const bar=document.createElement('canvas'); bar.width=144; bar.height=12;
 Object.assign(bar.style,{position:'fixed',left:'0',top:'0',zIndex:'2147483647',pointerEvents:'none',
  width:'144px',height:'12px',imageRendering:'pixelated'});
 document.body.append(bar);
 const ctx=bar.getContext('2d'); window.__c20Rows=[]; window.__c20Act='setup'; let prior=-100;
 function update(now) {
  if(now-prior>=31) {
   prior=now;const a=window.pixelPreview,m=a.getMotion(),s=a.getState(),q=a.getAnchors();
   const stage=document.querySelector('#workstation'), mat=stage.getScreenCTM(),box=stage.getBoundingClientRect();
   const project=o=>{if(!o)return null;let p=new DOMPoint(o.x,o.y).matrixTransform(mat);return [Math.round(p.x),Math.round(p.y)];};
   const hat=stage.querySelector('[data-celebration="hat"]'), z=window.__c20Rows.length;
   const sens=a.getSensory(), held=Object.fromEntries(Object.entries(m.held).map(([k,v])=>[k,v.side]));
   const props=Object.fromEntries(Object.entries(m.props).filter(([,v])=>v.visible).map(([k,v])=>[k,project(v)]));
   const armScale=Object.fromEntries([...stage.querySelectorAll('[data-arm][data-link-extension]')].map(e=>[e.dataset.arm,Number(e.dataset.linkExtension)]));
   const row={id:z,armScale,ms:+now.toFixed(2),act:__c20Act,phase:m.phase,held,props,
    cast:m.character,room:m.room,busy:m.busy,visible:document.visibilityState,
    left:project(q.leftGrip),right:project(q.rightGrip),neck:project(q.sceneNeck),
    tip:project(q.rightFingertip),hat:hat?.getAttribute('data-hand-owned')??null,support:!!sens.renderedPose.rightContact,idlePen:a.getIdle().ownsPen,behavior:sens.behavior,expression:sens.renderedPose.expression,
    counts:['received','completed','dispatched','delivered','reviews'].map(k=>s[k].length),
    stage:[box.left,box.top,box.width,box.height].map(n=>Math.round(n))};
   window.__c20Rows.push(row);
   for(let i=0;i<18;i++) {ctx.fillStyle=(i===0||(i!==1&&((z>>(i-2))&1)))?'white':'black';ctx.fillRect(i*8,0,8,12);}
  }
  window.__c20Raf=requestAnimationFrame(update);
 }
 window.__c20Raf=requestAnimationFrame(update);
}"""

def decor(p, robot):
    act=lambda name:p.evaluate("v=>window.__c20Act=v", name)
    act("idle"); flag(p,'#idle-motion',True)
    p.wait_for_timeout(40200)
    flag(p,'#office-life',True)
    act("hat"); choose(p,'#life-kind','hat'); click(p,'#preview-life');p.wait_for_timeout(8500)
    kind,length={'aureus':('popper',3700),'nexus':('blower',4000),'atlas':('thumbs',4500),'pixel':('fireworks',5500)}[robot]
    act(kind);choose(p,'#life-kind',kind);click(p,'#preview-life');p.wait_for_timeout(length)
    choose(p,'#life-kind','hat')
    act("hat-stop-before");click(p,'#preview-life');p.wait_for_timeout(2300)
    before=p.evaluate("()=>({hat:document.querySelector('[data-celebration=hat]')?.dataset.handOwned,facts:pixelPreview.getState()})")
    act("hat-stop-after");click(p,'#stop-cycle');p.wait_for_timeout(500)
    after=p.evaluate("()=>({hat:!!document.querySelector('[data-celebration=hat]'),native:!!pixelPreview.getSensory().renderedPose.rightContact,facts:pixelPreview.getState()})")
    return dict(beforeOwner=before.get("hat"),afterProp=after["hat"],afterNative=after["native"],sameFacts=before["facts"]==after["facts"])

def run_batch(arg):
    rows, out, url, record, calibration, slot, startup_gate = arg
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    with sync_playwright() as d:
        browser=d.chromium.launch(executable_path=str(CHROME),headless=False,
          args=['--mute-audio','--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows'])
        for cfg in rows:
            dest=out/key(cfg);dest.mkdir(parents=True,exist_ok=False)
            opt=dict(viewport=SIZE,device_scale_factor=1)
            if record:opt.update(record_video_dir=dest,record_video_size=SIZE)
            context=None
            p=None
            startup=ExitStack()
            network={'failedRequests':[], 'scriptResponses':[], 'console':[]}
            receipt=dict(config=cfg,source=head,chrome=browser.version,physicalAudioMuted=True,headed=True,viewport=SIZE,deviceScaleFactor=1,calibration=calibration,clock='native',errors=[],sourceURL=url,sourceRoot=str(ROOT))
            try:
                if startup_gate is not None:
                    receipt['startupGate']={'requestedAtUnixNs':time.time_ns()}
                    startup.enter_context(startup_gate)
                    receipt['startupGate']['acquiredAtUnixNs']=time.time_ns()
                context=browser.new_context(**opt)
                p=context.new_page()
                if not record:
                    p.on('requestfailed',lambda req:network['failedRequests'].append({
                        'url':req.url,'type':req.resource_type,'failure':req.failure}))
                    p.on('console',lambda msg:network['console'].append({
                        'type':msg.type,'text':msg.text,'location':msg.location}) if msg.type in ('warning','error') else None)
                    def script_response(response):
                        if response.request.resource_type=='script':
                            network['scriptResponses'].append({'url':response.url,'status':response.status,
                                'contentType':response.headers.get('content-type'),'contentLength':response.headers.get('content-length')})
                    p.on('response',script_response)
                investigate_art=bool(os.environ.get('C20_VISUAL_ARTWORK_DIAGNOSTIC'))
                if investigate_art:
                    p.add_init_script("""(() => {
                      const observations=window.__c20Art={warnings:[],elementErrors:[]};
                      addEventListener('error',e=>{
                        const el=e.target;
                        if(el instanceof Element)observations.elementErrors.push({t:performance.now(),tag:el.tagName,
                          url:el.currentSrc||el.getAttribute('href')||el.getAttribute('src'),outer:el.outerHTML.slice(0,350)});
                      },true);
                      addEventListener('DOMContentLoaded',()=>{
                        const fallback=document.querySelector('#media-fallback');
                        function record(){observations.warnings.push({t:performance.now(),hidden:fallback.hidden,
                          text:fallback.textContent.trim()});}
                        if(fallback){record();new MutationObserver(record).observe(fallback,{attributes:true,subtree:true,childList:true,characterData:true});}
                      },{once:true});
                    })()""")
                p.on('pageerror',lambda e:receipt['errors'].append(str(e)))
                p.on('response',lambda r:receipt['errors'].append(str(r.status)+' '+r.url) if r.status>=400 else None)
                p.route('**/favicon.ico',lambda route:route.fulfill(status=204))
                if not record:
                    link=context.new_cdp_session(p);wid=link.send('Browser.getWindowForTarget')['windowId']
                    link.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':16+190*slot,'top':8+9*slot,'width':900,'height':605}})
                    receipt['windowBounds']=link.send('Browser.getWindowForTarget')['bounds']
                p.bring_to_front()
                p.goto(url,wait_until='networkidle')
                p.wait_for_function('!!window.pixelPreview?.sound',polling=100)
                important=('app.js','cast-rig.js','cinematic-rig.js','grips.js','scene.js','living-workshop.mjs','c18-idle.mjs','observation-source.json','qa/av15-probe.js')
                receipt['servedRuntimeSHA256']={}
                for name in important:
                    response=p.request.get(url.rstrip('/')+'/'+name)
                    digest=hashlib.sha256(response.body()).hexdigest()
                    if not response.ok or digest!=sha(ROOT/name):raise ValueError('Served runtime differs from candidate: '+name)
                    receipt['servedRuntimeSHA256'][name]=digest
                if json.loads((ROOT/'observation-source.json').read_bytes()).get('enabled') is not False:raise ValueError('Expected disabled source')
                changed=subprocess.check_output(['git','diff','--name-only','--relative',head,'--',*important],cwd=ROOT,text=True).splitlines()
                receipt['workingDiff']=changed
                if changed!=(sorted(calibration.split(',')) if calibration else []):raise ValueError('Unexpected working runtime diff: '+repr(changed))
                p.evaluate("async()=>{window.avQA=await import('./qa/av15-probe.js')}")
                p.locator('#sound-toggle').click()
                flag(p,'#auto-rotate',False);flag(p,'#office-life',False)
                p.evaluate('c=>avQA.select(c)',cfg)
                choose(p,'#desk-style',cfg['desk']);choose(p,'#tube-style',cfg['tube'])
                p.wait_for_function("c=>{const s=document.querySelector('#workstation').dataset;return s.room===c.room&&s.desk===c.desk&&s.tube===c.tube}",arg=cfg)
                p.evaluate("""async()=>{for(const el of document.querySelectorAll('[data-environment-plate]')){
                  if(el.getAttribute('display')==='none')continue;const im=new Image();im.src=el.getAttribute('href');await im.decode();
                  if(!im.naturalWidth)throw Error('undecoded environment');}}""")
                # Timed cases can overlap after their selected art has decoded.
                if startup_gate is not None:
                    receipt['startupGate']['decodedAtUnixNs']=time.time_ns()
                startup.close()
                receipt['appearance']=p.locator('#workstation').evaluate("""s=>({room:s.dataset.room,desk:s.dataset.desk,tube:s.dataset.tube,
                    viewBox:s.getAttribute('viewBox'),plates:[...s.querySelectorAll('[data-environment-plate]')].map(e=>({kind:e.dataset.environmentPlate,
                    href:e.getAttribute('href'),display:e.getAttribute('display')})),anchors:pixelPreview.getAnchors()})""")
                p.locator('#workstation').evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
                if record:
                    p.evaluate(STAMP);p.wait_for_timeout(240)
                    p.evaluate("window.__c20Act='work'")
                p.evaluate("()=>{window.__c20Vis=[{time:performance.now(),state:document.visibilityState,screenX,screenY}];document.addEventListener('visibilitychange',()=>__c20Vis.push({time:performance.now(),state:document.visibilityState,screenX,screenY}));}")
                if not record and cfg['robot']=='pixel':
                    p.evaluate("""()=>{const a=pixelPreview,phases={},get=q=>Object.fromEntries(['left','right'].flatMap(s=>[['Upper','Shoulder','Elbow'],['Fore','Elbow','Wrist']].map(([name,u,v])=>{const p=q[s+u],n=q[s+v];return [s+name,Math.hypot(n.x-p.x,n.y-p.y)]})));const rest=get(a.getAnchors());let prior=0,last=null;
                      function sample(t){if(t-prior>=80){const m=a.getMotion(),values=get(a.getAnchors());const phase=phases[m.phase]??={samples:0,links:{}};phase.samples++;
                        for(const [side,len] of Object.entries(values)){const ratio=len/rest[side],seg=phase.links[side]??={min:ratio,max:ratio,maxAdjacent:0};seg.min=Math.min(seg.min,ratio);seg.max=Math.max(seg.max,ratio);
                          if(last&&last.phase===m.phase)seg.maxAdjacent=Math.max(seg.maxAdjacent,Math.abs(ratio-last.values[side]/rest[side]));}
                        last={phase:m.phase,values};prior=t;}
                        window.__pixelLinkRaf=requestAnimationFrame(sample)}
                      window.__pixelLinks={source:'rendered shoulder/elbow/wrist registration lengths, ratios against neutral in this same viewport',restSceneUnits:rest,phases};
                      window.__pixelLinkRaf=requestAnimationFrame(sample)}""")
                receipt['result']=p.evaluate('c=>avQA.runCase(c)',cfg)
                if investigate_art:
                    receipt['artworkDiagnostics']=p.evaluate("""()=>({observations:window.__c20Art,
                        final:{hidden:document.querySelector('#media-fallback').hidden,text:document.querySelector('#media-fallback').textContent.trim()},
                        images:performance.getEntriesByType('resource').filter(r=>r.initiatorType==='img'||/webp|jpeg|png|jpg/.test(r.name)).map(r=>({
                          url:r.name,status:r.responseStatus,bytes:r.encodedBodySize,duration:r.duration}))})""")
                    receipt['networkDiagnostics']=network
                    p.screenshot(path=dest/'end-state.jpg',type='jpeg',quality=85)
                    if not receipt['artworkDiagnostics']['final']['hidden']:
                        p.locator('#media-fallback').screenshot(path=dest/'actual-warning.jpg',type='jpeg',quality=90)
                if not record and cfg['robot']=='pixel':
                    receipt['pixelProjectedLinks']=p.evaluate("()=>{cancelAnimationFrame(__pixelLinkRaf);return __pixelLinks}")
                receipt['visibilityHistory']=p.evaluate("()=>[...__c20Vis,{time:performance.now(),state:document.visibilityState,screenX,screenY}]")
                if record:
                    p.evaluate("window.__c20Act='settled'");p.wait_for_timeout(320)
                    if cfg['outcome']=='local': receipt["decorativeStop"]=decor(p,cfg["robot"])
                    p.evaluate('cancelAnimationFrame(window.__c20Raf)')
                    rows_snap=p.evaluate('window.__c20Rows')
                    for row in rows_snap:
                        if row['stage'][1]<12 and row['stage'][0]<144:
                            receipt['errors'].append('Video ID stamp overlaps the stage');break
                    with (dest/'states.ndjson').open('w',encoding='utf-8') as f:
                        for row in rows_snap:f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
                    receipt['telemetryFrames']=len(rows_snap)
                    receipt['stageAtWork']=next(s['stage'] for s in rows_snap if s['act']=='work')
                    receipt['hiddenSamples']=sum(s['visible']!='visible' for s in rows_snap)
                    receipt['telemetrySHA256']=sha(dest/'states.ndjson')
            except Exception as exc:
                receipt['errors'].append(repr(exc))
                if not record:
                    receipt['networkDiagnostics']=network
                try:
                    if not record:
                        receipt['scriptResourceTiming']=p.evaluate(r"""()=>performance.getEntriesByType('resource')
                            .filter(r=>r.initiatorType==='script'||/\.(?:mjs|js)(?:\?|$)/.test(r.name))
                            .map(r=>({url:r.name,duration:r.duration,status:r.responseStatus,transferSize:r.transferSize,
                                encodedBodySize:r.encodedBodySize,decodedBodySize:r.decodedBodySize,protocol:r.nextHopProtocol}))""")
                    receipt['diagnostics']=p.evaluate("()=>({url:location.href,title:document.title,ready:document.readyState,visible:document.visibilityState,api:!!window.pixelPreview,script:[...document.scripts].map(s=>s.src),loaded:performance.getEntriesByType('resource').slice(-12).map(v=>[v.name,v.duration]),stage:document.querySelector('#workstation')?.dataset?.character})")
                    p.screenshot(path=dest/'failure.jpg',type='jpeg',quality=75,timeout=3000)
                except Exception as detail:receipt['diagnosticError']=str(detail)
            finally:
                startup.close()
                video=p.video if record and p is not None else None
                if context is not None:
                    context.close()
                if video:
                    Path(video.path()).rename(dest/'workshop.webm')
                    receipt["recordingSHA256"]=sha(dest/'workshop.webm')
                save(dest/'receipt.json',receipt)
            print(key(cfg),receipt['errors'],receipt.get('result',{}).get('failures'), flush=True)
            if receipt['errors']:raise RuntimeError('Preserved incomplete capture '+str(dest)+': '+str(receipt['errors']))
        browser.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--group',choices=['record','remaining','matrix'],required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--url',default='http://127.0.0.1:56020/prototype/')
    parser.add_argument('--source-root',type=Path,help='Read-only detached prototype tree for an isolated matrix')
    parser.add_argument('--source-commit',help='Required exact Git commit when using a separate source root')
    parser.add_argument('--jobs',type=int,default=3)
    parser.add_argument('--case',action='append')
    parser.add_argument('--calibration',action='store_const',const='cinematic-rig.js',help='Capture exactly one named native case with only cinematic-rig.js changed from HEAD')
    parser.add_argument('--calibration-files',dest='calibration',choices=['app.js','living-workshop.mjs','app.js,living-workshop.mjs'],help='Allow exactly the named reviewed runtime diffs for one precommit recording')
    parser.add_argument('--resume-verified',action='store_true',help='Skip only already written same-source matrix cases with complete result and no capture errors')
    global ROOT
    args=parser.parse_args()
    if args.source_root or args.source_commit:
        if not args.source_root or not args.source_commit or args.group!='matrix' or args.calibration:
            parser.error('Specify an exact --source-root and --source-commit together for a frozen matrix')
        ROOT=args.source_root.resolve()
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        if head!=args.source_commit or subprocess.check_output(['git','status','--porcelain','--untracked-files=no','--','.'],cwd=ROOT,text=True).strip():
            parser.error('Detached source commit or working bytes differ from the requested freeze')
        os.environ['C20_VISUAL_SOURCE_ROOT']=str(ROOT)
    rec=args.group=='record'; rows=[dict(r,record=rec) for r in matrix() if (args.group=='matrix' or r['record']==rec) and (not args.case or key(r) in args.case)]
    if rec:rows.sort(key=lambda r:(('dispatch','review','split','local').index(r['outcome']),CAST.index(r['robot'])))
    if args.calibration and (not rec or len(rows)!=1):raise SystemExit('Calibration requires a single named recording')
    if not rows:raise SystemExit('No matching cases')
    if args.resume_verified:
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();pending=[]
        for cfg in rows:
            receipt=args.out/key(cfg)/'receipt.json'
            if not receipt.exists():pending.append(cfg);continue
            doc=json.loads(receipt.read_text(encoding='utf8'))
            if doc['config']!=cfg or doc['source']!=head or doc['errors'] or not doc.get('result') or not doc.get('servedRuntimeSHA256'):raise ValueError('Incomplete/stale existing result '+str(receipt))
        rows=pending
        if not rows:return
    jobs=1 if rec else min(args.jobs,len(rows));out=args.out.resolve()
    groups=[(rows[i::jobs],out,args.url,rec,args.calibration,i) for i in range(jobs)]
    if jobs==1:
        run_batch((*groups[0],None))
    else:
        with multiprocessing.Manager() as manager, ProcessPoolExecutor(jobs) as pool:
            startup_gate=manager.Lock()
            list(pool.map(run_batch,[(*group,startup_gate) for group in groups]))

if __name__=='__main__': main()
