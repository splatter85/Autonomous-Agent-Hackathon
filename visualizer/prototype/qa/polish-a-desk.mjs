// Controlled presentation-clock qualification through the assembled viewer's public controls.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const prototype=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const root=path.dirname(prototype);
const output=path.resolve(process.argv[2]??path.join(prototype,'evidence/polish-a/desk'));
const smoke=process.argv.includes('--smoke');
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css',
 '.json':'application/json','.png':'image/png','.webp':'image/webp','.svg':'image/svg+xml','.jpg':'image/jpeg'};
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
async function sources(){
 const names=(await readdir(prototype)).filter(n=>/\.(js|mjs|css|html|json)$/.test(n)&&!n.endsWith('.test.mjs')).sort();
 return Object.fromEntries(await Promise.all(names.map(async n=>[n,sha(await readFile(path.join(prototype,n)))])));
}
const server=createServer(async(req,res)=>{
 try{
  const route=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
  if(route==='/favicon.ico'){res.writeHead(204);res.end();return;}
  const file=path.resolve(root,'.'+(route.endsWith('/')?route+'index.html':route));
  if(!file.startsWith(root+path.sep))throw Error('Invalid resource path');
  const bytes=await readFile(file);
  res.writeHead(200,{'Content-Type':mime[path.extname(file)]||'application/octet-stream'});res.end(bytes);
 }catch{res.writeHead(404);res.end();}
});
await mkdir(output,{recursive:true});
const startHash=await sources();
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const url='http://127.0.0.1:'+server.address().port+'/prototype/';
const browser=await chromium.launch({headless:true,args:['--mute-audio','--autoplay-policy=no-user-gesture-required']});
const errors=[],checks=[],captures=[],geometry=[],audio=[];
const receipt={baseline:'295c7c361db8c4289a7c2f2e4d71ba5dcb106b79',
 checkoutHead:execFileSync('git',['rev-parse','HEAD'],{cwd:prototype,encoding:'utf8'}).trim(),
 browser:browser.version(),clock:'32 ms controlled RAF, real browser layout and Web Audio scheduling; speaker output muted',
 source:startHash,smoke,checks,captures,geometry,audio,errors,
 repairs:[
  {id:'DESK-SUPPORT',severity:'P2',reproduction:'Pixel spinning top overlapped the right keyboard corner in the use frame.',firstVerifiedRepairedCommit:'933a467a7fe4bdf6e7071ddb1404621a78fb7ab8',verify:'Inspect Pixel desk-top use and every support shadow in geometry.'},
  {id:'DESK-PREVIEW',severity:'P2',reproduction:'Requesting a second manual preview during use replaced the visible prop without stowing.',firstVerifiedRepairedCommit:'933a467a7fe4bdf6e7071ddb1404621a78fb7ab8',verify:'All eight preview-use cases require the original occurrence to remain active.'},
  {id:'DESK-TARGET',severity:'P2',reproduction:'The transient button center landed 86.15 CSS px right of the top in 1536 × 560 Cinema.',firstVerifiedRepairedCommit:'933a467a7fe4bdf6e7071ddb1404621a78fb7ab8',verify:'Project actual viewBox position and compare target center at three viewport/presentation combinations.'},
  {id:'DESK-TRACE',severity:'P3',reproduction:'Desk kind overwrote begin/interaction trace type and prevented per-beat attribution.',firstVerifiedRepairedCommit:'933a467a7fe4bdf6e7071ddb1404621a78fb7ab8',verify:'Attribute all contact traces once to begin/input and the 32 ms presentation clock.'}
 ],
 limits:['The 32 ms controlled RAF excludes native-time scheduling jitter and human listening.',
  'A real Chromium document receives a synthetic visibilitychange and hidden flag in the hide/restore case.',
  'The Pause control becomes available immediately on work admission. Its test pauses during the returning optional prop, then resumes the local work outcome.']};

