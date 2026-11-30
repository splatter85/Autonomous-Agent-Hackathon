import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import {applyObservation, applyObservationBatch, createObservationState, importObservations,
  observationView, recheckpointObservation} from './observations.js';
import {COURIER_VARIANTS, chooseCourier} from './receiving-couriers.mjs';

const scope={source:'authored-receiving-desk',run:'qualify-E',worker:'worker',queue:'receiving'};
const initial=(facts={},seq=0)=>applyObservation(createObservationState(scope,2),{kind:'snapshot',seq,facts});
const at=(seq,item,details={})=>({kind:'event',seq,type:'received',item,...details});
const snap=(seq,facts)=>({kind:'snapshot',seq,facts});
const pristine={received:[],completed:[],reviews:[],dispatched:[],delivered:[],
  director:false,continuity:false,workerQueue:{queueId:'receiving',pending:[]}};
const historical=JSON.parse(await readFile(new URL('./evidence/c21/ethos/stage4-readback.json',import.meta.url),'utf8'));

test('named, total-only, absent and disconnected receiving coverage stay distinct',()=>{
  const blank=initial();
  const known=initial({received:[]});
  const count=initial({received:{total:29}});
  assert.deepEqual([blank,known,count].map(s=>[observationView(s).received,observationView(s).receivedItems]),
    [[null,null],[0,[]],[29,null]]);
  const stale=applyObservation(known,{kind:'disconnect'});
  assert.equal(observationView(stale).quality.received,'stale');
  assert.equal(observationView(blank).quality.received,'unavailable');
  for(const state of [blank,known,count,stale])assert.equal(state.cue,null);
});

test('assignment-email metadata, review slips, queue and transfer IDs cannot establish an incoming capture',()=>{
  const item='same-token';
  const state=initial({reviews:[item],delivered:[item],dispatched:[],
    assignmentOrigins:[{item,source:'desk-drop',email:'mail@example.invalid'}],
    workerQueue:{queueId:'receiving',pending:[{submission:item,item:'different-item',revision:1}]}});
  const view=observationView(state);
  assert.equal(view.received,null);
  assert.equal(view.activity,null);
  assert.equal(view.director,null);
  assert.equal(view.workload.pending,1);
  assert.equal(state.cue,null);
});

test('courier selection is reproducible, internally weighted and suppresses comedy when requested',()=>{
  const counts={normal:0,'funny-a':0,'funny-b':0};
  const casts=new Set();
  let previous;
  for(let seed=0;seed<4000;seed++){
    const args={seed,previous}, first=chooseCourier(args);
    assert.deepEqual(chooseCourier(args),first);
    assert.notEqual(first.courier,previous?.courier);
    assert.ok(Object.hasOwn(COURIER_VARIANTS[first.courier],first.variant));
    assert.equal(chooseCourier({...args,allowComedy:false}).variant,'normal');
    assert.equal(chooseCourier({...args,weights:[0,1,0]}).variant,'funny-a');
    assert.equal(chooseCourier({...args,weights:[0,0,1]}).variant,'funny-b');
    counts[first.variant]++;casts.add(first.courier);previous=first;
  }
  assert.equal(casts.size,4);
  assert.ok(counts.normal>3000&&counts.normal<3400,JSON.stringify(counts));
  for(const variant of ['funny-a','funny-b'])assert.ok(counts[variant]>290&&counts[variant]<510,JSON.stringify(counts));
});

import {arrivalFromObservation, createArrivalQueue, parseCapture} from './receiving-arrivals.mjs';
import {courierFrame} from './receiving-couriers.mjs';
const stamp='2026-11-29T11:11:17.748347+00:00';
const capture=(source='mailpit',receivedAt=stamp)=>({source,receivedAt});
const occurrence=(state,provenance='fixture',status='current')=>
  arrivalFromObservation(observationView(state),{status,provenance,cue:state.cue});

