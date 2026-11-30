// Focused cold browser checks for H-only exported lighting and capture behavior.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const [release,out,source,option]=process.argv.slice(2);
assert.ok(release&&out&&/^[0-9a-f]{40}$/.test(source??''));
assert.ok(option===undefined||option==='--mixed-pixel','Unknown cold check option');
await mkdir(out);
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const raw=await readFile(path.join(release,'viewer-release.json')),manifest=JSON.parse(raw);
assert.equal(manifest.sourceCommit,source);
const report={source,manifestSha256:sha(raw),errors:[],marks:[],served:{}};
const mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'};
const server=createServer(async(req,res)=>{
 try {
  const name=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname.slice(1));
  if(name==='favicon.ico'){res.writeHead(204).end();return;}
  assert.ok(Object.hasOwn(manifest.files,name),name);
  const bytes=await readFile(path.join(release,name)),hash=sha(bytes);
  assert.equal(hash,manifest.files[name].sha256);report.served[name]=hash;
  res.writeHead(200,{'Content-Type':mime[path.extname(name)]??'application/octet-stream'}).end(bytes);
 } catch(error) {report.errors.push(error.message);res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
let browser;
try {
 browser=await chromium.launch({headless:true,args:['--mute-audio']});report.browser=browser.version();
 const root='http://127.0.0.1:'+server.address().port;
 const context=await browser.newContext({viewport:{width:1536,height:1000},serviceWorkers:'block'});
 const page=await context.newPage();
 page.on('pageerror',e=>report.errors.push(e.message));
 await context.route('**/*',route=>{
  const url=new URL(route.request().url());
  if(['blob:','data:'].includes(url.protocol))return route.continue();
  if(url.origin!==root||/observation-source|automatic-dj\.config|maintained-observation/.test(url.pathname)){
   report.errors.push('unexpected Studio request '+url.pathname);return route.abort();
  }
  return route.continue();
 });
 await page.goto(root+'/prototype/test-studio.html',{waitUntil:'networkidle'});
 await page.waitForFunction(()=>!document.getElementById('context').disabled);
 const frame=await (await page.locator('#viewer').elementHandle()).contentFrame();
 await frame.evaluate(()=>visualizerStudio.run('environment.time-night',{character:'pixel',room:'study',machine:'retro',inbound:'classic',outlet:'industrial',sound:false}));
 await frame.waitForFunction(()=>document.querySelector('#workstation').dataset.atmosphereTime==='Night');
 report.night=await frame.evaluate(()=>{
  const style=q=>getComputedStyle(document.querySelector(q)).filter;
  return {machine:style('[data-receiving-layer="machine"]'),copier:style('[data-life-layer="fixtures"]'),
    plates:style('[data-layer="indicators"]'),observation:pixelPreview.getObservation()};
 });
 assert.match(report.night.machine,/-plate-light/);assert.match(report.night.copier,/-cast-light/);
 assert.equal(report.night.plates,'none');assert.equal(report.night.observation,null);
 const night=await frame.locator('#workstation').screenshot({path:path.join(out,'study-night.jpg'),type:'jpeg',quality:90});
 report.night.screenshotSha256=sha(night);
 await frame.evaluate(()=>visualizerStudio.run('office.popper',{character:'pixel',room:'bright',speed:2,sound:false,captureAtMs:1750}));
 for(const ms of [1750,2400,3120,3320]){
  if(ms!==1750)await frame.evaluate(ms=>visualizerStudio.command('capture-next',ms),ms);
  await frame.waitForFunction(()=>visualizerStudio.status().capture?.reached||visualizerStudio.status().error);
  const row=await frame.evaluate(()=>{
   const state=visualizerStudio.status(),confetti=document.querySelector('[data-popper-confetti]');
   return {capture:state.capture,phase:state.phase,error:state.error,
     pieces:confetti?.querySelectorAll('[data-confetti]').length??0,
     opacity:confetti?Number(confetti.getAttribute('opacity')):0,observation:pixelPreview.getObservation()};
  });
  assert.equal(row.error,null);assert.equal(row.observation,null);
  assert.ok(Math.abs(row.capture.elapsedMs-ms)<1e-6);
  assert.equal(row.pieces,ms===3320?0:12);
  assert.ok(ms>=3120?row.opacity<.01:row.opacity>.5);
  if(ms===1750){
   await frame.evaluate(()=>visualizerStudio.command('inspect',{view:'effects',solo:false}));
   const png=await frame.evaluate(async()=>{
    const r=await visualizerStudio.capture(),bitmap=await createImageBitmap(r.blob);
    const result={width:bitmap.width,height:bitmap.height,bytes:Array.from(new Uint8Array(await r.blob.arrayBuffer())),metadata:r.metadata};
    bitmap.close();return result;
   });
   assert.equal(png.width,1536);assert.equal(png.height,865);assert.equal(png.metadata.inspection.view,'effects');
   const bytes=Buffer.from(png.bytes);await writeFile(path.join(out,'popper-effects.png'),bytes);
   row.png={width:png.width,height:png.height,sha256:sha(bytes),inspection:png.metadata.inspection};
  }
  report.marks.push({requested:ms,...row});
 }
 await frame.evaluate(()=>visualizerStudio.command('stop'));
 assert.equal(await frame.locator('[data-popper-confetti]').count(),0);
 if(option==='--mixed-pixel'){
  await frame.evaluate(()=>visualizerStudio.run('worker.attention-intake',{
   room:'bright',character:'pixel',speed:.5,sound:false,reducedMotion:false}));
  await frame.waitForFunction(()=>{
   const state=visualizerStudio.status();
   const {renderedPose}=pixelPreview.getSensory();
   const shown=[...document.querySelectorAll('[data-part="pixel-head"] g[mask*="-shared-visor"]')]
     .filter(node=>getComputedStyle(node).display!=='none');
   const mixed=Object.values(renderedPose.viewWeights??{}).filter(w=>w>.2).length>1;
   if(state.error)throw new Error(state.error);
   if(state.running&&mixed&&shown.length===1){
    visualizerStudio.command('pause');
    return true;
   }
   return false;
  },null,{timeout:12000});
  report.mixedPixel=await frame.evaluate(async ()=>{
   const state=visualizerStudio.status();
   const {renderedPose}=pixelPreview.getSensory();
   const group=[...document.querySelectorAll('[data-part="pixel-head"] g[mask*="-shared-visor"]')]
     .filter(node=>getComputedStyle(node).display!=='none');
   visualizerStudio.command('inspect',{view:'face',solo:false});
   const result=await visualizerStudio.capture(),bitmap=await createImageBitmap(result.blob);
   const data={event:state.activeId,paused:state.paused,weights:renderedPose.viewWeights,
    owners:group.map(node=>node.querySelector('use')?.getAttribute('href')),width:bitmap.width,height:bitmap.height,
    bytes:Array.from(new Uint8Array(await result.blob.arrayBuffer())),inspection:result.metadata.inspection};
   bitmap.close();return data;
  });
  const pixel=report.mixedPixel;
  assert.equal(pixel.event,'worker.attention-intake');assert.equal(pixel.paused,true);
  assert.ok(Object.values(pixel.weights).filter(w=>w>.2).length>1);
  assert.equal(pixel.owners.length,1);assert.match(pixel.owners[0],/-visor-(front|left|right)$/);
  assert.equal(pixel.width,1536);assert.equal(pixel.height,865);assert.equal(pixel.inspection.view,'face');
  const pixels=Buffer.from(pixel.bytes);delete pixel.bytes;pixel.sha256=sha(pixels);
  await writeFile(path.join(out,'mixed-pixel-face.png'),pixels);
  await frame.evaluate(()=>visualizerStudio.command('stop'));
  assert.equal(await frame.locator('[data-part="pixel-head"] g[mask*="-shared-visor"]:visible').count(),0);
 }
 assert.deepEqual(report.errors,[]);
 report.passed=true;
}catch(error){report.failure=error.stack;throw error;}
finally{
 await browser?.close();
 await new Promise(resolve=>server.close(resolve));
 report.driverSha256=sha(await readFile(new URL(import.meta.url)));
 await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
}
console.log('Passed cold H night lighting and four exact popper marks with exported inspection PNG.');