async function pageFor(seed=.66){
 const ctx=await browser.newContext({viewport:{width:1536,height:1080},deviceScaleFactor:1});
 const p=await ctx.newPage();
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url());});
 await p.addInitScript(seed=>{
  let now=0,id=0,frames=new Map();
  Math.random=()=>seed;
  window.requestAnimationFrame=cb=>{frames.set(++id,cb);return id;};
  window.cancelAnimationFrame=id=>frames.delete(id);
  window.advanceDeskQA=async ms=>{
   for(let step=0;step<Math.ceil(ms/32);step++){
    now+=32;const current=frames;frames=new Map();
    for(const cb of current.values())cb(now);
    await Promise.resolve();await Promise.resolve();
    if(step%32===0)await new Promise(resolve=>setTimeout(resolve,0));
   }
  };
 },seed);
 await p.goto(url,{waitUntil:'networkidle'});
 await p.waitForFunction('!!window.pixelPreview',null,{polling:50});
 await p.evaluate(()=>{
  for(const id of ['auto-rotate','idle-motion','atmosphere-enabled']){
   const el=document.getElementById(id);el.checked=false;el.dispatchEvent(new Event('change',{bubbles:true}));
  }
  document.querySelector('#workstation').scrollIntoView({block:'center'});
 });
 await step(p,96);
 return {ctx,p};
}
const step=(p,ms)=>p.evaluate(ms=>window.advanceDeskQA(ms),ms);
const desk=p=>p.evaluate(()=>pixelPreview.getDesk());
const click=(p,selector)=>p.locator(selector).first().evaluate(el=>el.click());
async function set(p,selector,value){
 await p.locator(selector).evaluate((el,value)=>{el.value=value;el.dispatchEvent(new Event('change',{bubbles:true}));},value);
}
async function checked(p,selector,value){
 await p.locator(selector).evaluate((el,value)=>{el.checked=value;el.dispatchEvent(new Event('change',{bubbles:true}));},value);
}
async function preview(p,kind){
 await set(p,'#life-kind',kind);await click(p,'#preview-life');await step(p,32);
 assert.equal((await desk(p))?.kind,kind);
}
async function advanceTo(p,test,{max=12000,increment=64}={}){
 for(let ms=0;ms<=max;ms+=increment){
  const moment=await desk(p);
  if(test(moment))return moment;
  await step(p,increment);
 }
 throw Error('Desk condition timed out: '+JSON.stringify(await desk(p)));
}
async function appearance(p,cast,room,material){
 await click(p,'[data-character="'+cast+'"]');
 await p.waitForFunction(c=>pixelPreview.getMotion().character===c,cast,{polling:50});
 await click(p,'.room-picker [data-room="'+room+'"]');
 await p.waitForFunction(r=>pixelPreview.getMotion().room===r,room,{polling:50});
 await set(p,'#desk-style',material);
 await p.waitForFunction(v=>document.querySelector('#workstation').dataset.desk===v,material,{polling:50});
 await step(p,64);
}
async function details(p){
 return p.evaluate(()=>{
  const svg=document.querySelector('#workstation'),prop=svg.querySelector('[data-desk-prop]');
  const moment=pixelPreview.getDesk(),grip=pixelPreview.getAnchors().rightGrip,button=document.querySelector('#desk-object-action');
  const ctm=prop?svg.getScreenCTM().inverse().multiply(prop.getScreenCTM()):null;
  const origin=ctm?{x:ctm.e,y:ctm.f}:null;
  const shadows=[...svg.querySelectorAll('[data-desk-prop-shadow]')];
  const shadow=shadows[0];
  return {moment,origin,grip,room:svg.dataset.room,material:svg.dataset.desk,
   layer:prop?.closest('[data-layer]')?.getAttribute('data-layer')??null,
   count:svg.querySelectorAll('[data-desk-prop]').length,shadows:shadows.length,
   shadowY:shadow?.getAttribute('display')==='inline'?Number(shadow.getAttribute('cy')):null,
   actionable:!button.hidden&&getComputedStyle(button).display!=='none',accessName:button.getAttribute('aria-label')||button.textContent.trim()};
 });
}
async function capture(p,file,data,selector='#workstation'){
 const bytes=await p.locator(selector).screenshot({type:'jpeg',quality:90,timeout:10000});
 await writeFile(path.join(output,file+'.jpg'),bytes);
 captures.push({file:file+'.jpg',sha256:sha(bytes),...data});
}
function assertRegistration(data){
 const {moment:m,origin,grip}=data;
 if(!m){assert.equal(data.count,0);assert.equal(data.shadows,0);assert.equal(data.actionable,false);return;}
 assert.equal(data.count,1);assert.equal(data.shadows,1);
 assert.ok(Math.hypot(origin.x-m.position.x,origin.y-m.position.y)<.15,'painted prop origin '+JSON.stringify(data));
 if(m.owner==='hand')assert.ok(Math.hypot(origin.x-grip.x,origin.y-grip.y)<.15,'painted right-hand contact');
 if(m.owner==='storage'){assert.equal(data.layer,'behind-desk-storage');assert.equal(m.visible,false);}
 if(m.owner==='desk'){
  assert.equal(data.layer,'desk-props');
  assert.ok(Math.abs(data.shadowY-(origin.y+27))<1,'top tip and support shadow');
 }
 assert.equal(data.actionable,!!m.canInteract);
}
const stages=[
 ['storage-reach',.104],['grasp',.153],['lift',.244],['use',.533],
 ['put-away',.775],['empty-hand',.895],['restored',1]
];
async function lifecycle(p,cast,kind){
 // Let the real Web Audio quiet interval elapse between controlled-clock vignettes.
 await new Promise(resolve=>setTimeout(resolve,800));
 const facts=await p.evaluate(()=>pixelPreview.getState());
 const journal=await p.evaluate(()=>pixelPreview.getDiscoveries().discovered);
 await preview(p,kind);
 const occurrence=(await desk(p)).id;
 const {room:dataRoom,material}=await details(p);
 const surface={original:'walnut',maple:'maple',slate:'slate'}[material];
 let inputUsed=false;
 for(const [label,point] of stages){
  const m=await advanceTo(p,m=>label==='restored'?m===null:!!m&&m.progress>=point);
  const data=await details(p);assertRegistration(data);
  if(m){
   assert.equal(m.preview,true);
   assert.equal(m.stage,label==='use'?(kind==='desk-top'?'play':'inspect'):label);
   assert.equal(m.character,cast);assert.equal(m.id,occurrence);
  }
  const filename=cast+'-'+kind+'-'+label;
  geometry.push({file:filename+'.jpg',...data});
  await capture(p,filename,{cast,kind,stage:label,room:data.room,material:data.material});
  if(label==='use'){
   assert.ok(data.accessName);
   // A second preview cannot replace a held/visible item mid-sequence.
   await set(p,'#life-kind',kind==='desk-top'?'desk-keepsake':'desk-top');
   await click(p,'#preview-life');
   assert.equal((await desk(p))?.id,occurrence);
   const button=p.locator('#desk-object-action'),box=await button.boundingBox();
   assert.ok(box&&box.width>=24&&box.height>=24);
   if(kind==='desk-top'){await p.mouse.click(box.x+box.width/2,box.y+box.height/2);}
   else{
    await p.locator('#tube-style').focus();await p.keyboard.press('Tab');
    assert.equal(await p.evaluate(()=>document.activeElement?.id),'desk-object-action','button reachable by Tab');
    if(cast==='pixel')await capture(p,'keyboard-keepsake-focus',{cast,kind,stage:'keyboard-focus'},'.stage-wrap');
    await p.keyboard.press('Enter');
   }
   await step(p,32);
   assert.equal((await desk(p)).canInteract,false,'one response consumed');
   assert.equal((await desk(p)).id,occurrence);
   assert.equal((await details(p)).actionable,false);
   await click(p,'#desk-object-action');await step(p,32);
   assert.equal((await desk(p)).id,occurrence);
   inputUsed=true;
  }
 }
 assert.ok(inputUsed);
 await click(p,'#desk-object-action');await step(p,64);
 assert.equal(await desk(p),null);
 assert.deepEqual(await p.evaluate(()=>pixelPreview.getState()),facts);
 assert.equal(await p.evaluate(()=>pixelPreview.getDiscoveries().discovered),journal);
 const trace=await p.evaluate(()=>pixelPreview.sound.trace());
 const notes=trace.filter(e=>e.id.startsWith(occurrence+'-'));
 const expected=['pickup',...(kind==='desk-top'?['placement']:[]),'interact','return'];
 assert.deepEqual(notes.map(n=>n.id.slice(occurrence.length+1)),expected);
 assert.ok(notes.every(n=>n.decorative&&n.name===(kind==='desk-top'?'top-contact':'keepsake-contact')));
 assert.ok(notes.some(n=>n.disposition==='played'),'at least one on-beat scheduled voice');
 assert.ok(notes.every(n=>n.room===dataRoom&&n.material===surface),'actual room and support material');
 const visual=await p.evaluate(()=>pixelPreview.trace());
 const started=visual.find(e=>e.kind==='desk.begin'&&e.id===occurrence);
 const input=visual.find(e=>e.kind==='desk.interact'&&e.id===occurrence);
 const timings={};
 for(const beat of expected){
  const marks=visual.filter(e=>e.kind==='cue'&&e.id===occurrence+'-'+beat);
  assert.equal(marks.length,1);
  const elapsed=marks[0].animationMs-started.animationMs;
  const target=beat==='pickup'?1850:beat==='placement'?4400:beat==='return'?9270:input.animationMs-started.animationMs;
  assert.ok(elapsed>=target&&elapsed<=target+64,'rendered '+beat+' at '+elapsed+' vs '+target);
  timings[beat]=elapsed;
 }
 audio.push({cast,kind,occurrence,notes,timings});
 checks.push(cast+' '+kind+' completed seven rendered stages, one accessible interaction and unique support cues');
}
async function checkNaturals(){
 for(const [kind,seed] of [['desk-top',.66],['desk-keepsake',.83],['wrist-check',.96]]){
  const {p,ctx}=await pageFor(seed);
  try{
   const facts=await p.evaluate(()=>pixelPreview.getState());
   const first=await advanceTo(p,m=>m?.kind===kind,{max:68000,increment:512});
   assert.equal(first.preview,false);
   const before=await p.evaluate(()=>pixelPreview.getDiscoveries().entries);
   assert.equal(before[kind],undefined);
   await advanceTo(p,m=>m?.kind===kind&&m.progress>=.65);
   const after=await p.evaluate(()=>pixelPreview.getDiscoveries());
   assert.equal(after.entries[kind].count,1);
   assert.equal(after.total,23);
   if(kind==='desk-top')await capture(p,'natural-desk-top',{kind,stage:'natural-use'});
   await advanceTo(p,m=>m===null);
   assert.deepEqual(await p.evaluate(()=>pixelPreview.getState()),facts);
   const d=await p.evaluate(()=>({s:pixelPreview.getEntertainment(),t:pixelPreview.getSensory().animationTime}));
   assert.ok(d.s.evaluations<=Math.ceil(d.t/250)+1);
   await p.reload({waitUntil:'networkidle'});
   await p.waitForFunction('!!window.pixelPreview',null,{polling:50});
   assert.deepEqual(await p.evaluate(k=>pixelPreview.getDiscoveries().entries[k],kind),after.entries[kind]);
   checks.push('Natural director '+kind+' qualified once in view, survived reload, unchanged work receipts');
  }finally{await ctx.close();}
 }
}
async function checkAlignment(p,kind){
 for(const [width,height,cinema] of [[1536,1080,false],[1536,560,true],[760,890,false]]){
  await p.setViewportSize({width,height});
  if(await p.locator('#cinema-toggle').getAttribute('aria-pressed')!==String(cinema))await click(p,'#cinema-toggle');
  await step(p,64);
  const delta=await p.evaluate(()=>{
   const svg=document.querySelector('#workstation'),point=pixelPreview.getDesk().position;
   const target=new DOMPoint(point.x,point.y).matrixTransform(svg.getScreenCTM());
   const box=document.querySelector('#desk-object-action').getBoundingClientRect();
   return {x:box.x+box.width/2-target.x,y:box.y+box.height/2-target.y};
  });
  assert.ok(Math.hypot(delta.x,delta.y)<8,'actual prop and '+kind+' action diverged at '+width+'×'+height+'; delta '+JSON.stringify(delta));
 }
 checks.push('Transient hit target aligns with '+kind+' in ordinary, wide Cinema and narrow views');
}
async function checkInterruptions(){
 const cases=['work','pause','stop','reduced','hidden','room','cast','material','reset','import','disable','dispose'];
 for(const mode of cases){
  const {ctx,p}=await pageFor();
  try{
   await click(p,'#sound-toggle');
   await preview(p,'desk-top');
   const original=await advanceTo(p,m=>m?.canInteract);
   const count=await p.evaluate(()=>pixelPreview.sound.trace().length);
   if(mode==='work'||mode==='pause'){
    await set(p,'#outcome','local');await click(p,'#play-cycle');
    assert.equal(await p.evaluate(()=>pixelPreview.getMotion().busy),true);
    assert.ok((await desk(p))?.interrupted);
    if(mode==='pause'){
     assert.equal(await p.locator('#pause-cycle').isEnabled(),true);
     await click(p,'#pause-cycle');
     assert.ok(await p.evaluate(()=>pixelPreview.getMotion().paused));
     assert.equal(await desk(p),null);
     assert.equal(await p.evaluate(()=>pixelPreview.sound.snapshot().active),0);
     const pausedFacts=await p.evaluate(()=>pixelPreview.getState());
     await step(p,6400);assert.deepEqual(await p.evaluate(()=>pixelPreview.getState()),pausedFacts);
     await click(p,'#pause-cycle');
     for(let i=0;i<120&&await p.evaluate(()=>pixelPreview.getMotion().busy);i++)await step(p,704);
     const result=await p.evaluate(()=>pixelPreview.getState());
     assert.equal(result.completed.length,1);assert.equal(result.dispatched.length,0);assert.equal(result.reviews.length,0);
    }else{
    await step(p,192);
    await capture(p,'work-interrupt-stow',{mode,stage:(await desk(p))?.stage});
    await step(p,704);
    assert.equal(await desk(p),null);
    await step(p,2200);
    assert.equal(await p.evaluate(()=>pixelPreview.getState().received.length),1);
    }
    const arrival=await p.evaluate(()=>pixelPreview.sound.trace().find(e=>e.name==='intake'&&e.disposition==='played'));
    assert.ok(arrival,'real work intake plays after decorative handoff');
   }else if(mode==='hidden'){
    await p.evaluate(()=>{
     Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});
     document.dispatchEvent(new Event('visibilitychange'));
    });
    assert.equal(await desk(p),null);
    await p.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));});
    await step(p,10000);
   }else if(mode==='reduced'){
    await checked(p,'#reduced-motion',true);
    await step(p,90000);
   }else if(mode==='room'||mode==='cast'||mode==='material'){
    if(mode==='room'){
     await click(p,'.room-picker [data-room="study"]');
     await p.waitForFunction(()=>pixelPreview.getMotion().room==='study',null,{polling:50});
    }else if(mode==='cast'){
     await click(p,'[data-character="atlas"]');
     await p.waitForFunction(()=>pixelPreview.getMotion().character==='atlas',null,{polling:50});
    }else{
     await set(p,'#desk-style','slate');
     await p.waitForFunction(()=>document.querySelector('#workstation').dataset.desk==='slate',null,{polling:50});
    }
    await step(p,128);
   }else if(mode==='import'){
    await click(p,'#load-example');
    await p.waitForFunction(()=>!!pixelPreview.getObservation(),null,{polling:50});
    await step(p,90000);
   }else if(mode==='disable'){
    await checked(p,'#office-life',false);await step(p,90000);
   }else if(mode==='dispose'){
    await p.evaluate(()=>pixelPreview.dispose());await step(p,128);
   }else{
    await click(p,mode==='reset'?'#reset-preview':'#stop-cycle');
    await step(p,mode==='stop'?90000:128);
   }
   assert.equal(await desk(p),null,'optional sequence ended on '+mode);
   assertRegistration(await details(p));
   const tail=await p.evaluate(n=>pixelPreview.sound.trace().slice(n),count);
   assert.equal(tail.filter(e=>e.id.startsWith(original.id+'-')).length,0,'no delayed original cue after '+mode);
   assert.equal(await p.evaluate(()=>pixelPreview.getDiscoveries().discovered),0);
   checks.push(mode+' clears optional prop, shadow, action and unsounded beats');
  }finally{await ctx.close();}
 }
}
async function compareReaction(){
 const reference=await pageFor(),tapped=await pageFor();
 try{
  for(const kind of ['desk-top','desk-keepsake']){
   for(const {p} of [reference,tapped]){
    await preview(p,kind);await advanceTo(p,m=>m?.canInteract);
   }
   await click(tapped.p,'#desk-object-action');
   await Promise.all([reference,tapped].map(({p})=>step(p,320)));
   const artTransform=p=>p.locator('[data-desk-prop] > g').getAttribute('transform');
   const quiet=await artTransform(reference.p),reacting=await artTransform(tapped.p);
   assert.notEqual(reacting,quiet,kind+' art responds at a matched presentation frame');
   const resting=await desk(reference.p),nudged=await desk(tapped.p);
   assert.equal(resting.progress,nudged.progress);
   assert.equal(resting.owner,nudged.owner);assert.deepEqual(resting.position,nudged.position);
   await capture(tapped.p,'pixel-'+kind+'-reaction',{kind,stage:nudged.stage,quiet,reacting});
   for(const {p} of [reference,tapped])await advanceTo(p,m=>m===null);
   checks.push(kind+' input changes rendered art at matched progress while preserving its supporting owner');
  }
 }finally{await Promise.all([reference.ctx.close(),tapped.ctx.close()]);}
}
const casts=[['pixel','bright','original'],['nexus','study','maple'],['atlas','observatory','slate'],['aureus','conservatory','maple']];
try{
 for(const [cast,room,material] of smoke?casts.slice(0,1):casts){
  const {ctx,p}=await pageFor();
  try{
   await appearance(p,cast,room,material);
   await click(p,'#sound-toggle');
   assert.equal(await p.evaluate(()=>pixelPreview.sound.enabled),true);
   for(const kind of ['desk-top','desk-keepsake'])await lifecycle(p,cast,kind);
  }finally{await ctx.close();}
 }
 const extra=await pageFor();
 try{
  await preview(extra.p,'desk-top');await advanceTo(extra.p,m=>m?.canInteract);
  await checkAlignment(extra.p,'desk-top');
 }finally{await extra.ctx.close();}
 if(!smoke){await compareReaction();await checkNaturals();await checkInterruptions();}
 assert.deepEqual(errors,[]);assert.deepEqual(await sources(),startHash);
 receipt.sourceUnchanged=true;
 await writeFile(path.join(output,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');
 console.log(JSON.stringify({checks,captures:captures.length,errors},null,2));
}finally{await browser.close();server.close();}
