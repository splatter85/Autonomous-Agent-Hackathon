# Run from any directory with Python Playwright and a current Chromium executable.
# Set DJ_PROOF_CHROME when Playwright's default Chromium isn't installed.
# The loopback fixture replaces the empty manifest and serves original generated
# tones from memory. It performs no write to the tracked config or assets.
import hashlib
import json
import math
import os
import struct
import threading
import wave
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(os.environ['DJ_PROOF_ROOT']) if 'DJ_PROOF_ROOT' in os.environ else Path(__file__).resolve().parent.parent
config = {"version": 1, "tracks": [], "groups": {}}
audio = {}
for group, bpm, hz in [('calm',120,87),('ramp',123,105),('high',124,129)]:
    rate, duration = 12000, 30
    data = BytesIO()
    with wave.open(data, 'wb') as wav:
        wav.setparams((1,2,rate,rate*duration,'NONE','not compressed'))
        w = bytearray()
        for i in range(rate*duration):
            t = i/rate
            p = t % (60/bpm)
            envelope = .55*min(1,p/.004)*math.exp(-p*31)*min(1,(.14-p)/.009) if p<.14 else 0
            sample = (.065+envelope)*math.sin(2*math.pi*hz*t)
            w += struct.pack('<h', int(32767*sample))
        wav.writeframes(w)
    audio['/music/'+group+'.wav'] = data.getvalue()
    config['groups'][group] = [group]
    config['tracks'].append({'id':group,'src':'music/'+group+'.wav','label':group,'timing':
      {'analysis':'measured-constant-grid-v1','confidence':.98,'bpm':bpm,'downbeat':0,'phraseBeats':8,'echoExit':True}})
html = b"""<!doctype html><input aria-label="Music volume" type="range" min="0" max="100" value="45">
<script type="module">
import {createAutomaticDj, scheduleHandoff} from './automatic-dj.mjs';
import {validateDjConfig, planHandoff} from './automatic-dj-core.mjs';
window.mono = 0;
window.reports = [];
window.dj = createAutomaticDj({now:()=>mono, tickInterval:50,
  onStatus:s=>reports.push(s),
  contextFactory:()=>{
    const ctx = window.musicContext = new AudioContext({sampleRate:44100});
    const analyser = window.analyser = ctx.createAnalyser();
    analyser.fftSize=1024;
    const nativeGain = ctx.createGain.bind(ctx);
    let num=0;
    ctx.createGain = () => {
      const node = nativeGain();
      if (++num===2) node.connect(analyser);
      return node;
    };
    return ctx;
  }});
const slider=document.querySelector('input');
slider.addEventListener('input', () => {
  dj.setVolume(slider.valueAsNumber/100); dj.unlock();
});
window.rms = () => {
  const samples = new Float32Array(analyser.fftSize);
  analyser.getFloatTimeDomainData(samples);
  return Math.sqrt(samples.reduce((sum,v)=>sum+v*v,0)/samples.length);
};
window.cut = (i,p,state='active') => dj.observe({version:1, scope:'test-fixture', sequence:i,
  mode:'demo', state, pending:p, ttlMs:60000});
window.render = async (echo=true, split=false) => {
  const parsed = validateDjConfig(await (await fetch('./automatic-dj.config.json')).json());
  const context = new OfflineAudioContext(split ? 2 : 1, 44100*21, 44100);
  const fetchDecode = async entry => context.decodeAudioData(await (await fetch(entry.src)).arrayBuffer());
  const fromTrack = parsed.groups.ramp[0], toTrack = parsed.groups.calm[0];
  const fromBuffer = await fetchDecode(fromTrack), toBuffer = await fetchDecode(toTrack);
  const fromConfig = {track:fromTrack, group:'ramp', startAt:0, endAt:30,
    rateSettledAt:0, buffer:fromBuffer, positionAt:t=>t};
  const to = {track:toTrack, group:'calm', buffer:toBuffer, in:0, out:30};
  const plan = planHandoff(fromConfig,to,11.9,true);
  if (!echo) plan.technique='beat-eq';
  const source = context.createBufferSource();
  source.buffer=fromBuffer;
  const bass=context.createBiquadFilter();
  bass.type='lowshelf';bass.frequency.value=175;
  const filter=context.createBiquadFilter();
  filter.type='lowpass'; filter.frequency.value=20000;filter.Q.value=.1;
  const gain=context.createGain();
  const bus=context.createGain();bus.gain.value=.56;
  source.connect(bass).connect(filter).connect(gain);
  if (split) {
    const merger = context.createChannelMerger(2);
    gain.connect(merger, 0, 0);
    bus.connect(merger, 0, 1);
    merger.connect(context.destination);
  } else {
    gain.connect(bus);
    bus.connect(context.destination);
  }
  source.start(0);
  scheduleHandoff(context,{input:bus},{...fromConfig,source,gain:gain.gain,
    bass:bass.gain, filter:filter.frequency,nodes:[source,bass,filter,gain]},to,plan);
  const output = await context.startRendering();
  const rendered = output.getChannelData(0);
  const rate=44100;
  if (split) {
    function impulseAt(samples, center) {
      let strongest = 0, position = 0;
      const low = Math.floor((center - .018) * rate), high = Math.floor((center + .023) * rate);
      for (let i = low; i < high; i += 15) {
        let energy = 0;
        for (let j = i; j < i + 240; j++) energy += samples[j] ** 2;
        if (energy > strongest) {
          strongest = energy;
          position = (i + 120) / rate;
        }
      }
      const quiet = Math.floor((center - .12) * rate);
      let baseline = 0;
      for (let j = quiet; j < quiet + 240; j++) baseline += samples[j] ** 2;
      if (strongest < Math.max(1e-6, baseline * 2)) throw new Error('No independently visible onset in the deck signal');
      return position;
    }
    const incoming = output.getChannelData(1);
    const residuals = [];
    for (const beat of [1, 2, 3, 4]) {
      const center = plan.at + beat * plan.beatSeconds;
      residuals.push((impulseAt(rendered, center) - impulseAt(incoming, center)) * 1000);
    }
    return residuals;
  }
  let peak=0, peakStep=0;
  for(let i=1;i<rendered.length;i++){
    peak=Math.max(peak,Math.abs(rendered[i]));
    peakStep=Math.max(peakStep,Math.abs(rendered[i]-rendered[i-1]));
  }
  function rmsSpan(from,to){
    let sum=0,n=0;
    for(let i=Math.floor(from*rate);i<Math.min(rendered.length,to*rate);i++){sum+=rendered[i]**2;n++}
    return Math.sqrt(sum/n);
  }
  const end=plan.at+plan.duration;
  const delay=.75*plan.beatSeconds;
  return {plan, peak, peakStep, overlap:rmsSpan(plan.at+.2,plan.at+plan.duration-.2),
    credibleTail:rmsSpan(end+delay*.35,end+delay*.55), afterTail:rmsSpan(end+plan.beatSeconds*2,end+plan.beatSeconds*2.18)};
};
dj.start();
</script>"""

