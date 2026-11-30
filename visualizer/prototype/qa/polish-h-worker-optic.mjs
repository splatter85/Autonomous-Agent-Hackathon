// Matched Windows Chromium review using public Studio controls and the same viewport.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import {mkdir, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
const baseline='fb7ffdce9b70f725c30095f1104c3e2c07daec63';
const report={baseline,completed:false,rows:[]};
const [directory]=process.argv.slice(2);
if(!directory)throw new Error('Usage: node qa/polish-h-worker-optic.mjs EMPTY_OUTPUT');
const out=path.resolve(directory);
await mkdir(out,{recursive:true});
assert.deepEqual(await readdir(out),[],'Choose a fresh evidence directory');
const h=await setup({baseline});
const expressions=['neutral','focused','curious','happy','concerned','sleepy','surprised','delighted','determined','wake'];
try{
  report.browser=h.browser.version();
  for(const version of ['base','current']){
    const {page,context}=await h.pageFor(version,{viewport:{width:1536,height:1100},controlled:true});
    await page.goto(page.url()+'?studio=1',{waitUntil:'networkidle'});
    await page.waitForFunction(()=>!!window.visualizerStudio);
    const status=()=>page.evaluate(()=>({phase:visualizerStudio.status().phase,motion:pixelPreview.getMotion().phase,pose:pixelPreview.getSensory().renderedPose}));
    const scene=page.locator('#workstation');
    const advance=(ms=16)=>page.evaluate(n=>window.__advance(n,16),ms);
    async function capture(id){
      const clip=await page.evaluate(()=>{
        const matrix=document.querySelector('#workstation').getScreenCTM();
        const a=new DOMPoint(698,420).matrixTransform(matrix);
        const b=new DOMPoint(838,562).matrixTransform(matrix);
        return {x:Math.floor(a.x),y:Math.floor(a.y),width:Math.ceil(b.x)-Math.floor(a.x),height:Math.ceil(b.y)-Math.floor(a.y)};
      });
      const image=await page.screenshot({type:'png',clip,animations:'allow'});
      await writeFile(path.join(out, version+'-'+id+'.png'),image);
      const row={version,id,clip,digest:createHash('sha256').update(image).digest('hex'),...await status()};
      report.rows.push(row);
      return row;
    }
    async function run(id,reducedMotion=false){
      const result=await page.evaluate(async ({id,reducedMotion})=>visualizerStudio.run(id,{character:'atlas',room:'bright',sound:false,speed:1,reducedMotion}),{id,reducedMotion});
      assert.equal(result.error,null,result.error);
    }
    await run('pose.preset-rest');await advance(128);
    for(const name of expressions){
      await run('pose.expression-'+name);await advance(128);
      await capture(name);
    }
    await run('pose.expression-sleepy',true);await advance(128);
    await capture('sleepy-reduced');
    await page.evaluate(()=>{window.hBlinkRun=visualizerStudio.run('pose.blink',{character:'atlas',room:'bright',sound:false,speed:1});});
    for(let i=0;i<25&&!(await status()).pose.blink;i++)await advance();
    assert.equal((await capture('blink')).pose.blink,true);
    await advance(256);
    assert.equal((await capture('blink-restored')).pose.blink,false);
    await run('worker.idle-sleep');
    await advance(64);
    const sleeping=await capture('idle-sleep');
    assert.equal(sleeping.pose.blink,true);
    await run('pose.preset-working');
    await capture('working');
    await scene.screenshot({path:path.join(out, version+'-working-scene.png'),type:'png'});
    await context.close();
  }
  const row=(version,id)=>report.rows.find(row=>row.version===version&&row.id===id);
  assert.equal(row('base','curious').digest,row('base','concerned').digest);
  assert.equal(row('base','curious').digest,row('base','wake').digest);
  assert.equal(new Set(expressions.map(id=>row('current',id).digest)).size,expressions.length);
  assert.equal(row('current','neutral').digest,row('base','neutral').digest);
  assert.equal(row('current','sleepy').digest,row('current','sleepy-reduced').digest);
  assert.notEqual(row('current','sleepy').digest,row('current','blink').digest);
  assert.equal(row('current','blink').digest,row('base','blink').digest);
  assert.equal(row('current','idle-sleep').digest,row('base','idle-sleep').digest);
  assert.equal(row('current','working').digest,row('base','working').digest);
  assert.deepEqual(h.errors,[]);
  report.completed=true;
}finally{
  report.sources=h.sources;
  report.errors=h.errors;
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
  await h.close();
}
