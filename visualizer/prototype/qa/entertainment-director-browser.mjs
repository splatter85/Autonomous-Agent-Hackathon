// Focused browser qualification. Uses installed Playwright, loopback files,
// muted Chromium, controlled presentation clock, and deterministic QA seeds.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,mkdir,writeFile,readdir} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createEntertainmentDirector} from '../entertainment-director.mjs';
const here=path.dirname(fileURLToPath(import.meta.url)),prototype=path.dirname(here),root=path.dirname(prototype);
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const baseCommit='9fa78ca75f7a14ea51d80e50a0657b806a3cf43e';
const output=path.resolve(process.argv[2]||path.join(prototype,'evidence/polish-entertainment'));
await mkdir(output,{recursive:true});
const mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml'};
const server=createServer(async(req,res)=>{
 try{
  const url=new URL(req.url,'http://localhost'),route=decodeURIComponent(url.pathname);
  const file=path.resolve(root,'.'+(route.endsWith('/')?route+'index.html':route));
  if(!file.startsWith(root+path.sep))throw Error('outside root');
  const bytes=await readFile(file);res.writeHead(200,{'Content-Type':mime[path.extname(file)]||'application/octet-stream'});res.end(bytes);
 }catch{res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const url='http://127.0.0.1:'+server.address().port+'/prototype/';
const browser=await chromium.launch({headless:true,args:['--mute-audio','--disable-background-timer-throttling']});
const errors=[],checks=[],captures=[];
const sha=b=>createHash('sha256').update(b).digest('hex');
const hashes=async()=>Object.fromEntries(await Promise.all((await readdir(prototype)).filter(n=>/\.(mjs|js|css|html|json)$/.test(n)).sort().map(async n=>[n,sha(await readFile(path.join(prototype,n)))])));
const before=await hashes();
const changed=['app.js','atmosphere.mjs','living-workshop.mjs','index.html','polish.css'];
const baseline=new Map(changed.map(f=>[f,execFileSync('git',['show',baseCommit+':visualizer/prototype/'+f],{cwd:root})]));
async function createPage(seed,{old=false}={}){
 const ctx=await browser.newContext({viewport:{width:1440,height:1050},deviceScaleFactor:1});
 const page=await ctx.newPage();
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('/favicon.ico'))errors.push(r.status()+' '+r.url());});
 if(old)await page.route('**/prototype/*',route=>{
  const name=new URL(route.request().url()).pathname.split('/').at(-1);
  return baseline.has(name)?route.fulfill({status:200,contentType:mime[path.extname(name)],body:baseline.get(name)}):route.continue();
 });
 await page.addInitScript(seed=>{
  Math.random=()=>seed;
  let callbacks=[],now=0;
  window.requestAnimationFrame=fn=>{callbacks.push(fn);return callbacks.length;};
  window.__advance=async ms=>{for(let n=0;n<Math.ceil(ms/32);n++){
   now+=32;const frame=callbacks;callbacks=[];for(const cb of frame)cb(now);
   await Promise.resolve();await Promise.resolve();
   if(n%32===0)await new Promise(r=>setTimeout(r,0));
  }};
 },seed);
 async function init(){
  await page.goto(url,{waitUntil:'networkidle'});
  await page.waitForFunction('!!window.pixelPreview',null,{polling:50});
  await page.evaluate(async()=>{
   document.getElementById('idle-motion').checked=false;
   document.getElementById('auto-rotate').checked=false;
   await window.__advance(96);
   for(const [id,v] of [['atmosphere-time','day'],['atmosphere-weather','clear']]){
    const el=document.getElementById(id);el.value=v;el.dispatchEvent(new Event('change',{bubbles:true}));
   }
   await window.__advance(96);
  });
 }
 await init();
 return {ctx,page,init};
}
const adv=(page,ms)=>page.evaluate(ms=>window.__advance(ms),ms);
const click=(page,id)=>page.evaluate(id=>document.getElementById(id).click(),id);
const set=(page,id,value)=>page.evaluate(([id,v])=>document.getElementById(id).value=v,[id,value]);
const state=page=>page.evaluate(()=>({life:pixelPreview.getLife(),window:pixelPreview.getAtmosphere()?.event??null,discoveries:pixelPreview.getDiscoveries(),director:pixelPreview.getEntertainment(),work:pixelPreview.getState()}));
async function shot(page,name,selector='.stage-column'){
 const file=name+'.png';await page.locator(selector).screenshot({path:path.join(output,file)});
 captures.push({file,sha256:sha(await readFile(path.join(output,file)))});
}
try{
 const office=await createPage(0),p=office.page;
 await adv(p,28000);assert.equal((await state(p)).discoveries.discovered,0);
 await adv(p,6500);let s=await state(p);
 assert.equal(s.life.background,'passer');assert.equal(s.window,null);
 assert.equal(s.discoveries.entries['passer-rolling'].count,1);
 assert.equal(s.work.completed.length,0);assert.equal(s.work.received.length,0);
 assert.ok(s.director.evaluations<=Math.ceil(34700/250));
 await shot(p,'rolling-colleague');
 checks.push('Natural office event: one discovery and unchanged work facts');
 await adv(p,15000);assert.equal((await state(p)).discoveries.entries['passer-rolling'].count,1);
 await p.evaluate(()=>{document.querySelector('#discovery-journal').open=true;});
 await shot(p,'discovery-journal','#discovery-journal');
 await p.evaluate(()=>{document.querySelector('#discovery-journal').open=false;scrollTo(0,0);});
 await set(p,'life-kind','birthday');await click(p,'preview-life');await adv(p,29000);
 s=await state(p);assert.equal(s.life.background,'birthday');assert.equal(s.discoveries.discovered,1);assert.equal(s.life.birthdayUsed,false);
 checks.push('Explicit birthday preview does not unlock or consume natural birthday');
 await office.init();assert.equal((await state(p)).discoveries.entries['passer-rolling'].count,1);
 checks.push('Journal persists through reload');
 // A new automatic event is interrupted before the discovery threshold.
 await adv(p,30100);s=await state(p);assert.equal(s.life.background,'passer');
 await set(p,'outcome','local');await click(p,'play-cycle');await adv(p,160);
 s=await state(p);assert.equal(s.life.background,null);assert.equal(s.window,null);
 assert.equal(s.discoveries.entries['passer-rolling'].count,1);
 assert.ok(!s.director.reserved);
 for(let i=0;i<180;i++){
  await adv(p,400);
  if((await p.evaluate(()=>pixelPreview.getMotion().busy))===false)break;
 }
 s=await state(p);assert.equal(s.work.completed.length,1);assert.equal(s.work.dispatched.length,0);
 checks.push('New real animation interrupts optional event; local result completes');
 await office.ctx.close();

 const win=await createPage(.99),w=win.page;
 await adv(w,70000);s=await state(w);console.log("window case",JSON.stringify({life:s.life,window:s.window,discoveries:s.discoveries,director:s.director}));
 assert.equal(s.life.background,null);assert.equal(s.window?.id,'birds');assert.equal(s.window.preview,false);
 assert.equal(s.discoveries.entries.birds.count,1);
 await shot(w,'window-birds');
 checks.push('Natural room event is coordinated and discovered');
 await click(w,'stop-cycle');await adv(w,96);assert.equal((await state(w)).window,null);
 await adv(w,180000);assert.equal((await state(w)).discoveries.discovered,1);
 checks.push('Stop clears optional activity without catch-up');
 await click(w,'reset-preview');await adv(w,96);
 await set(w,'atmosphere-event','balloon');await click(w,'preview-atmosphere-event');await adv(w,7000);
 s=await state(w);assert.equal(s.window?.id,'balloon');assert.equal(s.window.preview,true);assert.equal(s.discoveries.discovered,1);
 checks.push('Manual window preview does not unlock discoveries');
 await win.ctx.close();

 // Controlled frame cost, baseline versus candidate, before any optional
 // event is due. Includes existing render work; wall time not hardware CPU.
 const frameSamples=[];
 for(const old of [true,false,false,true,true,false]){
  const session=await createPage(.5,{old});const p=session.page;
  const ms=await p.evaluate(async()=>{await window.__advance(640);const start=performance.now();await window.__advance(9600);return performance.now()-start;});
  frameSamples.push({version:old?'baseline':'candidate',ms,frames:300,msPerFrame:ms/300});
  await session.ctx.close();
 }
 const d=createEntertainmentDirector({random:()=>.5});
 const c={enabled:true,idle:true,handsFree:true,scope:'perf',room:'bright',windowAllowed:true,daylight:1,weather:'clear'};
 const start=performance.now(),n=600000;
 for(let i=0;i<n;i++){const t=i*16.666;const planned=d.step(t,c);if(planned)d.note(planned.id,t);}
 const schedulerMs=performance.now()-start;
 assert.ok(d.snapshot().evaluations<=Math.ceil(n*16.666/250));
 const median=values=>[...values].sort((a,b)=>a-b)[Math.floor(values.length/2)];
 const timing={method:'muted headless Chromium controlled RAF; wall time, not hardware CPU; no event due during measurement',frameSamples,
 baselineMedianMsPerFrame:median(frameSamples.filter(s=>s.version==='baseline').map(s=>s.msPerFrame)),
 candidateMedianMsPerFrame:median(frameSamples.filter(s=>s.version==='candidate').map(s=>s.msPerFrame)),
 scheduler:{frames:n,evaluations:d.snapshot().evaluations,totalMs:schedulerMs,msPerFrame:schedulerMs/n}};
 const after=await hashes();assert.deepEqual(after,before);assert.deepEqual(errors,[]);
 const receipt={schemaVersion:1,baseCommit,browser:browser.version(),source:before,sourceUnchanged:true,checks,captures,timing,errors};
 await writeFile(path.join(output,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');
 console.log(JSON.stringify({checks:checks.length,captures:captures.length,timing,errors},null,2));
}finally{await browser.close();server.close();}
