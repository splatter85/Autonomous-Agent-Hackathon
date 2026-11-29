import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
const baseline='362347a15681840326f7bd4ad13af7db1f1fb7d5',out=process.argv[2];
if(!out)throw Error('output directory required');
await mkdir(out,{recursive:true});const h=await setup({baseline}),rest={},scan=[];
try{
 for(const version of ['base','current']){
  const {page,context}=await h.pageFor(version);
  await page.evaluate(()=>document.querySelector('[data-character="aureus"]').click());
  await page.waitForFunction(()=>pixelPreview.getMotion().character==='aureus',null,{polling:50,timeout:15000});
  rest[version]=await page.evaluate(()=>pixelPreview.getAnchors());
  await page.locator('#workstation').screenshot({path:path.join(out,'aureus-'+version+'.jpg'),type:'jpeg',quality:92});await context.close();
 }
 assert.ok(rest.base.leftElbow.x-rest.current.leftElbow.x>40&&rest.current.rightElbow.x-rest.base.rightElbow.x>40);
 for(const k of ['leftGrip','rightGrip','leftWrist','rightWrist'])assert.deepEqual(rest.base[k],rest.current[k]);
 const {page,context}=await h.pageFor('current',{idle:true});
 await page.evaluate(()=>document.querySelector('[data-character="atlas"]').click());
 await page.waitForFunction(()=>pixelPreview.getMotion().character==='atlas',null,{polling:50,timeout:15000});
 await page.evaluate(()=>{document.getElementById('office-life').checked=false;document.getElementById('office-life').dispatchEvent(new Event('change',{bubbles:true}));document.getElementById('idle-motion').checked=true;document.getElementById('idle-motion').dispatchEvent(new Event('change',{bubbles:true}));});
 await page.evaluate(()=>{document.getElementById('reduced-motion').checked=true;document.getElementById('reduced-motion').dispatchEvent(new Event('change',{bubbles:true}));document.getElementById('outcome').value='local';document.getElementById('play-cycle').click();});
 for(let i=0;i<30;i++){await page.evaluate(()=>window.__advance(1000));if(await page.evaluate(()=>pixelPreview.getIdle().eligible))break;}
 assert.equal(await page.evaluate(()=>pixelPreview.getIdle().eligible),true);
 await page.evaluate(()=>{document.getElementById('reduced-motion').checked=false;document.getElementById('reduced-motion').dispatchEvent(new Event('change',{bubbles:true}));});
 for(let i=0;i<100;i++){
  await page.evaluate(()=>window.__advance(320));
  const s=await page.evaluate(()=>({pose:pixelPreview.getSensory().renderedPose,lens:document.querySelector('[data-cast-part="moving-lens"]').getAttribute('transform')}));
  scan.push(s);
  if(s.pose.gazeX<-.90&&!scan.some((v,j)=>j<i&&v.pose.gazeX<-.90))await page.locator('#workstation').screenshot({path:path.join(out,'atlas-left.jpg'),type:'jpeg',quality:92});
  if(s.pose.gazeX>.90&&!scan.some((v,j)=>j<i&&v.pose.gazeX>.90))await page.locator('#workstation').screenshot({path:path.join(out,'atlas-right.jpg'),type:'jpeg',quality:92});
 }
 assert.ok(scan.some(s=>s.pose.gazeX<-.9)&&scan.some(s=>s.pose.gazeX>.9),'Atlas rendered pose did not reach both scan extremes');
 await context.close();
 assert.deepEqual(h.errors,[]);
 await writeFile(path.join(out,'receipt.json'),JSON.stringify({baseline,rest,scan,sources:h.sources,errors:h.errors,method:'controlled real Chromium rendering; author verification'},null,2)+'\n');
 console.log('Aureus rest anchors and Atlas both gaze extremes PASS');
}finally{await h.close();}
