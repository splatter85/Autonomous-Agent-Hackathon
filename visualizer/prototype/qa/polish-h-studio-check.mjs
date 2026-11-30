// Public continuous bookmarks and real Studio UI; actual PNG evidence, no pose spoofing.
import assert from 'node:assert/strict';
import {mkdir,readdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {CAPTURE_RECIPES} from '../test-studio-inspector.mjs';
const out=process.argv[2];if(!out)throw Error('Pass a new evidence directory.');
await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const h=await setup(),report={cases:[],errors:[],sources:null,completed:false};
let parent;
try{
 const {page,context}=await h.pageFor('current',{controlled:false,entry:'index.html?studio=1',viewport:{width:1536,height:1000}});
 await page.waitForFunction(()=>visualizerStudio?.status().ready);
 for(const [id,character,view]of [
  ['office.thumbs','pixel','hands'],['office.hat','nexus','face'],
  ['office.popper','atlas','effects'],['office.blower','aureus','hands'],
  ['office.fireworks','pixel','effects']]){
  const marks=CAPTURE_RECIPES[id],states=[];
  await page.evaluate(({id,character,ms})=>visualizerStudio.run(id,{character,room:'bright',sound:false,speed:2,captureAtMs:ms}),{id,character,ms:marks[0].ms});
  for(const [i,mark]of marks.entries()){
   if(i)await page.evaluate(ms=>visualizerStudio.command('capture-next',ms),mark.ms);
   await page.waitForFunction(()=>visualizerStudio.status().capture?.reached,null,{timeout:15000});
   const s=await page.evaluate(()=>visualizerStudio.status());
   assert.equal(s.error,null);assert.ok(Math.abs(s.capture.elapsedMs-mark.ms)<.001);
   await page.evaluate(view=>visualizerStudio.command('inspect',{view}),i===0?'scene':view);
   const file=id+'-'+i+'.png';
   await page.locator('#workstation').screenshot({path:path.join(out,file),animations:'allow'});
   const meta=await page.evaluate(async()=>{
    const result=await visualizerStudio.capture();return {...result.metadata,bytes:result.blob.size};
   });
   assert.equal(meta.targetMs,mark.ms);assert.ok(meta.bytes>10000);
   states.push({file,targetMs:mark.ms,actualMs:s.capture.elapsedMs,phase:s.phase,inspection:meta.inspection,bytes:meta.bytes});
  }
  await page.evaluate(()=>visualizerStudio.command('stop'));
  assert.equal(await page.evaluate(()=>visualizerStudio.status().running),false);
  report.cases.push({id,character,states});
 }
 parent=await context.newPage();
 await parent.goto(page.url().replace('index.html?studio=1','test-studio.html'),{waitUntil:'networkidle'});
 await parent.waitForFunction(()=>!document.querySelector('#context').disabled);
 const views=await parent.locator('#inspection-view option').evaluateAll(nodes=>nodes.map(n=>n.value));
 for(const id of ['face','hands','effects'])assert.ok(views.includes(id));
 assert.equal(await parent.locator('#batch-set option[value="entertainment"]').count(),1);
 assert.equal(await parent.locator('#batch-set option[value="stories"]').count(),1);
 await parent.locator('#inspection-panel').evaluate(n=>n.open=true);
 await parent.locator('[data-event-id="office.popper"]').click();
 await parent.locator('#pause').click();
 await parent.locator('#inspection-view').selectOption('hands');
 await parent.locator('#capture-current').click();
 await parent.waitForFunction(()=>document.querySelectorAll('#capture-gallery img').length===1);
 await parent.screenshot({path:path.join(out,'studio-new-controls.png'),fullPage:true});
 report.ui={views,frames:1};
 report.errors=h.errors;assert.deepEqual(h.errors,[]);report.completed=true;
 await context.close();
}finally{
 report.sources=h.sources.current;
 await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
 await h.close();
}
console.log('PASS: five foreground recipes, exact continuous marks, three detail views and real Studio capture UI.');
