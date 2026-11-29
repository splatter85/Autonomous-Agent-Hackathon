import assert from 'node:assert/strict';
import {mkdir,writeFile,rename} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
const out=process.argv[2];if(!out)throw Error('output directory required');
await mkdir(out,{recursive:true});const h=await setup(),cases=[];
try{
 for(const [kind,expected] of [['passer',['wake-soft','affirmation']],['cleaner',['cleaner-motor','cleaner-motor','cleaner-dock']],['delivery-cart',['cart-roll','cart-chime','cart-roll']]]){
  const {page,context}=await h.pageFor('current',{controlled:false,recordVideo:{dir:out,size:{width:1440,height:1050}}});
  const video=page.video();
  await page.evaluate(()=>document.getElementById('sound-toggle').click());
  await page.waitForFunction(()=>pixelPreview.sound.enabled===true,null,{timeout:6000});
  await page.evaluate(k=>{document.getElementById('life-kind').value=k;document.getElementById('preview-life').click()},kind);
  await page.waitForFunction(k=>pixelPreview.getLife().background===k,kind,{timeout:6000});
  await page.waitForFunction(()=>pixelPreview.getLife().background===null,null,{timeout:20000});
  const result=await page.evaluate(()=>({audio:pixelPreview.sound.trace().filter(e=>e.id?.startsWith('vehicle-')||e.id?.startsWith('colleague-')),visual:pixelPreview.trace().filter(e=>e.kind==='cue'&&(e.id?.startsWith('vehicle-')||e.id?.startsWith('colleague-')))}));
  assert.deepEqual(result.audio.map(e=>e.name),expected);
  assert.ok(result.audio.every(e=>e.disposition==='played'),JSON.stringify(result.audio));
  cases.push({kind,...result});console.log(kind,result.audio.map(e=>e.disposition).join(','));
  await context.close();await rename(await video.path(),path.join(out,kind+'-native.webm'));
 }
 assert.deepEqual(h.errors,[]);
 await writeFile(path.join(out,'native-audio.json'),JSON.stringify({method:'native Chromium animation clock and Web Audio; host muted',browser:h.browser.version(),sources:h.sources,errors:h.errors,cases},null,2)+'\n');
}finally{await h.close();}
