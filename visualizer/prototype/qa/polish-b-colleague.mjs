import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
const out=process.argv[2];if(!out)throw Error('output directory required');
await mkdir(out,{recursive:true});const h=await setup(),cases=[];
try{
 for(const [character,room] of [['pixel','bright'],['nexus','study'],['atlas','observatory'],['aureus','conservatory']]){
  const {context,page}=await h.pageFor('current');
  if(character!=='pixel'){
   await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);
   await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{polling:50,timeout:15000});
  }
  if(room!=='bright'){
   await page.evaluate(c=>document.querySelector('.room-picker button[data-room="'+c+'"]').click(),room);
   await page.waitForFunction(c=>pixelPreview.getMotion().room===c,room,{polling:50,timeout:15000});
  }
  const initial=await page.evaluate(()=>pixelPreview.getState());
  await page.evaluate(()=>{document.getElementById('life-kind').value='passer';document.getElementById('preview-life').click()});
  await page.evaluate(()=>window.__advance(96));
  assert.equal(await page.evaluate(()=>pixelPreview.getLife().background),'passer');
  let prior=0;const rows=[];
  for(const [stage,ms] of [['entry',800],['approach',2200],['wave',3300],['answer',4300],['depart',5600],['exit',7100],['clear',7800]]){
   await page.evaluate(ms=>window.__advance(ms),ms-prior);prior=ms;
   await page.locator('#workstation').screenshot({path:path.join(out,character+'-'+stage+'.jpg'),type:'jpeg',quality:90});
   rows.push(await page.evaluate(stage=>({stage,life:pixelPreview.getLife(),state:pixelPreview.getState(),pose:pixelPreview.getSensory().renderedPose,extras:document.querySelectorAll('[data-office-extra]').length,cues:pixelPreview.trace().filter(e=>e.kind==='cue'&&e.id?.startsWith('colleague-'))}),stage));
  }
  assert.equal(rows.at(-1).extras,0);assert.equal(rows.at(-1).life.background,null);
  assert.deepEqual(rows.at(-1).state,initial);
  assert.equal(rows.at(-1).cues.length,2);
  assert.ok(rows.find(r=>r.stage==='answer').pose.gazeX<-.25);
  assert.equal(await page.evaluate(()=>pixelPreview.getDiscoveries().discovered),0);
  // Stop during the greeting and confirm that both actors/overlays clear.
  await page.evaluate(()=>{document.getElementById('preview-life').click()});
  await page.evaluate(()=>window.__advance(3400));
  assert.equal(await page.evaluate(()=>pixelPreview.getLife().background),'passer');
  await page.evaluate(()=>document.getElementById('stop-cycle').click());
  await page.evaluate(()=>window.__advance(200));
  assert.equal(await page.evaluate(()=>document.querySelectorAll('[data-office-extra]').length),0);
  cases.push({character,room,rows});
  await context.close();console.log(character,'PASS');
 }
 assert.deepEqual(h.errors,[]);
 await writeFile(path.join(out,'receipt.json'),JSON.stringify({method:'controlled 32ms RAF real Chromium renders, self-review only',browser:h.browser.version(),sources:h.sources,errors:h.errors,cases},null,2)+'\n');
}finally{await h.close();}
