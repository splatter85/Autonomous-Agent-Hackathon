import test from 'node:test';
import assert from 'node:assert/strict';
import {vehicleFrame,mountOfficeVehicle,VEHICLE_DURATION,VEHICLE_KINDS} from './office-vehicles.mjs';
import {createLifePolicy} from './living-workshop.mjs';
import {createEntertainmentDirector,createDiscoveryJournal,createEncounterTracker} from './entertainment-director.mjs';
import {synthesizeCue} from './sound.js';
test('cleaner returns to the same offscreen dock using only the right aisle',()=>{
 const f=Array.from({length:1001},(_,i)=>vehicleFrame('cleaner',i/1000));
 assert.equal(f[0].x,f.at(-1).x);assert.ok(f[0].x>1536);
 assert.ok(f.every(v=>v.x>=1380&&v.x<=1588&&v.y===550));
 assert.equal(f[450].phase,'cleaning');assert.equal(f[570].phase,'turn');assert.ok(f[450].x>f[570].x);assert.equal(f[380].x,f[520].x);
 assert.equal(f[450].facing,-1);assert.equal(f[800].facing,1);assert.equal(f[0].visible,false);assert.equal(f[450].visible,true);
 for(let i=1;i<f.length;i++)assert.ok(Math.abs(f[i].x-f[i-1].x)<2);
});
test('cart has continuous traversal and stationary stop, then exits offscreen',()=>{
 const f=Array.from({length:1001},(_,i)=>vehicleFrame('delivery-cart',i/1000));
 assert.ok(f[0].x<0&&f.at(-1).x>1536);
 for(let i=1;i<f.length;i++)assert.ok(f[i].x>=f[i-1].x&&f[i].x-f[i-1].x<5);
 for(let i=430;i<570;i++){assert.equal(f[i].x,515);assert.equal(f[i].phase,'stop');assert.equal(f[i].visible,true);}
 assert.equal(f[0].visible,false);assert.equal(f.at(-1).visible,false);
});
test('vehicle finish gradients stay local during overlapping or retiring actors',()=>{
 const document={createElementNS(_ns,tag){
  return {ownerDocument:document,tag,children:[],attrs:{},append(child){this.children.push(child);},
   setAttribute(k,v){this.attrs[k]=v;}};
 }};
 const parent=document.createElementNS(null,'g');
 const mounted=VEHICLE_KINDS.flatMap(kind=>[mountOfficeVehicle(parent,kind),mountOfficeVehicle(parent,kind)]);
 const walk=n=>[n,...n.children.flatMap(walk)];
 const all=walk(parent),defs=all.filter(n=>n.attrs['data-vehicle-finish']);
 assert.equal(defs.length,4);
 const ids=defs.flatMap(n=>n.children.map(n=>n.attrs.id));
 assert.equal(new Set(ids).size,ids.length);
 assert.equal(all.filter(n=>n.tag==='filter').length,0);
 mounted.forEach((actor,i)=>actor.sample({id:String(i),progress:.45}));
 assert.equal(all.filter(n=>n.attrs['data-vehicle-phase']==='cleaning').length,2);
 assert.equal(all.filter(n=>n.attrs['data-vehicle-phase']==='stop').length,2);
});
test('vehicles share bounded admission and work cancels all phases',()=>{
 const calm={enabled:true,automatic:false,handsFree:true,fresh:true,room:'bright',character:'pixel',scope:'fixture'};
 for(const kind of VEHICLE_KINDS)for(const f of [.02,.15,.45,.57,.78,.96])for(const block of [{busy:true},{handsFree:false},{fresh:false},{reduced:true},{hidden:true},{paused:true},{stopped:true},{room:'study'}]){
  const p=createLifePolicy();p.step(0,calm);p.request(kind,'v',{preview:true});
  assert.equal(p.step(1,calm).background.kind,kind);
  const t=1+VEHICLE_DURATION[kind]*f;assert.equal(p.step(t,calm).background.kind,kind);
  p.request('passer','next',{preview:true});assert.equal(p.step(t+1,{...calm,...block}).background,null);assert.equal(p.snapshot().pending,null);
 }
});
test('rare vehicles require eligibility; hidden and preview frames never unlock discoveries',()=>{
 const calm={enabled:true,idle:true,handsFree:true,scope:'test',room:'bright',windowAllowed:false,peripheralEligible:true};
 const opts={firstGap:[1000,1000],gap:[1000,1000],rareAfter:0,random:()=>.999};
 const d=createEntertainmentDirector(opts);d.step(0,calm);assert.equal(d.step(1000,calm).kind,'delivery-cart');
 const n=createEntertainmentDirector(opts);n.step(0,{...calm,peripheralEligible:false});assert.notEqual(n.step(1000,{...calm,peripheralEligible:false}).kind,'delivery-cart');
 const journal=createDiscoveryJournal({clock:()=>1}),track=createEncounterTracker({director:d,journal});
 track.sample('office','delivery-cart',{id:'v',progress:.48,visible:false},0);assert.equal(journal.snapshot().discovered,0);
 track.sample('office','delivery-cart',{id:'v',progress:.49,visible:true},250);assert.equal(journal.snapshot().entries['delivery-cart'].count,1);
 track.sample('office','cleaner',{id:'p',progress:.45,visible:true,preview:true},500);assert.equal(journal.snapshot().entries.cleaner,undefined);
});
test('original motor, wheel, docking and chime cues use bounded distinct room-filtered PCM',()=>{
 for(const name of ['cleaner-motor','cleaner-dock','cart-roll','cart-chime']){
  const a=synthesizeCue(name,{room:'bright'}).samples,b=synthesizeCue(name,{room:'study'}).samples;
  assert.ok(a.length>0);assert.notDeepEqual(a,b);assert.ok(a.every(x=>Number.isFinite(x)&&Math.abs(x)<.81));assert.equal(Math.abs(a[0]),0);assert.ok(Math.abs(a.at(-1))<.003);
 }
});
