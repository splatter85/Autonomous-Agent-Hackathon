import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup,checkpoint} from './polish-a-review-browser.mjs';
const output=process.argv[2];
if(!output)throw Error('Pass an output directory for the native audio scheduling receipt');
await mkdir(output,{recursive:true});
const h=await setup(),cases=[];
try{
for(const [character,kind] of [['pixel','desk-top'],['aureus','desk-keepsake']]){
 const {page,context}=await h.pageFor('current',{controlled:false});
 if(character!=='pixel'){await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{polling:50});}
 await page.evaluate(()=>document.querySelector('#sound-toggle').click());
 await page.waitForFunction(()=>pixelPreview.sound.enabled===true,null,{timeout:6000});
 await page.evaluate(k=>{document.querySelector('#life-kind').value=k;document.getElementById('preview-life').click()},kind);
 await page.waitForFunction(()=>pixelPreview.getDesk()?.canInteract===true,null,{timeout:11000});
 await page.locator('#desk-object-action').focus();await page.keyboard.press('Enter');
 await page.waitForFunction(()=>pixelPreview.getDesk()===null,null,{timeout:13000});
 const sample=await page.evaluate(()=>({audio:pixelPreview.sound.trace().filter(e=>['top-contact','keepsake-contact'].includes(e.name)),visual:pixelPreview.trace().filter(e=>['top-contact','keepsake-contact'].includes(e.name))}));
 const beats=sample.audio.map(e=>e.id.split('-').at(-1));
 assert.deepEqual(beats,kind==='desk-top'?['pickup','placement','interact','return']:['pickup','interact','return']);
 const caseResult={character,kind,...sample};cases.push(caseResult);console.log(character,kind,beats,sample.audio.map(e=>e.disposition));
 await context.close();
}
 await writeFile(path.join(output,'native-audio.json'),JSON.stringify({checkpoint,browser:h.browser.version(),method:'Native Chromium animation clock; browser audio enabled, host audio muted; keyboard activation.',errors:h.errors,sources:h.sources,cases},null,2)+'\n');
 assert.ok(cases.every(c=>c.audio.every(e=>e.disposition==='played')),'One or more native desk voices were coalesced');
}finally{await h.close();}
