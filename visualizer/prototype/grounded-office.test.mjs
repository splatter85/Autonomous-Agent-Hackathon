import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {GROUNDED,variantDeck} from './grounded-office.mjs';
import {createEntertainmentDirector,DISCOVERIES} from './entertainment-director.mjs';
import {createLifePolicy} from './living-workshop.mjs';
import {createBellProgram,BELL_LINES} from './office-pop-reaction.mjs';
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';
const office={enabled:true,handsFree:true,busy:false,pressure:0,automatic:false,scope:'qa',room:'bright',character:'pixel'};
test('each variant has a real clickable Studio row, a single registry duration and live interruption',()=>{
 for(const [kind,e]of Object.entries(GROUNDED)){
  const rows=STUDIO_EVENTS.filter(row=>row.action==='life'&&row.args.kind===kind);
  assert.deepEqual(rows.map(row=>row.args.variant),e.variants.map((_,i)=>i),kind);
  assert.ok(DISCOVERIES.some(d=>d.id===kind&&d.grounded));
  const life=createLifePolicy({seed:4});life.step(0,office);
  assert.ok(life.request(kind,'original',{preview:true,variant:e.variants.length-1}));let task=life.step(1,office).background;
  assert.equal(task.variant,e.variants.length-1);assert.equal(task.progress,0);
  task=life.step(1+e.durationMs*.5,office).background;assert.equal(task.progress,.5);
  life.request('arrival','fixture-mail');const frame=life.step(2+e.durationMs*.5,{...office,busy:true});
  assert.equal(frame.background,null);assert.equal(frame.reaction.kind,'arrival');assert.equal(frame.deskPops,0);
 }
});
test('automatic encounters visit every cast variation before a repeat and never pick a stale preview',()=>{
 const choose=variantDeck(()=>.63);for(const [key,e]of Object.entries(GROUNDED)){
  const picks=Array.from({length:e.variants.length*3},()=>choose(key,999));
  for(let i=0;i<3;i++)assert.equal(new Set(picks.slice(i*e.variants.length,(i+1)*e.variants.length)).size,e.variants.length);
  if(e.variants.length>1)assert.notEqual(picks[e.variants.length-1],picks[e.variants.length]);
 }
});
test('dozing and exterior events are admitted only with evidence and every new normal event can actually be selected',()=>{
 const run=extra=>{const d=createEntertainmentDirector({random:()=>.21,firstGap:[0,0],gap:[0,0],rareAfter:0});const seen=new Set();
  for(let now=1;now<3200000;now+=2000){
   const c={...office,scope:'qa',idle:true,deskEligible:true,peripheralEligible:true,comedyEligible:true,keepAmbientDue:true,showcase:true,windowAllowed:true,daylight:1,dozing:now%18000<3000,...extra};
   const req=d.step(now,c);if(req){seen.add(req.id);d.note(req.id,now);}
  }return seen;};
 const seen=run({}); for(const key of Object.keys(GROUNDED))assert.ok(seen.has(key),key);
 const blocked=run({windowAllowed:false,dozing:false});for(const k of ['window-cleaner','giant-window','boss-nap'])assert.ok(!blocked.has(k),k);
 assert.equal(run({busy:true}).size,0);
});
test('Bell visits four times per five witnessed events; 20 different lines before any repeat',()=>{
 const next=createBellProgram(()=>.47); const lines=[];
 for(let i=0;i<5;i++){const group=Array.from({length:5},next).filter(Boolean);assert.equal(group.length,4);lines.push(...group);}
 assert.equal(new Set(lines).size,20);assert.equal(new Set(BELL_LINES).size,20);
});
test('release manifest contains every new runtime including both independently built renderers',async()=>{
 const manifest=(await readFile(new URL('../release-files.txt',import.meta.url),'utf8')).split(/\r?\n/);
 for(const f of ['grounded-office','office-scramble','office-pop-reaction','office-ambient-encounters','copier-incident'])
  assert.ok(manifest.includes('prototype/'+f+'.mjs'),f);
});
