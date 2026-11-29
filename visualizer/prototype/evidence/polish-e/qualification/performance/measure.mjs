// Windows Splatter. Run from the repository's visualizer/prototype directory.
import assert from 'node:assert/strict';
import os from 'node:os';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {readFile,writeFile} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from '../../../../qa/polish-a-review-browser.mjs';

const baseline='209e63fbbed8e6f86a84b002697a8c5020e38887', candidate=process.argv[2];
assert.match(candidate??'',/^[a-f0-9]{40}$/,'Supply the exact qualified runtime commit.');
const git=(...args)=>execFileSync('git',args,{maxBuffer:32*1024*1024});
for(const pin of [baseline,candidate])assert.equal(git('rev-parse',pin+'^{commit}').toString().trim(),pin);
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const raw=new URL('./performance.json',import.meta.url);
const order=['base','current','current','base'],scenarios=['idle','settled-import','duck','demo-email','courier'];
const samples=[], started=new Date().toISOString(),host=await setup({baseline});
const browser=host.browser.version(),hashes={},sizes={};
const assertStatus=(page,fn,arg)=>page.waitForFunction(fn,arg,{polling:50,timeout:10000});
const snapshot=page=>page.evaluate(()=>{
  const app=pixelPreview,svg=document.querySelector('#workstation');
  return {phase:app.getMotion().phase,busy:app.getMotion().busy,desk:app.getDesk()?.kind??null,
    receipt:app.getReceiving?.().active?.phase??null,authoritativeReceipts:app.getState().received.length,
    inputSheetCount:svg.querySelectorAll('[data-courier-paper],[data-receiving-email-paper]').length,
    actorCount:svg.querySelectorAll('[data-courier-actor],[data-courier-overlay],[data-receiving-email]').length,
    liveDom:document.querySelectorAll('*').length,office:app.getLife().background,
    importSource:app.getObservation()?.source??null,viewBox:svg.getAttribute('viewBox')};
});
const metrics=async cdp=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
const heap=async cdp=>{await cdp.send('HeapProfiler.collectGarbage');const m=await metrics(cdp);
  return {bytes:m.JSHeapUsedSize,total:m.JSHeapTotalSize,dom:await cdp.send('Memory.getDOMCounters')};};
const costs=(m,n,frames)=>Object.fromEntries(['TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration']
  .map(k=>[k,(n[k]-m[k])*1000/frames]));
