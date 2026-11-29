"""Actual 1x all-cast pump pressure onset, generated effects output and active Stop on the exact final freeze."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import traceback
from playwright.sync_api import sync_playwright

QA=Path(__file__).resolve().parent
H=runpy.run_path(str(QA/'c20-audio-qualification.py'))
BASE=H['BASE']
BASELINE='a61fc64e13aa12c3a1a85e660ff3d617aae1cc92'
SAMPLE="""async () => {
  const app=pixelPreview, s=app.sound, capture=s.createCaptureStream();
  if(!capture)throw Error('No effects output');
  const meter=new AudioContext(), input=meter.createMediaStreamSource(capture.stream);
  const analyser=meter.createAnalyser(), zero=meter.createGain();zero.gain.value=0;
  input.connect(analyser).connect(zero).connect(meter.destination);await meter.resume();
  analyser.fftSize=1024;const buffer=new Float32Array(analyser.fftSize);
  const rms=()=>{analyser.getFloatTimeDomainData(buffer);let sum=0;for(const x of buffer)sum+=x*x;return Math.sqrt(sum/buffer.length);};
  const facts=JSON.stringify(app.getState()), start=performance.now(), rows=[];
  const initial=s.trace().length;
  document.querySelector('#office-life').checked=true;document.querySelector('.office-preview').open=true;
  document.querySelector('#life-kind').value='blower';document.querySelector('#preview-life').click();
  let stoppedAt=null, atStop=null;
  while(performance.now()-start<4800){
    await new Promise(requestAnimationFrame);
    const now=performance.now(),prop=document.querySelector('[data-celebration=blower]'),press=prop?.querySelector('[data-pump-press]');
    const displacement=press?.transform.baseVal.numberOfItems ? press.transform.baseVal.getItem(0).matrix.f:null;
    const traces=s.trace().slice(initial).filter(x=>x.name==='blower'),played=traces.find(x=>x.disposition==='played');
    const a=s.snapshot(),row={now,elapsed:now-start,visible:document.visibilityState,owner:prop?.dataset.handOwned??null,
      displacement,grip:app.getSensory().renderedPose.rightGripAmount,active:a.active,rms:rms(),played:played?.id??null};
    rows.push(row);
    if(stoppedAt===null && displacement>3 && row.active>0 && row.rms>.0001){
      atStop=row;stoppedAt=now;document.querySelector('#stop-cycle').click();
    }
    if(stoppedAt!==null&&now-stoppedAt>430)break;
  }
  const out={rows,atStop,trace:s.trace().slice(initial).filter(x=>x.name==='blower'),factsBefore:JSON.parse(facts),
    factsAfter:app.getState(),after:{sound:s.snapshot(),rms:rms(),prop:!!document.querySelector('[data-celebration=blower]'),
      native:!!app.getSensory().renderedPose.rightContact},meterSampleRate:meter.sampleRate};
  input.disconnect();analyser.disconnect();zero.disconnect();capture.release();await meter.close();
  out.meterClosed=meter.state==='closed';out.captureRetired=capture.stream.getTracks().every(t=>t.readyState==='ended');
  return out;
}"""

def main(out):
    out.mkdir(parents=True,exist_ok=False)
    root=QA.parent
    identity=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    assert identity==BASE
    hashes=H['verify_sources'](); delta={}
    for name in H['FILES']:
        original=subprocess.check_output(['git','show',BASELINE+':visualizer/prototype/'+name],cwd=root)
        digest=hashlib.sha256(original).hexdigest()
        if digest!=hashes[name]:delta[name]={'old':digest,'new':hashes[name]}
    assert list(delta)==['living-workshop.mjs']
    report={'source':BASE,'comparedWith':BASELINE,'hashes':hashes,'changedAmong18Inputs':delta,'utcStart':H['utc'](),
            'runnerSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'nativeClock':True,'headed':True,
            'physicalAudioMuted':True,'url':H['URL'],'cases':{},'errors':[],'failed':{}}
    def save():
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=str(H['CHROME']),headless=False,args=['--mute-audio'])
        try:
            report['chrome']=browser.version
            for cast in ('aureus','nexus','atlas','pixel'):
                page=H['clean_page'](browser,report['errors'])
                try:
                    page.goto(H['URL'],wait_until='networkidle')
                    page.wait_for_function('!!window.pixelPreview')
                    tab=page.context.new_cdp_session(page)
                    wid=tab.send('Browser.getWindowForTarget')['windowId']
                    tab.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'windowState':'normal'}})
                    tab.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':22,'top':12,'width':800,'height':515}})
                    page.wait_for_function("screen.availLeft===0 && screenX>=0 && document.visibilityState==='visible'")
                    screen=page.evaluate("({x:screenX,y:screenY,width:outerWidth,height:outerHeight,availWidth:screen.availWidth,availHeight:screen.availHeight,visible:document.visibilityState})")
                    assert screen['x']+screen['width']<=screen['availWidth']+2 and screen['y']+screen['height']<=screen['availHeight']+2,screen
                    if cast!='pixel':
                        page.locator('[data-character="'+cast+'"]').evaluate('e=>e.click()')
                        page.wait_for_function('c=>pixelPreview.getMotion().character===c',arg=cast)
                    H['unlock'](page)
                    data=page.evaluate(SAMPLE);data['actualScreen']=screen;report['cases'][cast]=data
                    rows=data['rows'];trace=data['trace'];positive=next(x for x in rows if (x['displacement'] or 0)>0)
                    assert len(trace)==1 and trace[0]['disposition']=='played'
                    d=positive['now']-trace[0]['scheduledMs'];data['scheduledToFirstPositivePressureMs']=d
                    first_sound=next(x for x in rows if x['rms']>.0001);data['scheduledToFirstSampledOutputMs']=first_sound['now']-trace[0]['scheduledMs']
                    assert abs(d)<=80 and positive['owner']=='right' and all(x['visible']=='visible' for x in rows)
                    assert any(x['owner']=='right' and x['displacement']==0 and not x['played'] for x in rows)
                    assert data['atStop'] and data['atStop']['played']==trace[0]['id']
                    assert data['atStop']['grip']>positive['grip'] and data['atStop']['displacement']>positive['displacement']
                    assert data['atStop']['active']>0 and data['after']['sound']['active']==0 and data['after']['rms']<1e-7
                    assert data['factsBefore']==data['factsAfter'] and not data['after']['prop'] and not data['after']['native']
                    assert data['captureRetired'] and data['meterClosed']
                except Exception:
                    report['failed'][cast]=traceback.format_exc()
                finally:
                    page.close();save();print(cast,report['failed'].get(cast,'ok'),flush=True)
        finally:browser.close()
    report['utcEnd']=H['utc']();report['sourceStable']=H['verify_sources']()==hashes;save()
    if not report['sourceStable'] or report['errors'] or report['failed']:raise SystemExit(1)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('out',type=Path);main(parser.parse_args().out)