test('an explicit original receipt preserves its exact source clock and never substitutes the ledger route',()=>{
  const badLedger=historical.orders.find(order=>order.order==='000029');
  assert.deepEqual([badLedger.captured_route,badLedger.ledger_route,badLedger.disposition,badLedger.work_required],
    ['mailpit','desk-drop','duplicate',false]);
  const source=capture(badLedger.captured_route,badLedger.capture_time);
  const state=applyObservation(initial(pristine),at(1,badLedger.order,{capture:source}));
  const receipt=occurrence(state);
  assert.deepEqual([receipt.item,receipt.route,receipt.receivedAt,receipt.mode],
    [badLedger.order,'email',badLedger.capture_time,'fixture']);
  const view=observationView(state);
  assert.deepEqual([view.received,view.completed,view.dispatched,view.delivered,view.reviews,
    view.workload.pending,view.activity,view.director,view.continuity],[1,0,[],[],[],0,null,false,false]);
  assert.equal(occurrence(state,'producer').mode,'source');
  assert.equal(occurrence(state,'producer','stale'),null);
});

test('capture is immutable at its source cut and rejects unbound or malformed fields atomically',()=>{
  const base=initial(pristine), packet=at(1,'job',{capture:capture('desk-drop')});
  const accepted=applyObservation(base,packet);
  assert.equal(occurrence(accepted).route,'desk-drop');
  assert.equal(occurrence(applyObservation(accepted,packet)),null);
  assert.throws(()=>applyObservation(accepted,at(1,'job',{capture:capture('mailpit')})));
  assert.throws(()=>applyObservation(accepted,at(1,'job',{capture:capture('desk-drop','2026-11-29T11:11:18Z')})));
  for(const invalid of [
    {source:'email',receivedAt:stamp},{source:'desk-drop',ledger:true,receivedAt:stamp},
    {source:'mailpit'},{source:'mailpit',receivedAt:'2026-02-30T00:00:00Z'},
    {source:'mailpit',receivedAt:'11:11 pm'},{source:'mailpit',receivedAt:'2026-11-29T11:11:17'},
    {source:'mailpit',receivedAt:'2026-11-29T11:11:17+08:00'}
  ]){
    assert.throws(()=>parseCapture(invalid));
    assert.throws(()=>applyObservation(base,at(1,'bad',{capture:invalid})));
  }
  assert.throws(()=>applyObservation(applyObservation(createObservationState(scope,1),snap(0,{})),packet));
  assert.deepEqual(observationView(base).receivedItems,[]);
  assert.equal(parseCapture(capture()).receivedAt,stamp);
});

test('unrouted fresh legacy receipt stays neutral even alongside plausible sender and assignment labels',()=>{
  const base=initial({...pristine,assignmentOrigins:[{item:'new',email:'mail@example.invalid',source:'desk-drop'}]});
  const state=applyObservation(base,at(1,'new'));
  const receipt=occurrence(state);
  assert.equal(receipt.route,'unknown');assert.equal(receipt.item,'new');assert.equal(receipt.receivedAt,null);
  assert.equal(occurrence(applyObservation(state,at(2,'new',{capture:capture()}))),null);
  assert.equal(observationView(state).workload.pending,0);
});

test('historical, disconnected, partial, total-only and catch-up input never replays an arrival',()=>{
  const packet=at(1,'job',{capture:capture()});
  let fresh=initial(pristine), prior=initial({...pristine,received:['job']});
  assert.equal(occurrence(applyObservation(prior,packet)),null);
  for(const base of [initial({}),initial({received:{total:9}}),applyObservation(fresh,{kind:'disconnect'})]){
    assert.equal(occurrence(applyObservation(base,packet)),null);
  }
  const missed=applyObservation(fresh,at(4,'job',{capture:capture()}));
  assert.equal(occurrence(missed),null);
  const recovered=applyObservation(missed,snap(4,{...pristine,received:['job']}));
  assert.equal(occurrence(recovered),null);
  assert.equal(occurrence(applyObservation(recovered,at(5,'job',{capture:capture()}))),null);
  const batch=applyObservationBatch(fresh,[packet,at(2,'second',{capture:capture('desk-drop')})]);
  assert.equal(occurrence(batch),null);
  assert.equal(observationView(batch).received,2);
  const compacted=recheckpointObservation(batch,snap(3,{...pristine,received:['job','second']}));
  assert.equal(occurrence(compacted),null);
  const imported=importObservations({version:2,scope,packets:[snap(0,pristine),packet]});
  assert.equal(arrivalFromObservation(imported,{status:'current',provenance:'fixture'}),null);
});

