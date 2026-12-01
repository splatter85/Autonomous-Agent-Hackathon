import test from 'node:test';
import assert from 'node:assert/strict';
import {createEntertainmentDirector,createDiscoveryJournal,createEncounterTracker,DISCOVERIES,DIRECTOR_INTERVAL,DISCOVERY_KEY,decodeDiscovery} from './entertainment-director.mjs';
import {createLifePolicy} from './living-workshop.mjs';
import {createAtmosphereDirector} from './atmosphere.mjs';
const calm={enabled:true,idle:true,handsFree:true,scope:'demo-1|bright|pixel',room:'bright',windowAllowed:true,daylight:1,night:0,weather:'clear'};
const opts={random:()=>0,firstGap:[1000,1000],gap:[2000,2000],rareAfter:180000};
test('director throttles selection to 4 Hz with a single reservation',()=>{
 const d=createEntertainmentDirector(opts);let selected=[];
 for(let t=0;t<2000;t+=16) {const p=d.step(t,calm);if(p)selected.push(p);}
 assert.equal(selected.length,1);assert.equal(selected[0].id,'passer-rolling');
 assert.ok(d.snapshot().evaluations<=Math.ceil(2000/DIRECTOR_INTERVAL));
 assert.equal(d.snapshot().reserved,'passer-rolling');
});
test('work, reduced motion, hidden or stale context clears reservations and waits fresh gap',()=>{
 for(const block of [{busy:true},{hidden:true},{paused:true},{reduced:true},{stopped:true},{stale:true},{handsFree:false},{enabled:false}]){
  const d=createEntertainmentDirector(opts);d.step(0,calm);assert.ok(d.step(1000,calm));assert.equal(d.step(1001,{...calm,...block}),null);
  assert.equal(d.snapshot().reserved,null);
  assert.equal(d.step(90000,calm),null);assert.equal(d.step(90500,calm),null);assert.ok(d.step(91000,calm));
 }
});
test('room switches and occupied or pending gestures suppress auto admission',()=>{
 const d=createEntertainmentDirector(opts);d.step(0,calm);
 assert.equal(d.step(1200,{...calm,occupied:true}),null);
 assert.equal(d.step(10000,{...calm,pending:true}),null);
 assert.equal(d.step(11000,calm),null);assert.ok(d.step(13000,calm));
 assert.equal(d.step(13001,{...calm,scope:'new'}),null);assert.equal(d.snapshot().reserved,null);
});
test('recent actual events cannot immediately repeat; window events obey room and light',()=>{
 const d=createEntertainmentDirector(opts);d.step(0,calm);
 const first=d.step(1000,calm);d.note(first.id,1000);
 const next=d.step(3000,calm);assert.equal(next.id,'coffee');
 d.note(next.id,3000);const third=d.step(5000,calm);assert.equal(third.channel,'window');assert.ok(['balloon','birds'].includes(third.id));
 const night={...calm,scope:'night',room:'observatory',night:1,daylight:0,weather:'clear'};
 const other=createEntertainmentDirector({...opts,random:()=>.999});
 other.step(0,night);assert.equal(other.step(1000,night).kind,'satellite');
 const day={...night,night:0,daylight:1};
 other.interrupt();other.step(200000,day);assert.notEqual(other.step(201000,day)?.kind,'meteor');
});
test('legacy renderer auto paths can be disabled and requested previews are marked',()=>{
 const l=createLifePolicy(),state={...calm,character:'pixel',automatic:false,admit:true,pressure:0,fresh:true};
 assert.equal(l.step(90000,state).background,null);
 l.request('coffee','director-1');assert.equal(l.step(90001,{...state,admit:false}).background,null);
 const started=l.step(90002,state).background;assert.equal(started.kind,'coffee');assert.equal(started.preview,false);
 assert.equal(l.step(90003,{...state,busy:true}).background,null);
 l.request('hat','manual',{preview:true});assert.equal(l.step(90004,state).foreground.preview,true);
 const a=createAtmosphereDirector({random:()=>0});let f=a.step({room:'bright',eventEligible:true,dt:60000,automatic:false});assert.equal(f.event,null);
 a.setPreview({time:'day',weather:'clear'});a.requestEvent('balloon',{preview:false});f=a.step({room:'bright',eventEligible:true,dt:16,automatic:false});
 assert.equal(f.event.id,'balloon');assert.equal(f.event.preview,false);
 a.cancelEvent();a.requestEvent('birds');f=a.step({room:'bright',eventEligible:true,dt:16,automatic:false});assert.equal(f.event.preview,true);
});
test('journal counts distinct rendered occurrences only, survives reload, rejects bad data',()=>{
 const data=new Map();let writes=0,time=123;
 const storage={getItem:k=>data.get(k),setItem(k,v){writes++;data.set(k,v);}};
 const j=createDiscoveryJournal({storage,clock:()=>time});
 assert.equal(j.snapshot().total,DISCOVERIES.length);
 const row={id:'coffee',occurrence:'a',progress:.8};
 for(const b of [{preview:true},{visible:false},{progress:.1},{id:'fake'}])assert.equal(j.observe({...row,...b}),false);
 assert.equal(j.observe(row),true);assert.equal(j.observe(row),false);assert.equal(writes,1);time++;
 assert.equal(j.observe({...row,occurrence:'b'}),true);assert.equal(writes,2);
 assert.equal(createDiscoveryJournal({storage}).snapshot().entries.coffee.count,2);
 assert.deepEqual(decodeDiscovery('{"version":1,"entries":{"coffee":{"count":-1,"first":0,"last":0},"unknown":{"count":1,"first":0,"last":0}}}'),{});
 assert.equal(DISCOVERIES.length,36);assert.equal(new Set(DISCOVERIES.map(x=>x.id)).size,DISCOVERIES.length);
 assert.ok(data.get(DISCOVERY_KEY).length<24000);
});
test('desk moments require explicit desk eligibility and share one interruptible reservation',()=>{
 const desk={...calm,windowAllowed:false,deskEligible:true};
 const moments=[['desk-top',.66,'top'],['desk-keepsake',.83,'keepsake'],['wrist-check',.96,null]];
 for(const [id,draw,prop] of moments){
  const director=createEntertainmentDirector({...opts,random:()=>draw});
  director.step(0,desk);
  const picked=director.step(1000,desk);
  assert.deepEqual(picked,{id,kind:id,channel:'desk',occurrence:'director-1'});
  const entry=DISCOVERIES.find(e=>e.id===id);
  assert.equal(entry.prop,prop);
  assert.equal(entry.stage,'foreground');
  assert.ok(entry.cooldownMs>=150000);
  assert.equal(director.step(1001,{...desk,deskEligible:false}),null);
  assert.equal(director.snapshot().reserved,null);
  assert.equal(director.step(1250,desk),null);
  assert.equal(director.step(1500,desk),null);
  const ordinary=createEntertainmentDirector({...opts,random:()=>draw});
  ordinary.step(0,calm);
  assert.notEqual(ordinary.step(1000,calm)?.channel,'desk');
 }
});

