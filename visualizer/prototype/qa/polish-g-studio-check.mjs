// Exercise real Studio transport and native raster capture on a private Windows browser.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../../',import.meta.url));
if(!process.argv[2])throw new Error('Pass an empty output directory.');
const out=path.resolve(process.argv[2]);
await mkdir(out,{recursive:true});
assert.deepEqual(await readdir(out),[]);
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const report={host:os.hostname(),sources:{},transport:[],requests:{},errors:[]};
const types={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.webp':'image/webp','.jpg':'image/jpeg'};
const server=createServer(async(req,res)=>{
  const name=new URL(req.url,'http://localhost').pathname;
  if(name==='/favicon.ico'){res.writeHead(204).end();return;}
  const file=path.resolve(root,'.'+decodeURIComponent(name));
  if(!file.startsWith(path.resolve(root)+path.sep)){res.writeHead(403).end();return;}
  try{
    const bytes=await readFile(file);
    if(/\.(m?js|html|css)$/.test(name))report.sources[name]=digest(bytes);
    res.writeHead(200,{'Content-Type':types[path.extname(file)]??'application/octet-stream','Cache-Control':'no-store'}).end(bytes);
  }catch{res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio']});
report.browser=browser.version();
const context=await browser.newContext({viewport:{width:1536,height:865},deviceScaleFactor:1,serviceWorkers:'block'});
let capturePass=null,holdArt=null;
const ready=page=>page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{timeout:35000});
const frozen=page=>page.waitForFunction(()=>visualizerStudio.status().capture?.reached,null,{timeout:35000});
context.on('page',page=>page.on('pageerror',e=>report.errors.push(e.message)));
context.on('requestfailed',req=>report.errors.push(req.failure()?.errorText+' '+req.url()));
context.on('response',res=>{if(res.status()>=400)report.errors.push(res.status()+' '+res.url());});
await context.route('**/*',async route=>{
  const req=route.request(),url=new URL(req.url());
  if(url.protocol==='blob:'||url.protocol==='data:')return route.continue();
  if(url.origin!==origin||/observation-source\.json|automatic-dj\.config\.json|maintained-observation/.test(url.pathname)){
    report.errors.push('Unexpected request '+url.href);return route.abort();
  }
  if(capturePass&&url.pathname.startsWith('/assets/')){
    const requests=report.requests[capturePass]??=[];
    requests.push({type:req.resourceType(),path:url.pathname});
  }
  if(holdArt&&url.pathname.endsWith(holdArt.asset)){
    holdArt.notify();await holdArt.released;
  }
  return route.continue();
});
function retained(page) {
  return page.evaluate(()=>{
    const s=visualizerStudio.status();
    return {id:s.activeId,running:s.running,phase:s.phase,captureReady:s.capabilities.capture,generation:s.generation,
      room:s.room,office:document.querySelector('#office-life').checked,actors:document.querySelectorAll('[data-colleague]').length};
  });
}
function assertCleared(state) {
  assert.equal(state.running,false);assert.equal(state.captureReady,false);
  assert.equal(state.office,false);assert.equal(state.actors,0);
}
try{
  const page=await context.newPage();
  await page.goto(origin+'/prototype/index.html?studio=1',{waitUntil:'networkidle'});await ready(page);
  for(const [command,queued] of [['stop',false],['reset',false],['stop',true]]){
    await page.evaluate(async({command,queued})=>{
      const pending=visualizerStudio.run('office.passer-walking',{sound:false});
      if(queued)queueMicrotask(()=>visualizerStudio.command(command));else visualizerStudio.command(command);
      await pending;
    },{command,queued});
    const result=await retained(page);assertCleared(result);
    assert.equal(result.phase,command==='stop'?'Stopped - scene cleared':'Ready');
    report.transport.push({command,queued,result});
  }
  await page.evaluate(async()=>{
    await Promise.all([visualizerStudio.run('office.birthday'),visualizerStudio.run('office.coffee',{speed:2,sound:false})]);
  });
  await page.waitForFunction(()=>pixelPreview.getLife().background==='coffee');
  assert.deepEqual(await page.locator('[data-colleague]').evaluateAll(nodes=>nodes.map(n=>n.dataset.colleague)),['pip','spool']);
  report.replacement=await retained(page);
  await page.evaluate(async()=>{
    await visualizerStudio.run('office.passer-walking',{sound:false,speed:2});
    visualizerStudio.command('repeat',true);
    // Stop in the microtask that actually invokes automatic replay, immediately
    // after that invocation yields. All movement before this point uses native RAF.
    const enqueue=window.queueMicrotask.bind(window);
    window.queueMicrotask=callback=>enqueue(()=>{
      const state=visualizerStudio.status();
      const replay=state.repeat&&!state.running&&state.phase.startsWith('Finished');
      callback();
      if(replay){window.queueMicrotask=enqueue;window.repeatStopped=visualizerStudio.command('stop').generation;}
    });
  });
  await page.waitForFunction(()=>window.repeatStopped,null,{timeout:30000});
  await page.waitForTimeout(220);
  report.repeatStop=await retained(page);assertCleared(report.repeatStop);
  assert.equal(report.repeatStop.generation,await page.evaluate(()=>window.repeatStopped));

  const parent=await context.newPage();
  await parent.goto(origin+'/prototype/test-studio.html',{waitUntil:'networkidle'});
  await parent.waitForFunction(()=>!document.querySelector('#context').disabled);
  const child=await (await parent.locator('#viewer').elementHandle()).contentFrame();
  for(const [action,room,asset] of [['stop','observatory','/observatory.webp'],['reset','study','/study-registered.png']]){
    let release,notify;
    const reached=new Promise(resolve=>{notify=resolve;});
    holdArt={asset,notify,released:new Promise(resolve=>{release=resolve;})};
    try{
      await parent.locator('#scene-room').selectOption(room);
      await parent.locator('[data-event-id="office.birthday"]').click();
      await Promise.race([reached,parent.waitForFunction(()=>false,null,{timeout:5000})]);
      assert.equal(await parent.locator('#scene-room').isDisabled(),true);
      assert.equal(await parent.locator('#stop').isEnabled(),true);
      assert.equal(await parent.locator('#reset').isEnabled(),true);
      await parent.locator('#'+action).click();
      await parent.waitForFunction(()=>!document.querySelector('#context').disabled);
    }finally{holdArt=null;release();}
    await parent.waitForLoadState('networkidle');await parent.waitForTimeout(220);
    const result=await retained(child);assertCleared(result);assert.equal(result.room,'bright');
    assert.equal(result.phase,action==='stop'?'Stopped - scene cleared':'Ready');
    report.transport.push({delayedAsset:asset,action,result});
  }
  await parent.close();
  await page.evaluate(()=>visualizerStudio.run('office.coffee',{room:'study',sound:false,speed:2,captureAtMs:7700}));
  await frozen(page);await page.waitForLoadState('networkidle');
  const native=await page.locator('#workstation').screenshot({type:'png',animations:'allow'});
  for(const pass of ['cold','warm']){
    capturePass=pass;report.requests[pass]=[];
    const raster=await page.evaluate(async encoded=>{
      const frame=await visualizerStudio.capture();
      const a=await createImageBitmap(frame.blob),b=await createImageBitmap(await (await fetch('data:image/png;base64,'+encoded)).blob());
      if(a.width!==b.width||a.height!==b.height)throw new Error('Native capture dimensions disagree.');
      const canvas=document.createElement('canvas');canvas.width=a.width;canvas.height=a.height;
      const ctx=canvas.getContext('2d',{willReadFrequently:true});
      function pixels(image){ctx.drawImage(image,0,0);return ctx.getImageData(0,0,a.width,a.height).data;}
      const left=pixels(a),right=pixels(b);let error=0,bright=0,dark=0;
      for(let i=0;i<left.length;i+=4){
        error+=Math.abs(left[i]-right[i])+Math.abs(left[i+1]-right[i+1])+Math.abs(left[i+2]-right[i+2]);
        const maximum=Math.max(left[i],left[i+1],left[i+2]);if(maximum>180)bright++;if(maximum<80)dark++;
      }
      const bytes=new Uint8Array(await frame.blob.arrayBuffer());
      const sum=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
      const result={sha256:[...sum].map(n=>n.toString(16).padStart(2,'0')).join(''),bytes:bytes.length,width:a.width,height:a.height,
        meanChannelDifference:error/(left.length/4*3),bright,dark,targetMs:frame.metadata.targetMs};
      a.close();b.close();return result;
    },native.toString('base64'));
    await page.waitForLoadState('networkidle');capturePass=null;
    assert.equal(raster.targetMs,7700);assert.equal(raster.width,1536);assert.equal(raster.height,865);
    assert.ok(raster.bright>10000&&raster.dark>10000&&raster.meanChannelDifference<1);
    assert.ok(report.requests[pass].every(r=>r.type==='fetch'),'redundant image request');
    if(pass==='cold')assert.ok(report.requests[pass].length>0);
    else {assert.equal(report.requests[pass].length,0);assert.equal(raster.sha256,report.cold.sha256);}
    report[pass]=raster;
  }
  report.nativeSha256=digest(native);
  await page.locator('#workstation').screenshot({path:path.join(out,'study-sip.jpg'),type:'jpeg',quality:87});
  assert.deepEqual(report.errors,[]);report.passed=true;
}finally{
  report.driverSha256=digest(await readFile(fileURLToPath(import.meta.url)));
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
  await browser.close();await new Promise(resolve=>server.close(resolve));
}
console.log('Passed native Studio interruption, delayed UI artwork and cold/warm raster qualification.');