class Server(SimpleHTTPRequestHandler):
    def log_message(self, _message, *_args): pass
    def do_GET(self):
        special = {'/': (html,'text/html'), '/automatic-dj.config.json': (json.dumps(config).encode(),'application/json')}
        if self.path in audio: special[self.path] = (audio[self.path], 'audio/wav')
        if self.path in special:
            body, mime = special[self.path]
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else: super().do_GET()

server = ThreadingHTTPServer(('127.0.0.1',0),partial(Server,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base = 'http://127.0.0.1:'+str(server.server_port)
with sync_playwright() as play:
    browser = play.chromium.launch(executable_path=os.environ.get('DJ_PROOF_CHROME'),headless=True,
      ignore_default_args=['--mute-audio','--disable-background-timer-throttling','--disable-renderer-backgrounding',
        '--disable-backgrounding-occluded-windows'])
    profile = browser.new_context()
    profile.add_init_script("localStorage.setItem('operator-workshop.music-volume.v1','.45')")
    errors = []
    a = profile.new_page()
    a.on('pageerror', lambda event: errors.append(str(event)))
    a.goto(base)
    a.wait_for_function("window.dj?.getState().status==='permission'")
    denied = a.evaluate("dj.getState()")
    a.locator('input').press('ArrowRight')
    a.wait_for_function("dj.getState().status==='playing'")
    a.wait_for_function("rms()>.018")
    volume = a.evaluate("dj.getVolume()")
    assert volume == .46
    before = a.evaluate("rms()")
    b = profile.new_page()
    b.on('pageerror', lambda event: errors.append(str(event)))
    b.goto(base)
    b.locator('input').press('ArrowRight')
    b.wait_for_function("dj.getState().status==='other'")
    assert b.evaluate("rms()") == 0
    assert a.evaluate("dj.getState().ownsPlayback")
    a.evaluate("cut(1,1); mono=8500")
    a.wait_for_function("dj.getState().planned?.technique==='beat-eq'", timeout=13000,polling=100)
    planned = a.evaluate("dj.getState().planned")
    a.wait_for_function("musicContext.currentTime>dj.getState().planned.startsAt+.2", timeout=17000,polling=100)
    before_zero = a.evaluate('musicContext.currentTime')
    a.locator('input').press('Home')
    a.wait_for_function("rms()<1e-7", polling=10)
    zero_elapsed = a.evaluate('musicContext.currentTime') - before_zero
    assert zero_elapsed < .25
    a.wait_for_function("!dj.getState().ownsPlayback")
    b.wait_for_function("dj.getState().status==='playing'")
    b.wait_for_function("rms()>.018")
    after = b.evaluate("rms()")
    dry = a.evaluate("render()")
    no_echo = a.evaluate("render(false)")
    beat_residuals = a.evaluate("render(false,true)")
    assert max(map(abs, beat_residuals)) < 20, beat_residuals
    assert abs(dry['credibleTail'] - no_echo['credibleTail']) > .0001
    assert abs(dry['afterTail'] - no_echo['afterTail']) < 1e-6
    assert dry['plan']['technique']=='beat-eq-echo'
    assert .05<dry['peak']<.8 and dry['peakStep']<.05 and dry['overlap']>.02, dry
    assert not errors
    print(json.dumps({"browser":browser.version,"denied":denied['status'],"ownerVolume":volume,
      "preMixRms":before,"secondaryInitialRms":0,"recoveredSecondOwnerRms":after,"mutedRms":a.evaluate("rms()"),
      "zeroElapsed":zero_elapsed,"liveHandoff":planned,"offline":dry,"noEcho":no_echo,"beatResidualMs":beat_residuals,"errors":errors,"sha256":{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ('automatic-dj.mjs','automatic-dj-core.mjs','automatic-dj.config.json','automatic-dj.test.mjs')}},indent=2))