test('v1 journal keeps earlier entries and adds each visible natural desk moment once',()=>{
 const data=new Map([[DISCOVERY_KEY,JSON.stringify({version:1,entries:{coffee:{count:7,first:2,last:13}}})]]);
 const storage={getItem:key=>data.get(key),setItem:(key,value)=>data.set(key,value)};
 const j=createDiscoveryJournal({storage,clock:()=>19});
 let visible=true;
 const tracker=createEncounterTracker({director:{note(){}},journal:j,isVisible:()=>visible});
 for(const kind of ['desk-top','desk-keepsake','wrist-check']){
  const frame={id:'natural-'+kind,progress:.75};
  tracker.sample('desk',kind,{...frame,id:'manual-'+kind,preview:true},1000);
  tracker.sample('desk',kind,{...frame,progress:.1},1300);
  visible=false;tracker.sample('desk',kind,frame,1600);
  assert.equal(j.snapshot().entries[kind],undefined);
  visible=true;tracker.sample('desk',kind,frame,1900);
  tracker.sample('desk',kind,frame,2200);
 }
 const saved=createDiscoveryJournal({storage}).snapshot().entries;
 assert.deepEqual(saved.coffee,{count:7,first:2,last:13});
 for(const id of ['desk-top','desk-keepsake','wrist-check'])assert.deepEqual(saved[id],{count:1,first:19,last:19});
});