test('presentation admission keeps FIFO, retains skipped IDs and releases all copies on cancellation',()=>{
  const queue=createArrivalQueue({limit:2,maxSeen:15});
  let state=initial(pristine);
  const values=['one','two','three','four','five','six'].map((item,i)=>{
    state=applyObservation(state,at(i+1,item,{capture:capture(i%2?'desk-drop':'mailpit')}));
    return occurrence(state);
  });
  assert.ok(queue.offer(values[0]).accepted);
  assert.ok(queue.offer(values[1]).accepted);
  assert.equal(queue.offer(values[2]).accepted,false);
  assert.equal(queue.next().id,values[0].id);
  queue.finish();
  assert.equal(queue.next().id,values[1].id);
  queue.finish();
  assert.equal(queue.next(),null);
  assert.equal(queue.offer(values[0]).accepted,false);
  assert.equal(queue.offer(values[2]).accepted,false);
  assert.ok(queue.offer(values[3]).accepted);
  assert.equal(queue.next().id,values[3].id);
  assert.ok(queue.offer(values[4]).accepted);
  queue.clear();
  assert.equal(queue.next(),null);
  assert.equal(queue.offer(values[3]).accepted,false);
  assert.equal(queue.offer(values[4]).accepted,false);
  assert.ok(queue.offer(values[5]).accepted);
});

function near(a,b,tolerance=1e-6){return Math.hypot(a.x-b.x,a.y-b.y)<=tolerance;}

for(const [courier,variants] of Object.entries(COURIER_VARIANTS)){
  for(const variant of Object.keys(variants)){
    test(courier+' / '+variant+' plants each foot, keeps a physical grip, and releases once at the shared feeder',()=>{
      const frames=Array.from({length:1001},(_,i)=>courierFrame({courier,variant,progress:i/1000}));
      assert.ok(frames[0].body.hip.x<0&&frames.at(-1).body.hip.x<0);
      assert.equal(frames.at(-1).visible,false);
      const owners=[], phases=new Set(), beats=new Set();
      let staticFootIntervals=0, movingIntervals=0;
      for(const [i,f] of frames.entries()){
        const prior=frames[i-1];
        phases.add(f.phase);beats.add(f.beat);
        if(owners.at(-1)!==f.paper.owner)owners.push(f.paper.owner);
        if(f.paper.owner==='courier'){
          assert.ok(f.paper.visible);
          assert.ok(f.hands.some(hand=>hand.pinch&&(
            near(hand,f.paper.nearGrip)||near(hand,f.paper.farGrip))),'one physical pinch at all times');
        }else assert.ok(f.hands.every(hand=>!hand.pinch),'hands released when rollers take ownership');
        if(f.phase==='contact')assert.ok(near(f.paper.tip,{x:167,y:495}),'shared leading-edge contact');
        if(prior?.paper.owner==='rollers'&&f.paper.owner==='rollers'){
          assert.ok(f.paper.tip.x>=prior.paper.tip.x&&f.paper.tip.y===495);
        }
        if(f.paper.owner==='intake')assert.equal(f.paper.visible,false);
        assert.ok(f.feet.some(foot=>foot.planted),'body always has ground support');
        assert.ok(f.feet.every(foot=>foot.y<=541+1e-9),'foot below the ground rail');
        if(!prior||Math.abs(f.body.hip.x-prior.body.hip.x)<.001)continue;
        movingIntervals++;
        for(let leg=0;leg<f.feet.length;leg++){
          if(f.feet[leg].planted&&prior.feet[leg].planted){
            assert.ok(near(f.feet[leg],prior.feet[leg]),'planted foot drift');
            staticFootIntervals++;
          }
        }
      }
      assert.deepEqual(owners,['courier','rollers','intake']);
      assert.deepEqual([...phases],['entry','carry','insert','contact','release','turn','exit']);
      assert.ok(movingIntervals>250&&staticFootIntervals>250);
      if(variant!=='normal')assert.ok(beats.size>1);
      const reduced=courierFrame({courier,variant,progress:.36,reducedMotion:true});
      assert.equal(reduced.variant,'normal');
      assert.ok(reduced.feet.every(foot=>foot.planted));
    });
  }
}

