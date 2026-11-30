// Frozen-source ordinary viewer checks for a pose change after a known mixed frame.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const [pin,out,option]=process.argv.slice(2);
assert.ok(out&&(pin==='current'||/^[0-9a-f]{40}$/.test(pin??'')));
const sourceBase=pin==='current'?'1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9':pin;
const version=pin==='current'?'current':'base';
assert.ok(option==='--expected-stale'||option==='--expected-fixed');
const fixed=option==='--expected-fixed';
await mkdir(out);
const host=await setup({baseline:sourceBase}),cases=[];
const sha=data=>createHash('sha256').update(data).digest('hex');
const advance=(page,ms)=>page.evaluate(ms=>window.__advance(ms,16),ms);
async function read(page){
  return page.evaluate(()=>{
    const m=pixelPreview.getMotion(),q=pixelPreview.getState(),p=pixelPreview.getPose();
    const s=pixelPreview.getSensory(),render=s.renderedPose;
    const group=[...document.querySelectorAll('[data-part="pixel-head"] g[mask*="-shared-visor"]')]
      .filter(node=>getComputedStyle(node).display!=='none');
    return {animationMs:s.animationTime,behavior:s.behavior,view:render.view,baseView:p.view,
      weights:render.viewWeights??{[render.view]:1},baseWeights:p.viewWeights??null,
      visor:group.length,phase:m.phase,busy:m.busy,held:Object.keys(m.held),
      receiving:pixelPreview.getReceiving().active!==null,source:pixelPreview.getObservation(),
      facts:['received','completed','dispatched','delivered','reviews'].map(key=>q[key].length),
      active:q.activeItem,pending:q.queued};
  });
}
async function reachMix(page){
  await page.evaluate(()=>{
    function field(id,v){
      const n=document.getElementById(id);
      if(n.type==='checkbox')n.checked=v;else n.value=v;
      n.dispatchEvent(new Event('change',{bubbles:true}));
    }
    for(const id of ['idle-motion','office-life','atmosphere-enabled','auto-rotate','reduced-motion'])field(id,false);
    field('long-work',true);field('outcome','local');field('sample-arrival','email');
    const camera=document.getElementById('auto-cinematics');
    if(camera.getAttribute('aria-pressed')==='true')camera.click();
    document.getElementById('play-cycle').click();
  });
  await page.evaluate(async ()=>{
    const prime=()=>pixelPreview.getMotion().phase.startsWith('Considering')
      && pixelPreview.getSensory().renderedPose.viewWeights?.thinking>.85&&!document.getElementById('demo-intake').disabled;
    for(let n=0;n<1200&&!prime();n++)await window.__advance(32,16);
    if(!prime())throw new Error('The ordinary intake never became eligible during thinking.');
    document.getElementById('demo-intake').click();
    for(let n=0;n<330;n++){
      await window.__advance(16,16);
      const s=pixelPreview.getSensory();
      if(s.behavior==='intake'&&pixelPreview.getMotion().busy&&
        Object.values(s.renderedPose.viewWeights??{}).filter(w=>w>.2).length>1)return;
    }
    throw new Error('No painted mixed pose during the receipt.');
  });
}
async function photo(page,name){
  const bounds=await page.locator('#workstation').evaluate(svg=>{
    // Measure only the visible head region. The SVG head group also owns
    // offscreen definitions, which would otherwise expand its element bounds.
    const matrix=svg.getScreenCTM();
    const a=new DOMPoint(590,174).matrixTransform(matrix);
    const b=new DOMPoint(928,435).matrixTransform(matrix);
    return {x:Math.floor(a.x),y:Math.floor(a.y),width:Math.ceil(b.x)-Math.floor(a.x),height:Math.ceil(b.y)-Math.floor(a.y)};
  });
  assert.ok(bounds.width>50&&bounds.height>50);
  const image=await page.screenshot({clip:bounds,type:'png',path:path.join(out,name+'.png')});
  return {file:name+'.png',sha256:sha(image),width:bounds.width,height:bounds.height};
}
const marks=[0,160,400,1600,3408];
function operationalState(row){return [row.facts,row.active,row.pending,row.source];}
async function check(kind){
  const {page,context}=await host.pageFor(version,{controlled:true,viewport:{width:1536,height:1100},seed:.69});
  try{
    await reachMix(page);
    const before=await read(page);
    before.paint=await photo(page,kind+'-before');
    assert.ok(before.busy&&before.source===null&&Object.values(before.weights).filter(w=>w>.2).length>1);
    let stopped;
    if(kind!=='reset'){
      await page.evaluate(()=>document.getElementById('stop-cycle').click());
      stopped=await read(page);
      stopped.paint=await photo(page,kind+'-stopped');
      assert.deepEqual(stopped.weights,before.weights);
      assert.equal(stopped.paint.sha256,before.paint.sha256,'Stop must preserve actual held-frame head pixels');
      assert.deepEqual(operationalState(stopped),operationalState(before));
      assert.deepEqual(stopped.held,before.held);
    }
    await page.evaluate(kind=>{
      if(kind==='reset')document.getElementById('reset-preview').click();
      else if(kind==='manual')document.querySelector('[data-view="left"]').click();
      else document.getElementById('play-cycle').click();
    },kind);
    let prior=0;
    const after=[];
    const targets=kind==='replay'?[0,160,400,800,1600]:marks;
    for(const target of targets){
      if(target>prior)await advance(page,target-prior);
      prior=target;
      after.push({afterActionMs:target,...await read(page)});
      if(target===0||target===targets.at(-1))after.at(-1).paint=await photo(page,kind+'-after-'+target);
    }
    cases.push({kind,before,stopped,after});
    for(const row of after){
      if(kind==='replay'){
        assert.equal(row.busy,true);assert.equal(row.source,null);
        assert.ok(row.facts[0]>=stopped.facts[0]);
        assert.deepEqual(row.facts.slice(1),stopped.facts.slice(1));
        if(row.afterActionMs>0){
          assert.equal(row.baseView,'left');
          if(fixed)assert.equal(row.baseWeights,null);
          else assert.deepEqual(row.baseWeights,before.weights);
        }
        continue;
      }
      assert.equal(row.busy,false);assert.equal(row.receiving,false);assert.equal(row.source,null);
      const selected=kind==='reset'?'front':'left';
      assert.equal(row.view,selected);
      if(fixed){
        assert.deepEqual(row.weights,{[selected]:1});
        assert.equal(row.visor,0);
      }else assert.deepEqual(row.weights,before.weights);
      if(kind==='reset'){
        assert.deepEqual(row.facts,[0,0,0,0,0]);
        assert.deepEqual(row.held,[]);
      }else{
        assert.deepEqual(operationalState(row),operationalState(stopped));
        assert.deepEqual(row.held,stopped.held);
      }
    }
  }finally{await context.close();}
}
let passed=false,failure;
try{
  for(const kind of ['reset','manual','replay'])await check(kind);
  assert.deepEqual(host.errors,[]);
  const served=host.sources[version];
  const changed=new Set(pin==='current'?['visualizer/prototype/app.js']:[]);
  const immutable=Object.keys(served).filter(name=>!changed.has(name));
  const queries=immutable.map(name=>sourceBase+':'+name+'\n').join('');
  const raw=execFileSync('git',['--no-replace-objects','cat-file','--batch'],{input:queries,maxBuffer:32*1024*1024});
  let pos=0;
  for(const name of immutable){
    const digest=served[name];
    const nl=raw.indexOf(10,pos);
    const [,kind,length]=raw.subarray(pos,nl).toString().split(' ');
    assert.equal(kind,'blob',name);
    const end=nl+1+Number(length);
    assert.equal(sha(raw.subarray(nl+1,end)),digest,name);
    pos=end+1;
  }
  assert.equal(pos,raw.length);
  if(pin==='current'){
    const app=served['visualizer/prototype/app.js'];
    assert.equal(app,'86b16109e3be9e900d6e68ae8c16304bd45e9bc2f842bec891232fdc82fb18d8');
    assert.equal(sha(await readFile('visualizer/prototype/app.js')),app);
  }
  passed=true;
}catch(error){failure=error.stack;throw error;}
finally{
  await host.close();
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({passed,failure,pin,expectation:option,browser:host.browser.version(),
    method:'Controlled 16 ms ordinary rendering; exact Git response hashes and captured head pixels',cases,
    served:host.sources[version],errors:host.errors,driverSha256:sha(await readFile(new URL(import.meta.url)))},null,2)+'\n');
}
console.log(JSON.stringify({passed,pin,expectation:option,cases:cases.length,served:Object.keys(host.sources[version]).length}));
