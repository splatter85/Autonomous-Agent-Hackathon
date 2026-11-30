// Exercise the ordinary viewer, actual Web Audio deck, and authored source polling on private loopback.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {installDanceWitness} from './polish-i-render-observation.mjs';

const [destination, ...selected] = process.argv.slice(2);
if (!destination) throw Error('Pass an empty evidence directory and optional interruption names.');
const modes = selected.length ? selected : ['source-intake','mute','audio-suspend','natural-end','room-change','stop'];
assert.ok(modes.every(x => ['source-intake','mute','audio-suspend','natural-end','room-change','stop','worker-sway'].includes(x)));
const out = path.resolve(destination);
await mkdir(out, {recursive: true});
assert.deepEqual(await readdir(out), []);
const hz = 12000, seconds = 58, bpm = 117, firstHit = .173, period = 60 / bpm;
const wave = Buffer.alloc(44 + hz * seconds * 2);
wave.write('RIFF'); wave.writeUInt32LE(wave.length - 8, 4); wave.write('WAVEfmt ', 8);
wave.writeUInt32LE(16, 16); wave.writeUInt16LE(1, 20); wave.writeUInt16LE(1, 22);
wave.writeUInt32LE(hz, 24); wave.writeUInt32LE(hz * 2, 28); wave.writeUInt16LE(2, 32);
wave.writeUInt16LE(16, 34); wave.write('data', 36); wave.writeUInt32LE(wave.length - 44, 40);
for (let i = 0; i < seconds * hz; i++) {
  const t = i / hz, beat = Math.floor((t - firstHit) / period), age = beat < 0 ? 10 : t - firstHit - beat * period;
  const kick = .64 * Math.exp(-age * 24) * Math.sin(2 * Math.PI * 68 * age);
  const offbeatAge = age - period / 2;
  const hat = offbeatAge < 0 ? 0 : .072 * Math.exp(-offbeatAge * 44) * Math.sin(2 * Math.PI * 1700 * t);
  const pad = .043 * Math.sin(2 * Math.PI * 220 * t) + .027 * Math.sin(2 * Math.PI * 329 * t);
  wave.writeInt16LE(Math.round(32767 * (kick + hat + pad)), 44 + i * 2);
}
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const host = await setup();
const results = [], errors = [];
const pageErrors=()=>host.errors.filter(message=>!/^404 http:\/\/127\.0\.0\.1:\d+\/sandbox\/state$/.test(message));
try {
 for (const mode of modes) {
  const genre = mode === 'worker-sway' ? null : mode === 'mute' ? 'k-pop' : 'boy-band';
  const dir = path.join(out, mode);
  await mkdir(dir);
  const {context, page} = await host.pageFor('current', {controlled:false, seed:.17,
    viewport:{width:1536,height:1000}, recordVideo:{dir,size:{width:1536,height:1000}}});
  const log = [], shots = [];
  let publication = 'idle', sequence = 0, passed = false;
  const scope = {source:'phase-i-qa',run:'ordinary-'+mode,worker:'fixture-worker',queue:'private-queue'};
  const track = 'beat-fixture';
  const config = {version:1, tracks:[{id:track,label:'Authored pulse fixture',src:'music/phase-i-proof.wav',...(mode==='natural-end'?{trim:{in:0,out:20}}:{})}],
    groups:{calm:[track],ramp:[track],high:[track]},...(genre&&{[genre]:{tracks:[track],during:['calm','ramp','high']}})};
  const state = () => page.evaluate(() => {
    const api = window.pixelPreview, source = api.getObservation(), phase = api.getMusicPerformance();
    const {sceneNeck,leftWrist,rightWrist}=api.getAnchors();
    return {wall:performance.now(), source:source?.phase, facts:source?{received:source.received,completed:source.completed,pending:source.workload?.pending}:null, work:api.getMotion().phase,
      score: {active:phase.active, phase:phase.phase, scoreBeat:phase.scoreBeat, reason:phase.reason,
        count:phase.count, genre:phase.genre, routineId:phase.routineId, worker:phase.worker},
      deck:api.dj.getPerformancePlayback(), workerDeck:api.dj.getPerformancePlayback({includeUntagged:true}),
      pose:{sceneNeck,leftWrist,rightWrist},audible:api.dj.getAudibleTrack(), audio:api.dj.getState(),
      reduced:api.getCamera().reduced,idle:api.getIdle(),
      stage:document.querySelectorAll('[data-music-performance]').length,
      actors:document.querySelectorAll('[data-music-performance] [data-dance-slot]').length,
      room:api.getMotion().room, sourceLabel:document.querySelector('#source-mode').textContent};
  });
  async function witness(label, predicate, deadline) {
    const end = Date.now() + deadline;
    do {
      const sample = await state();
      log.push(sample);
      if (predicate(sample)) {
        const file = label + '.jpg';
        const bytes = await page.locator('#workstation').screenshot({type:'jpeg',quality:92,path:path.join(dir,file)});
        shots.push({label,file,sha256:sha(bytes),sample,painted:await page.evaluate(()=>window.__danceAudit.read())});
        return sample;
      }
      await page.waitForTimeout(90);
    } while (Date.now() < end);
    throw Error('Unreached '+label+': '+JSON.stringify(log.at(-1)));
  }
  try {
    await page.route('**/automatic-dj.config.json', route => route.fulfill({json:config}));
    await page.route('**/music/phase-i-proof.wav', route => route.fulfill({contentType:'audio/wav',body:wave}));
    const producer = 'phase-i-isolated-qualification';
    await page.route('**/observation-source.json', route => route.fulfill({json:mode==='stop'?{enabled:false}:{enabled:true,version:2,
      producer,provenance:'fixture',endpoint:'/phase-i-qa-cut.json',scope}}));
    await page.route('**/phase-i-qa-cut.json', route => {
      const at=Date.now()-15, work=publication==='working';
      const facts={received:work?['qa-sheet']:[],completed:[],reviews:[],dispatched:[],delivered:[],
        director:false,continuity:false,workerQueue:{queueId:scope.queue,pending:[]},
        activity:work?{phase:'working',item:'qa-sheet'}:{phase:'idle'}};
      return route.fulfill({json:{profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',
        version:2,producer,scope,recheckpoint:true,generatedAt:new Date(at).toISOString(),
        expiresAt:new Date(at+45000).toISOString(),packets:[{kind:'snapshot',seq:++sequence,facts}]}});
    });
    if (mode==='audio-suspend') await page.addInitScript(() => {
      const original=AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start=function(...args) {
        if(this.buffer?.duration>50)window.__qualifyingAudioContext=this.context;
        return Reflect.apply(original,this,args);
      };
    });
    await page.reload({waitUntil:'networkidle'});
    await page.waitForFunction(demo=>demo?!!pixelPreview.getMotion()?.character:pixelPreview.getObservation()?.phase==='idle',mode==='stop');
    if(mode==='stop')await page.locator('#animation-lab > summary').click();
    await page.evaluate(installDanceWitness);
    await page.evaluate(workerSway=>{
      for(const [id,value] of [['auto-rotate',false],['idle-motion',workerSway],['atmosphere-enabled',false],['office-life',!workerSway]]){
        const input=document.getElementById(id); input.checked=value; input.dispatchEvent(new Event('change',{bubbles:true}));
      }
    },mode==='worker-sway');
    const before=await state();log.push(before);
    assert.equal(before.deck,null,'A locked, silent page cannot own a performance clock.');
    assert.equal(before.workerDeck,null);
    assert.equal(before.stage,0);assert.equal(before.actors,0);
    const slider=page.locator('#music-volume');
    if(mode==='worker-sway')await page.locator('#show-audio').click();
    await slider.focus(); await slider.press('End');
    if(mode==='worker-sway'){
      const rock=(label,side)=>witness(label,s=>s.workerDeck?.playing&&side*s.score.worker.torsoSway>2.5,15000);
      const left=await rock('worker-left',1),right=await rock('worker-right',-1);
      assert.ok(Math.abs(left.workerDeck.bpm-bpm)<.5);
      assert.ok(left.pose.sceneNeck.x-right.pose.sceneNeck.x>8);
      for(const side of ['left','right']){
        const a=left.pose[side+'Wrist'],b=right.pose[side+'Wrist'];
        assert.ok(Math.hypot(a.x-b.x,a.y-b.y)<.05);
      }
      assert.ok([left,right].every(s=>s.workerDeck.genre===null&&!s.deck&&!s.score.active&&s.stage===0));
      await page.locator('#show-view').click();
      const reduced=page.locator('#reduced-motion');
      await reduced.check();
      await witness('reduced-motion',s=>s.reduced&&s.workerDeck?.playing&&s.score.worker.torsoSway===0,3500);
      await reduced.uncheck();
      await rock('resumed',1);
      await page.locator('#show-audio').click();
      await slider.focus();await slider.press('Home');
      await witness('muted',s=>!s.workerDeck&&s.score.worker.torsoSway===0,3500);
      assert.equal(await page.locator('#sandbox-toggle').isDisabled(),true);
      assert.deepEqual(pageErrors(),[]);
      results.push({mode,genre,deckId:left.workerDeck.deckId,shots});
      passed=true;
      continue;
    }
    const playing = await witness('measured-deck', s=>s.deck?.genre===genre && s.audio.ownsPlayback,15000);
    assert.ok(Math.abs(playing.deck.bpm-bpm)<.5 && playing.deck.confidence>=.72);
    const ensemble = await witness('formed-ensemble', s=>s.score.active && s.score.phase==='phrase' && s.stage===1 && s.actors>=2,35000);
    assert.equal(ensemble.score.genre,genre);
    if(mode==='source-intake') publication='working';
    if(mode==='mute'){await slider.focus();await slider.press('Home');}
    if(mode==='audio-suspend')await page.evaluate(()=>window.__qualifyingAudioContext.suspend());
    if(mode==='room-change')await page.locator('[data-room="study"]').click();
    if(mode==='stop')await page.locator('#stop-cycle').click();
    await witness('interrupted', s=>s.stage===0 && !s.score.active && s.actors===0 &&
      (mode==='source-intake'?s.source==='working':mode==='natural-end'?s.deck?.deckId!==ensemble.deck.deckId:
       mode==='room-change'?s.room==='study':mode==='stop'||s.deck===null),
      ['source-intake','natural-end'].includes(mode)?14000:3500);
    await page.waitForTimeout(700);
    const clear=await state();assert.equal(clear.stage,0);assert.equal(clear.actors,0);
    if(mode==='source-intake'){
      assert.ok(clear.source==='working' && /fixture/i.test(clear.sourceLabel));
      assert.equal(ensemble.facts.received,0);assert.equal(clear.facts.received,1);
      assert.equal(clear.facts.completed,0);
      assert.ok(clear.deck?.trackId===track,'Work must not fabricate ending the actual deck.');
    }
    if(mode==='audio-suspend'){
      await page.evaluate(()=>window.__qualifyingAudioContext.resume());
      await witness('real-clock-resumed',s=>s.deck?.playing===true,10000);
    }
    assert.deepEqual(pageErrors(),[]);
    results.push({mode,genre,deckId:ensemble.deck.deckId,routine:ensemble.score.routineId,
      count:ensemble.actors,admittedAt:ensemble.deck.position,after:clear,shots});
    passed=true;
  } catch(error) {
    errors.push({mode,message:error.message});console.error(mode,error.message);
  } finally {
    const video=page.video();await context.close();
    await writeFile(path.join(dir,'receipt.json'),JSON.stringify({mode,genre,passed,video:await video.path(),
      fixture:'Authored in-memory PCM and version 2 fixture publications. Native Chromium graph, muted speaker output.',
      waveSha256:sha(wave),bpm,firstHit,config,shots,samples:log,errors:errors.filter(e=>e.mode===mode)},null,2)+'\n');
  }
 }
} finally {
 await writeFile(path.join(out,'report.json'),JSON.stringify({complete:!errors.length,results,errors,
   browser:host.browser.version(),sources:host.sources.current,pageErrors:pageErrors()},null,2)+'\n');
 await host.close();
}
if(errors.length)throw Error(errors.length+' native ordinary interruption cases failed.');
