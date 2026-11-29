// P34 native video and interleaved local performance sample. No recording during timing.
import assert from 'node:assert/strict';
import {mkdir,readFile,rename,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {baseline,wide,provenance,sha,configure,begin} from './polish-d1-browser.mjs';

const out=process.argv[2]&&path.resolve(process.argv[2]);
const mode=process.argv[3];
if(!out||!['--video','--perf'].includes(mode))throw Error('Usage: node qa/polish-d1-native.mjs OUTPUT --video|--perf');
await mkdir(out,{recursive:true});
const h=await setup({baseline}),pin=await provenance(),rows=[];
let completed=false,failure=null;
const quantile=(s,p)=>s[Math.min(s.length-1,Math.floor(s.length*p))];
const options={controlled:false,seed:.69,viewport:{width:1440,height:900}};
async function arm(page){
  const target=await page.evaluate(()=>pixelPreview.getSensory().animationTime+20500);
  await page.waitForFunction(t=>pixelPreview.getSensory().animationTime>=t,target,{timeout:60000,polling:125});
}
async function nativeCase(cast,action){
  const {page,context}=await h.pageFor('current',{...options,recordVideo:{dir:out,size:options.viewport}});
  const recording=page.video();let trace;
  try{
    await configure(page,cast);await arm(page);
    await page.evaluate(()=>{
      const rows=[];window.__film=rows;let previous='';
      function run(time){
        const s=pixelPreview.getCamera(),view=document.querySelector('#workstation').getAttribute('viewBox');
        const key=s.phase+'|'+view+'|'+s.occurrence;
        if(previous!==key){rows.push({time,animationTime:pixelPreview.getSensory().animationTime,...s,renderedView:view});previous=key;}
        if(!window.__filmStopped)requestAnimationFrame(run);
      }
      requestAnimationFrame(run);
    });
    await begin(page,action);
    await page.waitForFunction(()=>window.__film.some(f=>f.phase==='hold'),null,{timeout:70000,polling:100});
    await page.waitForFunction(()=>window.__film.at(-1)?.phase==='wide',null,{timeout:15000,polling:100});
    trace=await page.evaluate(()=>{window.__filmStopped=true;return window.__film;});
    const phases=trace.flatMap((f,i)=>!i||f.phase!==trace[i-1].phase?[f.phase]:[]);
    assert.deepEqual(phases,['wide','enter','hold','return','wide']);
    assert.ok(trace.filter(f=>f.phase==='enter').length>=8&&trace.filter(f=>f.phase==='return').length>=8,'sampled native interpolated frames');
    assert.ok(trace.every(f=>f.renderedView===f.viewBox),'rendered SVG equals sampled controller');
    assert.equal(trace[0].renderedView,wide);assert.equal(trace.at(-1).renderedView,wide);
  }finally{await context.close();}
  const file=cast+'-'+action+'.webm';await rename(await recording.path(),path.join(out,file));
  const bytes=await readFile(path.join(out,file));assert.ok(bytes.length>10240);
  const traceFile=cast+'-'+action+'-native.json',traceBytes=JSON.stringify(trace,null,2)+'\n';
  await writeFile(path.join(out,traceFile),traceBytes);
  rows.push({cast,action,shot:trace.find(f=>f.phase==='hold').shot,traceFrames:trace.length,
    video:{file,bytes:bytes.length,sha256:sha(bytes)},trace:{file:traceFile,sha256:sha(traceBytes)}});
  console.log(cast,action,trace.length,'native camera samples');
}
async function performanceCase(version){
  const {page,context}=await h.pageFor(version,options);
  try{
    await configure(page,'pixel');await arm(page);
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const metrics=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(v=>[v.name,v.value]));
    const before=await metrics(cdp);
    await begin(page,'duck-squeak');
    const measurement=await page.evaluate(()=>new Promise(resolve=>{
      const times=[],phases=new Set(),stages=new Set();let cropped=0;
      const root=document.querySelector('#workstation'),wide='0 0 1536 865';
      function frame(t){
        times.push(t);const s=pixelPreview.getDesk();if(s)stages.add(s.stage);
        const c=pixelPreview.getCamera?.();if(c)phases.add(c.phase);
        if(root.getAttribute('viewBox')!==wide)cropped++;
        if(t-times[0]<9000){requestAnimationFrame(frame);return;}
        resolve({times,cropped,phases:[...phases],stages:[...stages]});
      }
      requestAnimationFrame(frame);
    }));
    const after=await metrics(cdp),t=measurement.times,frames=t.length-1,ms=t.at(-1)-t[0];
    const gaps=t.slice(1).map((v,i)=>v-t[i]).sort((a,b)=>a-b);
    assert.ok(frames>30&&measurement.stages.length>=3,'native foreground story stages');
    if(version==='current'){
      assert.ok(measurement.cropped>0);assert.ok(measurement.phases.includes('hold'));
    }else assert.equal(measurement.cropped,0);
    const sample={version,frames,elapsedMs:ms,fps:1000*frames/ms,p50Ms:quantile(gaps,.5),p95Ms:quantile(gaps,.95),
      maxMs:gaps.at(-1),over25Ms:gaps.filter(g=>g>25).length,croppedFrames:measurement.cropped,stages:measurement.stages,
      taskMsPerFrame:1000*(after.TaskDuration-before.TaskDuration)/frames,
      scriptMsPerFrame:1000*(after.ScriptDuration-before.ScriptDuration)/frames};
    rows.push(sample);console.log(JSON.stringify(sample));
  }finally{await context.close();}
}
try{
  if(mode==='--video'){
    for(const [cast,action] of [['pixel','work'],['nexus','duck-squeak'],['atlas','wrist-check'],['aureus','window']])await nativeCase(cast,action);
  }else{
    for(const version of ['base','current','current','base'])await performanceCase(version);
  }
  assert.deepEqual(h.errors,[]);completed=true;
}catch(e){failure=e.stack;throw e;}finally{
  try{await writeFile(path.join(out,mode==='--video'?'native.json':'perf.json'),JSON.stringify({completed,failure,...pin,baseline,
    browser:h.browser.version(),viewport:options.viewport,method:mode==='--video'?
      'Four separate real-time Chromium recordings (silent); native requestAnimationFrame trace and served-byte hashes.':
      'Same host and Chromium, unrecorded ABBA order, fresh context, authored duck preview, 9s native frame samples, CDP process task/script time. Focused duration only.',
    rows,sources:h.sources,errors:h.errors},null,2)+'\n');}
  finally{await h.close();}
}
