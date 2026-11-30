// Bounded native H/I comparisons on the same viewer, with a separate controlled Studio cleanup pass.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const baseline=process.argv[4]??'1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9',candidatePin=process.argv[5];
for(const pin of [baseline,candidatePin].filter(Boolean))assert.match(pin,/^[a-f0-9]{40}$/,'Use the full immutable Git commit.');
const destination=process.argv[2],phase=process.argv[3]??'all';
assert.ok(destination&&['all','native','cleanup','resume-writing','resume-cleanup'].includes(phase),'Pass an empty evidence directory and all, native or cleanup.');
const out=path.resolve(destination);
await mkdir(out,{recursive:true});
const resumeWriting=phase==='resume-writing',resumeCleanup=phase==='resume-cleanup';
const previousFile=resumeCleanup?'native-full-pass.json':resumeWriting?'idle-ensemble-pass.json':null;
const expectedFiles=resumeCleanup?['idle-ensemble-pass.json','native-full-pass.json']:resumeWriting?['idle-ensemble-pass.json']:[];
assert.deepEqual((await readdir(out)).sort(),expectedFiles,'Use a new directory or the prior matched measurements.');
const prior=previousFile?JSON.parse(await readFile(path.join(out,previousFile))):null;
if(prior){
  assert.equal(prior.baseline,baseline);
  assert.deepEqual(prior.runs.map(r=>r.scenario+':'+r.version),(resumeCleanup?['idle','ensemble','writing']:['idle','ensemble']).flatMap(s=>['base','current','current','base'].map(v=>s+':'+v)));
}
const git=(...args)=>execFileSync('git',args,{maxBuffer:32*1024*1024});
const root=git('rev-parse','--show-toplevel').toString().trim();
assert.equal(git('rev-parse',baseline+'^{commit}').toString().trim(),baseline);
const candidateHead=candidatePin??git('rev-parse','HEAD').toString().trim();
if(candidatePin)assert.equal(git('rev-parse',candidatePin+'^{commit}').toString().trim(),candidatePin);
const baseExport=await mkdtemp(path.join(os.tmpdir(),'visualizer-i-performance-H-'));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const viewport={width:1536,height:1100},order=['base','current','current','base'];
const routines=['side-pocket','walk-up','corner-answer','switchframe','prism-relay','compass-turn'];
const fixture={sampleRate:12000,seconds:58,bpm:117,origin:.173,id:'pulse-fixture'};
const config={version:1,tracks:[{id:fixture.id,label:'Authored pulse',src:'music/performance-pulse.wav'}],
  groups:{calm:[fixture.id],ramp:[fixture.id],high:[fixture.id]},'boy-band':{tracks:[fixture.id],during:['calm','ramp','high']}};
