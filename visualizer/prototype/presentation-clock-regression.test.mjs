import test from 'node:test';
import assert from 'node:assert/strict';
import {setImmediate as settle} from 'node:timers/promises';
import {createEntertainmentDirector,createEncounterTracker,createDiscoveryJournal} from './entertainment-director.mjs';
import {createLifePolicy} from './living-workshop.mjs';
import {createObservationFeed} from './observation-feed.mjs';
import {applyHardAmbientBoundary} from './c18-idle.mjs';
import {demoTweenFrameDelta} from './animation-timeline.mjs';

const calm={enabled:true,idle:true,handsFree:true,scope:'desk/epoch',room:'bright',
  windowAllowed:false,keepAmbientDue:true,peripheralEligible:true,deskEligible:true,
  comedyEligible:true};

test('first demo RAF after suspension keeps the active tween at its last visible pose',()=>{
 const printMs=1100;
 let previous=1980, traveled=440;
 const frame=time=>{
  traveled+=demoTweenFrameDelta(time,previous);
  previous=time;
  return Math.min(1,traveled/printMs);
 };
 assert.equal(frame(2000),460/printMs);
 assert.equal(frame(302000),460/printMs,'the hidden gap is not printer progress');
 assert.equal(frame(302016),476/printMs,'the next ordinary frame continues in place');
 assert.equal(demoTweenFrameDelta(5000,undefined),0);
 assert.equal(demoTweenFrameDelta(999,1000),0);
});

test('repeated receipt/work interruptions keep a due cameo without admitting it during foreground work',()=>{
 const firstGap=[18000,18000],gap=[35000,35000],events=[];
 const d=createEntertainmentDirector({random:()=>.99,firstGap,gap});
 for(let t=0;t<=180000;t+=250){
  const cycle=t%15000; // 4/min, with quick transitions after arrivals
  if(cycle===0||cycle===2750)d.interrupt(true);
  const occupied=cycle<1000,busy=cycle>=2750&&cycle<6000;
  const p=d.step(t,{...calm,busy,idle:!busy,occupied});
  if(!p)continue;
  assert.equal(occupied||busy,false);
  d.note(p.id,t);
  events.push({id:p.id,t});
 }
 assert.equal(events[0]?.t,18000+3000); // first eligible frame after the 18 s deadline
 assert.ok(events.length>=4,'new arrivals do not postpone every quiet opportunity');
 assert.ok(new Set(events.map(x=>x.id)).size>=3,'persistent busy cycles still rotate');
});

test('hard hidden, paused, stale and owner-held boundaries rewarm rather than burst',()=>{
 for(const blocked of [{hidden:true},{paused:true},{stopped:true},{stale:true}]){
  const d=createEntertainmentDirector({random:()=>0,firstGap:[1500,1500],gap:[2500,2500]});
  assert.equal(d.step(0,calm),null);
  d.interrupt(true);
  assert.equal(d.step(500,{...calm,busy:true}),null);
  assert.equal(d.step(2000,{...calm,...blocked}),null);
  assert.equal(d.step(9000,{...calm,...blocked}),null);
  assert.equal(d.step(10000,calm),null);
  assert.equal(d.step(11250,calm),null);
  assert.ok(d.step(11500,calm));
 }
});

test('coalesced signed STOP and Start cancel the active scene even when the last state is quiet',()=>{
 const director=createEntertainmentDirector({random:()=>0,firstGap:[1000,1000]});
 const life=createLifePolicy(),lifeContext={...calm,automatic:false,fresh:true};
 director.step(0,calm);life.step(0,lifeContext);
 life.request('birthday','old-run-cameo');
 assert.equal(life.step(50,lifeContext).background.kind,'birthday');
 const idle={phase:'idle',quality:{activity:'current'}};
 const stop={phase:'stopped.owner',quality:{activity:'current'}};
 const cancel=()=>{director.interrupt();life.cancel();};
 assert.equal(applyHardAmbientBoundary({status:'current',observation:idle,paperCuts:[stop,idle]},cancel),true);
 assert.equal(life.step(100,lifeContext).background,null);
 assert.equal(director.step(250,calm),null);
 assert.equal(director.step(1000,calm),null);
 assert.ok(director.step(1250,calm));
 assert.equal(applyHardAmbientBoundary({status:'current',observation:{...stop,phase:'stopped'}},cancel),false);
 assert.equal(applyHardAmbientBoundary({status:'stale',observation:idle},cancel),true);
});