test('queue saturation cannot evict a recent identity or mutate signed-off source facts',()=>{
  const first={id:'a',item:'x',route:'desk-drop',mode:'fixture'};
  const q=createArrivalQueue({limit:1,maxSeen:2});
  assert.equal(q.offer(first).accepted,true);
  first.item='changed-after-offer';
  assert.equal(q.next().item,'x');
  q.next().item='mutated-copy';
  assert.equal(q.snapshot().active.item,'x');
  assert.equal(q.offer({...first,id:'b'}).reason,'coalesced');
  q.clear();
  assert.equal(q.offer({...first,id:'c'}).reason,'capacity');
  assert.equal(q.offer({...first,id:'a'}).reason,'duplicate');
  assert.equal(q.snapshot().seen,2);
  q.clear({forget:true});
  assert.equal(q.offer({...first,id:'c'}).accepted,true);
});

test('scope, producer category and receipt identity bind presentation separately from the settled source view',()=>{
  const source=applyObservation(initial(pristine),at(1,'paper',{capture:capture()}));
  const view=observationView(source);
  assert.equal(Object.hasOwn(view,'cue'),false);
  assert.equal(arrivalFromObservation(view,{status:'current',provenance:'fixture'}),null);
  for(const provenance of ['saved','ledger','mailto',''])assert.equal(occurrence(source,provenance),null);
  assert.equal(arrivalFromObservation(view,{status:'current',provenance:'fixture',cue:{...source.cue,item:'different'}}),null);
  const newScope=applyObservation(applyObservation(createObservationState({...scope,run:'different'},2),
    snap(0,pristine)),at(1,'paper',{capture:capture()}));
  assert.notEqual(occurrence(source).id,occurrence(newScope).id);
});

test('maintained feed exposes a receipt only during its accepted poll callback',async()=>{
  const {createObservationFeed}=await import('./observation-feed.mjs');
  const {setImmediate:settle}=await import('node:timers/promises');
  const source={enabled:true,endpoint:'/isolated.json',provenance:'fixture',producer:'isolated-publisher',version:2,scope};
  const one=at(1,'one',{capture:capture('desk-drop')});
  const publications=[[snap(0,pristine)],[one],[one],[at(2,'ghost',{capture:capture()}),at(1,'one',{capture:capture()})],
    [snap(2,{...pristine,received:['one']})]];
  const updates=[],scheduled=new Map();
  let next=0, timerId=0,time=Date.UTC(2026,10,29,12);
  const feed=createObservationFeed(source,{origin:'http://127.0.0.1:8000',intervalMs:100,timeoutMs:30,
    now:()=>time,onUpdate:u=>updates.push(u),setTimer:(f,delay)=>{scheduled.set(++timerId,{f,delay});return timerId;},
    clearTimer:id=>scheduled.delete(id),fetchImpl:async()=>new Response(JSON.stringify({
      profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',producer:source.producer,
      generatedAt:new Date(time).toISOString(),expiresAt:new Date(time+30000).toISOString(),
      version:2,scope,recheckpoint:false,packets:publications[next++]
    }),{headers:{'content-type':'application/json'}})});
  try{
    feed.start();await settle();
    for(let i=1;i<publications.length;i++){
      const poll=[...scheduled].find(([,job])=>job.delay===100);
      assert.ok(poll);scheduled.delete(poll[0]);time+=100;poll[1].f();await settle();
      assert.equal(Object.hasOwn(feed.getState(),'cue'),false);
      assert.equal(Object.hasOwn(feed.getState().view,'cue'),false);
    }
    const emitted=updates.map(u=>arrivalFromObservation(u.view,u)).filter(Boolean);
    assert.deepEqual(emitted.map(e=>[e.route,e.item]),[['desk-drop','one']]);
    assert.ok(updates.some(u=>u.status==='stale'));
    assert.deepEqual(feed.getState().view.receivedItems,['one']);
  }finally{feed.stop();}
});

