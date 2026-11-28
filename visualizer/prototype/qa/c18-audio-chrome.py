"""Measure C18 idle contacts and the enabled effects graph in muted, installed Chrome."""
import argparse
import hashlib
import json
import os
import runpy
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(os.environ['PROGRAMFILES']) / 'Google/Chrome/Application/chrome.exe'

# Drive only the presentation RAF. The native audio clock, analyser and wall clock stay real.
CLOCK = """(() => {
  let now=0, serial=0;
  const pending=new Map();
  window.requestAnimationFrame=fn=>{pending.set(++serial,fn);return serial;};
  window.cancelAnimationFrame=id=>pending.delete(id);
  window.frame=async()=>{
    now+=32;
    for(const [id,fn] of [...pending]) if(pending.delete(id)) fn(now);
    await Promise.resolve();await Promise.resolve();
  };
  window.advance=async count=>{
    for(let i=0;i<count;i++){await frame();if(i%16===0)await new Promise(resolve=>setTimeout(resolve,0));}
  };
})();"""

def check(value, message):
    if not value:
        raise AssertionError(message)

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def exercise(page, url, frames, contacts_only=False):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script(CLOCK)
    page.goto(url, wait_until='networkidle')
    page.wait_for_function('!!window.pixelPreview', polling=50)
    page.evaluate("""() => {
      document.querySelector('#auto-rotate').checked=false;
      document.querySelector('#office-life').checked=false;
      document.querySelector('#idle-motion').checked=true;
      document.querySelector('#reduced-motion').checked=true;
      document.querySelector('#long-work').checked=false;
      document.querySelector('#outcome').value='local';
      document.querySelector('#play-cycle').click();
    }""")
    for _ in range(70):
        page.evaluate('advance(32)')
        if not page.evaluate('pixelPreview.getMotion().busy'):
            break
    check(page.evaluate("pixelPreview.getState().phase==='idle' && pixelPreview.getIdle().eligible"),
          'Expected explicitly idle demo Worker after local completion')
    page.evaluate("""() => {const box=document.querySelector('#reduced-motion');box.checked=false;
      box.dispatchEvent(new Event('change'));}""")
    page.evaluate('advance(1)')
    facts = page.evaluate('JSON.stringify(pixelPreview.getState())')
    page.evaluate('advance(350)')
    check('Chin in hand' in page.evaluate('pixelPreview.getMotion().phase'), 'Expected Pixel chin rest')
    page.locator('#workstation').screenshot(path=frames/'pixel-chin.png')
    page.evaluate('advance(698)')
    check(page.evaluate('pixelPreview.getIdle().ownsPen'), 'Idle hand did not acquire the desk pen')
    # Genuine keyboard action unlocks Web Audio while the visual clock is parked.
    page.locator('#sound-toggle').focus()
    page.keyboard.press('Enter')
    page.wait_for_function("pixelPreview.sound.snapshot().context==='running'", polling=50)
    page.evaluate("""async () => {
      const capture=pixelPreview.sound.createCaptureStream();
      if(!capture) throw Error('Could not tap the real effects graph');
      const ctx=new AudioContext(),analyser=ctx.createAnalyser(),silent=ctx.createGain();
      const input=ctx.createMediaStreamSource(capture.stream);
      analyser.fftSize=2048;silent.gain.value=0;
      input.connect(analyser);analyser.connect(silent);silent.connect(ctx.destination);
      await ctx.resume();
      const samples=new Float32Array(analyser.fftSize);
      const meter=window.meter={peak:0};
      const interval=setInterval(()=>{
        analyser.getFloatTimeDomainData(samples);
        for(const sample of samples)meter.peak=Math.max(meter.peak,Math.abs(sample));
      },5);
      window.closeMeter=async()=>{clearInterval(interval);input.disconnect();silent.disconnect();
        analyser.disconnect();capture.release();await ctx.close();};
    }""")
    page.wait_for_timeout(140)
    contacts = []
    for index in range(3):
        # Stop on the first rendered frame which requested this exact contact.
        contact = page.evaluate("""async index=>{
          for(let i=0;i<90;i++){
            await frame();
            const taps=pixelPreview.sound.trace().filter(e=>e.name==='pen-tap');
            if(taps.length<=index)continue;
            const row=taps[index], svg=document.querySelector('#workstation');
            const pen=svg.querySelector('[data-prop="pen"]');
            const at=new DOMPoint(0,0).matrixTransform(pen.getScreenCTM()).matrixTransform(svg.getScreenCTM().inverse());
            const distance=Math.hypot(at.x-775,at.y-607);
            const duplicate=pixelPreview.sound.cue('pen-tap',{id:row.id,epoch:row.epoch});
            return {row,point:[at.x,at.y],distance,duplicate,owner:pen.parentNode.getAttribute('data-grip-layer')};
          }
          throw Error('Missed idle pen tap '+index);
        }""", index)
        check(contact['row']['disposition']=='played' and not contact['duplicate'], f'Invalid contact disposition {contact}')
        check(contact['owner']=='right' and contact['distance']<=2.1, f'Visible pen missed tabletop target {contact}')
        check(0 <= contact['row']['scheduledMs']-contact['row']['visualMs'] < 120, f'Scheduling outlier {contact}')
        contacts.append(contact)
        if index==0:
            page.locator('#workstation').screenshot(path=frames/'pixel-tap.png')
        # Keep the separate audio clock honest when accelerating time between taps.
        page.wait_for_timeout(335)
    peak = page.evaluate('meter.peak')
    check(peak>.0002, f'Silent graph at registered contacts ({peak})')
    check(len({c['row']['id'] for c in contacts})==3, 'Tap identities repeated')

    if contacts_only:
        page.evaluate('closeMeter()')
        check(not errors, errors)
        return {'contacts':contacts,'audioPeak':peak,'errors':errors}

    # Test the optional-effect budget and cancellation alongside a normal desk voice.
    boundary = page.evaluate("""()=>{
      const s=pixelPreview.sound,epoch=s.snapshot().epoch;
      const emit=(name,id,extra={})=>s.cue(name,{id,epoch,...extra});
      const thought=emit('hum','qa-thought');
      const crowded=emit('fireworks','qa-crowded');
      const paper=emit('roll','qa-paper');
      s.cancelDecorative();
      const active=s.snapshot().active;
      const reduced=emit('wake-alarm','qa-reduced',{reduced:true});
      s.cancel();
      return {thought,crowded,paper,active,reduced,stopped:s.snapshot().active};
    }""")
    check(boundary==dict(thought=True,crowded=False,paper=True,active=1,reduced=False,stopped=0), boundary)
    page.evaluate("""() => {const box=document.querySelector('#reduced-motion');box.checked=true;
      box.dispatchEvent(new Event('change'));}""")
    parked = page.evaluate("""()=>({owns:pixelPreview.getIdle().ownsPen,pen:pixelPreview.getMotion().props.pen,
        hand:document.querySelector('[data-prop="pen"]').parentNode.getAttribute('data-grip-layer')})""")
    check(not parked['owns'] and parked['hand'] is None and parked['pen']['x']==816 and parked['pen']['y']==634, parked)
    check(page.evaluate('JSON.stringify(pixelPreview.getState())')==facts, 'Decorative cues altered work facts')
    page.evaluate('closeMeter()')
    check(not errors, errors)
    return {'contacts':contacts,'audioPeak':peak,'voiceBoundary':boundary,'parked':parked,'errors':errors}

