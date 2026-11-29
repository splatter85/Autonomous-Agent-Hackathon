"""Record native-clock party blower trials on the four stock hand rigs, with stamped state and independent stop cases."""
import argparse,hashlib,json,os,runpy,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
H=Path(__file__).resolve().parent;R=H.parent;B=runpy.run_path(str(H/'c20-visual-chrome.py'))
size={'width':1600,'height':1000};sha=lambda b:hashlib.sha256(b).hexdigest()
def run(out,url,expected,reference,stock,screen_left):
    out.mkdir(parents=True,exist_ok=False);source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=reference,text=True).strip()
    stamp=B['STAMP'].replace('const row={id:z,armScale','''const h=stage.querySelector('[data-celebration="blower"]'),press=h?.querySelector('[data-pump-press]'),folds=h?.querySelector('[data-pump-folds]');
   const row={id:z,visibleToy:!!h&&h.getAttribute('display')!=='none',pressurePlate:press?.getAttribute('transform')??null,folds:folds?.getAttribute('transform')??null,gripAmount:sens.renderedPose.rightGripAmount??0,owner:h?.getAttribute('data-hand-owned')??null,ribbon:h?.querySelector('[data-blower]')?.getAttribute('d')??null,armScale''')
    with sync_playwright() as d:
      browser=d.chromium.launch(executable_path=str(B['CHROME']),headless=False,args=['--mute-audio','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows'])
      try:
       for c in ('nexus','aureus','atlas','pixel'):
        case=out/c;case.mkdir();ctx=browser.new_context(viewport=size,device_scale_factor=1,record_video_dir=case,record_video_size=size)
        page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/favicon.ico',lambda r:r.fulfill(status=204))
        page.goto(url,wait_until='networkidle');page.bring_to_front();
        window=runpy.run_path(str(H/'c20-visual-monitor.py'))['place'](browser,screen_left) if screen_left is not None else None
        page.wait_for_function('!!window.pixelPreview',polling=100)
        served={}
        for n in ('app.js','cinematic-rig.js','living-workshop.mjs','c18-idle.mjs','observation-source.json'):
            response=page.request.get(url.rstrip('/')+'/'+n);digest=sha(response.body());assert response.ok and digest==sha((reference/n).read_bytes());served[n]=digest
        assert served['living-workshop.mjs']==expected and not json.loads((reference/'observation-source.json').read_text())['enabled']
        flag,click,choose=B['flag'],B['click'],B['choose']
        flag(page,'#auto-rotate',False);flag(page,'#idle-motion',False);flag(page,'#office-life',False);flag(page,'#reduced-motion',False)
        click(page,f'button[data-character="{c}"]');page.wait_for_function('c=>pixelPreview.getMotion().character===c',arg=c,polling=100)
        click(page,'button[data-room="observatory"]');page.wait_for_function("pixelPreview.getMotion().room==='observatory'",polling=100)
        page.locator('#workstation').evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})");page.locator('#sound-toggle').click();flag(page,'#office-life',True);choose(page,'#life-kind','blower')
        facts=page.evaluate('pixelPreview.getState()');page.evaluate(stamp);page.wait_for_timeout(220);page.evaluate("window.__c20Act='blower'")
        click(page,'#preview-life');page.wait_for_timeout(4200);assert not page.evaluate('pixelPreview.getLife().foreground')
        page.evaluate("window.__c20Act='blower-stop'");click(page,'#preview-life');page.wait_for_timeout(1860);before=page.evaluate("()=>({life:pixelPreview.getLife().foreground,owner:document.querySelector('[data-celebration=blower]')?.dataset.handOwned,grip:pixelPreview.getSensory().renderedPose.rightGripAmount})")
        click(page,'#stop-cycle');page.evaluate("window.__c20Act='settled'");page.wait_for_timeout(420)
        after=page.evaluate("()=>({life:pixelPreview.getLife().foreground,prop:!!document.querySelector('[data-celebration=blower]'),grip:pixelPreview.getSensory().renderedPose.rightGripAmount??0,facts:pixelPreview.getState(),sound:pixelPreview.sound.snapshot(),cues:pixelPreview.sound.trace().filter(e=>e.name==='blower')})")
        assert before['life']=='blower' and before['owner']=='right' and not after['prop'] and not after['life'] and after['facts']==facts and not errors,(before,after,errors)
        rows=page.evaluate('()=>{cancelAnimationFrame(__c20Raf);return __c20Rows}');stage=next(r['stage'] for r in rows if r['act']=='blower')
        assert all(r['visible']=='visible' for r in rows) and any(r['pressurePlate'] is not None for r in rows)==(not stock) and rows[-1]['owner'] is None
        (case/'states.ndjson').write_text(''.join(json.dumps(r,separators=(',',':'))+'\n' for r in rows),encoding='utf8')
        video=page.video;ctx.close();Path(video.path()).rename(case/'workshop.webm')
        info={'source':source,'servedRuntimeSHA256':served,'recordingSHA256':sha((case/'workshop.webm').read_bytes()),'telemetrySHA256':sha((case/'states.ndjson').read_bytes()),'cast':c,'viewport':size,'deviceScaleFactor':1,'stageAtWork':stage,'clock':'native normal','nativeWindow':window,'stock':stock,'physicalAudioMuted':True,'headed':True,'chrome':browser.version,'sourceURL':url,'errors':errors,'interrupted':before,'cleared':{k:v for k,v in after.items() if k!='facts'},'facts':facts,'sameFacts':True,'states':len(rows)}
        (case/'receipt.json').write_text(json.dumps(info,indent=1),encoding='utf8');print(c,info['states'],flush=True)
      finally:browser.close()
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('out',type=Path);a.add_argument('--expected-living-sha',required=True);a.add_argument('--url',default='http://127.0.0.1:56020/prototype/');a.add_argument('--reference-root',type=Path,default=R);a.add_argument('--stock',action='store_true');a.add_argument('--screen-left',type=int);v=a.parse_args();run(v.out,v.url,v.expected_living_sha,v.reference_root,v.stock,v.screen_left)
