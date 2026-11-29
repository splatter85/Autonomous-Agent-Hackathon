import assert from 'node:assert/strict';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {checkpoint,setup} from './polish-a-review-browser.mjs';

const output=process.argv[2];
if(!output)throw Error('Pass an output directory for the silent native-clock recordings');
await mkdir(output,{recursive:true});
const h=await setup(),captures=[];
try {
 for(const [character,kind] of [['pixel','desk-top'],['aureus','desk-keepsake']]){
  const {page,context}=await h.pageFor('current',{controlled:false,recordVideo:{dir:output,size:{width:1440,height:1050}}});
  const video=page.video();
  if(character!=='pixel'){
   await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);
   await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{polling:50});
  }
  const started=await page.evaluate(kind=>{
   document.querySelector('#life-kind').value=kind;
   document.querySelector('#preview-life').click();
   return {at:performance.now(),task:pixelPreview.getDesk(),work:pixelPreview.getState()};
  },kind);
  assert.equal(started.task?.kind,kind);
  await page.waitForFunction(()=>pixelPreview.getDesk()?.canInteract===true,null,{timeout:14000});
  await page.keyboard.press('Tab');
  await page.locator('#desk-object-action').focus();
  await page.keyboard.press('Enter');
  await page.waitForFunction(()=>pixelPreview.getDesk()===null,null,{timeout:15000});
  const end=await page.evaluate(()=>({at:performance.now(),work:pixelPreview.getState(),journal:pixelPreview.getDiscoveries().discovered,
    props:document.querySelectorAll('[data-desk-prop]').length,actions:pixelPreview.trace().filter(x=>x.kind==='desk.interact').length}));
  assert.equal(end.props,0);
  assert.equal(end.journal,0);
  assert.equal(end.actions,1);
  assert.deepEqual(end.work,started.work);
  await context.close();
  const file=character+'-'+kind+'-native.webm',target=path.join(output,file);
  await video.saveAs(target);
  await video.delete();
  const bytes=await readFile(target);
  captures.push({character,kind,file,sha256:createHash('sha256').update(bytes).digest('hex'),bytes:bytes.length,elapsedWallMs:end.at-started.at});
  console.log(file,bytes.length);
 }
 assert.deepEqual(h.errors,[]);
 await writeFile(path.join(output,'native-video.json'),JSON.stringify({checkpoint,browser:h.browser.version(),method:'Muted headless native RAF, 1440 × 1050 at device scale 1, authored previews with keyboard activation.',captures,sources:h.sources,errors:h.errors},null,2)+'\n');
}finally{await h.close();}