function makeWav({sampleRate,seconds,bpm,origin}){
  const wave=Buffer.alloc(44+seconds*sampleRate*2),period=60/bpm;
  wave.write('RIFF');wave.writeUInt32LE(wave.length-8,4);wave.write('WAVEfmt ',8);
  wave.writeUInt32LE(16,16);wave.writeUInt16LE(1,20);wave.writeUInt16LE(1,22);
  wave.writeUInt32LE(sampleRate,24);wave.writeUInt32LE(sampleRate*2,28);
  wave.writeUInt16LE(2,32);wave.writeUInt16LE(16,34);wave.write('data',36);wave.writeUInt32LE(wave.length-44,40);
  for(let i=0;i<sampleRate*seconds;i++){
    const t=i/sampleRate,beat=Math.floor((t-origin)/period),age=beat<0?10:t-origin-beat*period;
    const kick=.64*Math.exp(-age*24)*Math.sin(2*Math.PI*68*age),off=age-period/2;
    const hat=off<0?0:.072*Math.exp(-off*44)*Math.sin(2*Math.PI*1700*t);
    const pad=.043*Math.sin(2*Math.PI*220*t)+.027*Math.sin(2*Math.PI*329*t);
    wave.writeInt16LE(Math.round(32767*(kick+hat+pad)),44+i*2);
  }
  return wave;
}
const wave=makeWav(fixture),host=await setup({baseline});
const keys=['TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration'];
const readMetrics=async cdp=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
async function memory(page,cdp,inspectDetached=false){
  const live=await page.evaluate(()=>({liveNodes:document.querySelectorAll('*').length,stages:document.querySelectorAll('[data-music-performance]').length,
    actors:document.querySelectorAll('[data-dance-slot]').length}));
  const samples=[];
  for(let i=0;i<(inspectDetached?3:1);i++){
    await cdp.send('HeapProfiler.collectGarbage');
    samples.push(await cdp.send('Memory.getDOMCounters'));
  }
  const counter=samples.reduce((a,b)=>a.nodes<=b.nodes?a:b);
  const result={...counter,...live,heapBytes:(await readMetrics(cdp)).JSHeapUsedSize};
  if(inspectDetached){
    const {detachedNodes}=await cdp.send('DOM.getDetachedDomNodes');
    const owned=[];
    function inspect(node){
      if(!node)return;
      const attributes=node.attributes??[];
      if(attributes.includes('data-music-performance')||attributes.includes('data-dance-slot'))
        owned.push({name:node.nodeName,attributes});
      for(const child of [...node.children??[],...node.shadowRoots??[]])inspect(child);
    }
    for(const entry of detachedNodes)inspect(entry.treeNode);
    result.rawNodeSamples=samples.map(sample=>sample.nodes);
    result.detachedRootCount=detachedNodes.length;
    result.detachedOwnedNodes=owned;
  }
  return result;
}
function summary(gaps){
  const sorted=[...gaps].sort((a,b)=>a-b),quantile=p=>sorted[Math.ceil(sorted.length*p)-1];
  return {frames:sorted.length,p50:quantile(.5),p95:quantile(.95),p99:quantile(.99),max:sorted.at(-1),over25:sorted.filter(g=>g>25).length};
}
const report={complete:false,phase,started:new Date().toISOString(),baseline,candidateHead,baseExport,viewport,order,
  host:os.hostname(),os:os.release(),cpu:os.cpus()[0]?.model,browser:host.browser.version(),
  methodology:'H ABBA order, fresh contexts and two native windows per version per scenario. RAF gaps and CDP task, script, layout and style deltas. No forced GC or film encoding inside measured windows. Separate controlled 16 ms RAF for lifecycle only.',
  limits:'Private loopback, native headless Chromium with muted hardware output, deterministic seed and an original decoded PCM fixture. The H ensemble comparator is its actually playing music-only scene. Two short windows per case are descriptive and do not measure physical GPU utilization, energy, or long-session behavior.',
  fixture:{...fixture,sha256:sha(wave),config},runs:prior?.runs??[],cleanup:[],sourceHashes:{},pageErrors:host.errors,
  resumedMeasurements:prior?{file:previousFile,driverSha256:prior.driverSha256,started:prior.started,finished:prior.finished,reason:resumeCleanup?'A post-GC node count decrease was incorrectly classified as growth. Repeated only controlled cleanup.':'H exposes authored ink strokes but lacks the later penDown inspector flag. Original eight completed idle/ensemble windows retained.'}:null};