test('the email carrier, hatch, gripper and rollers consume one paper on the equipment registration',async()=>{
  const {emailFrame}=await import('./receiving-delivery.mjs');
  const owners=[],phases=[];
  let priorTip;
  for(let i=0;i<=2000;i++){
    const f=emailFrame(i/2000);
    if(owners.at(-1)!==f.paper.owner)owners.push(f.paper.owner);
    if(phases.at(-1)!==f.phase)phases.push(f.phase);
    if(f.phase==='tube')assert.equal(f.paper.visible,false);
    if(f.phase==='contact'){
      assert.ok(near(f.paper.tip,{x:167,y:495}));
      assert.ok(near(f.grip,{x:167-44+.65*4.5,y:495+.65*11.5}));
    }
    if(f.phase==='release'){
      assert.ok(f.paper.tip.x+1e-10>=priorTip.x);
      assert.equal(f.paper.tip.y,495);
    }
    if(f.phase==='scan')assert.equal(f.paper.visible,false);
    if(priorTip&&f.paper.visible)assert.ok(Math.hypot(f.paper.tip.x-priorTip.x,f.paper.tip.y-priorTip.y)<2);
    priorTip=f.paper.tip;
  }
  assert.deepEqual(owners,['hatch','gripper','rollers','intake']);
  assert.deepEqual(phases,['tube','hatch','transfer','contact','release','scan','finished']);
});

test('rapid unknown-route observations stay neutral and settle all waiters on disconnect',async()=>{
  const {createReceivingDelivery}=await import('./receiving-delivery.mjs');
  const sounds=[], travel=[],activity=[];
  const host=createReceivingDelivery({scene:{},equipment:{setActivity:v=>activity.push(v),reset:()=>{}},
    onCue:(...cue)=>sounds.push(cue),onTravel:p=>travel.push(p)});
  const offer=i=>host.offer({id:'source-'+i,item:'item-'+i,route:'unknown',mode:'fixture'});
  const receipts=Array.from({length:9},(_,i)=>offer(i));
  assert.deepEqual(receipts.map(r=>r.reason),['queued','queued','queued','queued','queued','queued','coalesced','coalesced','coalesced']);
  assert.equal(host.step(1).visible,false);
  assert.equal(host.snapshot().active.item,'item-0');
  assert.equal(host.snapshot().active.frame.paper.visible,false);
  host.step(800);assert.deepEqual(await receipts[0].done,{completed:true,reason:'completed'});
  host.step(816);assert.equal(host.snapshot().active.item,'item-1');
  host.step(848,{enabled:false});
  const terminal=await Promise.all(receipts.map(r=>r.done));
  assert.ok(terminal.slice(1,6).every(r=>!r.completed&&r.reason==='source-unavailable'));
  assert.ok(terminal.slice(6).every(r=>!r.completed&&r.reason==='coalesced'));
  assert.equal(offer(0).reason,'duplicate');assert.equal(host.snapshot().active,null);
  assert.equal(host.snapshot().queue.pending.length,0);
  assert.equal(sounds.length,0);assert.ok(travel.every(p=>p===1));
  assert.ok(activity.every(f=>!f.approach&&!f.feed&&!f.scan&&!f.hatch));
  host.dispose();assert.equal(offer(12).reason,'disposed');
});

test('reduced email motion presents a stationary feeder with no traveling capsule or gripper sweep',async()=>{
  const {emailFrame}=await import('./receiving-delivery.mjs');
  for(let i=0;i<=100;i++){
    const f=emailFrame(i/100,{reduced:true});
    assert.equal(f.routeProgress,1);
    assert.equal(f.gripperVisible,false);
    assert.ok(near(f.grip,{x:188,y:468}));
    assert.equal(f.approach,0);
    assert.equal(f.hatch,0);
    assert.equal(f.paper.tip.y,495);
    if(i<=55)assert.equal(f.paper.tip.x,167);
    else assert.ok(f.paper.tip.x>=167&&f.paper.tip.x<=231);
  }
});
