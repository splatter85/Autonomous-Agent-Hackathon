import assert from 'node:assert/strict';
import path from 'node:path';
import fs from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const {setup}=await import(pathToFileURL(path.resolve('visualizer/prototype/qa/polish-a-review-browser.mjs')));
const host=await setup();
try{
  const {page,context}=await host.pageFor('current',{controlled:false});
  await page.goto(new URL('test-studio.html',page.url()).href,{waitUntil:'networkidle'});
  const frame=page.frames().find(f=>f!==page.mainFrame());
  await frame.waitForFunction(()=>window.visualizerStudio?.status().ready);
  await frame.evaluate(()=>visualizerStudio.run('work.extended',{sound:false,speed:2}));
  await frame.waitForFunction(()=>{
    if(pixelPreview.getMotion().phase!=='Writing with the nib on the paper')return false;
    visualizerStudio.command('pause');return true;
  },null,{polling:'raf',timeout:40000});
  const result=await frame.evaluate(async()=>{
    const read=()=>({studio:visualizerStudio.status().phase,canonical:pixelPreview.getMotion().phase,held:pixelPreview.getMotion().held,pen:pixelPreview.getMotion().props.pen});
    const before=read();await new Promise(r=>setTimeout(r,420));const after=read();
    const {metadata,blob}=await visualizerStudio.capture();
    return {before,after,metadata,bytes:blob.size};
  });
  assert.deepEqual(result.after,result.before);assert.equal(result.before.canonical,'Writing with the nib on the paper');
  assert.equal(result.before.studio,result.before.canonical);assert.equal(result.metadata.phase,result.before.canonical);
  assert.ok(result.bytes>100000);assert.deepEqual(host.errors,[]);
  const receipt={complete:true,nativeWindowMs:420,browser:host.browser.version(),...result,served:host.sources.current,
    driverSha256:createHash('sha256').update(await fs.readFile(new URL(import.meta.url))).digest('hex')};
  await fs.writeFile(process.argv[2],JSON.stringify(receipt,null,2)+'\n');
  console.log(result.before.studio,result.metadata.phase,result.bytes);await context.close();
}finally{await host.close();}
