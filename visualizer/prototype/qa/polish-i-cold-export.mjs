// Cold-check the public Package I presentations against a single immutable release.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {mkdir,readFile,readdir,realpath,writeFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const [folder,output,sourceCommit]=process.argv.slice(2);
assert.match(sourceCommit??'',/^[0-9a-f]{40}$/);
const root=await realpath(folder),out=path.resolve(output);
assert.ok(out!==root&&!out.startsWith(root+path.sep));
await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const sha=data=>createHash('sha256').update(data).digest('hex');
const raw=await readFile(path.join(root,'viewer-release.json')),manifest=JSON.parse(raw);
assert.equal(manifest.sourceCommit,sourceCommit);
const receipt={complete:false,sourceCommit,root,manifestSha256:sha(raw),served:{},errors:[],contexts:{}};
const mime={'.js':'text/javascript','.mjs':'text/javascript','.html':'text/html','.json':'application/json','.css':'text/css',
  '.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml'};
const server=createServer(async(req,res)=>{
  const name=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname.slice(1));
  try {
    if(name==='favicon.ico'){res.writeHead(204).end();return;}
    assert.ok(Object.hasOwn(manifest.files,name),name);
    const file=await realpath(path.join(root,name));
    assert.ok(file.startsWith(root+path.sep),file);
    const bytes=await readFile(file),hash=sha(bytes);
    assert.equal(manifest.files[name].sha256,hash,name);
    receipt.served[name]=hash;
    res.writeHead(200,{'Content-Type':mime[path.extname(name)]??'application/octet-stream','Cache-Control':'no-store'}).end(bytes);
  }catch(e){receipt.errors.push(String(e));res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio']});
receipt.browser=browser.version();
async function session(name){
  const context=await browser.newContext({viewport:{width:1536,height:1000},deviceScaleFactor:1,serviceWorkers:'block'});
  const requests=new Set();
  await context.route('**/*',route=>{
    const u=new URL(route.request().url());
    if(['blob:','data:'].includes(u.protocol))return route.continue();
    requests.add(u.pathname.slice(1));
    if(u.origin!==origin||name==='studio'&&/observation-source\.json|automatic-dj\.config\.json|maintained-observation|\/sandbox\//.test(u.pathname)){
      receipt.errors.push(name+' unexpected request '+u.href);return route.abort();
    }
    return route.continue();
  });
  if(name==='studio')await context.addInitScript(()=>{
    window.coldStore=[];
    for(const [obj,key,label] of [[Storage.prototype,'getItem','read storage'],[Storage.prototype,'setItem','write storage'],
      [IDBFactory.prototype,'open','IndexedDB'],[LockManager.prototype,'request','Web Lock']]){
      const fn=obj[key];obj[key]=function(...args){window.coldStore.push(label);return fn.apply(this,args);};
    }
  });
  const page=await context.newPage();
  page.on('pageerror',error=>receipt.errors.push(String(error)));
  page.on('response',r=>{if(r.status()>=400)receipt.errors.push(r.status()+' '+r.url());});
  return {page,context,requests};
}
async function recordedImage(page,name){
  const link=page.locator('#capture-gallery figure:last-child a');
  const decoded=await link.evaluate(async a=>{
    const blob=await(await fetch(a.href)).blob(), bitmap=await createImageBitmap(blob);
    const canvas=document.createElement('canvas');canvas.width=80;canvas.height=45;
    const ctx=canvas.getContext('2d');ctx.drawImage(bitmap,0,0,80,45);
    const rgba=ctx.getImageData(0,0,80,45).data;
    let light=0,dark=0;
    for(let i=0;i<rgba.length;i+=4){if(Math.max(...rgba.slice(i,i+3))>180)light++;if(Math.max(...rgba.slice(i,i+3))<80)dark++;}
    const digest=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer());
    return {width:bitmap.width,height:bitmap.height,bytes:blob.size,light,dark,type:blob.type,
      sha256:Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('')};
  });
  assert.equal(decoded.type,'image/png');assert.equal(decoded.width,1536);assert.equal(decoded.height,865);
  assert.ok(decoded.dark>90&&decoded.light>90);
  const pending=page.waitForEvent('download');await link.click();const download=await pending;
  const data=await readFile(await download.path());assert.equal(sha(data),decoded.sha256);
  await writeFile(path.join(out,name+'.png'),data);
  return {...decoded,file:name+'.png',suggestedFilename:download.suggestedFilename()};
}
async function capture(page,viewer,id,mark){
  const target=page.locator('[data-event-id="'+id+'"]');
  await target.click();
  await viewer.waitForFunction(id=>visualizerStudio.status().activeId===id,id);
  await page.waitForFunction(()=>!document.querySelector('#context').disabled);
  const open=await page.locator('#inspection-panel').evaluate(el=>el.open);
  if(!open)await page.locator('#inspection-panel > summary').click();
  await page.locator('#capture-bookmark').selectOption(String(mark));
  const old=await page.locator('#capture-gallery figure:last-child img').getAttribute('src',{timeout:300}).catch(()=>null);
  await page.locator('#capture-phase').click();
  await page.waitForFunction(prev=>{const p=document.querySelector('#capture-gallery figure:last-child img');
    return !!p&&p.src!==prev&&p.complete&&p.naturalWidth>0;},old,{timeout:60000});
  await viewer.waitForFunction(mark=>{const s=visualizerStudio.status();return s.paused&&s.capture?.targetMs===mark;},mark);
  const state=await viewer.evaluate(()=>{
    const s=visualizerStudio.status(), perf=pixelPreview.getMusicPerformance(), w=pixelPreview.getSensory(),m=pixelPreview.getMotion();
    const stage=document.querySelector('[data-music-performance]'),svg=document.querySelector('#workstation');
    const pen=svg.querySelector('[data-prop="pen"]'),face=svg.querySelector('[data-paper-shape="flat"] > path:nth-of-type(2)');
    const nib=pen&&face?new DOMPoint(0,0).matrixTransform(pen.getScreenCTM()).matrixTransform(face.getScreenCTM().inverse()):null;
    return {id:s.activeId,source:s.source,observed:pixelPreview.getObservation(),capture:s.capture,paused:s.paused,
      roles:stage?[...stage.querySelectorAll('[data-dance-role]')].map(n=>n.dataset.danceRole):[],
      slots:stage?[...stage.querySelectorAll('[data-dance-slot]')].map(n=>n.dataset.danceSlot):[],routine:stage?.dataset.musicPerformance,
      genre:stage?.dataset.genre,formation:stage?.dataset.formation,stages:svg.querySelectorAll('[data-music-performance]').length,
      workPhase:m.phase,penDown:w.penDown,held:Object.keys(m.held),nib:nib?{x:nib.x,y:nib.y}:null,
      working:w.penDown===true&&Object.hasOwn(m.held,'pen')&&m.phase.startsWith('Writing'),nibOnFace:!!(nib&&face.isPointInFill(nib)),
      worker:perf.worker,storage:[...window.coldStore]};
  });
  assert.equal(state.source,'synthetic-only');assert.equal(state.observed,null);assert.deepEqual(state.storage,[]);
  assert.equal(state.capture.targetMs,mark);assert.ok(Math.abs(state.capture.elapsedMs-mark)<1e-5);
  return {...state,png:await recordedImage(page,id.replaceAll('.','-'))};
}
async function stop(page,viewer){
  await page.locator('#stop').click();
  await viewer.waitForFunction(()=>!visualizerStudio.status().running&&document.querySelectorAll('[data-music-performance],[data-dance-role]').length===0);
  return viewer.evaluate(()=>({dancers:document.querySelectorAll('[data-dance-role]').length,
    stages:document.querySelectorAll('[data-music-performance]').length,worker:pixelPreview.getMusicPerformance().worker,
    observation:pixelPreview.getObservation(),storage:[...window.coldStore]}));
}
try {
  const normal=await session('ordinary');
  try{
    await normal.page.goto(origin+'/prototype/index.html',{waitUntil:'networkidle'});
    const state=await normal.page.evaluate(()=>({observation:pixelPreview.getObservation(),studio:typeof visualizerStudio,
      clock:pixelPreview.dj.getPerformancePlayback(),stageCount:document.querySelectorAll('[data-music-performance]').length,
      label:document.querySelector('#source-mode').textContent}));
    assert.deepEqual([state.observation,state.studio,state.clock,state.stageCount],[null,'undefined',null,0]);
    assert.match(state.label,/demonstration|no live connection/i);
    assert.ok(normal.requests.has('prototype/observation-source.json'));assert.ok(!normal.requests.has('prototype/test-studio-runtime.mjs'));
    receipt.contexts.ordinary={state,requests:[...normal.requests].sort()};
  }finally{await normal.context.close();}
  const {page,context,requests}=await session('studio');
  try{
    await page.goto(origin+'/prototype/test-studio.html',{waitUntil:'networkidle'});
    await page.waitForFunction(()=>!document.querySelector('#context').disabled);
    const viewer=await(await page.locator('#viewer').elementHandle()).contentFrame();
    await page.locator('#speed').selectOption('2');
    const quartet=await capture(page,viewer,'dance.compass-turn',6200);
    receipt.contexts.studio={quartet};
    assert.equal(quartet.stages,1);assert.equal(quartet.routine,'compass-turn');assert.equal(quartet.genre,'k-pop');
    assert.equal(quartet.roles.length,4);assert.deepEqual([...quartet.slots].sort(),['0','1','2','3']);
    const firstStop=await stop(page,viewer);receipt.contexts.studio.firstStop=firstStop;
    await page.locator('#speed').selectOption('1');
    const writing=await capture(page,viewer,'dance.worker-working',17000);
    receipt.contexts.studio.writing=writing;
    assert.ok(writing.working&&writing.nibOnFace,JSON.stringify(writing));assert.equal(writing.stages,0);
    assert.ok(writing.worker.leftShoulderLift+writing.worker.rightShoulderLift>.05);
    const secondStop=await stop(page,viewer);
    for(const status of [firstStop,secondStop]){
      assert.equal(status.stages+status.dancers,0);assert.equal(status.observation,null);assert.deepEqual(status.storage,[]);
      assert.equal(status.worker.leftShoulderLift+status.worker.rightShoulderLift+(status.worker.shoulderRestDrop??0),0);
    }
    assert.deepEqual(await page.evaluate(()=>window.coldStore),[]);
    receipt.contexts.studio={quartet,firstStop,writing,secondStop,requests:[...requests].sort()};
  }finally{await context.close();}
  assert.deepEqual(receipt.errors,[]);receipt.complete=true;
}finally{
  receipt.driverSha256=sha(await readFile(fileURLToPath(import.meta.url)));
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');
  await browser.close();await new Promise(resolve=>server.close(resolve));
}
console.log('Cold ordinary/Studio I check passed. '+Object.keys(receipt.served).length+' manifest-bound resources.');