def observed_boundary(page, url):
    # Reuse the maintained C16 fixture envelope. Intercept only this isolated
    # page's requests, without touching the production source configuration.
    fixture=runpy.run_path(str(ROOT/'qa'/'c16-recovery-fixture-chrome.py'))
    publication=fixture['publication']
    scope=fixture['SCOPE']
    endpoint='/c18-idle-fixture.json'
    source={'enabled':True,'endpoint':endpoint,'provenance':'fixture',
            'producer':'c16-browser-fixture','version':2,'scope':scope}
    current=publication(10,phase='idle',ttl=240)
    facts=current['packets'][0]['facts']
    facts['activity']['item']=None
    facts['workerQueue']['pending']=[]
    cut=[current]
    page.route('**/prototype/observation-source.json',lambda route:route.fulfill(json=source))
    page.route('**'+endpoint,lambda route:route.fulfill(json=cut[0]))
    page.add_init_script(CLOCK)
    page.goto(url,wait_until='networkidle')
    page.wait_for_function("window.pixelPreview?.getIdle().eligible",polling=50,timeout=9000)
    page.evaluate("""()=>{document.querySelector('#idle-motion').checked=true;
      document.querySelector('#office-life').checked=false;}""")
    page.evaluate('advance(1060)')
    check(page.evaluate('pixelPreview.getIdle().ownsPen'), 'Fresh explicit fixture idle did not acquire pen')
    fresh=page.evaluate("pixelPreview.getObservation().phase")
    cut[0]=publication(11,valid=False,ttl=240)
    page.wait_for_function("document.querySelector('#source-mode').textContent.includes('Last known')",polling=50,timeout=9000)
    page.evaluate('advance(3)')
    stale=page.evaluate("({owns:pixelPreview.getIdle().ownsPen,eligible:pixelPreview.getIdle().eligible,pen:pixelPreview.getMotion().props.pen})")
    check(not stale['owns'] and not stale['eligible'] and stale['pen']['x']==816, stale)
    cut[0]=publication(12,phase='reviewing',ttl=240)
    page.wait_for_function("pixelPreview.getObservation().phase==='reviewing' && document.querySelector('#source-mode').textContent.includes('Current')",polling=50,timeout=9000)
    page.evaluate('advance(1060)')
    check(not page.evaluate('pixelPreview.getIdle().ownsPen || pixelPreview.getIdle().eligible'),
          'Reviewing fixture entered idle')
    page.evaluate('pixelPreview.dispose()')
    return {'provenance':'loopback-fixture','freshPhase':fresh,'staleInterrupted':stale,'reviewingSuppressed':True}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--contacts-only',action='store_true')
    args=parser.parse_args()
    frames=args.out.parent
    frames.mkdir(parents=True,exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT.parent))) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser=playwright.chromium.launch(executable_path=str(CHROME),headless=False,args=['--mute-audio'])
                try:
                    context=browser.new_context(viewport={'width':1440,'height':960},reduced_motion='no-preference')
                    try:
                        url=f'http://127.0.0.1:{server.server_port}/prototype/'
                        page=context.new_page()
                        report=exercise(page,url,frames,args.contacts_only)
                        page.close()
                        if not args.contacts_only:
                            report['observations']=observed_boundary(context.new_page(),url)
                    finally:
                        context.close()
                    report['browser']=browser.version
                finally:
                    browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)
    report['sha256']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                      for name in ['app.js','c18-idle.mjs','sound.js','qa/c18-audio-chrome.py']}
    report['frames']=['pixel-chin.png','pixel-tap.png']
    args.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'taps':len(report['contacts']),'peak':report['audioPeak'],
                      'maximumContactError':max(c['distance'] for c in report['contacts']),'browser':report['browser']}))

if __name__=='__main__':
    main()
