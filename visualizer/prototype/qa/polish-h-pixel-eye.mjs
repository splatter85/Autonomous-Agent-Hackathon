// Package H D04. Actual Chromium paint through the ordinary viewer and a small isolated rig grid.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const baseline='c0a8b4c15de4ae045a6a22e9582397a16da33ec5';
const [destination,...flags]=process.argv.slice(2);
if(!destination)throw new Error('Usage: node qa/polish-h-pixel-eye.mjs EMPTY_OUTPUT [--svg-fallback]');
const out=path.resolve(destination);
await mkdir(out,{recursive:true});
assert.deepEqual(await readdir(out),[],'Choose an empty output directory');
const host=await setup({baseline});
const fallback=flags.includes('--svg-fallback');
const report={baseline,completed:false,browser:host.browser.version(),forcedFallback:fallback,normal:{},grid:{static:[],mixed:[]}};

const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const advance=(page,ms)=>page.evaluate(ms=>window.__advance(ms,16,true),ms);
const sceneCapture=async(page,file,clip)=>digest(await page.screenshot({
  clip,path:path.join(out,file),type:'png',animations:'allow'
}));

async function start(version){
  const options={controlled:true,seed:.69,viewport:{width:1440,height:1050},idle:true};
  const {context,page}=await host.pageFor(version,options);
  if(fallback){
    await context.addInitScript(()=>{
      const support=CSS.supports.bind(CSS);
      CSS.supports=(...args)=>args.includes('plus-lighter')?false:support(...args);
    });
    await page.reload({waitUntil:'networkidle'});
    await advance(page,192);
  }
  return {context,page};
}

async function normalTransition(page,version){
  await page.evaluate(()=>{
    for(const [id,value] of [['idle-motion',true],['auto-rotate',false],['office-life',true],['atmosphere-enabled',true],['long-work',true]]){
      const input=document.getElementById(id);
      input.checked=value;
      input.dispatchEvent(new Event('change',{bubbles:true}));
    }
    for(const id of ['atmosphere-time','atmosphere-weather']){
      const input=document.getElementById(id);input.value='auto';input.dispatchEvent(new Event('change',{bubbles:true}));
    }
    document.getElementById('outcome').value='local';
    document.getElementById('play-cycle').click();
  });
  async function observe(){
    return page.evaluate(()=>{
      const a=pixelPreview,s=a.getSensory(),motion=a.getMotion(),state=a.getState(),pose=s.renderedPose;
      const matrix=document.getElementById('workstation').getScreenCTM();
      const p=new DOMPoint(585,248).matrixTransform(matrix),q=new DOMPoint(925,468).matrixTransform(matrix);
      const visor=document.querySelector('[data-part="pixel-head"] > g[mask]');
      return {ms:s.animationTime,behavior:s.behavior,phase:motion.phase,view:pose.view,weights:pose.viewWeights,
        queued:state.queued.length,ready:!document.getElementById('demo-intake').disabled,
        owner:visor?.getAttribute('display')==='inline'?visor.querySelector('use')?.getAttribute('href'):null,
        clip:{x:Math.floor(p.x),y:Math.floor(p.y),width:Math.ceil(q.x)-Math.floor(p.x),height:Math.ceil(q.y)-Math.floor(p.y)}};
    });
  }
  async function seek(predicate,budget){
    for(let ms=0;ms<budget;ms+=96){
      const row=await observe();
      if(predicate(row))return row;
      await advance(page,96);
    }
    throw new Error('Ordinary Pixel transition fixture did not advance');
  }
  await seek(row=>row.phase.startsWith('Writing'),35000);
  const rows=[];
  for(const ordinal of [1,2]){
    await seek(row=>row.ready,12000);
    await page.evaluate(()=>document.getElementById('demo-intake').click());
    if(ordinal===1){
      await seek(row=>row.queued===1,12000);
      continue;
    }
    // The delivery admits its work fact after its physical receipt. Sample the
    // lead-in, interruption and return through consecutive 16 ms frames.
    await seek(row=>row.ms>=29040,12000);
    for(let index=0;index<57;index++){
      const row=await observe();
      const strong=Object.values(row.weights??{}).filter(weight=>weight>.15).length>1;
      if(strong||index%4===0){
        row.file=version+'-eye-'+row.ms+'.png';
        row.digest=await sceneCapture(page,row.file,row.clip);
      }
      rows.push(row);
      await advance(page,16);
    }
  }
  const mixed=rows.filter(row=>Object.values(row.weights??{}).filter(weight=>weight>.15).length>1);
  assert.ok(mixed.length>=6,'expected the two ordinary thinking/front blends');
  assert.ok(rows.some(row=>row.queued===2&&row.behavior==='intake'));
  assert.ok(mixed.every(row=>(row.owner!==null)===(version==='current')),'only the repaired mixed pose has one visor owner');
  return rows;
}

const views=['front','left','right','working','thinking'];
const fixed=views.flatMap(view=>[{view,gazeX:0,gazeY:0},{view,gazeX:.85,gazeY:-.7}]);
fixed.push({view:'front',blink:true},{view:'front',expression:'happy'},{view:'front',expression:'sleepy'});
const mixed=views.flatMap((a,index)=>views.slice(index+1).map(b=>({
  view:b,viewWeights:{[a]:.47,[b]:.53},gazeX:.65,gazeY:-.3,name:a+'-to-'+b
})));
async function rigGrid(page,version){
  await page.evaluate(async()=>{
    const {createPixelHead}=await import('./pixel-head.js');
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.id='audit-pixel-head';svg.setAttribute('viewBox','-320 -550 640 635');
    svg.setAttribute('style','position:fixed;left:38px;top:50px;width:512px;height:508px;z-index:999;background:#ac9987');
    document.body.appendChild(svg);
    window.__auditPixelHead=createPixelHead(svg,{neck:{x:0,y:0}});
  });
  await page.waitForLoadState('networkidle');
  async function capture(state,name){
    await page.evaluate(state=>window.__auditPixelHead.setPose({view:'front',gazeX:0,gazeY:0,blink:false,expression:'neutral',...state}),state);
    const file=version+'-'+name+'.png';
    const bytes=await page.locator('#audit-pixel-head').screenshot({path:path.join(out,file),type:'png'});
    return {file,state,digest:digest(bytes)};
  }
  const rows=[];
  for(const [index,pose] of fixed.entries())rows.push(await capture(pose,'fixed-'+index));
  if(version==='current')for(const pose of mixed)report.grid.mixed.push(await capture(pose,pose.name));
  return rows;
}

try{
  const staticFrames={};
  for(const version of ['base','current']){
    const {context,page}=await start(version);
    try{
      report.normal[version]=await normalTransition(page,version);
      staticFrames[version]=await rigGrid(page,version);
    }finally{await context.close();}
  }
  for(const [index,before] of staticFrames.base.entries()){
    const after=staticFrames.current[index];
    assert.equal(after.digest,before.digest,'Settled Pixel art changed: '+JSON.stringify(before.state));
    report.grid.static.push({before,after});
  }
  assert.deepEqual(host.errors,[]);
  report.completed=true;
}finally{
  report.sources=host.sources;report.errors=host.errors;
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
  await host.close();
}
