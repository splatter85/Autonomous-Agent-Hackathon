// Worker answer qualification. Native mode uses an ordinary decoded deck and
// scheduler. Matched Studio controls isolate the canonical cue in the browser
// test harness while exercising the same receiving, writing and contact rigs.
import assert from 'node:assert/strict';
import path from 'node:path';
import { readFile, rename } from 'node:fs/promises';
import { setup } from './polish-a-review-browser.mjs';
import { destination, checkSources, save, sha } from './polish-i2-checks.mjs';

const [dir, pin, mode = 'all'] = process.argv.slice(2);
assert.ok(['all', 'native', 'matched'].includes(mode));
const out = await destination(dir, pin);
const viewport = { width: 1536, height: 1000 };
const host = await setup({ headed: true });
const report = { passed: false, mode, pin, headed: true, browser: host.browser.version(), viewport,
  driver: sha(await readFile(new URL(import.meta.url))), native: null, matched: [],
  controlledMethod: 'Paired actual Studio work cycles on the same controlled timeline. Answer page only: a QA module route supplies the production sampleWorkerCue to the production sampleSeatedGroove during physically landed writing. Control page: unmodified normal groove. Capture coordinates are native CSS pixels. These four paired tests do not establish ordinary admission.' };

// Passive reads of the painted hands, shoulder joints, pen-tip and paper face.
function measure() {
  const api = window.pixelPreview, svg = document.querySelector('#workstation');
  const motion = api.getMotion(), sensory = api.getSensory(), score = api.getMusicPerformance();
  const ct = el => el?.getScreenCTM();
  const values = m => m ? [m.a, m.b, m.c, m.d, m.e, m.f] : null;
  const joint = (point, m) => {
    const p = new DOMPoint(point.x, point.y).matrixTransform(m);
    return { x: p.x, y: p.y };
  };
  const mat = ct(svg), anchors = api.getAnchors(), joints = {}, hands = {};
  for (const side of ['left','right']) {
    for (const key of ['Shoulder','Elbow','Wrist','Grip']) joints[side + key] = joint(anchors[side + key],mat);
    const hand = svg.querySelector('[data-grip-origin="' + side + '"]') ?? svg.querySelector('[data-pixel-part="' + side + '-hand"]');
    hands[side] = values(ct(hand));
  }
  const pen = svg.querySelector('[data-prop="pen"]'), paper = svg.querySelector('[data-prop="active-paper"]');
  const face = paper.querySelector('[data-paper-shape="flat"] > path:nth-of-type(2)');
  const nib = new DOMPoint(0,0).matrixTransform(ct(pen)), onSheet = nib.matrixTransform(ct(paper).inverse());
  return { phase: motion.phase, time: sensory.animationTime, penDown: sensory.penDown, heldPen: !!motion.held.pen,
    touchesFace: !!face && face.isPointInFill(nib.matrixTransform(ct(face).inverse())),
    ink: (paper.querySelector('[data-paper-shape="flat"] > path[stroke="#365c61"]')?.getAttribute('d')?.match(/L/g) || []).length, joints, hands, pen: values(ct(pen)), paper: values(ct(paper)),
    nib: [onSheet.x,onSheet.y], cue: score.workerCue ?? null, testCue: window.__i2Applied ?? null,
    worker: score.worker, score: { beat: score.scoreBeat, id: score.variation, synthetic: score.synthetic, deckId: score.deckId },
    deck: api.dj.getPerformancePlayback(), work: motion.character, source: api.getObservation()?.phase ?? 'local demonstration' };
}

