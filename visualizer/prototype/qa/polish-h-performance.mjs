// Package H matched Splatter measurements. Native intervals and accelerated cleanup are reported separately.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const [candidate,destination,phase='all',...options]=process.argv.slice(2);
assert.ok(candidate&&destination&&['all','native','cleanup'].includes(phase),
  'Usage: node qa/polish-h-performance.mjs CANDIDATE_COMMIT|current EMPTY_DESTINATION [all|native|cleanup] [--baseline=PIN] [--scenarios=LIST]');
const choices=Object.fromEntries(options.map(option=>{
  const match=/^--(baseline|scenarios)=(.+)$/.exec(option);
  assert.ok(match,'Unknown option: '+option);
  return match.slice(1);
}));
assert.equal(Object.keys(choices).length,options.length,'Repeated option');
const baseline=choices.baseline??'fb7ffdce9b70f725c30095f1104c3e2c07daec63';
assert.match(baseline,/^[a-f0-9]{40}$/,'The baseline needs a full Git pin.');
const git=(...args)=>execFileSync('git',args,{maxBuffer:32*1024*1024});
for(const pin of [baseline,candidate].filter(pin=>pin!=='current')){
  assert.match(pin,/^[a-f0-9]{40}$/);
  assert.equal(git('rev-parse',pin+'^{commit}').toString().trim(),pin);
}
const repo=git('rev-parse','--show-toplevel').toString().trim();
const out=path.resolve(destination);
await mkdir(out,{recursive:true});
assert.deepEqual(await readdir(out),[],'Choose an empty evidence directory');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const viewport={width:1536,height:1100};
const order=['base','current','current','base'];
const defaultScenarios=[
  {id:'idle',weather:null,action:null,duration:4200},
  {id:'night-snow',weather:'snow',action:null,duration:4200},
  {id:'night-popper',weather:'clear',action:'popper',duration:4400},
  {id:'night-courier',weather:'cloudy',action:'courier',duration:9000},
  {id:'work-night-rain',weather:'rain',action:'work',duration:4900}
];
const pixelScenario={id:'pixel-work-transition',weather:null,action:'pixel-transition',duration:5200};
const scenarios=choices.scenarios?choices.scenarios.split(',').map(id=>{
  const scenario=[...defaultScenarios,pixelScenario].find(entry=>entry.id===id);
  assert.ok(scenario,'Unknown scenario: '+id);
  return scenario;
}):defaultScenarios;
assert.equal(scenarios.length,new Set(scenarios).size,'Repeated scenario');
const pixelSelected=scenarios.includes(pixelScenario);
const durationKeys=['TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration'];
const host=await setup({baseline}),started=new Date().toISOString(),runs=[],cleanup=[],sources={};
const counters=async cdp=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(k=>[k.name,k.value]));
async function cleanCounters(cdp){
  await cdp.send('HeapProfiler.collectGarbage');
  return {heapBytes:(await counters(cdp)).JSHeapUsedSize,...await cdp.send('Memory.getDOMCounters')};
}
async function prepare(page,{weather,action},controlled){
  await page.evaluate(({weather,action})=>{
    function field(id,value){
      const el=document.getElementById(id);
      if(el.type==='checkbox')el.checked=value;else el.value=value;
      el.dispatchEvent(new Event('change',{bubbles:true}));
    }
    const camera=document.getElementById('auto-cinematics');
    if(camera.getAttribute('aria-pressed')==='true')camera.click();
    for(const [id,on] of [['auto-rotate',false],['idle-motion',false],['reduced-motion',false],
      ['office-life',!!weather],['atmosphere-enabled',!!weather]])field(id,on);
    if(weather){field('atmosphere-time','night');field('atmosphere-weather',weather);}
    if(action==='popper')field('life-kind','popper');
    if(action==='courier'){field('receiving-route','desk-drop');field('courier-variant','reginald:funny-b');}
    if(action==='work')field('outcome','dispatch');
    if(action==='pixel-transition'){
      field('outcome','local');field('long-work',true);field('sample-arrival','email');
    }
  },{weather,action});
  if(controlled)await page.evaluate(()=>window.__advance(256,16));
  else await page.waitForTimeout(480);
}
function summarize(gaps){
  const sorted=gaps.toSorted((a,b)=>a-b);
  const at=p=>sorted[Math.max(0,Math.ceil(sorted.length*p)-1)];
  return {intervals:sorted.length,p50:at(.5),p95:at(.95),p99:at(.99),max:sorted.at(-1),over25:gaps.filter(x=>x>25).length};
}
async function native(version,scenario,ordinal){
  const {page,context}=await host.pageFor(version,{controlled:false,viewport,seed:.69});
  try {
    await prepare(page,scenario,false);
    if(scenario===pixelScenario){
      await page.evaluate(()=>document.getElementById('play-cycle').click());
      await page.waitForFunction(()=>{
        const {renderedPose}=pixelPreview.getSensory();
        return pixelPreview.getMotion().phase.startsWith('Considering')
          && renderedPose.viewWeights?.thinking>.85 && !document.getElementById('demo-intake').disabled;
      },null,{timeout:45000});
    }
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const beforeGC=await cleanCounters(cdp),before=await counters(cdp);
    const data=await page.evaluate(({action,duration})=>new Promise((resolve,reject)=>{
      const button={popper:'preview-life',courier:'preview-receiving',work:'play-cycle','pixel-transition':'demo-intake'}[action];
      const measureHead=action==='pixel-transition',transitions=[];
      let lastKey;
      const owned='[data-celebration="popper"],[data-popper-confetti],[data-courier-actor],[data-courier-overlay]';
      function observed(elapsed){
        const svg=document.querySelector('#workstation');
        return {elapsed,lighting:svg.dataset.atmosphereTime??null,weather:svg.dataset.atmosphereWeather??null,
          ...(measureHead?{phase:pixelPreview.getMotion().phase,pending:pixelPreview.getState().queued.length}:{}),
          foreground:pixelPreview.getLife().foreground,busy:pixelPreview.getMotion().busy,
          courier:svg.querySelector('[data-courier-actor]')?.getAttribute('data-courier-phase')??null,
          confetti:svg.querySelectorAll('[data-popper-confetti] [data-confetti]').length,
          owned:svg.querySelectorAll(owned).length};
      }
      const gaps=[],witnesses=[];
      let start,previous,next=0;
      function tick(t){
        try{
          if(start===undefined){start=t;if(button)document.getElementById(button).click();}
          if(previous!==undefined)gaps.push(Math.round((t-previous)*1000)/1000);
          previous=t;
          const elapsed=t-start;
          if(measureHead){
            const {behavior,renderedPose}=pixelPreview.getSensory();
            const weights=renderedPose.viewWeights??{[renderedPose.view]:1};
            const active=Object.entries(weights).filter(([,weight])=>weight>.15).map(([view])=>view).sort();
            const key=behavior+'|'+active.join('/');
            if(key!==lastKey){
              transitions.push({elapsed,behavior,active,weights});
              lastKey=key;
            }
          }
          if(elapsed>=next){witnesses.push(observed(elapsed));next=elapsed+250;}
          if(elapsed<duration){requestAnimationFrame(tick);return;}
          resolve({gaps,witnesses,elapsed,final:observed(elapsed),...(measureHead?{transitions}:{})});
        }catch(error){reject(error);}
      }
      requestAnimationFrame(tick);
    }),scenario);
    const after=await counters(cdp);
    const afterGC=await cleanCounters(cdp);
    assert.ok(data.gaps.length>scenario.duration/40,scenario.id+' native sample too sparse');
    if(scenario.weather){
      assert.ok(data.witnesses.every(row=>row.lighting==='Night'&&row.weather===scenario.weather),JSON.stringify(data.witnesses));
    }else assert.ok(data.witnesses.every(row=>row.weather===null));
    switch(scenario.action){
      case 'popper':
        assert.ok(data.witnesses.some(row=>row.foreground==='popper'));
        if(version==='current')assert.ok(data.witnesses.some(row=>row.confetti===12));
        assert.equal(data.final.owned,0);
        break;
      case 'courier':
        assert.ok(data.witnesses.some(row=>row.courier==='insert'));
        assert.equal(data.final.owned,0);
        break;
      case 'work':
        assert.ok(data.witnesses.some(row=>row.busy));
        break;
      case 'pixel-transition':
        assert.ok(data.witnesses.every(row=>row.busy));
        assert.ok(data.witnesses.some(row=>row.phase.startsWith('Considering')));
        assert.ok(data.witnesses.some(row=>row.phase.startsWith('Writing')));
        assert.ok(data.witnesses.some(row=>row.pending>0));
        assert.ok(data.transitions.some(row=>row.behavior==='intake'&&row.active.length>1),JSON.stringify(data.transitions));
        break;
    }
    const perFrameMs=Object.fromEntries(durationKeys.map(k=>[k,(after[k]-before[k])*1000/data.gaps.length]));
    runs.push({version,scenario:scenario.id,ordinal,...data,perFrameMs,summary:summarize(data.gaps),beforeGC,afterGC});
  }finally{await context.close();}
}
async function lifecycle(version){
  const scenario=defaultScenarios.find(s=>s.action==='popper');
  const {page,context}=await host.pageFor(version,{controlled:true,viewport,seed:.69});
  try{
    await prepare(page,scenario,true);
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const cold=await cleanCounters(cdp);
    // A first authored cycle warms Chrome's lazily decoded SVG/DOM resources
    // on both revisions. Measure retained change against the same settled scene.
    await page.evaluate(async ()=>{
      document.getElementById('play-cycle').click();
      await window.__advance(26000,16);
      document.getElementById('reset-preview').click();
      await window.__advance(160,16);
    });
    const initial=await cleanCounters(cdp),cycles=[];
    for(let cycle=1;cycle<=2;cycle++){
      const rows=await page.evaluate(async ()=>{
      const advance=ms=>window.__advance(ms,16);
      const button=id=>document.getElementById(id).click();
      const owned=()=>document.querySelectorAll('[data-celebration="popper"],[data-popper-confetti],[data-courier-actor],[data-courier-overlay]').length;
      const rows=[];
      for(const action of ['complete','stop','work']){
        button('preview-life');
        await advance(1904);
        const during=owned();
        if(action==='stop')button('stop-cycle');
        if(action==='work')button('play-cycle');
        await advance(action==='work'?14000:2500);
        rows.push({action,during,remaining:owned()});
        button('reset-preview');await advance(80);
      }
      return rows;
      });
      const final=await cleanCounters(cdp);
      cycles.push({cycle,final,rows});
    }
    cleanup.push({version,mode:'accelerated forward 16 ms RAF',cold,initial,cycles});
    for(const {final,rows} of cycles){
      assert.ok(rows.every(row=>row.during>0&&row.remaining===0),JSON.stringify(rows));
      assert.equal(final.documents,initial.documents);
      assert.equal(final.jsEventListeners,initial.jsEventListeners);
    }
  }finally{await context.close();}
}
async function pixelLifecycle(version){
  const {page,context}=await host.pageFor(version,{controlled:true,viewport,seed:.69});
  try{
    await prepare(page,pixelScenario,true);
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    async function cycle(){
      return page.evaluate(async ()=>{
        const click=id=>document.getElementById(id).click();
        const advance=ms=>window.__advance(ms,16);
        const sense=()=>pixelPreview.getSensory();
        const admission=()=>pixelPreview.getMotion().phase.startsWith('Considering')
          && sense().renderedPose.viewWeights?.thinking>.85 && !document.getElementById('demo-intake').disabled;
        click('play-cycle');
        for(let elapsed=0;elapsed<43000&&!admission();elapsed+=32)await advance(32);
        if(!admission())throw new Error('Pixel sustained thinking never reached ordinary intake eligibility');
        click('demo-intake');
        let mixed=0,intakeMixed=0;
        for(let elapsed=0;elapsed<5200;elapsed+=16){
          await advance(16);
          const {behavior,renderedPose}=sense();
          if(Object.values(renderedPose.viewWeights??{}).filter(w=>w>.15).length>1){
            mixed++;
            if(behavior==='intake')intakeMixed++;
          }
        }
        const pending=pixelPreview.getState().queued.length;
        click('reset-preview');
        // Let the real authored head blend and work-ledger teardown settle.
        await advance(1600);
        const {renderedPose}=sense(),motion=pixelPreview.getMotion();
        const head=document.querySelector('[data-part="pixel-head"]');
        return {mixed,intakeMixed,pending,busy:motion.busy,held:motion.held,receiving:pixelPreview.getReceiving().active,
          view:renderedPose.view,singleView:Object.values(renderedPose.viewWeights??{front:1}).filter(w=>w>.001).length,
          headNodes:head?.querySelectorAll('*').length};
      });
    }
    const cold=await cleanCounters(cdp),warm=await cycle(),initial=await cleanCounters(cdp),cycles=[];
    for(let repeat=1;repeat<=2;repeat++){
      const state=await cycle(),final=await cleanCounters(cdp);
      cycles.push({repeat,state,final});
    }
    cleanup.push({version,mode:'accelerated Pixel thinking/receipt and reset, 16 ms',cold,warm,initial,cycles});
    assert.ok([warm,...cycles.map(row=>row.state)].every(state=>state.mixed>0&&state.pending===1&&!state.busy
      &&!Object.keys(state.held).length&&!state.receiving&&state.view==='front'&&state.singleView===1
      &&state.headNodes===warm.headNodes),JSON.stringify({warm,cycles}));
    for(const {final} of cycles){
      for(const kind of ['documents','nodes','jsEventListeners'])assert.equal(final[kind],initial[kind],kind);
    }
  }finally{await context.close();}
}
let failure,complete=false;
try{
  if(phase!=='cleanup'){
    for(const version of ['base','current']){
      const {context}=await host.pageFor(version,{controlled:false,viewport});
      await context.close();
    }
    for(const scenario of scenarios){
      for(const [i,version] of order.entries()){
        await native(version,scenario,i+1);
        const {summary,perFrameMs}=runs.at(-1);
        console.log(JSON.stringify({case:scenario.id,version,ordinal:i+1,...summary,taskMs:perFrameMs.TaskDuration}));
      }
    }
  }
  if(phase!=='native')for(const version of ['base','current'])await (pixelSelected?pixelLifecycle:lifecycle)(version);
  for(const [version,pin] of [['base',baseline],['current',candidate]]){
    let bytes=0;
    for(const [file,digest] of Object.entries(host.sources[version])){
      const actual=pin==='current'?await readFile(path.join(repo,file)):git('show',pin+':'+file);
      assert.equal(sha(actual),digest,file);
      bytes+=actual.length;
    }
    sources[version]={pin,files:Object.keys(host.sources[version]).length,bytes,sha256:host.sources[version]};
  }
  assert.deepEqual(host.errors,[]);
  complete=true;
}catch(error){failure=error.stack;throw error;}
finally{
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({complete,failure,started,finished:new Date().toISOString(),
    baseline,candidate,phase,host:os.hostname(),platform:process.platform,os:os.release(),cpu:os.cpus()[0]?.model,
    browser:host.browser.version(),viewport,order,scenarios,speakerOutput:'Muted native Chromium, production viewer controls',
    runs,cleanup,sources,served:host.sources,errors:host.errors,driverSha256:sha(await readFile(new URL(import.meta.url)))},null,2)+'\n');
  await host.close();
}