test('denied storage degrades to session only; encounter tracker excludes previews and offscreen frames',()=>{
 const notes=[];let visible=false;
 const journal=createDiscoveryJournal({storage:{getItem(){throw Error('denied')},setItem(){throw Error('denied')}},clock:()=>1});
 const tracker=createEncounterTracker({director:{note:(id,t)=>notes.push([id,t])},journal,isVisible:()=>visible});
 tracker.sample('office','coffee',{id:'a',progress:.3},0);
 tracker.sample('office','coffee',{id:'a',progress:.7},250);
 assert.equal(journal.snapshot().discovered,0);visible=true;
 tracker.sample('office','coffee',{id:'a',progress:.7},500);
 tracker.sample('office','coffee',{id:'a',progress:.9},750);
 tracker.sample('window','balloon',{id:'balloon',serial:1,preview:true,progress:.9},1000);
 assert.equal(journal.snapshot().entries.coffee.count,1);assert.equal(journal.snapshot().discovered,1);
 assert.equal(journal.snapshot().persistent,false);assert.equal(notes.length,2);
});

test('comedy shares the existing reservation and requires affirmative work-safe eligibility',()=>{
 const context={...calm,windowAllowed:false,deskEligible:true,peripheralEligible:true,comedyEligible:true};
 const director=createEntertainmentDirector({...opts,random:()=>.999,rareAfter:0});
 director.step(0,context);
 const selected=director.step(1000,context);
 assert.ok(DISCOVERIES.find(item=>item.id===selected.id)?.story,'chosen comedy has a rendered-payoff gate');
 assert.equal(selected.channel,'office');
 assert.equal(director.step(1001,{...context,busy:true}),null);
 assert.equal(director.snapshot().reserved,null);
 const blocked=createEntertainmentDirector({...opts,random:()=>.999,rareAfter:0});
 blocked.step(0,{...context,comedyEligible:false});
 const ordinary=blocked.step(1000,{...context,comedyEligible:false});
 assert.ok(ordinary&&!DISCOVERIES.find(e=>e.id===ordinary.id).story);
});

test('story recurrence advances only after a visible natural rendered payoff and survives reload',()=>{
 const data=new Map(),storage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)};
 const journal=createDiscoveryJournal({storage,clock:()=>123});
 const tracker=createEncounterTracker({director:{note(){}},journal});
 for(const id of ['duck-squeak','cart-double-take','smoke-break']){
  const task={id:'natural-'+id,progress:.8,visible:true,payoff:false};
  tracker.sample('comedy',id,task,0);
  assert.equal(journal.snapshot().entries[id],undefined,'elapsed time alone is not a rendered payoff');
  tracker.sample('comedy',id,{...task,payoff:true,visible:false},250);
  tracker.sample('comedy',id,{...task,id:'preview-'+id,payoff:true,preview:true},500);
  assert.equal(journal.snapshot().entries[id],undefined);
  tracker.sample('comedy',id,{...task,payoff:true},750);
  tracker.sample('comedy',id,{...task,payoff:true},1000);
  assert.equal(journal.snapshot().entries[id].count,1);
  assert.equal(createDiscoveryJournal({storage}).snapshot().entries[id].count,1);
 }
});

test('sky traffic stays in daylight bright studio and airplane uses rare policy',()=>{
 const plane=DISCOVERIES.find(e=>e.id==='airplane'),solo=DISCOVERIES.find(e=>e.id==='solo-bird');
 assert.equal(plane.rare,true);assert.ok(plane.weight<solo.weight);
 for(const id of ['solo-bird','airplane']){
  const e=DISCOVERIES.find(e=>e.id===id);assert.equal(e.group,'Bright studio');
 }
 const a=createAtmosphereDirector({random:()=>.8});a.step({room:'observatory',eventEligible:true});
 assert.equal(a.requestEvent('airplane'),false);assert.equal(a.requestEvent('solo-bird'),false);
});
