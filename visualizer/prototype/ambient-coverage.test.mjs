import test from 'node:test';
import assert from 'node:assert/strict';
import {createEntertainmentDirector,officeDiscovery} from './entertainment-director.mjs';
import {createLifePolicy} from './living-workshop.mjs';

const base={enabled:true,idle:true,handsFree:true,scope:'test',room:'bright',windowAllowed:false,
 deskEligible:true,comedyEligible:true,peripheralEligible:true,keepAmbientDue:true};
const office=['passer-rolling','passer-walking','coffee','birthday','cleaner','delivery-cart','cart-double-take','smoke-break'];
const signature=['thumbs','hat','popper','blower','fireworks','desk-pop'];

test('20-minute disconnected showcase admits every office cameo and signature through the real life scheduler',()=>{
 for(const draw of [0,.37,.9999]){
  const director=createEntertainmentDirector({random:()=>draw}),life=createLifePolicy();
  let otherUntil=0,snapshot={},lastOccurrence;const seen=new Set(),visited=[];
  for(let t=0;t<=1200000;t+=250){
   const clock={...base,showcase:true,occupied:!!(snapshot.foreground||snapshot.background||t<otherUntil),
    pending:!!life.snapshot().pending,nextPasserWalking:life.snapshot().nextPasserWalking,birthdayUsed:life.snapshot().birthdayUsed};
   const p=director.step(t,clock);
   if(p&&p.channel==='desk'){otherUntil=t+8000;director.note(p.id,t);seen.add(p.id);}
   else if(p){assert.equal(Boolean(p.preview),signature.includes(p.id));life.request(p.kind,p.occurrence,{preview:p.preview});}
   snapshot=life.step(t,{fresh:true,scope:'test',automatic:false,enabled:true,handsFree:true,admit:true,pressure:0,character:'pixel'});
   const task=snapshot.foreground??snapshot.background,id=officeDiscovery(task);
   if(task&&task.id!==lastOccurrence){director.note(id,t);lastOccurrence=task.id;}
   if(task&&task.progress>=.7&&!seen.has(id)){seen.add(id);if(office.includes(id))visited.push([t/1000,id]);}
  }
  for(const id of [...office,...signature,'desk-top','desk-keepsake','wrist-check','duck-squeak'])assert.ok(seen.has(id),draw+': '+id+' missing; '+JSON.stringify(visited));
 }
});

test('regular foreground interruptions do not starve background but never schedule during work or on STOP',()=>{
 const d=createEntertainmentDirector({random:()=>0});const seen=new Set();
 for(let t=0;t<=80000;t+=250){
  const working=t%7000<4000;const p=d.step(t,{...base,idle:!working,busy:working});
  if(p){assert.equal(working,false);assert.ok(!signature.includes(p.id));d.note(p.id,t);seen.add(p.id);}
 }
 assert.ok(seen.size>1);
 assert.equal(d.step(90000,{...base,stopped:true}),null);
 assert.equal(d.step(90100,base),null); // hard STOP discarded timer; warm up again.
});
