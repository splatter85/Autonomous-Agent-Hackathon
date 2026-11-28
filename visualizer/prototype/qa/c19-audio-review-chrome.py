"""C19 focused effects-ownership and DJ tail probes against installed Chrome."""
import hashlib
import json
import os
import runpy
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'
URL = os.environ.get('C19_AUDIO_URL', 'http://127.0.0.1:55919/prototype/')
OUT = ROOT / 'evidence' / 'c19' / 'audio'
CLOCK = runpy.run_path(str(ROOT / 'qa' / 'c18-audio-chrome.py'))['CLOCK']


def observed_idle_exit(page):
    fixture = runpy.run_path(str(ROOT / 'qa' / 'c16-recovery-fixture-chrome.py'))
    publish = fixture['publication']
    idle = publish(10, phase='idle', ttl=240)
    idle['packets'][0]['facts']['activity']['item'] = None
    idle['packets'][0]['facts']['workerQueue']['pending'] = []
    endpoint = '/c19-audio-observed-fixture.json'
    fixture_state = {'ready': False, 'before': None}

    def serve_cut(route):
        if not fixture_state['ready'] or fixture_state['before'] is not None:
            route.fulfill(json=idle if fixture_state['before'] is None else fixture_state['working'])
            return
        fixture_state['before'] = page.evaluate("""async () => {
          await advance(8);
          const cue=pixelPreview.sound.trace().find(e=>e.name==='hum'&&e.disposition==='played');
          return {cue, audio:pixelPreview.sound.snapshot(), now:performance.now()};
        }""")
        fixture_state['working'] = publish(11, phase='working', ttl=240)
        route.fulfill(json=fixture_state['working'])

    page.add_init_script(CLOCK)
    page.route('**/observation-source.json', lambda route: route.fulfill(json={
        'enabled': True, 'endpoint': endpoint, 'provenance': 'fixture',
        'producer': 'c16-browser-fixture', 'version': 2, 'scope': fixture['SCOPE']
    }))
    page.route('**' + endpoint, serve_cut)
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_function('window.pixelPreview?.getIdle().eligible', polling=30)
    page.evaluate("""async () => {
      document.querySelector('#office-life').checked=false;
      document.querySelector('#idle-motion').checked=true;
      await advance(684);
      window.observeAudioExit=undefined;
      const observer=new MutationObserver(()=>{
        if(pixelPreview.getObservation()?.phase!=='working')return;
        window.observeAudioExit={active:pixelPreview.sound.snapshot().active,now:performance.now()};
        observer.disconnect();
      });
      observer.observe(document.querySelector('#source-mode'),{childList:true});
    }""")
    page.locator('#sound-toggle').focus()
    page.keyboard.press('Enter')
    page.wait_for_function("pixelPreview.sound.snapshot().context==='running'", polling=30)
    fixture_state['ready'] = True
    page.wait_for_function('!!window.observeAudioExit', polling=30, timeout=8500)
    after = page.evaluate("""async () => {
      await frame();
      return {...window.observeAudioExit,afterFrame:pixelPreview.sound.snapshot().active,
        eligible:pixelPreview.getIdle().eligible, phase:pixelPreview.getObservation().phase};
    }""")
    before = fixture_state['before']
    assert before.get('cue') and before['audio']['active'] == 1, before
    delay = after['now'] - before['cue']['scheduledMs']
    assert 0 <= delay < 500 and after['phase'] == 'working' and not after['eligible'], (delay, after)
    return {'before': before, 'after': after, 'cueToAcceptedCutMs': delay,
            'decorativeVoiceCancelled': after['afterFrame'] == 0}


def trimmed_late_handoff(page):
    return page.evaluate("""async () => {
      const {planHandoff}=await import('./automatic-dj-core.mjs');
      const {scheduleHandoff}=await import('./automatic-dj.mjs');
      async function render(withHandoff){
        const samples=44100, context=new OfflineAudioContext(1,Math.ceil(samples*4.4),samples);
        const buffer=context.createBuffer(1,samples*5,samples);
        const signal=buffer.getChannelData(0);
        for(let i=0;i<signal.length;i++)signal[i]=.24*Math.sin(i*2*Math.PI*400/samples);
        const source=context.createBufferSource(), gain=context.createGain();
        source.buffer=buffer;source.connect(gain).connect(context.destination);
        source.start(0);source.stop(4);
        gain.gain.setValueAtTime(1,3.78);gain.gain.linearRampToValueAtTime(0,4);
        const current={source,gain:gain.gain,nodes:[source,gain],track:{id:'trimmed'},startAt:0,endAt:4};
        const incoming={buffer:context.createBuffer(1,samples*4,samples),track:{id:'next'},in:0,out:4,group:'ramp'};
        const plan=planHandoff(current,incoming,3.965,true);
        if(withHandoff&&plan){
          scheduleHandoff(context,{input:context.destination},current,incoming,plan);
        }
        const pcm=(await context.startRendering()).getChannelData(0);
        const range=(start,end)=>Math.max(...pcm.slice(Math.floor(samples*start),Math.floor(samples*end)).map(Math.abs));
        return {plan,trimmedOut:current.endAt,postTrimPeak:range(4.03,4.12)};
      }
      const control=await render(false), planned=await render(true);
      if(control.postTrimPeak>1e-6)throw Error('Trim control is not silent');
      return {control,planned,trimmedAudioRemainedSilent:planned.postTrimPeak<1e-6};
    }""")