async function prepareOrdinary(page,scenario){
  await page.route('**/observation-source.json',route=>route.fulfill({json:{enabled:false}}));
  await page.route('**/automatic-dj.config.json',route=>route.fulfill({json:config}));
  await page.route('**/music/performance-pulse.wav',route=>route.fulfill({contentType:'audio/wav',body:wave}));
  await page.addInitScript(seconds=>{
    // Passive timestamp witness on the same real decoded source in both revisions.
    const start=AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start=function(at,offset,...rest){
      if(Math.abs((this.buffer?.duration??0)-seconds)<.01){
        const context=this.context,when=at??context.currentTime,from=offset??0;
        window.__perfMedia=()=>context.currentTime-when+from;
      }
      return Reflect.apply(start,this,arguments);
    };
  },fixture.seconds);
  await page.reload({waitUntil:'networkidle'});
  await page.waitForFunction(()=>!!window.pixelPreview);
  await page.evaluate(scenario=>{
    for(const [id,value] of [['auto-rotate',false],['idle-motion',false],['office-life',scenario==='ensemble'],
      ['atmosphere-enabled',false],['reduced-motion',false],['long-work',scenario==='writing']]){
      const el=document.getElementById(id);el.checked=value;el.dispatchEvent(new Event('change',{bubbles:true}));
    }
    const camera=document.getElementById('auto-cinematics');
    if(camera.getAttribute('aria-pressed')==='true')camera.click();
  },scenario);
  if(scenario==='idle'){await page.waitForTimeout(480);return;}
  const slider=page.locator('#music-volume');
  await slider.focus();await slider.press('End');
  await page.waitForFunction(()=>window.__perfMedia?.()>=.5&&pixelPreview.dj.getAudibleTrack(),null,{timeout:20000});
  if(scenario==='ensemble'){
    await page.waitForFunction(()=>window.__perfMedia()>=18.5,null,{timeout:30000});
  }else{
    await page.evaluate(()=>document.getElementById('play-cycle').click());
    await page.waitForFunction(()=>pixelPreview.getMotion().phase.startsWith('Writing')&&document.querySelector('path[data-stroke-id]'),null,{timeout:40000});
  }
}
function probe(){
  const api=window.pixelPreview,m=api.getMotion(),s=api.getMusicPerformance?.();
  const deck=api.dj.getPerformancePlayback?.();
  return {media:window.__perfMedia?.()??null,audible:!!api.dj.getAudibleTrack(),phase:m.phase,busy:m.busy,
    penDown:m.phase.startsWith('Writing')&&!!document.querySelector('path[data-stroke-id]'),stroke:document.querySelector('path[data-stroke-id]')?.getAttribute('data-stroke-id')??null,actors:document.querySelectorAll('[data-dance-slot]').length,routine:s?.routineId??null,
    scorePhase:s?.phase??null,scoreBeat:s?.scoreBeat??null,workerGroove:s?.worker?.active??null,measuredBpm:deck?.bpm??null,
    measuredConfidence:deck?.confidence??null};
}
async function native(version,scenario,ordinal){
  const {context,page}=await host.pageFor(version,{controlled:false,viewport,seed:.17});
  try{
    await prepareOrdinary(page,scenario);
    await page.evaluate('window.__performanceProbe=('+probe.toString()+')');
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const preGC=await memory(page,cdp),before=await readMetrics(cdp);
    const duration=scenario==='writing'?2400:4200;
    const data=await page.evaluate(ms=>new Promise(resolve=>{
      const gaps=[],witnesses=[];
      let first,last,next=0;
      function sample(now){
        first??=now;
        if(last!==undefined)gaps.push(Math.round((now-last)*1000)/1000);
        last=now;
        const elapsed=now-first;
        if(elapsed>=next){witnesses.push({elapsed,...window.__performanceProbe()});next=elapsed+250;}
        if(elapsed>=ms)resolve({gaps,witnesses,elapsed});else requestAnimationFrame(sample);
      }
      requestAnimationFrame(sample);
    }),duration);
    const after=await readMetrics(cdp),postGC=await memory(page,cdp);
    const perFrameMs=Object.fromEntries(keys.map(k=>[k,(after[k]-before[k])*1000/data.gaps.length]));
    const result={version,scenario,ordinal,duration,...data,summary:summary(data.gaps),perFrameMs,preGC,postGC};
    report.runs.push(result);
    console.log(JSON.stringify({version,scenario,ordinal,...result.summary,taskMs:perFrameMs.TaskDuration}));
    assert.ok(data.gaps.length>duration/40,'Sparse native RAF coverage');
    if(scenario==='idle')assert.ok(data.witnesses.every(w=>!w.busy&&!w.audible&&!w.actors));
    if(scenario==='writing')assert.ok(data.witnesses.some(w=>w.busy&&w.penDown&&w.phase.startsWith('Writing')&&w.audible));
    if(scenario==='ensemble'){
      assert.ok(data.witnesses.every(w=>w.audible));
      if(version==='current')assert.ok(data.witnesses.every(w=>w.actors>=2&&w.routine&&w.measuredConfidence>=.72),
        'Missing actual ensemble in matched playback window: '+JSON.stringify(data.witnesses));
      else assert.ok(data.witnesses.every(w=>w.actors===0));
    }
  }finally{await context.close();}
}
async function lifecycle(){
  const {page,context}=await host.pageFor('current',{controlled:true,viewport,seed:.17,entry:'index.html?studio=1'});
  try{
    await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:50});
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const cold=await memory(page,cdp,true);
    async function run(id,end){
      return page.evaluate(async({id,end})=>{
        const api=visualizerStudio;
        await api.run('dance.'+id,{character:'pixel',room:'bright',sound:false,speed:1});
        await window.__advance(5100,16);
        const active=api.status();
        const actorCount=document.querySelectorAll('[data-dance-slot]').length;
        if(!active.running||active.performance?.routineId!==id||actorCount<2)throw Error('Unadmitted '+id);
        if(end==='complete'){
          await window.__advance(16000,16);
          const final=api.status();
          if(final.running||!final.phase.startsWith('Finished')||final.error)throw Error('Unfinished '+id+' '+final.phase);
        }else api.command(end);
        const remaining=document.querySelectorAll('[data-music-performance],[data-dance-slot]').length;
        if(remaining)throw Error('Uncleared stage after '+id+' '+end);
        api.command('reset');await window.__advance(160,16);
        return {id,end,actorCount,remaining};
      },{id,end});
    }
    await run('side-pocket','complete');
    const initial=await memory(page,cdp,true),cycles=[];
    for(let i=0;i<3;i++){
      const rows=[];
      for(const [id,end] of [['corner-answer','stop'],['prism-relay','reset']])rows.push(await run(id,end));
      cycles.push({name:'stop-reset-'+(i+1),rows,settled:await memory(page,cdp,true)});
    }
    for(let i=0;i<2;i++){
      const rows=[];
      for(const id of routines)rows.push(await run(id,'complete'));
      cycles.push({name:'six-completions-'+(i+1),rows,settled:await memory(page,cdp,true)});
    }
    report.cleanup.push({cold,initial,cycles});
    for(const c of cycles){
      for(const key of ['documents','jsEventListeners','liveNodes','stages','actors'])
        assert.equal(c.settled[key],initial[key],c.name+' retained '+key);
    }
    // Chromium reports all renderer DOM allocations, including transient
    // inspector nodes. Check ownership directly and retain its raw samples.
    for(const {settled,name} of cycles)assert.deepEqual(settled.detachedOwnedNodes,[],name+' retained detached performers');

  }finally{await context.close();}
}
async function verifySources(){
  for(const [version,current] of Object.entries(host.sources)){
    const previous=prior?.sourceHashes[version]??{};
    for(const [name,digest] of Object.entries(current))if(previous[name])assert.equal(previous[name],digest,'Source changed between qualified windows: '+name);
    const served={...previous,...current};
    for(const [file,digest] of Object.entries(served)){
      const bytes=version==='base'?git('show',baseline+':'+file):await readFile(path.join(root,file));
      assert.equal(sha(bytes),digest,version+' served different bytes for '+file);
      if(version==='current'&&candidatePin)assert.equal(sha(git('show',candidatePin+':'+file)),digest,'Candidate Git blob differs for '+file);
      if(version==='base'){
        const copy=path.join(baseExport,file);
        await mkdir(path.dirname(copy),{recursive:true});await writeFile(copy,bytes);
        assert.equal(sha(await readFile(copy)),digest);
      }
    }
    report.sourceHashes[version]=served;
  }
  report.driverSha256=sha(await readFile(new URL(import.meta.url)));
}
try{
  if(phase!=='cleanup'&&!resumeCleanup){
    for(const v of ['base','current']){
      const {context}=await host.pageFor(v,{controlled:false,viewport});
      await context.close();
    }
    for(const scenario of (resumeWriting?['writing']:['idle','ensemble','writing']))
      for(const [i,v] of order.entries())await native(v,scenario,i+1);
  }
  if(phase!=='native')await lifecycle();
  assert.deepEqual(host.errors,[]);
  report.complete=true;
}catch(error){report.failure=error.stack;throw error;}
finally{
  try{await verifySources();}catch(error){report.complete=false;report.failure=error.stack;throw error;}
  finally{
    report.finished=new Date().toISOString();
    await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
    await host.close();
  }
}
