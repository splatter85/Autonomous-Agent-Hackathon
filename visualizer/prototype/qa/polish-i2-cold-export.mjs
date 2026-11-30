// Compare live immutable preview responses with its published manifest, then exercise its public presentations.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {destination,owned,sha} from './polish-i2-checks.mjs';

const [directory,output,pin,address]=process.argv.slice(2);
const out=await destination(output,pin);
const origin=new URL(address);
assert.ok(origin.protocol==='http:'&&origin.hostname==='127.0.0.1'&&origin.pathname==='/'&&!origin.search);
const raw=await readFile(path.join(directory,'viewer-release.json')),manifest=JSON.parse(raw);
assert.equal(manifest.sourceCommit,pin);
const live=await fetch(new URL('viewer-release.json',origin),{redirect:'error'});
assert.ok(live.ok);assert.equal(sha(Buffer.from(await live.arrayBuffer())),sha(raw));
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const browser=await chromium.launch({headless:false,args:['--mute-audio']});
const report={pin,origin:origin.origin,manifest:sha(raw),browser:browser.version(),headed:true,
  driverSha256:sha(await readFile(new URL(import.meta.url))),contexts:{},errors:[],passed:false};

async function session(mode){
 const context=await browser.newContext({viewport:{width:1536,height:1000},serviceWorkers:'block'});
 const facts={responses:{},rows:[]};report.contexts[mode]=facts;
 await context.route('**/*',async route=>{
  const url=new URL(route.request().url());
  if(['blob:','data:'].includes(url.protocol))return route.continue();
  const name=decodeURIComponent(url.pathname.slice(1));
  try{
   assert.equal(url.origin,origin.origin);assert.equal(route.request().method(),'GET');
   if(name==='favicon.ico')return route.fulfill({status:204});
   if(mode==='studio')assert.doesNotMatch(name,/observation-source\.json|automatic-dj\.config\.json|maintained-observation|sandbox\//);
   assert.ok(Object.hasOwn(manifest.files,name),'Unmanifested response '+name);
   const response=await route.fetch({maxRedirects:0});
   assert.equal(response.status(),200,name);
   const body=await response.body();assert.equal(sha(body),manifest.files[name].sha256,name);
   facts.responses[name]=sha(body);await route.fulfill({response,body});
  }catch(error){report.errors.push(error.message);await route.abort().catch(()=>{});}
 });
 if(mode==='studio')await context.addInitScript(()=>{
  window.__coldOperations=[];
  for(const [proto,key] of [[Storage.prototype,'getItem'],[Storage.prototype,'setItem'],[IDBFactory.prototype,'open'],[LockManager.prototype,'request']]){
   const original=proto[key];
   proto[key]=function(...args){window.__coldOperations.push(key);return Reflect.apply(original,this,args);};
  }
 });
 const page=await context.newPage();page.on('pageerror',e=>report.errors.push(e.message));
 try{
  const entry=mode==='studio'?'prototype/test-studio.html':'prototype/index.html';
  await page.goto(new URL(entry,origin).href,{waitUntil:'networkidle'});
  if(mode==='ordinary'){
   const s=await page.evaluate(selector=>({observation:pixelPreview.getObservation(),studio:typeof visualizerStudio,
    clock:pixelPreview.dj.getPerformancePlayback(),owned:document.querySelectorAll(selector).length,
    label:document.querySelector('#source-mode').textContent}),owned);
   assert.deepEqual([s.observation,s.studio,s.clock,s.owned],[null,'undefined',null,0]);
   assert.match(s.label,/demonstration|no live connection/i);assert.ok(facts.responses['prototype/observation-source.json']);
   assert.ok(!facts.responses['prototype/test-studio-runtime.mjs']);facts.rows.push(s);
  }else{
   await page.waitForFunction(()=>!document.querySelector('#context').disabled);
   const frame=await(await page.locator('#viewer').elementHandle()).contentFrame();
   for(const [name,recipe,count] of [['bell-join','neon-tide',2],['solo','rose-fan',1]]){
    const id='dance.story-'+name;
    await page.locator('[data-event-id="'+id+'"]').click();
    await frame.waitForFunction(id=>{const s=visualizerStudio.status();const p=pixelPreview.getMusicPerformance();return s.activeId===id&&p.active&&p.scoreBeat>=11&&p.scoreBeat<17;},id,{timeout:20000});
    const result=await frame.evaluate(()=>{
     const p=pixelPreview.getMusicPerformance(),s=visualizerStudio.status(),count=q=>document.querySelectorAll(q).length;
     return {id:s.activeId,source:s.source,observation:pixelPreview.getObservation(),scoreBeat:p.scoreBeat,variation:p.variation,
      recipe:p.effects?.recipe,actors:count('[data-dance-slot]'),bell:count('[data-dance-bell]'),fixtures:count('[data-stage-fixture]'),
      pools:count('[data-stage-pool]'),fog:count('[data-floor-fog]'),stage:count('[data-music-performance]'),storage:window.__coldOperations};
    });
    assert.equal(result.id,id);assert.equal(result.variation,name);assert.equal(result.recipe,recipe);assert.equal(result.actors,count);
    assert.equal(result.bell,name==='bell-join'?1:0);assert.equal(result.stage,1);assert.ok(result.pools>=2&&result.fixtures>=2);
    if(name==='bell-join')assert.ok(result.fog>0);
    assert.equal(result.source,'synthetic-only');assert.equal(result.observation,null);assert.deepEqual(result.storage,[]);
    await page.screenshot({path:path.join(out,name+'.jpg'),type:'jpeg',quality:82});
    await page.locator('#stop').click();
    await frame.waitForFunction(selector=>!visualizerStudio.status().running&&document.querySelectorAll(selector).length===0,owned);
    result.stoppedClean=true;facts.rows.push(result);
   }
   assert.deepEqual(await page.evaluate(()=>window.__coldOperations),[]);
   assert.ok(facts.responses['prototype/performance-effects.mjs']&&facts.responses['prototype/performance-variations.mjs']);
  }
 }finally{await context.close();}
}
try{
 await session('ordinary');await session('studio');assert.deepEqual(report.errors,[]);report.passed=true;
}catch(error){report.failure=String(error.stack||error);throw error;}
finally{await browser.close();await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');}