def intake_panning(page):
    page.add_init_script(CLOCK)
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_function('!!window.pixelPreview', polling=30)
    page.evaluate("""() => {
      window.intakePanRamps=[];
      const prototype=AudioContext.prototype,native=prototype.createStereoPanner;
      prototype.createStereoPanner=function(){
        const panner=native.call(this),param=panner.pan,ramps=[];
        const ramp=param.linearRampToValueAtTime;
        param.linearRampToValueAtTime=function(value,time){
          ramps.push({value,time});
          return ramp.call(this,value,time);
        };
        intakePanRamps.push(ramps);
        return panner;
      };
    }""")
    page.locator('#sound-toggle').focus()
    page.keyboard.press('Enter')
    page.wait_for_function("pixelPreview.sound.snapshot().context==='running'", polling=30)
    return page.evaluate("""async () => {
      document.querySelector('#preview-demo').click();
      let cue;
      for(let frameIndex=0;frameIndex<60&&!cue;frameIndex++){
        await frame();
        cue=pixelPreview.sound.trace().find(e=>e.name==='intake'&&e.disposition==='played');
      }
      if(!cue)throw Error('Primary demo did not emit its intake sound');
      const {anchors}=await fetch('./scene-calibration.json').then(result=>result.json());
      const route=anchors.intakeRoute;
      const lengths=route.slice(1).map(([x,y],index)=>Math.hypot(x-route[index][0],y-route[index][1]));
      const total=lengths.reduce((sum,step)=>sum+step,0);
      let distance=0;
      const expected=route.slice(1).map(([x],index)=>{
        distance+=lengths[index];
        return {value:(x-768)/768,time:cue.audioTime+1.63*distance/total};
      });
      const observed=intakePanRamps.find(ramps=>ramps.length);
      const matches=observed?.length===expected.length&&observed.every((ramp,index)=>
        Math.abs(ramp.time-expected[index].time)<1e-8&&Math.abs(ramp.value-expected[index].value)<1e-8);
      return {cue,expected,observed,matches};
    }""")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = ['app.js', 'sound.js', 'c18-idle.mjs', 'automatic-dj.mjs', 'automatic-dj-core.mjs',
             'motion.js', 'scene-calibration.json']
    hashes = lambda: {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files}
    report = {'sourceHashes': hashes(), 'harnessSha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'outputMuted': True, 'headed': True, 'errors': []}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=str(CHROME), headless=False, args=['--mute-audio'])
            try:
                report['browser'] = browser.version
                page = browser.new_page(reduced_motion='no-preference')
                page.on('pageerror', lambda error: report['errors'].append(str(error)))
                report['maintainedIdleExit'] = observed_idle_exit(page)
                report['lateTrimHandoff'] = trimmed_late_handoff(page)
                page.evaluate('pixelPreview.dispose()')
                page.close()
                page = browser.new_page(reduced_motion='no-preference')
                page.on('pageerror', lambda error: report['errors'].append(str(error)))
                report['intakePanning'] = intake_panning(page)
                page.evaluate('pixelPreview.dispose()')
            finally:
                browser.close()
    except Exception as error:
        report['errors'].append(repr(error))
        raise
    finally:
        report['stableSources'] = report['sourceHashes'] == hashes()
        path = OUT / os.environ.get('C19_AUDIO_RECEIPT', 'review-baseline.json')
        path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({name: report[name] for name in ('browser', 'maintainedIdleExit', 'lateTrimHandoff', 'intakePanning', 'stableSources', 'errors')}))
    if report['errors'] or not report['stableSources']:
        raise SystemExit(1)
    if os.environ.get('C19_AUDIO_EXPECT_REPAIRED') == '1':
        if not report['maintainedIdleExit']['decorativeVoiceCancelled']:
            raise SystemExit('A decorative voice survived loss of fresh idle')
        if not report['lateTrimHandoff']['trimmedAudioRemainedSilent']:
            raise SystemExit('The DJ reopened media beyond its trim')
        if not report['intakePanning']['matches']:
            raise SystemExit('The production intake omitted its registered stereo waypoints')


if __name__ == '__main__':
    main()