async function prepare(page,scenario) {
  await page.evaluate(scenario=>{
    const check=(id,v)=>{const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change',{bubbles:true}));};
    for(const [id,v]of [['idle-motion',false],['office-life',scenario==='duck'],['atmosphere-enabled',false],
      ['auto-rotate',false],['reduced-motion',false]])check(id,v);
    const camera=document.getElementById('auto-cinematics');if(camera.getAttribute('aria-pressed')==='true')camera.click();
    if(scenario==='settled-import')document.getElementById('load-example').click();
    if(scenario==='duck')document.getElementById('life-kind').value='duck-squeak';
    if(scenario==='demo-email'){document.getElementById('outcome').value='local';if(document.getElementById('sample-arrival'))document.getElementById('sample-arrival').value='email';}
    if(scenario==='courier'&&document.getElementById('receiving-route')){
      document.getElementById('receiving-route').value='desk-drop';document.getElementById('courier-variant').value='tank:funny-b';
    }
  },scenario);
  if(scenario==='settled-import')await assertStatus(page,()=>!!pixelPreview.getObservation());
  assert.equal(await page.evaluate(()=>pixelPreview.sound.snapshot().context),'unopened');
}
async function nativeRun(version,scenario,ordinal) {
  const {page,context}=await host.pageFor(version,{controlled:false,seed:.69,viewport:{width:1536,height:1100}});
  try{
    await prepare(page,scenario);
    const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    const initial=await snapshot(page);const collected=await heap(cdp);const before=await metrics(cdp);
    const native=await page.evaluate(({scenario,version})=>new Promise(resolve=>{
      const app=pixelPreview,witnesses=[],gaps=[];
      let first,prior,index=0;
      function tick(t){
        if(first===undefined){
          first=t;
          if(scenario==='duck')document.getElementById('preview-life').click();
          if(scenario==='demo-email')document.getElementById('play-cycle').click();
          if(scenario==='courier'&&version==='current')document.getElementById('preview-receiving').click();
        }else gaps.push(t-prior);
        prior=t;
        if(t-first>=[400,1700,4500,6300][index]){
          witnesses.push({time:t-first,phase:app.getMotion().phase,desk:app.getDesk()?.kind??null,
            receiving:app.getReceiving?.().active?.phase??null,courier:!!document.querySelector('[data-courier-actor]')});index++;
        }
        if(t-first<6600)requestAnimationFrame(tick);else resolve({gaps,elapsed:t-first,witnesses});
      }
      requestAnimationFrame(tick);
    }),{scenario,version});
    const after=await metrics(cdp),end=await snapshot(page),afterGC=await heap(cdp);
    assert.ok(native.gaps.length>12&&native.elapsed>=6600);
    if(scenario==='duck')assert.ok(native.witnesses.some(w=>w.desk==='duck-squeak'));
    if(scenario==='demo-email')assert.ok(end.busy&&end.authoritativeReceipts===1,'same demo has received one item');
    if(scenario==='courier')assert.equal(native.witnesses.some(w=>w.courier),version==='current');
    if(scenario==='settled-import')assert.equal(end.importSource,initial.importSource);
    samples.push({mode:'native',version,scenario,ordinal,frames:native.gaps.length,elapsedMs:native.elapsed,
      gapsMs:native.gaps.map(x=>Number(x.toFixed(3))),witnesses:native.witnesses,perFrameMs:costs(before,after,native.gaps.length),
      beforeGC:collected,heapAfterBytes:after.JSHeapUsedSize,afterGC,beforeState:initial,endState:end});
    console.log(version,scenario,ordinal,native.gaps.length);
  }finally{await context.close();}
}
async function sustained(version,ordinal){
  const {page,context}=await host.pageFor(version,{controlled:true,seed:.69,viewport:{width:1536,height:1100}});
  try{
    await prepare(page,'idle');
    const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    await page.evaluate(()=>window.__advance(150,16));
    const initial=await snapshot(page),beforeGC=await heap(cdp),before=await metrics(cdp);
    const result=await page.evaluate(async version=>{
      const records=[],variants=['normal','funny-a','funny-b'];let frames=0;
      for(const courier of ['bolt','reginald','tank','zip'])for(const variant of variants){
        if(version==='current'){
          document.getElementById('receiving-route').value='desk-drop';document.getElementById('courier-variant').value=courier+':'+variant;
          document.getElementById('preview-receiving').click();
        }
        await window.__advance(160,32);frames+=5;
        const active=pixelPreview.getReceiving?.().active;
        await window.__advance(8320,32);frames+=260;
        records.push({courier,variant,admitted:active?.courier===courier&&active?.variant===variant,
          retired:!pixelPreview.getReceiving?.().active,remainingNodes:document.querySelectorAll('[data-courier-paper],[data-courier-actor],[data-courier-overlay]').length});
      }
      return {frames,records};
    },version);
    for(const r of result.records){assert.equal(r.admitted,version==='current');assert.ok(r.retired);assert.equal(r.remainingNodes,0);}
    const after=await metrics(cdp),end=await snapshot(page),afterGC=await heap(cdp);
    assert.equal(end.authoritativeReceipts,initial.authoritativeReceipts);
    samples.push({mode:'controlled',version,scenario:'12-delivery-residency',ordinal,frames:result.frames,elapsedMs:result.frames*32,
      perFrameMs:costs(before,after,result.frames),beforeGC,heapAfterBytes:after.JSHeapUsedSize,afterGC,
      beforeState:initial,endState:end,records:result.records});
    console.log(version,'controlled',ordinal,result.frames);
  }finally{await context.close();}
}
// Long isolated runs can be released between measured windows without losing data.
const checkpoint=path.join(os.tmpdir(),'av20-perf-'+candidate+'-'+process.pid);
async function saveWindow(){
  await writeFile(checkpoint+'.json',JSON.stringify({candidate,baseline,browser,samples}));
  if(existsSync(checkpoint+'.stop'))throw new Error('Coordinator stopped performance after a saved window.');
}
console.log('Temporary checkpoint',checkpoint);
let complete=false,failure;
try{
  // Run each version once without measurement. This fills the server resource cache.
  for(const version of ['base','current']){
    const {context}=await host.pageFor(version,{controlled:false,viewport:{width:1536,height:1100}});await context.close();
  }
  for(const scenario of scenarios)for(const [i,version]of order.entries()){await nativeRun(version,scenario,i+1);await saveWindow();}
  for(const [i,version]of order.entries()){await sustained(version,i+1);await saveWindow();}
  for(const [version,pin]of [['base',baseline],['current',candidate]]){
    hashes[version]={};let bytes=0;
    for(const [name,digest]of Object.entries(host.sources[version])){
      const source=git('show',pin+':'+name);
      assert.equal(sha(source),digest,'Served bytes mismatch '+pin+' '+name);
      hashes[version][name]=digest;bytes+=source.length;
    }
    sizes[version]={loadedFiles:Object.keys(hashes[version]).length,loadedBytes:bytes};
  }
  assert.equal(samples.length,24);assert.deepEqual(host.errors,[]);complete=true;
}catch(err){failure=err.stack;throw err;}
finally{
  await writeFile(raw,JSON.stringify({complete,failure,started,finished:new Date().toISOString(),baseline,candidate,
    browser,platform:process.platform,architecture:process.arch,osRelease:os.release(),host:os.hostname(),
    processor:os.cpus()[0]?.model,viewport:{width:1536,height:1100},driver:sha(await readFile(fileURLToPath(import.meta.url))),
    harness:sha(await readFile(new URL('../../../../qa/polish-a-review-browser.mjs',import.meta.url))),
    order,samples,sizes,sources:hashes,errors:host.errors},null,2)+'\n');
  await host.close();
}
