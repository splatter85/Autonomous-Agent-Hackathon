// Native Chromium through the public synthetic bridge and the responsive studio UI.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {access,mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../../',import.meta.url));
if(!process.argv[2])throw new Error('Pass an empty review directory.');
const out=path.resolve(process.argv[2]);await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const types={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.png':'image/png','.webp':'image/webp','.jpg':'image/jpeg','.json':'application/json'};
const report={host:os.hostname(),versions:{},frozen:false,pixels:[],ui:{},sources:{},errors:[]};
for(const name of ['app.js','test-studio-runtime.mjs','test-studio-inspector.mjs','test-studio.html','test-studio.css','test-studio.mjs','qa/polish-f-inspection-check.mjs'])report.sources[name]=hash(await readFile(path.join(root,'prototype',name)));
const server=createServer(async(req,res)=>{
  const pathname=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname);
  const file=path.resolve(root,'.'+pathname);
  if(!file.startsWith(path.resolve(root)+path.sep)){res.writeHead(403).end();return;}
  try{await access(file);res.writeHead(200,{'Content-Type':types[path.extname(file)]??'application/octet-stream'}).end(await readFile(file));}
  catch{res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio']});report.versions.browser=browser.version();
const context=await browser.newContext({viewport:{width:1536,height:865},deviceScaleFactor:1});
context.on('page',page=>page.on('pageerror',error=>report.errors.push(String(error))));
const ready=page=>page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{timeout:35000});
const reached=page=>page.waitForFunction(()=>window.visualizerStudio.status().capture?.reached,null,{timeout:35000});
const pose=page=>page.evaluate(()=>({receiver:pixelPreview.getReceiving().active,pen:pixelPreview.getIdle().ownsPen,motion:pixelPreview.getMotion().phase,generation:visualizerStudio.status().generation}));
async function compare(page,name){
  const png=await page.locator('#workstation').screenshot({type:'png',animations:'allow'});
  const {metadata,stats,preview}=await page.evaluate(async encoded=>{
    const {blob,metadata}=await visualizerStudio.capture();
    const bitmaps=await Promise.all([createImageBitmap(blob),fetch('data:image/png;base64,'+encoded).then(r=>r.blob()).then(b=>createImageBitmap(b))]);
    const pixels=bitmaps.map(image=>{const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const ctx=c.getContext('2d');ctx.drawImage(image,0,0);return ctx.getImageData(0,0,c.width,c.height).data;});
    let delta=0,large=0,nonblank=0;const n=pixels[0].length/4;
    for(let i=0;i<pixels[0].length;i+=4){
      const d=Math.max(...[0,1,2].map(k=>Math.abs(pixels[0][i+k]-pixels[1][i+k])));
      delta+=d;if(d>24)large++;if(Math.max(...pixels[0].subarray(i,i+3))>62)nonblank++;
    }
    const preview=document.createElement('canvas');preview.width=800;preview.height=451;
    preview.getContext('2d').drawImage(bitmaps[0],0,0,800,451);
    bitmaps.forEach(b=>b.close());
    return {metadata,stats:{meanMaxChannel:delta/n,largeDifferenceFraction:large/n,nonblankFraction:nonblank/n,pngBytes:blob.size},preview:preview.toDataURL('image/jpeg',.90).split(',')[1]};
  },png.toString('base64'));
  await writeFile(path.join(out,name+'.jpg'),Buffer.from(preview,'base64'));
  report.pixels.push({name,metadata,stats,canonicalScreenshotSha256:hash(png)});
  assert.ok(stats.meanMaxChannel<4&&stats.largeDifferenceFraction<.035,name+' live/captured pixel mismatch '+JSON.stringify(stats));
  assert.ok(stats.nonblankFraction>.005,name+' blank frame');
  return metadata;
}
try{
  const direct=await context.newPage();await direct.goto(origin+'/prototype/index.html?studio=1');await ready(direct);
  await direct.evaluate(()=>visualizerStudio.run('receiving.bolt-normal',{room:'bright',sound:false,speed:2,captureAtMs:4920}));await reached(direct);
  const contact=await pose(direct);await direct.waitForTimeout(260);assert.deepEqual(await pose(direct),contact);report.frozen=true;
  const hit=await compare(direct,'bright-bolt-contact');assert.equal(hit.elapsedMs,4920);assert.equal(hit.phase,'contact');
  await direct.evaluate(()=>visualizerStudio.command('inspect',{view:'receiving',solo:true}));
  await compare(direct,'bolt-solo-contact');
  await direct.evaluate(()=>visualizerStudio.command('capture-next',5500));await reached(direct);
  const released=await pose(direct);assert.equal(released.generation,contact.generation);assert.equal(released.receiver.phase,'release');
  report.sameRun={contact,release:released};
  await direct.evaluate(()=>visualizerStudio.command('reset'));
  assert.equal(await direct.locator('#workstation').getAttribute('viewBox'),'0 0 1536 865');
  await direct.evaluate(()=>visualizerStudio.run('office.coffee',{room:'study',sound:false,speed:2,captureAtMs:7700}));await reached(direct);
  await compare(direct,'study-copier-sip');
  await direct.evaluate(()=>visualizerStudio.command('inspect',{view:'office',solo:true}));
  await compare(direct,'office-solo-sip');
  await direct.evaluate(()=>visualizerStudio.command('reset'));await direct.close();
  const page=await context.newPage();await page.setViewportSize({width:412,height:820});await page.goto(origin+'/prototype/test-studio.html');
  const viewer=page.frames().find(f=>f!==page.mainFrame())??(await page.waitForEvent('frameattached'));
  await ready(viewer);await page.waitForFunction(()=>!document.querySelector('#context').disabled);
  await page.locator('#catalog-list [data-event-id="worker.idle-pen"]').click();
  await page.locator('#inspection-panel summary').click();
  await page.locator('#speed').selectOption('2');await page.locator('#capture-batch').click();
  await page.waitForFunction(()=>document.querySelectorAll('#capture-gallery img').length===3,null,{timeout:40000});
  await page.waitForFunction(()=>document.querySelector('#cancel-batch').hidden);
  const names=await page.locator('#capture-gallery a').evaluateAll(nodes=>nodes.map(n=>n.download));
  assert.equal(new Set(names).size,3);
  const download=page.waitForEvent('download');await page.locator('#download-record').click();const record=await download;
  const details=JSON.parse(await readFile(await record.path(),'utf8'));
  assert.deepEqual(details.frames.map(f=>f.targetMs),[1400,3200,6100]);
  assert.equal(new Set(details.frames.map(f=>f.generation)).size,1);
  assert.ok(details.frames[1].ownership.idlePen,'pen should be held in the middle phase');
  const sheetEvent=page.waitForEvent('download');await page.locator('#download-sheet').click();const sheet=await sheetEvent;
  assert.ok((await readFile(await sheet.path())).length>20000);
  await page.locator('#capture-batch').click();await page.locator('#cancel-batch').click();
  await page.waitForTimeout(700);assert.equal(await page.locator('#capture-gallery img').count(),3);
  assert.equal(await viewer.evaluate(()=>visualizerStudio.status().running),false);
  await page.locator('#inspection-panel').scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(out,'narrow-capture.jpg'),type:'jpeg',quality:87});
  report.ui={mobileOverflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),names,frames:details.frames,cancel:true,sheet:sheet.suggestedFilename()};
  assert.equal(report.ui.mobileOverflow,false);
  await page.setViewportSize({width:1440,height:1040});await page.locator('#inspection-panel').scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(out,'desktop-capture.jpg'),type:'jpeg',quality:89});
  await page.locator('#clear-captures').click();assert.equal(await page.locator('#capture-gallery img').count(),0);
  assert.deepEqual(report.errors,[]);report.passed=true;
}finally{
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
  await browser.close();await new Promise(resolve=>server.close(resolve));
}
console.log('PASS',report.pixels.length,'native/captured pixel comparisons; continuous contact, mobile batch, download and cancellation.');