function pulseWave() {
  const rate = 12000, frames = rate * 120, period = 60 / 117;
  const wav = Buffer.alloc(44 + 2 * frames);
  wav.write('RIFF'); wav.writeUInt32LE(wav.length - 8, 4); wav.write('WAVEfmt ', 8);
  wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(rate, 24); wav.writeUInt32LE(rate * 2, 28); wav.writeUInt16LE(2,32);
  wav.writeUInt16LE(16,34); wav.write('data',36); wav.writeUInt32LE(frames * 2,40);
  for (let i=0; i<frames; i++) {
    const t=i/rate, b=Math.floor((t-.173)/period), age=b<0?10:t-.173-b*period, hat=age-period/2;
    const kick=.64*Math.exp(-age*24)*Math.sin(2*Math.PI*68*age);
    const off=hat<0?0:.072*Math.exp(-hat*44)*Math.sin(2*Math.PI*1700*t);
    const pad=.043*Math.sin(2*Math.PI*220*t)+.027*Math.sin(2*Math.PI*329*t);
    wav.writeInt16LE(Math.round(32767*(kick+off+pad)),44+2*i);
  }
  return wav;
}
async function nativeWriting() {
  const wav=pulseWave(), track='worker-answer-pulse', seed=(61+.25)/4294967295;
  const config={version:1,tracks:[{id:track,label:'Authored 117 BPM pulse',src:'music/worker-answer.wav'}],
    groups:{calm:[track],ramp:[track],high:[track]},'boy-band':{tracks:[track],during:['calm','ramp','high']}};
  const { page, context }=await host.pageFor('current',{viewport,controlled:false,seed,randomSequence:false,
    recordVideo:{dir:out,size:viewport}});
  const video=page.video();
  const record=report.native={ track, appSeed:61, sha256:sha(wav), durationSeconds:120, confidenceMinimum:.72,
    clock:'Actual dominant Web Audio source, 117 BPM authored pulse, 0.173 s onset. Headed Chromium, muted physical output.',
    samples:[], peaks:{}, landedRampSamples:{left:0,right:0} };
  try {
    await page.route('**/observation-source.json',r=>r.fulfill({json:{enabled:false}}));
    await page.route('**/automatic-dj.config.json',r=>r.fulfill({json:config}));
    await page.route('**/music/worker-answer.wav',r=>r.fulfill({contentType:'audio/wav',body:wav}));
    await page.reload({waitUntil:'networkidle'});
    await page.waitForFunction(()=>!!window.pixelPreview);
    await page.evaluate(()=>{
      for(const [id,enabled] of [['auto-rotate',false],['idle-motion',false],['office-life',false],['atmosphere-enabled',false],['reduced-motion',false],['working-personality',true],['long-work',true]]) {
        const input=document.getElementById(id); input.checked=enabled; input.dispatchEvent(new Event('change',{bubbles:true}));
      }
      document.getElementById('outcome').value='local';
      const camera=document.getElementById('auto-cinematics');
      if(camera.getAttribute('aria-pressed')==='true') camera.click();
    });
    const volume=page.locator('#music-volume'); await volume.focus(); await volume.press('End');
    await page.waitForFunction(()=>pixelPreview.dj.getPerformancePlayback()?.confidence>=.72,null,{timeout:30000});
    await page.evaluate(()=>{document.getElementById('play-cycle').click();});
    // Observe two complete pen passes and enable normal office entertainment at
    // a time when both future answers should occur during landed writing. The
    // test never changes the occurrence, cue, beat, playback speed or work pose.
    record.admission=await page.evaluate(()=>new Promise((resolve,reject)=>{
      const starts=[],ends=[],start=performance.now(); let previous=false;
      function tick(now){
        const p=pixelPreview.dj.getPerformancePlayback(), motion=pixelPreview.getMotion();
        const writing=pixelPreview.getSensory().penDown&&!!motion.held.pen&&motion.phase.startsWith('Writing');
        if(writing&&!previous)starts.push(now);
        if(!writing&&previous)ends.push(now);
        previous=writing;
        if(starts.length>=2&&ends.length>=1&&p?.confidence>=.72){
          const gap=starts.at(-1)-starts.at(-2), length=ends[0]-starts[0], beatMs=60000/p.bpm;
          const firstBeat=Math.ceil(p.beat+6550/beatMs);
          const left=now+(firstBeat+10.2-p.beat)*beatMs, right=now+(firstBeat+12.5-p.beat)*beatMs;
          for(let future=1;future<=4;future++){
            const land=starts.at(-1)+gap*future;
            if(left-land>280&&right-land<length-140){
              const enabled=document.getElementById('office-life');enabled.checked=true;
              enabled.dispatchEvent(new Event('change',{bubbles:true}));
              resolve({wall:now,measuredPassMs:gap,measuredLandedMs:length,estimatedLeftMs:left,estimatedRightMs:right,
                clockAtEnable:p,starts,ends});return;
            }
          }
        }
        if(now-start>65000){reject(Error('No observed writing window for both answers: '+JSON.stringify({starts,ends})));return;}
        requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }));
    const start=Date.now();let sampleCount=0;
    while(Date.now()-start<26000) {
      const row=await page.evaluate(measure);
      if(row.score.id||sampleCount++%8===0)record.samples.push({phase:row.phase,time:row.time,score:row.score,
        deck:row.deck?.beat,confidence:row.deck?.confidence,cue:row.cue,worker:row.worker,penDown:row.penDown,
        held:row.heldPen,ink:row.ink,touchesFace:row.touchesFace,nib:row.nib});
      if(row.cue?.amount>.24 && row.penDown && row.heldPen && row.touchesFace && row.ink>0) {
        const side=row.cue.side;
        assert.equal(row.score.id,'worker-answer');assert.equal(row.score.synthetic,false);
        assert.equal(row.deck.trackId,track);assert.equal(row.deck.deckId,row.score.deckId);
        assert.ok(row.deck.confidence>=.72);
        // A newly landed nib enables the normal 350 ms work-groove ramp. Keep
        // the zero-lift observation and wait for a genuinely rendered answer.
        const lift=side+'ShoulderLift', previous=record.peaks[side];
        if(row.worker[lift]<=0)record.landedRampSamples[side]++;
        else if(!previous || previous.worker[lift]<row.worker[lift])record.peaks[side]=row;
      }
      if(row.score.beat>=16&&record.peaks.left&&record.peaks.right)break;
      await page.waitForTimeout(25);
    }
    assert.ok(record.peaks.left&&record.peaks.right,'The actual ordinary source must produce both answered shoulders during landed writing.');
    await page.evaluate(()=>document.getElementById('stop-cycle').click());
    assert.equal(await page.evaluate(()=>document.querySelectorAll('[data-music-performance]').length),0);
  } finally {
    await context.close();
    const tmp=await video.path();await rename(tmp,path.join(out,'ordinary-worker-answer.webm'));
    record.film={file:'ordinary-worker-answer.webm',sha256:sha(await readFile(path.join(out,'ordinary-worker-answer.webm')))};
    await save(out,'worker-review.json',report);
  }
}

const shim=`
export {liftShoulderKeepingWrist,linkRotation} from './worker-groove.mjs?matched-original';
import {sampleSeatedGroove as sample} from './worker-groove.mjs?matched-original';
import {sampleWorkerCue} from './performance-variations.mjs';
let firstBeat=null;
export function sampleSeatedGroove(p, options={}) {
  const writing=options.enabled&&options.working&&p?.playing&&Number.isFinite(p.beat);
  if(writing&&firstBeat===null) firstBeat=p.beat;
  const cue=writing?sampleWorkerCue({variation:'worker-answer'},9.55+(p.beat-firstBeat)):null;
  window.__i2Applied=cue;
  return sample(p,{...options,cue});
}
`;
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const maxDiff=(a,b)=>Math.max(...a.map((v,i)=>Math.abs(v-b[i])));
const advance=(page,ms)=>page.evaluate(ms=>__advance(ms,16,true),ms);
async function matched(character) {
  const pair=[];
  try {
    for(const label of ['answer','control']){
      const tab=await host.pageFor('current',{entry:'index.html?studio=1',controlled:true,seed:.5,viewport});
      pair.push(tab);
      if(label==='answer')await tab.page.route('**/worker-groove.mjs',r=>r.fulfill({contentType:'text/javascript',body:shim}));
      await tab.page.reload({waitUntil:'networkidle'});
      await tab.page.waitForFunction(()=>window.visualizerStudio?.status().ready);
      await tab.page.evaluate(character=>{window.__writingRun=visualizerStudio.run('dance.worker-working',
        {character,room:'bright',sound:false,speed:1});},character);
      await tab.page.waitForFunction(()=>!visualizerStudio.status().phase.startsWith('Loading'),null,{polling:30});
      await tab.page.waitForLoadState('networkidle');
    }
    const pages=pair.map(t=>t.page);
    const step=ms=>Promise.all(pages.map(p=>advance(p,ms)));
    await step(12000);
    const row={character,peaks:{},samples:[],maxHandMatrix:0,maxPropMatrix:0,maxWristOrGrip:0,maxLinkLength:0,maxNibOnSheet:0};
    report.matched.push(row);
    for(let i=0;i<460;i++){
      await step(52);
      const [on,off]=await Promise.all(pages.map(p=>p.evaluate(measure)));
      assert.equal(on.phase,off.phase);assert.ok(Math.abs(on.time-off.time)<.00001);
      if(!on.testCue||on.testCue.amount<=.1)continue;
      assert.ok(on.penDown&&off.penDown&&on.heldPen&&off.heldPen&&on.touchesFace&&off.touchesFace&&on.ink&&off.ink);
      const side=on.testCue.side, joint=key=>distance(on.joints[key],off.joints[key]);
      row.maxNibOnSheet=Math.max(row.maxNibOnSheet,maxDiff(on.nib,off.nib));
      for(const limb of ['left','right']){
        row.maxHandMatrix=Math.max(row.maxHandMatrix,maxDiff(on.hands[limb],off.hands[limb]));
        row.maxWristOrGrip=Math.max(row.maxWristOrGrip,joint(limb+'Wrist'),joint(limb+'Grip'));
        for(const [a,b] of [['Shoulder','Elbow'],['Elbow','Wrist']]){
          row.maxLinkLength=Math.max(row.maxLinkLength,Math.abs(distance(on.joints[limb+a],on.joints[limb+b])-distance(off.joints[limb+a],off.joints[limb+b])));
        }
      }
      row.maxPropMatrix=Math.max(row.maxPropMatrix,maxDiff(on.pen,off.pen),maxDiff(on.paper,off.paper));
      const detail={time:on.time,phase:on.phase,side,amount:on.testCue.amount,ink:on.ink,nib:on.nib,
        shoulderShift:joint(side+'Shoulder'),elbowShift:joint(side+'Elbow'),on:on.worker,off:off.worker};
      row.samples.push(detail);
      if(!row.peaks[side]||row.peaks[side].shoulderShift<detail.shoulderShift){
        row.peaks[side]={...detail,onHands:on.hands,offHands:off.hands,onPen:on.pen,offPen:off.pen,onPaper:on.paper,offPaper:off.paper};
      }
      if(row.peaks.left&&row.peaks.right&&on.testCue.side==='right'&&on.testCue.amount>.9&&row.peaks.right.shoulderShift>.15) break;
    }
    assert.ok(row.peaks.left?.shoulderShift>.15&&row.peaks.right?.shoulderShift>.15,'Both answered bearings must separate from baseline on '+character);
    for(const k of ['maxHandMatrix','maxPropMatrix','maxWristOrGrip','maxNibOnSheet'])assert.ok(row[k]<.05,character+' '+k+' '+row[k]);
    assert.ok(row.maxLinkLength<.08);
    await save(out,'worker-review.json',report);
  } finally { for(const t of pair)await t.context.close(); }
}
try {
  if(mode!=='matched')await nativeWriting();
  if(mode!=='native') {
    report.controlledShimSha256=sha(shim);
    for(const character of ['pixel','nexus','atlas','aureus'])await matched(character);
  }
  report.source=checkSources(host.sources.current,pin);
  assert.deepEqual(host.errors,[]);report.passed=true;
} catch(error) { report.failure=error.stack; throw error; }
finally { report.servedSha256=host.sources.current;await save(out,'worker-review.json',report);await host.close(); }
