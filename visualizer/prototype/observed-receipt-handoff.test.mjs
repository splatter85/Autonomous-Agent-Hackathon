import test from 'node:test';
import assert from 'node:assert/strict';
import {arrivalFromObservation,createReceiptPresentation} from './receiving-arrivals.mjs';
import {courierFrame,COURIER_DURATION_MS} from './receiving-couriers.mjs';
import {emailFrame,EMAIL_TRANSIT_MS} from './receiving-delivery.mjs';
import {createObservedPaper} from './observed-paper.mjs';
import {SCENE_ANCHORS} from './scene.js';

const scope={source:'test',run:'one',worker:'worker',queue:'queue'};
const cut=(cursor,phase,{item=null,queue=[],done=[]}={})=>({cursor,phase,activeItem:item,scope,
 pending:queue.map(item=>({item})),completedItems:done,receivedItems:[...new Set([...queue,...done,...(item?[item]:[])])],
 quality:{activity:'current',workerQueue:'current',completed:'current',received:'current'}});
const observe=(paper,view,options={})=>paper.observe(view,{status:'current',animate:true,time:0,...options});
function receipt(source,item,view= cut(2,'working',{item})){
 return arrivalFromObservation(view,{status:'current',provenance:'producer',
  cue:{type:'receipt',item,capture:{source,receivedAt:'2026-11-30T10:00:00Z'}}});
}
function setup(){
 const paper=createObservedPaper(SCENE_ANCHORS);
 const gate=createReceiptPresentation({onStart:paper.deliveryStarted,onEnd:paper.deliveryEnded});
 observe(paper,cut(1,'idle'));return {paper,gate};
}

test('courier paper feeds fully before the order prints, but the walking exit does not block it',()=>{
 const {paper,gate}=setup(),item='000024',delivery=receipt('desk-drop',item),lease=gate.start(delivery);
 observe(paper,cut(2,'working',{item}));
 const p=.7099;
 assert.equal(gate.step({...courierFrame({courier:'bolt',variant:'normal',progress:p}),id:delivery.id,route:delivery.route}),false);
 assert.equal(gate.pending(item),true);
 assert.equal(paper.sample(COURIER_DURATION_MS*p).stage,'empty');
 const feeder=.71, frame={...courierFrame({courier:'bolt',variant:'normal',progress:feeder}),id:delivery.id,route:delivery.route};
 assert.equal(frame.paper.visible,false);
 assert.equal(gate.step(frame),true);
 const start=COURIER_DURATION_MS*feeder;
 assert.equal(gate.pending(item),false);
 assert.equal(paper.sample(start).stage,'print');
 assert.equal(paper.sample(start+950).stage,'handoff');
 assert.equal(gate.settle(delivery.id,lease,true),false); // exit cannot release it a second time
 assert.equal(paper.sample(start+2751).stage,'writing');
});

test('calendar invite mail uses the same tube-first gate and output still needs a confirmed completed order',()=>{
 const {paper,gate}=setup(),item='000025',delivery=receipt('mailpit',item),lease=gate.start(delivery);
 assert.equal(delivery.route,'email');
 observe(paper,cut(2,'working',{item}));
 const tube={...emailFrame(.999),id:delivery.id,route:delivery.route};
 assert.ok(tube.routeProgress<1);
 assert.equal(gate.step(tube),false);
 assert.equal(paper.sample(EMAIL_TRANSIT_MS-1).stage,'empty');
 assert.ok(gate.settle(delivery.id,lease,true));
 assert.equal(paper.sample(EMAIL_TRANSIT_MS).stage,'print');
 assert.deepEqual(paper.takeFinished(),[]);
 observe(paper,cut(3,'reviewing',{item}),{time:4000});
 assert.equal(paper.sample(4000).stage,'handoff');
 assert.equal(paper.sample(5800).stage,'settled');
 observe(paper,cut(4,'idle'),{time:6000});
 assert.equal(paper.sample(6000).stage,'empty');
 assert.deepEqual(paper.takeFinished(),[]);
});

test('STOP drops queued carrier gates and late completion cannot reopen a reset or a newer receipt',()=>{
 const {paper,gate}=setup(),item='000001',delivery=receipt('mailpit',item),beforeStop=gate.start(delivery);
 observe(paper,cut(2,'working',{item}));
 gate.clear();
 observe(paper,cut(3,'stopped.owner',{done:[item]}),{time:3000});
 assert.equal(gate.settle(delivery.id,beforeStop,true),false);
 assert.equal(paper.sample(30000).stage,'empty');
 assert.deepEqual(paper.takeFinished(),[]);
 const next=gate.start(delivery);
 assert.equal(gate.settle(delivery.id,beforeStop,true),false);
 assert.equal(gate.pending(item),true);
 assert.equal(gate.settle(delivery.id,next,true),true);
 assert.equal(gate.pending(item),false);
});

test('an active review cannot materialize its work-mat sheet ahead of a known carrier',()=>{
 const {paper,gate}=setup(),item='000026',delivery=receipt('mailpit',item),lease=gate.start(delivery);
 observe(paper,cut(2,'reviewing',{item}));
 assert.equal(paper.sample(1900).stage,'empty');
 assert.ok(gate.settle(delivery.id,lease,true));
 assert.equal(paper.sample(2400).stage,'print');
 assert.equal(paper.sample(3350).stage,'handoff');
 assert.equal(paper.sample(5150).stage,'settled');
 assert.equal(paper.sample(30000).pen,undefined);
 assert.deepEqual(paper.takeFinished(),[]);
});

test('an old review cannot keep the work mat after a different item starts',()=>{
 const {paper}=setup(),review='000026',next='000027';
 observe(paper,cut(1,'idle',{queue:[review]}));
 observe(paper,cut(2,'reviewing',{item:review,queue:[review]}));
 assert.equal(paper.sample(2000).stage,'settled');
 observe(paper,cut(3,'working',{item:next,queue:[review]}),{time:2100});
 assert.equal(paper.sample(2100).item,next);
 assert.equal(paper.sample(2101).stage,'writing');
 assert.equal(paper.visiblePendingCount(),1); // the old order still appears as queue evidence
});
