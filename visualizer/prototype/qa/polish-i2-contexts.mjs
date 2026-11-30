import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {setup} from './polish-a-review-browser.mjs';
import {makePerformanceScore,samplePerformanceScore} from '../music-performance.mjs';
import {STUDIO_EVENTS} from '../test-studio-catalog.mjs';
import {destination,checkSources,save,resourceSample,owned} from './polish-i2-checks.mjs';

const [folder,pin]=process.argv.slice(2),out=await destination(folder,pin);
const casts=['pixel','nexus','atlas','aureus'],rooms=['bright','study','observatory','conservatory'];
const stories=['late-arrival','wrong-count','solo','bell-investigate','bell-interrupt','bell-join','worker-answer'];
const recipes=['none','amber-arc','rose-fan','velvet-mist','prism-cross','relay-blades','neon-tide'];
const ids=[...stories.map(s=>'story-'+s),...recipes.map(s=>'fx-'+s),'travel-cascade-together','travel-together-cascade','travel-cascade-cascade'];
const host=await setup({headed:true});
const report={host:process.env.COMPUTERNAME,headed:host.headed,browser:host.browser.version(),pin,rows:[],cleanup:[],checks:[],
  clock:'Controlled 32 ms requestAnimationFrame through public Studio. Contact evidence supplements the native films.',passed:false,
  harness:createHash('sha256').update(await readFile(new URL(import.meta.url))).digest('hex')};
try{
 const features=STUDIO_EVENTS.filter(e=>/^dance\.(fx|story|travel)-/.test(e.id));
 report.structural={scores:0,samples:0,actions:features.map(e=>e.id),casts,rooms,beatStep:.5,
   method:'Pure production score sampling for every selector in every cast/room. Separate from the painted context cases.'};
 for(const character of casts)for(const room of rooms)for(const {args} of features){
  const plan=makePerformanceScore(args.genre,{...args,character,room},()=>.17,120);
  assert.ok(plan);
  for(let beat=0;beat<=plan.totalBeats;beat+=.5){
   const s=samplePerformanceScore(plan,beat);
   assert.ok(s.actors.every(a=>Number.isFinite(a.x)&&Number.isFinite(a.y)&&a.opacity>=0&&a.opacity<=1));
   assert.equal(s.effects.recipe,args.effects);
   assert.equal(s.variation,args.variation);
   if(s.variation==='solo')assert.equal(s.actors.length,1);
   report.structural.samples++;
  }
  report.structural.scores++;
 }
 const {page,context}=await host.pageFor('current',{entry:'index.html?studio=1',controlled:true,viewport:{width:1536,height:1000}});
 try{
  const cdp=await context.newCDPSession(page);
  await cdp.send('Performance.enable');
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:40});
  async function run(row){
   const result=await page.evaluate(async({row,owned})=>{
    const api=window.pixelPreview,studio=window.visualizerStudio;
    const scene=document.querySelector('#workstation'),facts=()=>['received','completed','dispatched','delivered','reviews'].map(k=>api.getState()[k].length);
    await studio.run('dance.'+row.id,{character:row.cast,room:row.room,sound:false,speed:1,seed:row.seed});
    const start=studio.status(),initialFacts=facts(),samples=[];
    if(start.error||!start.running)throw Error('Studio refused '+row.id+': '+start.error);
    let elapsed=0;
    for(const ms of [1000,4750,5600,6250,7000,8050,9300]){
     await window.__advance(ms-elapsed,32,true);elapsed=ms;
     const p=api.getMusicPerformance(),root=scene.querySelector('[data-music-performance]');
     const select=sel=>[...scene.querySelectorAll(sel)];
     const box=node=>{const r=node.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(v=>Math.round(v*10)/10);};
     samples.push({ms,active:p.active,phase:p.phase,event:p.event?.phase,workerCue:p.workerCue??null,variation:root?.dataset.variation,
       entry:root?.dataset.entryStyle,exit:root?.dataset.exitStyle,recipe:p.effects?.recipe,stage:select('[data-music-performance]').length,
       fixtures:select('[data-stage-fixture]').length,beams:select('[data-stage-beam]').length,fog:select('[data-floor-fog]').length,
       bell:select('[data-dance-bell]').map(box),heads:select('[data-dance-slot] [data-colleague-head]').map(box),
       actors:select('[data-dance-slot]').map(node=>({slot:node.dataset.danceSlot,alpha:node.getAttribute('opacity'),box:box(node)}))});
    }
    if(row.end==='complete')await window.__advance(22000-elapsed,32,true);
    else studio.command(row.end);
    await window.__advance(256,32,true);
    const end=studio.status(),remaining=scene.querySelectorAll(owned).length;
    return {start:{room:start.room,character:start.character},samples,remaining,running:end.running,error:end.error,initialFacts,finalFacts:facts()};
   },{row,owned});
   assert.equal(result.start.room,row.room);assert.equal(result.start.character,row.cast);
   assert.equal(result.remaining,0);assert.equal(result.running,false);assert.ok(!result.error);
   assert.deepEqual(result.initialFacts,result.finalFacts);
   assert.ok(result.samples.every(s=>s.active&&s.stage===1),row.id+' failed to keep one active owner');
   const sample=result.samples[3];
   if(row.id.startsWith('fx-'))assert.equal(sample.recipe,row.id.slice(3));
   if(row.id.startsWith('story-'))assert.equal(sample.variation,row.id.slice(6));
   if(row.id==='story-solo')assert.equal(sample.actors.length,1);
   if(sample.recipe==='none')assert.equal(sample.fixtures+sample.beams+sample.fog,0);
   else assert.ok(sample.fixtures>0 && sample.beams>0);
   if(row.id.startsWith('story-bell-'))assert.ok(result.samples.some(s=>s.bell.length===1));
   return {...row,...result};
  }
  let i=0;
  for(const cast of casts)for(const room of rooms){
   const n=i++;
   const selected=['story-solo',ids[n%ids.length],ids[(n+8)%ids.length]];
   for(const id of new Set(selected)){
    report.rows.push(await run({id,cast,room,seed:'i2-cell-'+n+'-'+id,end:['complete','stop','reset'][report.rows.length%3]}));
   }
   await save(out,'matrix.json',report);
  }
  await run({id:'story-bell-join',cast:'pixel',room:'bright',seed:'cleanup-warm',end:'complete'});
  const warm=await resourceSample(page,cdp,true);report.cleanup.push(warm);
  for(let pass=0;pass<4;pass++){
   for(const [k,id] of stories.entries())await run({id:'story-'+id,cast:'pixel',room:'bright',seed:'cycle-'+pass+'-'+id,end:['stop','reset','complete'][(pass+k)%3]});
   const settled=await resourceSample(page,cdp,true);report.cleanup.push(settled);
   assert.equal(settled.owned,0);assert.equal(settled.detached.owned,0);
   for(const key of ['elements','documents','jsEventListeners'])assert.equal(settled[key],warm[key],'Settled '+key+' changed on pass '+pass);
  }
  report.checks.push('16 cast/room contexts, true solo in every context, all seven stories, seven lighting choices and three explicit travel styles; 28 repeated lifecycle operations after warmup.');
  report.sources=checkSources(host.sources.current,pin);
  assert.deepEqual(host.errors,[]);
  report.passed=true;
 }finally{await context.close();}
}catch(e){report.failure=e.stack;throw e;}
finally{await save(out,'matrix.json',report);await host.close();}
