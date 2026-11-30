// Verify two cold entry points using only a pinned standalone directory as the HTTP root.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdir,readFile,readdir,realpath,writeFile} from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const [releasePath,outputPath,pin]=process.argv.slice(2);
if(!releasePath||!outputPath||!/^([0-9a-f]{40})$/.test(pin??''))throw new Error('Usage: node qa/polish-f-export-check.mjs STANDALONE EMPTY_OUTPUT SOURCE_COMMIT');
const release=await realpath(releasePath),out=path.resolve(outputPath);
assert.ok(!out.startsWith(release+path.sep)&&out!==release);
await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[],'Choose an empty evidence directory');
const hash=data=>createHash('sha256').update(data).digest('hex');
const manifestBytes=await readFile(path.join(release,'viewer-release.json')),manifest=JSON.parse(manifestBytes);
assert.equal(manifest.sourceCommit,pin);assert.equal(manifest.profile,'agent-visualizer.static-release.v1');
const receipt={platform:os.platform(),host:os.hostname(),sourceCommit:pin,release,manifestSha256:hash(manifestBytes),
  manifestFieldsSha256:manifest.manifestFieldsSha256,payloadCount:Object.keys(manifest.files).length,served:{},contexts:{},errors:[]};
const types={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'};
const server=createServer(async(req,res)=>{
  try{
    const name=decodeURIComponent(new URL(req.url,'http://localhost').pathname).slice(1);
    if(name==='favicon.ico'){res.writeHead(204).end();return;}
    assert.ok(Object.hasOwn(manifest.files,name),'Unlisted path '+name);
    const file=await realpath(path.join(release,name));
    assert.ok(file.startsWith(release+path.sep),'Asset outside standalone');
    const data=await readFile(file),meta=manifest.files[name],digest=hash(data);
    assert.equal(data.length,meta.bytes,name);assert.equal(digest,meta.sha256,name);
    const blob=createHash('sha1').update('blob '+data.length+'\0').update(data).digest('hex');
    assert.equal(blob,meta.gitBlob,name);
    receipt.served[name]=digest;
    res.writeHead(200,{'Content-Type':types[path.extname(name)]??'application/octet-stream','Cache-Control':'no-store'}).end(data);
  }catch(e){receipt.errors.push(String(e));res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio']});receipt.browser=browser.version();
async function session(key){
  const context=await browser.newContext({viewport:{width:1440,height:960},deviceScaleFactor:1,reducedMotion:'no-preference',serviceWorkers:'block'});
  const requests=new Set();
  const record=receipt.contexts[key]={resources:[],canceledImageLoads:[],phase:'boot'};
  const completed=new Map();
  await context.route('**/*',async route=>{
    const u=new URL(route.request().url());
    if(u.protocol==='blob:'||u.protocol==='data:')return route.continue();
    requests.add(u.pathname.slice(1));record.resources=[...requests].sort();
    if(u.origin!==origin||key==='studio'&&/observation-source\.json|automatic-dj\.config\.json|maintained-observation|\/sandbox\//.test(u.pathname)){
      receipt.errors.push(key+' unexpected request '+u.href);return route.abort();
    }
    return route.continue();
  });
  const page=await context.newPage();
  page.on('pageerror',e=>receipt.errors.push(key+' '+e.message));
  page.on('response',r=>{if(r.status()>=400)receipt.errors.push(key+' '+r.status()+' '+r.url());});
  page.on('requestfinished',r=>{
    if(!r.url().startsWith(origin+'/'))return;
    const name=new URL(r.url()).pathname.slice(1);
    if(!completed.has(name))completed.set(name,[]);
    completed.get(name).push({phase:record.phase,type:r.resourceType()});
  });
  page.on('requestfailed',r=>{
    const name=new URL(r.url()).pathname.slice(1),reason=r.failure()?.errorText;
    // Chromium can start an image load on a detached SVG clone, then cancel it
    // when capture replaces the href with verified, embedded image bytes.
    if(key==='studio'&&record.phase==='capture phase'&&r.resourceType()==='image'&&
       reason==='net::ERR_ABORTED'&&name.startsWith('assets/')&&Object.hasOwn(manifest.files,name)){
      record.canceledImageLoads.push({name,reason,phase:record.phase});return;
    }
    receipt.errors.push(key+' '+record.phase+' failed '+r.url()+' '+reason);
  });
  return {context,page,record,requests,completed};
}
async function screenshot(locator,name){
  const data=await locator.screenshot({path:path.join(out,name),type:'jpeg',quality:88,animations:'allow'});return {name,bytes:data.length,sha256:hash(data)};
}
try{
  const cfg=JSON.parse(await readFile(path.join(release,manifest.entryOwnedConfig)));assert.deepEqual(cfg,{enabled:false});
  receipt.defaultSource=cfg;
  {
    const {context,page,record,requests}=await session('normal');
    try{
      await page.goto(origin+'/prototype/index.html',{waitUntil:'networkidle'});
      await page.waitForFunction(()=>window.pixelPreview?.getMotion().character);
      const ordinary=await page.evaluate(()=>({studio:typeof window.visualizerStudio,source:document.querySelector('#source-mode').textContent,
        observation:pixelPreview.getObservation(),music:pixelPreview.dj.getState().status}));
      assert.equal(ordinary.studio,'undefined');assert.equal(ordinary.observation,null);assert.match(ordinary.source,/demonstration|no live connection/i);
      assert.ok(requests.has('prototype/observation-source.json'));assert.ok(requests.has('prototype/automatic-dj.config.json'));
      assert.ok(requests.has('prototype/music-motion.mjs'));assert.ok(!requests.has('prototype/test-studio-runtime.mjs'));
      const detector=await page.evaluate(async()=>{
        const {createBassPulse}=await import('./music-motion.mjs'),p=createBassPulse();
        p.sample(0,0);p.sample(.1,.3);p.sample(.2,.001);p.sample(.35,.001);p.sample(.49,.001);p.sample(.6,.4);return p.sample(.65,.015);
      });
      assert.ok(detector>.5);record.entry={...ordinary,detectorSample:detector};
      await page.locator('#animation-lab > summary').click();
      await page.locator('details.office-preview').filter({has:page.locator('#preview-life')}).locator('summary').click();
      await page.locator('#life-kind').selectOption('coffee');await page.locator('#preview-life').click();
      await page.waitForFunction(()=>pixelPreview.getLife().background==='coffee'&&document.querySelectorAll('[data-colleague]').length===2);
      record.colleagues=await page.locator('[data-colleague]').evaluateAll(nodes=>nodes.map(n=>n.dataset.colleague));
      assert.deepEqual(record.colleagues,['pip','spool']);assert.ok(requests.has('prototype/background-colleagues.mjs'));
      assert.equal(await page.evaluate(()=>pixelPreview.getObservation()),null);
      await page.waitForLoadState('networkidle');
    }finally{await context.close();}
  }
  {
    const {context,page,record,requests,completed}=await session('studio');
    try{
      const control='export-f6-control',initial='unchanged';
      await context.addInitScript(({control,initial,origin})=>{
        if(location.origin!==origin)return;
        if(window===top)localStorage.setItem(control,initial);
        const log=window.__exportStoreAccess=[];
        for(const k of ['getItem','setItem','removeItem','clear']){
          const fn=Storage.prototype[k];
          Storage.prototype[k]=function(...args){if(this===localStorage)log.push([k,args[0]??null]);return fn.apply(this,args);};
        }
        if(window.indexedDB){const fn=IDBFactory.prototype.open;IDBFactory.prototype.open=function(...args){log.push(['indexedDB',args[0]]);return fn.apply(this,args);};}
        if(navigator.locks){const fn=LockManager.prototype.request;LockManager.prototype.request=function(...args){log.push(['lock',args[0]]);return fn.apply(this,args);};}
      },{control,initial,origin});
      await page.goto(origin+'/prototype/test-studio.html',{waitUntil:'networkidle'});await page.waitForFunction(()=>!document.querySelector('#context').disabled);
      const viewer=await (await page.locator('#viewer').elementHandle()).contentFrame();assert.ok(viewer.url().endsWith('/prototype/index.html?studio=1'));
      record.phase='select scene';await page.locator('#scene-room').selectOption('study');await page.locator('#speed').selectOption('2');
      await page.locator('[data-event-id="office.coffee"]').click();await page.waitForFunction(()=>!document.querySelector('#context').disabled);
      await page.waitForLoadState('networkidle');record.phase='capture phase';await page.locator('#inspection-panel > summary').click();await page.locator('#capture-bookmark').selectOption('7700');await page.locator('#capture-phase').click();
      await page.waitForFunction(()=>document.querySelectorAll('#capture-gallery img').length===1,null,{timeout:45000});
      const state=await viewer.evaluate(()=>{const a=visualizerStudio.status();return {id:a.activeId,room:a.room,phase:a.phase,capture:a.capture,paused:a.paused,
        source:a.source,observation:pixelPreview.getObservation(),colleagues:[...document.querySelectorAll('[data-colleague]')].map(n=>n.dataset.colleague),
        cups:document.querySelectorAll('[data-colleague-cup][display="inline"]').length,studioAccess:window.__exportStoreAccess};});
      assert.equal(state.id,'office.coffee');assert.equal(state.room,'study');assert.equal(state.source,'synthetic-only');assert.equal(state.observation,null);
      assert.equal(state.paused,true);assert.ok(Math.abs(state.capture.elapsedMs-7700)<1e-6,'native capture timestamp');assert.equal(state.capture.targetMs,7700);
      assert.deepEqual(state.colleagues,['pip','spool']);assert.equal(state.cups,2);assert.deepEqual(state.studioAccess,[]);
      record.frozen=state;
      await page.waitForLoadState('networkidle');record.phase='verify capture assets';
      for(const diagnostic of record.canceledImageLoads){
        const reads=completed.get(diagnostic.name)??[];
        assert.ok(reads.some(r=>r.type==='image'),'no completed live image '+diagnostic.name);
        assert.ok(reads.some(r=>r.type==='fetch'&&r.phase==='capture phase'),'no completed image embed '+diagnostic.name);
        const decoded=await viewer.evaluate(async name=>{
          const response=await fetch('/'+name);if(!response.ok)throw new Error('Failed artwork recheck');
          const blob=await response.blob(),bitmap=await createImageBitmap(blob);
          const digest=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer());
          const result={width:bitmap.width,height:bitmap.height,sha256:[...new Uint8Array(digest)].map(x=>x.toString(16).padStart(2,'0')).join('')};bitmap.close();return result;
        },diagnostic.name);
        assert.ok(decoded.width>0&&decoded.height>0);assert.equal(decoded.sha256,manifest.files[diagnostic.name].sha256);
        Object.assign(diagnostic,{completedLiveImage:true,completedCaptureFetch:true,decoded});
      }
      record.phase='decode PNG';const f=await page.locator('#capture-gallery a').evaluate(async a=>{
        const blob=await (await fetch(a.href)).blob();const bitmap=await createImageBitmap(blob);
        const c=document.createElement('canvas');c.width=64;c.height=36;const ctx=c.getContext('2d');ctx.drawImage(bitmap,0,0,64,36);
        const data=ctx.getImageData(0,0,64,36).data;let bright=0,dark=0;
        for(let i=0;i<data.length;i+=4){if(Math.max(data[i],data[i+1],data[i+2])>180)bright++;if(Math.max(data[i],data[i+1],data[i+2])<80)dark++;}
        const array=new Uint8Array(await blob.arrayBuffer());const digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',array))].map(x=>x.toString(16).padStart(2,'0')).join('');
        return {name:a.download,width:bitmap.width,height:bitmap.height,bytes:blob.size,contentType:blob.type,bright,dark,sha256:digest};
      });
      assert.equal(f.width,1536);assert.equal(f.height,865);assert.equal(f.contentType,'image/png');assert.ok(f.bright>90&&f.dark>90);
      record.phase='download';const pendingDownload=page.waitForEvent('download');await page.locator('#capture-gallery a').click();
      const download=await pendingDownload;assert.equal(download.suggestedFilename(),f.name);
      assert.equal(hash(await readFile(await download.path())),f.sha256);
      record.png={...f,downloadVerified:true};record.stage=await screenshot(viewer.locator('#workstation'),'study-copier-export.jpg');
      await page.waitForLoadState('networkidle');record.phase='stop';await page.locator('#stop').click();await viewer.waitForFunction(()=>!visualizerStudio.status().running);
      record.stopped=await viewer.evaluate(()=>({actors:document.querySelectorAll('[data-colleague]').length,captureReady:visualizerStudio.status().capabilities.capture,storage:window.__exportStoreAccess}));
      assert.deepEqual(record.stopped,{actors:0,captureReady:false,storage:[]});
      record.parentStorage=await page.evaluate(()=>window.__exportStoreAccess);assert.deepEqual(record.parentStorage,[]);
      assert.equal(await page.evaluate(k=>localStorage.getItem(k),control),initial);
      await page.waitForLoadState('networkidle');
      for(const name of ['test-studio-inspector.mjs','test-studio-runtime.mjs','background-colleagues.mjs'])assert.ok(requests.has('prototype/'+name),name);
    }finally{await context.close();}
  }
  assert.deepEqual(receipt.errors,[]);receipt.passed=true;
}finally{
  receipt.servedCount=Object.keys(receipt.served).length;receipt.driverSha256=hash(await readFile(fileURLToPath(import.meta.url)));
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');await browser.close();await new Promise(resolve=>server.close(resolve));
}
console.log('PASS: '+receipt.servedCount+' distinct exported payloads verified in cold native Chromium.');