test('an interrupted or hidden birthday does not spend the one natural birthday payoff',()=>{
 const life=createLifePolicy(),director=createEntertainmentDirector();
 const journal=createDiscoveryJournal({storage:null,clock:()=>123});
 let visible=true;
 const tracker=createEncounterTracker({director,journal,isVisible:()=>visible});
 const context={automatic:false,enabled:true,fresh:true,handsFree:true};
 function frame(time,change){
  const task=life.step(time,{...context,...change}).background;
  if(tracker.sample('office',task?.kind,task,time)&&task.kind==='birthday')life.recordBirthday(task.id);
 }
 life.request('birthday','first');
 frame(0);frame(1400);frame(1500,{busy:true});
 assert.equal(life.snapshot().birthdayUsed,false);
 assert.equal(life.recordBirthday('first'),false);
 life.request('birthday','second');
 frame(2000);
 visible=false;frame(27200);
 assert.equal(life.snapshot().birthdayUsed,false);
 visible=true;frame(27500);
 assert.equal(life.snapshot().birthdayUsed,true);
 assert.equal(journal.snapshot().entries.birthday.count,1);
});

const scope={source:'test-desk',run:'test-run',worker:'worker',queue:'queue'};
const source={enabled:true,endpoint:'/observations.json',provenance:'producer',
  producer:'hermes-desk-view',version:2,scope};
const start=Date.parse('2026-11-30T06:00:00Z');
const snap=(seq,received)=>({kind:'snapshot',seq,facts:{received,activity:{phase:'idle',item:null}}});
const receipt=(seq,item)=>({kind:'event',seq,type:'received',item});
function publication(offset,packets){
 const doc={profile:'agent-visualizer.observation-publication.v1',provenance:source.provenance,
  producer:source.producer,version:2,scope,packets,recheckpoint:true,
  generatedAt:new Date(start+offset).toISOString(),expiresAt:new Date(start+offset+1000).toISOString()};
 return new Response(JSON.stringify(doc),{headers:{'content-type':'application/json'}});
}

for(const resumeAt of [500,2500]){
 test('resume settles exactly one publication without replaying receipt or paper cuts ('+resumeAt+' ms)',async()=>{
  let time=start,requests=0,id=0;
  const timers=new Map(),updates=[];
  const feed=createObservationFeed(source,{origin:'http://127.0.0.1:8800',
    now:()=>time,intervalMs:100,timeoutMs:200,setTimer(callback,delay){timers.set(++id,{callback,delay});return id;},
    clearTimer(i){timers.delete(i);},onUpdate:update=>updates.push(update),
    fetchImpl(){
     requests++;
     return requests===1?publication(0,[snap(1,[])]):
       requests===2?publication(resumeAt,[snap(1,[]),receipt(2,'during'),snap(3,['during'])]):
       publication(resumeAt+100,[snap(3,['during']),receipt(4,'after'),snap(5,['during','after'])]);
    }});
  try{
   feed.start();await settle();
   assert.equal(updates.at(-1).status,'current');
   time=start+resumeAt; // background timers did not run
   feed.resumePresentation();
   if(resumeAt>1000)assert.equal(updates.at(-1).status,'stale');
   await settle();
   assert.equal(updates.at(-1).view.received,1);
   assert.deepEqual(updates.at(-1).cues,[]);
   assert.deepEqual(updates.at(-1).paperCuts,[]);
   assert.equal(updates.at(-1).continuedFrom,null);
   time+=100;
   const [pollId,poll]=[...timers].find(([,v])=>v.delay===100);
   timers.delete(pollId);poll.callback();
   await settle();
   assert.equal(updates.at(-1).view.received,2);
   assert.deepEqual(updates.at(-1).cues.map(cue=>cue.item),['after']);
   assert.equal(requests,3);
  }finally{feed.stop();}
 });
}
