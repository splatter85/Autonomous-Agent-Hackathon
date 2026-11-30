import assert from 'node:assert/strict';
import {setup} from './polish-a-review-browser.mjs';
import {destination,checkSources,save,resourceSample,describeIntervals} from './polish-i2-checks.mjs';

const [dir,baseline,candidate]=process.argv.slice(2),out=await destination(dir,candidate);
assert.match(baseline,/^[a-f0-9]{40}$/);
const host=await setup({headed:true,baseline});
const report={baseline,candidate,browser:host.browser.version(),headed:true,host:process.env.COMPUTERNAME,
  order:['base','current','current','base'],rows:[],passed:false,
  method:'Same device, visible Chromium, 1536x1000 viewport, native requestAnimationFrame, private source-disabled Studio. Fresh context every window. No recording, screenshot, geometry reading, forced GC or film decoding during timings. Synthetic Studio clock: 120 BPM. Writing window starts at real nib landing. Matched full-paint comparison includes the new effects; browser counters do not measure physical GPU utilization or speaker output.'};
try{
 for(const scenario of ['idle','quartet','writing'])for(const version of report.order){
  const {page,context}=await host.pageFor(version,{controlled:false,seed:.17,entry:'index.html?studio=1',viewport:{width:1536,height:1000}});
  try{
   await page.waitForFunction(()=>visualizerStudio?.status().ready);
   const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
   const id=scenario==='writing'?'dance.worker-working':'dance.switchframe';
   if(scenario!=='idle'){
    await page.evaluate(async({id,version})=>{
     await visualizerStudio.run(id,{character:'pixel',room:'bright',speed:1,sound:false,count:4,formation:'chevron',entrance:'split',
      ...(version==='current'?{variation:'plain',effects:'neon-tide',entryStyle:'together',exitStyle:'together'}:{})});
    },{id,version});
    if(scenario==='quartet')await page.waitForFunction(()=>pixelPreview.getMusicPerformance().scoreBeat>=9,null,{timeout:25000});
    else await page.waitForFunction(()=>pixelPreview.getSensory().penDown&&pixelPreview.getMotion().held.pen,null,{timeout:45000});
   }else await page.waitForTimeout(1500);
   const state=()=>page.evaluate(()=>({phase:pixelPreview.getMotion().phase,penDown:pixelPreview.getSensory().penDown,
    actors:document.querySelectorAll('[data-dance-slot]').length,fixtures:document.querySelectorAll('[data-stage-fixture]').length,
    recipe:pixelPreview.getMusicPerformance()?.effects?.recipe??null}));
   const mode=await state(),before=await resourceSample(page,cdp);
   const intervals=await page.evaluate(ms=>new Promise(resolve=>{
    const gaps=[];let first,previous;
    function frame(t){if(first==null)first=t;if(previous!=null)gaps.push(t-previous);previous=t;
     if(t-first>=ms)resolve(gaps);else requestAnimationFrame(frame);}
    requestAnimationFrame(frame);
   }),scenario==='writing'?1300:5000);
   const after=await resourceSample(page,cdp),end=await state();
   if(scenario==='quartet'){assert.equal(mode.actors,4);assert.equal(end.actors,4);if(version==='current')assert.equal(mode.recipe,'neon-tide');}
   if(scenario==='writing')assert.equal(mode.penDown,true);
   const row={version,scenario,mode,end,intervals:describeIntervals(intervals),before,after};
   for(const key of ['task','script','layout','style'])row[key+'MsPerFrame']=1000*(after[key]-before[key])/intervals.length;
   report.rows.push(row);await save(out,'performance.json',report);
  }finally{await context.close();}
 }
 report.sources={base:checkSources(host.sources.base,baseline),current:checkSources(host.sources.current,candidate)};
 assert.deepEqual(host.errors,[]);report.passed=true;
}catch(error){report.failure=error.stack;throw error;}
finally{await save(out,'performance.json',report);await host.close();}
