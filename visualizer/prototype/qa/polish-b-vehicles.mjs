import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
const out=process.argv[2];if(!out)throw Error('output directory required');
await mkdir(out,{recursive:true});const h=await setup(),cases=[];
const stages={cleaner:[['dock',300],['departure',2700],['cleaning',6200],['turn',8000],['return',10500],['docking',13600],['clear',14300]],'delivery-cart':[['entry',1700],['approach',4200],['stop',7100],['depart',9300],['side-aisle',12600],['exit',13900],['clear',14800]]};
try{
 for(const [character,room] of [['pixel','bright'],['nexus','study'],['atlas','observatory'],['aureus','conservatory']]){
  const {context,page}=await h.pageFor('current');
  if(character!=='pixel'){await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{polling:50,timeout:15000});}
  if(room!=='bright'){await page.evaluate(c=>document.querySelector('.room-picker button[data-room="'+c+'"]').click(),room);await page.waitForFunction(c=>pixelPreview.getMotion().room===c,room,{polling:50,timeout:15000});}
  const initial=await page.evaluate(()=>pixelPreview.getState());
  for(const kind of Object.keys(stages)){
   const preview=()=>page.evaluate(k=>{document.getElementById('life-kind').value=k;document.getElementById('preview-life').click()},kind);
   const beforeCues=await page.evaluate(()=>pixelPreview.trace().filter(e=>e.kind==='cue'&&e.id?.startsWith('vehicle-')).length);
   await preview();await page.evaluate(()=>window.__advance(96));assert.equal(await page.evaluate(()=>pixelPreview.getLife().background),kind);
   const rows=[];let prior=0;
   for(const [stage,ms] of stages[kind]){
    await page.evaluate(ms=>window.__advance(ms),ms-prior);prior=ms;
    await page.locator('#workstation').screenshot({path:path.join(out,character+'-'+kind+'-'+stage+'.jpg'),type:'jpeg',quality:90});
    rows.push(await page.evaluate(stage=>({stage,life:pixelPreview.getLife(),state:pixelPreview.getState(),vehicle:[...document.querySelectorAll('[data-office-vehicle]')].map(e=>({kind:e.getAttribute('data-office-vehicle'),phase:e.getAttribute('data-vehicle-phase'),transform:e.getAttribute('transform'),wheels:[...e.querySelectorAll('[data-vehicle-wheel]')].map(w=>w.getAttribute('transform'))})),cues:pixelPreview.trace().filter(e=>e.kind==='cue'&&e.id?.startsWith('vehicle-'))}),stage));
   }
   assert.equal(rows.at(-1).vehicle.length,0);assert.equal(rows.at(-1).life.background,null);assert.deepEqual(rows.at(-1).state,initial);
   assert.equal(rows.at(-1).cues.length-beforeCues,3);
   assert.equal(await page.evaluate(()=>pixelPreview.getDiscoveries().discovered),0);
   await preview();await page.evaluate(k=>window.__advance(k==='cleaner'?6200:7100),kind);
   assert.equal(await page.evaluate(()=>pixelPreview.getLife().background),kind);
   await page.evaluate(()=>document.getElementById('stop-cycle').click());await page.evaluate(()=>window.__advance(200));
   assert.equal(await page.evaluate(()=>document.querySelectorAll('[data-office-vehicle]').length),0);
   cases.push({character,room,kind,rows});console.log(character,kind,'PASS');
  }
  // Actual demo work takes immediate priority; visual-only egress can finish while work proceeds.
  await page.evaluate(()=>{document.getElementById('life-kind').value='delivery-cart';document.getElementById('preview-life').click()});
  await page.evaluate(()=>window.__advance(7100));
  await page.evaluate(()=>document.getElementById('play-cycle').click());
  const interrupted=await page.evaluate(()=>({life:pixelPreview.getLife(),motion:pixelPreview.getMotion(),state:pixelPreview.getState(),vehicle:document.querySelector('[data-office-vehicle]')?.getAttribute('data-vehicle-phase')}));
  assert.equal(interrupted.life.background,null);assert.equal(interrupted.life.retiring,true);assert.equal(interrupted.motion.busy,true);
  assert.equal(interrupted.vehicle,'interrupted-egress');
  await page.evaluate(()=>window.__advance(2200));assert.equal(await page.evaluate(()=>document.querySelectorAll('[data-office-vehicle]').length),0);
  await context.close();
 }
 assert.deepEqual(h.errors,[]);
 await writeFile(path.join(out,'receipt.json'),JSON.stringify({method:'controlled 32ms RAF; rendered Chromium; self-review only',browser:h.browser.version(),sources:h.sources,errors:h.errors,cases},null,2)+'\n');
}finally{await h.close();}
