import assert from 'node:assert/strict';
import {mkdir,readFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {destination,checkSources,save,resourceSample,describeIntervals,sha,owned} from './polish-i2-checks.mjs';

const [dir,pin,mode,...requested]=process.argv.slice(2),out=await destination(dir,pin);
assert.ok(['gates','soak'].includes(mode));
const cases=['stop','reset','mute','hidden','reduced','room','worker','intake','source-loss','dispose','suspend'];
const chosen=mode==='soak'?['soak']:requested.length?requested:cases;
assert.ok(chosen.every(s=>s==='soak'||cases.includes(s)));
const host=await setup({headed:true});
const report={pin,mode,driverSha256:sha(await readFile(new URL(import.meta.url))),headed:host.headed,browser:host.browser.version(),host:process.env.COMPUTERNAME,
  clock:'Native animation and Web Audio clocks in a visible private loopback browser; physical output muted. Authored PCM and optional source-cut fixture. No real desk access.',
  started:new Date().toISOString(),rows:[],passed:false};
const ids=['band','pop'],genres=['boy-band','k-pop'];
function pcm(bpm,frequency){
 const rate=12000,seconds=54,n=rate*seconds,b=Buffer.alloc(44+n*2);
 b.write('RIFF');b.writeUInt32LE(36+n*2,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);
 b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);
 b.write('data',36);b.writeUInt32LE(n*2,40);
 for(let i=0;i<n;i++){const t=i/rate,period=60/bpm,phase=t<.173?20:(t-.173)%period,hat=phase-period/2;
  const sample=.64*Math.exp(-24*phase)*Math.sin(2*Math.PI*68*phase)+.043*Math.sin(2*Math.PI*frequency*t)+
   (hat>0?.06*Math.exp(-44*hat)*Math.sin(2*Math.PI*1700*t):0);
  b.writeInt16LE(Math.round(32767*sample),44+2*i);}
 return b;
}
const waves=[pcm(117,220),pcm(123,250)];
report.audio=waves.map((b,i)=>({track:ids[i],genre:genres[i],bpm:[117,123][i],sha256:sha(b)}));
async function one(gate){
 const where=path.join(out,gate);await mkdir(where);
 const evidence={gate,samples:[],checkpoints:[],shows:[],decks:[],errors:[]};
 const errorsAtStart=host.errors.length;
 const record=gate==='intake',size={width:1536,height:1000};
 const {page,context}=await host.pageFor('current',{controlled:false,seed:.17,viewport:size,...(record?{recordVideo:{dir:where,size}}:{})});
 const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
 let cut='idle',seq=0,minimizedWindow;
 const source=['intake','source-loss','soak'].includes(gate),scope={source:'i2-fixture',run:gate,worker:'bench',queue:'private'};
 const selected=gate==='soak'?ids:[ids[0]];
 const config={version:1,tracks:selected.map(id=>({id,label:id+' private measured PCM',src:'music/i2-'+id+'.wav'})),
  groups:{calm:selected,ramp:selected,high:selected}};
 for(const [i,id] of selected.entries())config[genres[i]]={tracks:[id],during:['calm','ramp','high']};
 await page.route('**/automatic-dj.config.json',r=>r.fulfill({json:config}));
 for(const [i,id] of selected.entries())await page.route('**/music/i2-'+id+'.wav',r=>r.fulfill({contentType:'audio/wav',body:waves[i]}));
 await page.route('**/observation-source.json',r=>r.fulfill({json:source?{enabled:true,version:2,producer:'i2-private',provenance:'fixture',endpoint:'/i2-cuts.json',scope}:{enabled:false}}));
 await page.route('**/i2-cuts.json',r=>{
  if(cut==='lost')return r.fulfill({json:{profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',producer:'i2-private',scope,version:2,recheckpoint:true,
   generatedAt:'2000-01-01T00:00:00Z',expiresAt:'2000-01-02T00:00:00Z',packets:[]}});
  const now=Date.now()-15,working=cut==='work',facts={received:working?['qa-sheet']:[],completed:[],dispatched:[],delivered:[],reviews:[],
   director:false,continuity:false,workerQueue:{queueId:'private',pending:[]},activity:working?{phase:'working',item:'qa-sheet'}:{phase:'idle'}};
  return r.fulfill({json:{profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',producer:'i2-private',scope,version:2,recheckpoint:true,
   generatedAt:new Date(now).toISOString(),expiresAt:new Date(now+45000).toISOString(),packets:[{kind:'snapshot',seq:++seq,facts}]}});
 });
 if(gate==='suspend')await page.addInitScript(()=>{
  const start=AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start=function(...args){if(this.buffer?.duration>50)window.__i2Audio=this.context;return Reflect.apply(start,this,args);};
 });
 const state=()=>page.evaluate(owned=>{
  const api=pixelPreview,p=api.getMusicPerformance(),d=api.dj.getPerformancePlayback(),m=api.getMotion(),o=api.getObservation();
  return {ms:performance.now(),active:p.active,phase:p.phase,beat:p.scoreBeat,reason:p.reason,variation:p.variation,event:p.event?.phase,
   genre:p.genre,recipe:p.effects?.recipe,showDeck:p.deckId,track:d?.trackId,deck:d?.deckId,clock:d&&{bpm:d.bpm,position:d.position,confidence:d.confidence,genre:d.genre},
   room:m.room,cast:m.character,work:m.phase,source:o?.phase,received:o?.received,sourceStatus:document.querySelector('#source-status').textContent,
   fixtures:document.querySelectorAll('[data-stage-fixture]').length,hidden:document.hidden,held:Object.keys(m.held),owned:document.querySelectorAll(owned).length,stage:document.querySelectorAll('[data-music-performance]').length,
   volume:api.dj.getVolume(),owners:api.dj.getState().ownsPlayback};
 },owned);
 const wait=async(test,ms,label)=>{
  const deadline=Date.now()+ms;let s;
  do{s=await state();if(test(s)){evidence.checkpoints.push({label,...s});return s;}await page.waitForTimeout(90);}while(Date.now()<deadline);
  throw Error('Did not reach '+label+': '+JSON.stringify(s));
 };
 try{
  await page.reload({waitUntil:'networkidle'});await page.waitForFunction(source=>source?pixelPreview.getObservation()?.phase==='idle':!!window.pixelPreview,source);
  await page.evaluate(()=>{
   for(const [id,v] of [['auto-rotate',false],['idle-motion',false],['atmosphere-enabled',false],['office-life',true]]){
    const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));}
  });
  if(['stop','reset'].includes(gate))await page.locator('#animation-lab > summary').click();
  const slider=page.locator('#music-volume');await slider.focus();await slider.press('End');
  await wait(s=>s.clock?.confidence>=.72&&s.owners,18000,'Actual measured deck');
  if(gate==='soak'){
   await page.evaluate(()=>{
    window.__i2Gaps=[];let last;
    function tick(t){if(last!==undefined)window.__i2Gaps.push(t-last);last=t;window.__i2Raf=requestAnimationFrame(tick);}
    window.__i2Raf=requestAnimationFrame(tick);
   });
   const start=Date.now(),seenShows=new Set(),seenDecks=new Set(),periods=[];let since=0;
   evidence.warm=await resourceSample(page,cdp,true);
   do{
    const s=await state(),elapsed=Date.now()-start;evidence.samples.push(s);
    if(s.deck&&!seenDecks.has(s.deck)){seenDecks.add(s.deck);evidence.decks.push({elapsed,...s});}
    if(s.active&&!seenShows.has(s.showDeck)){seenShows.add(s.showDeck);evidence.shows.push({elapsed,...s});}
    if(elapsed-since>=30000){
     const gaps=await page.evaluate(()=>window.__i2Gaps.splice(0));
     periods.push({elapsed,intervals:describeIntervals(gaps),resources:await resourceSample(page,cdp)});
     since=elapsed;
     await save(where,'progress.json',{elapsed,shows:evidence.shows.length,decks:evidence.decks.length,last:s,windows:periods});
    }
    if(elapsed>=360000&&seenShows.size>=3)break;
    await page.waitForTimeout(650);
   }while(Date.now()-start<510000);
   await page.evaluate(()=>cancelAnimationFrame(window.__i2Raf));
   evidence.wallMs=Date.now()-start;evidence.windows=periods;
   assert.ok(evidence.wallMs>=360000&&seenShows.size>=3,'Six minutes and three natural performances required');
   assert.deepEqual(new Set(evidence.decks.map(s=>s.clock.genre)),new Set(genres));
   assert.ok(evidence.samples.every(s=>s.stage<=1&&s.source==='idle'&&s.received===0));
   await slider.focus();await slider.press('Home');await wait(s=>s.owned===0,2500,'Natural session mute and clear');
   evidence.settled=await resourceSample(page,cdp,true);
   assert.equal(evidence.settled.detached.owned,0);
  }else{
   const on=await wait(s=>s.active&&s.phase==='phrase'&&s.owned>0&&s.stage===1,42000,'Owned performance');
   assert.ok(on.recipe&&on.recipe!=='none'&&on.fixtures>0,'Gate needs an actual illuminated stage.');
   if(gate==='stop')await page.locator('#stop-cycle').click();
   if(gate==='reset')await page.locator('#reset-preview').click();
   if(gate==='mute'){await slider.focus();await slider.press('Home');}
   if(gate==='reduced')await page.emulateMedia({reducedMotion:'reduce'});
   if(gate==='room')await page.locator('[data-room="study"]').first().click();
   if(gate==='worker'){
    await page.locator('#character-toggle').click();
    const beforeChoice=await state();assert.ok(beforeChoice.active&&beforeChoice.stage===1);
    evidence.checkpoints.push({label:'Visible picker before selecting Atlas',...beforeChoice});
    await page.locator('#character-options button[data-character="atlas"]').click();
   }
   if(gate==='intake')cut='work';
   if(gate==='source-loss')cut='lost';
   if(gate==='dispose')await page.evaluate(()=>pixelPreview.dispose());
   if(gate==='suspend')await page.evaluate(()=>window.__i2Audio.suspend());
   if(gate==='hidden'){
    await page.evaluate(selector=>{window.__i2Visibility=[];document.addEventListener('visibilitychange',()=>{
     const score=pixelPreview.getMusicPerformance();window.__i2Visibility.push({state:document.visibilityState,ms:performance.now(),active:score.active,reason:score.reason,owned:document.querySelectorAll(selector).length});
    });},owned);
    await cdp.send('Emulation.setFocusEmulationEnabled',{enabled:false});
    const current=await cdp.send('Browser.getWindowForTarget');minimizedWindow=current.windowId;
    const beforeHide=await state();assert.ok(!beforeHide.hidden&&beforeHide.active&&beforeHide.stage===1);
    evidence.checkpoints.push({label:'Immediately before native minimize',windowBounds:current.bounds,...beforeHide});
    await cdp.send('Browser.setWindowBounds',{windowId:minimizedWindow,bounds:{windowState:'minimized'}});
    await wait(s=>s.hidden,6500,'Native document hidden');
   }
   const cleared=await wait(s=>!s.active&&s.owned===0,gate==='source-loss'?16000:9000,'All theater and choreography cleared');
   if(gate==='intake'){assert.equal(cleared.received,1);assert.equal(cleared.source,'working');assert.equal(cleared.deck,on.deck);}
   if(gate==='mute')assert.equal(cleared.volume,0);
   if(gate==='room')await wait(s=>s.room==='study',5000,'New room committed');
   if(gate==='worker')await wait(s=>s.cast==='atlas',5000,'New Worker committed');
   if(gate==='hidden'){
    await cdp.send('Browser.setWindowBounds',{windowId:minimizedWindow,bounds:{windowState:'normal'}});
    minimizedWindow=undefined;await page.bringToFront();await wait(s=>!s.hidden,6500,'Native document restored');
    evidence.visibility=await page.evaluate(()=>window.__i2Visibility);
    assert.deepEqual(evidence.visibility.map(row=>row.state),['hidden','visible']);
    assert.ok(!evidence.visibility[0].active&&evidence.visibility[0].owned===0,'Native hide handler clears stage synchronously');
   }
   if(gate==='reduced')await page.emulateMedia({reducedMotion:'no-preference'});
   if(gate==='suspend'){await page.evaluate(()=>window.__i2Audio.resume());await wait(s=>s.clock?.confidence>=.72,7000,'Measured clock recovered');}
   if(gate==='source-loss'){assert.match(cleared.sourceStatus,/last known|unavailable/i);cut='idle';await wait(s=>s.source==='idle'&&/current/i.test(s.sourceStatus),12000,'Fresh fixture recovered');}
   await page.waitForTimeout(750);const settled=await state();assert.equal(settled.owned,0);
   evidence.checkpoints.push({label:'Settled',...settled});evidence.resources=await resourceSample(page,cdp,true);assert.equal(evidence.resources.detached.owned,0);
  }
  assert.deepEqual(host.errors.slice(errorsAtStart),[]);evidence.passed=true;
 }catch(e){evidence.errors.push(e.stack);throw e;}
 finally{
  if(minimizedWindow!==undefined)await cdp.send('Browser.setWindowBounds',{windowId:minimizedWindow,bounds:{windowState:'normal'}}).catch(()=>{});
  const video=page.video();await context.close();if(video)evidence.video=await video.path();await save(where,'receipt.json',evidence);
 }
 return {gate,passed:true,shows:evidence.shows.length,decks:evidence.decks.length,wallMs:evidence.wallMs,video:evidence.video};
}
try{
 for(const gate of chosen){
  try{report.rows.push(await one(gate));}
  catch(error){report.rows.push({gate,passed:false,error:error.message});}
  await save(out,'session.json',report);
 }
 report.sources=checkSources(host.sources.current,pin);
 assert.ok(report.rows.every(row=>row.passed),'See the individual gate receipts for failures.');
 report.passed=true;
}catch(e){report.failure=e.stack;throw e;}
finally{report.finished=new Date().toISOString();await save(out,'session.json',report);await host.close();}
