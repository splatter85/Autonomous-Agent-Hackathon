import test from 'node:test';
import assert from 'node:assert/strict';
import {intakeSheetPose,projectIntakePoint,SCENE_ANCHORS} from './scene.js';
import {createObservedPaper} from './observed-paper.mjs';
import {WRITING_PEN_ROTATION} from './motion.js';
import {SONNY_PEN_ROTATION, SONNY_WRITING_DURATION, sonnyWriting} from './mechanical-polish.mjs';

const anchors=SCENE_ANCHORS;
const mat={...anchors.writing,rotation:0};
const cut=(cursor,phase,activeItem,pending,quality={})=>({cursor,phase,activeItem,
 pending:pending.map(item=>({item})),quality:{activity:'current',workerQueue:'current',...quality}});
const accept=(paper,view,options={})=>paper.observe(view,{status:'current',animate:true,time:0,...options});

test('the same item leaves a multi-sheet queue and starts active work once',()=>{
 const paper=createObservedPaper(anchors);
 const pending=cut(4,'idle',null,['000007','000008','000009']);
 const active=cut(5,'working','000008',['000007','000009']);
 const before=structuredClone([pending,active]);
 accept(paper,pending);
 assert.deepEqual(paper.sample(0),{stage:'empty'});
 accept(paper,active);
 const pickup=paper.sample(0),carry=paper.sample(1100);
 assert.equal(pickup.stage,'handoff');
 assert.deepEqual(pickup.paper,intakeSheetPose(anchors.intake,2));
 assert.deepEqual(paper.sample(460).paper,pickup.paper);
 assert.ok(carry.paper.tray>0&&carry.paper.tray<1);
 assert.ok(carry.paper.x>pickup.paper.x&&carry.paper.x<mat.x);
 assert.ok(carry.paper.y<mat.y);
 const writing=paper.sample(2900);
 assert.equal(writing.stage,'writing');
 assert.deepEqual(writing.paper,mat);
 assert.notDeepEqual(paper.sample(3400).pen,writing.pen);
 accept(paper,active,{time:3500});
 accept(paper,cut(6,'working','000008',['000007','000009','000010']),{time:4000});
 assert.equal(paper.sample(4000).stage,'writing');
 assert.notDeepEqual(paper.sample(12000).pen,writing.pen);
 assert.deepEqual([pending,active],before);
});

test('the output sheet feeds and rests on the same tray plane',()=>{
 const atSlot=intakeSheetPose(anchors.intake,0,0);
 const rest=intakeSheetPose(anchors.intake);
 const top=intakeSheetPose(anchors.intake,7);
 assert.equal(rest.tray,1);
 assert.deepEqual(intakeSheetPose(anchors.intake,100),top);
 assert.ok(top.y<rest.y&&rest.y-top.y<9);
 const width=projectIntakePoint({x:100,y:0},1);
 const depth=projectIntakePoint({x:0,y:100},1);
 assert.ok(Math.abs(width.y/width.x+34/157)<1e-9);
 assert.ok(depth.x>0&&depth.y>0);
 assert.ok(Math.abs((rest.y-atSlot.y)/(rest.x-atSlot.x)-depth.y/depth.x)<1e-9);
 assert.deepEqual(projectIntakePoint({x:50,y:-31}),{x:50,y:-31});
});

test('attach, reconnect, and skipped cuts put the sheet straight on the mat and write',()=>{
 const active=cut(40,'working','000008',['000009']);
 const paper=createObservedPaper(anchors);
 accept(paper,active);
 const attached=paper.sample(0);
 assert.equal(attached.stage,'writing');
 assert.deepEqual(attached.paper,mat);
 assert.deepEqual(attached.pen,anchors.restingPen);
 assert.equal(paper.sample(620).pen.rotation,WRITING_PEN_ROTATION);
 assert.notDeepEqual(paper.sample(1400).pen,paper.sample(1800).pen);
 accept(paper,cut(41,'idle',null,['000009']));
 accept(paper,active,{status:'stale'});
 assert.equal(paper.sample(1).stage,'empty');
 accept(paper,cut(42,'working','000009',[]));
 assert.deepEqual(paper.sample(2000).paper,mat);
 assert.equal(paper.sample(2001).stage,'writing');
 accept(paper,cut(43,'idle',null,['000010']));
 accept(paper,cut(45,'working','000010',[]));
 assert.deepEqual(paper.sample(2002).paper,mat);
 assert.equal(paper.sample(2003).stage,'writing');
});

test('replacement, wait, stop, unknown queue, and reduced motion prevent a replay',()=>{
 const paper=createObservedPaper(anchors);
 accept(paper,cut(1,'idle',null,['a','b','c']));
 accept(paper,cut(2,'working','a',['b','c']));
 assert.equal(paper.sample(700).stage,'handoff');
 accept(paper,cut(3,'working','b',['c']),{time:700});
 assert.equal(paper.sample(701).stage,'handoff');
 assert.equal(paper.sample(701).travel,0);
 accept(paper,cut(4,'waiting','b',['c']),{time:900});
 assert.equal(paper.sample(900).stage,'empty');
 accept(paper,cut(5,'working','b',['c']),{time:900});
 assert.equal(paper.sample(900).stage,'writing');
 assert.deepEqual(paper.sample(900).paper,mat);
 accept(paper,cut(6,'working','c',[]),{time:1000});
 assert.equal(paper.sample(1001).stage,'handoff');
 assert.deepEqual(paper.sample(1002,{animate:false}),{stage:'settled',paper:mat});
 assert.equal(paper.sample(2200).stage,'writing');
 assert.deepEqual(paper.sample(2200).paper,mat);
 accept(paper,cut(7,'stopped.owner',null,['d']));
 assert.equal(paper.sample(2200).stage,'empty');
 accept(paper,cut(8,'working','d',[],{workerQueue:'unavailable'}));
 assert.equal(paper.sample(2200).stage,'writing');
 accept(paper,cut(9,'idle',null,['e']));
 accept(paper,cut(10,'working','e',[]),{animate:false});
 accept(paper,cut(10,'working','e',[]));
 assert.equal(paper.sample(2200).stage,'writing');
 assert.deepEqual(paper.sample(2200).paper,mat);
});

test('an unrelated queue removal or an item still pending cannot animate the handoff',()=>{
 const paper=createObservedPaper(anchors);
 accept(paper,cut(1,'idle',null,['a','b']));
 accept(paper,cut(2,'working','c',['a']));
 assert.equal(paper.sample(0).stage,'writing');
 assert.deepEqual(paper.sample(0).paper,mat);
 accept(paper,cut(3,'idle',null,['a','d']));
 accept(paper,cut(4,'working','d',['d']));
 assert.equal(paper.sample(0).stage,'writing');
 assert.deepEqual(paper.sample(0).paper,mat);
});

test('active plus still queued cannot draw a sheet before its carrier finishes',()=>{
 const model=createObservedPaper(anchors),id='000001';
 accept(model,workCut(1,'idle',null,[],[]));
 const carrier=model.deliveryStarted(id);
 accept(model,workCut(2,'idle',null,[id],[]),{time:100});
 accept(model,workCut(3,'working',id,[id],[]),{time:200});
 assert.deepEqual(model.sample(200),{stage:'empty'});
 model.deliveryEnded(id,carrier,true);
 assert.equal(model.sample(300).stage,'print');
 accept(model,workCut(4,'working',id,[id],[]),{time:400});
 assert.equal(model.sample(1200).stage,'print');
 const settledWork=model.sample(1250);
 assert.equal(settledWork.stage,'writing'); // an overlapping queue cannot prove pickup
 assert.deepEqual(settledWork.paper,mat);
});

test('a transient queue-freshness loss never snaps an already witnessed pickup to the mat',()=>{
 const model=createObservedPaper(anchors),id='000001';
 accept(model,workCut(1,'idle',null,[id],[]));
 accept(model,workCut(2,'working',id,[],[]),{time:20});
 assert.equal(model.sample(20).stage,'handoff');
 const gripping=model.sample(600);
 assert.ok(gripping.travel>0&&gripping.travel<1);
 accept(model,cut(3,'working',id,[],{workerQueue:'unavailable'}),{time:600});
 assert.deepEqual(model.sample(600),gripping);
 assert.equal(model.sample(1819).stage,'handoff');
 assert.equal(model.sample(1820).stage,'writing');
});

test('an admitted same-order native witness loss parks the existing ink without resetting the pickup',()=>{
 const model=createObservedPaper(anchors),id='000001',scope={source:'source',run:'run',worker:'worker',queue:'queue'};
 const view=(cursor,phase,active,pending=[])=>({...workCut(cursor,phase,active,pending,[]),scope});
 accept(model,view(1,'idle',null,[id]));
 accept(model,view(2,'working',id),{time:20});
 model.sample(20); // begin the witnessed handoff
 const writing=model.sample(3000);
 assert.equal(writing.stage,'writing');
 assert.equal(writing.pickup,1);
 assert.ok(writing.ink.length>0);
 assert.equal(model.takeCue(id,'pen-pickup'),true);
 accept(model,view(3,'assigned',id),{time:3020});
 const parked=model.sample(3020);
 assert.equal(parked.stage,'settled');
 assert.equal(parked.parked,true);
 assert.equal(parked.item,id);
 assert.deepEqual(parked.ink,writing.ink);
 assert.equal(parked.pen,undefined);
 assert.deepEqual(model.sample(9000),parked);
 accept(model,view(4,'working',id),{time:9500});
 assert.deepEqual(model.sample(9500),writing);
 assert.equal(model.takeCue(id,'pen-pickup'),false);
 accept(model,view(5,'assigned',id),{time:9600});
 accept(model,{...view(5,'assigned',id),scope:{...scope,run:'different-run'}},{time:9700});
 assert.deepEqual(model.sample(10000),{stage:'empty'});
});

test('if proof drops mid-handoff, the contact freezes until verified work; signed STOP cancels it',()=>{
 const model=createObservedPaper(anchors),id='000001';
 accept(model,workCut(1,'idle',null,[id],[]));
 accept(model,workCut(2,'working',id,[],[]),{time:20});
 model.sample(20);
 const moving=model.sample(600);
 assert.ok(moving.travel>0);
 accept(model,workCut(3,'assigned',id,[],[]),{time:700});
 assert.deepEqual(model.sample(5000),moving);
 accept(model,workCut(4,'working',id,[],[]),{time:6000});
 assert.deepEqual(model.sample(6000),moving);
 assert.ok(model.sample(6100).travel>moving.travel);
 accept(model,workCut(5,'stopped.owner',null,[],[]),{time:6100});
 assert.deepEqual(model.sample(6500),{stage:'empty'});
 assert.deepEqual(model.takeFinished(),[]);
});

test('Sonny shows each written mark at the nib and lifts without connecting the marks',()=>{
 const paper=createObservedPaper(anchors),opts={character:'nexus'};
 accept(paper,cut(2,'working','a',[]));
 const pickup=paper.sample(0,opts);
 assert.deepEqual(pickup.pen,anchors.restingPen);
 assert.deepEqual(pickup.ink,[]);
 let previousDown=true,priorInk;
 for(let time=0;time<SONNY_WRITING_DURATION;time+=7){
  const expected=sonnyWriting(time),sample=paper.sample(620+time,opts);
  assert.equal(sample.pen.rotation,SONNY_PEN_ROTATION);
  assert.ok(Math.abs(sample.pen.x-mat.x-expected.nib.x)<1e-9);
  assert.ok(Math.abs(sample.pen.y-mat.y-expected.nib.y)<1e-9);
  if(expected.down){
   const endpoint=sample.ink[expected.mark].at(-1);
   assert.ok(Math.abs(sample.pen.x-mat.x-endpoint.x)<1e-9);
   assert.ok(Math.abs(sample.pen.y-mat.y-endpoint.y)<1e-9);
  }else if(!previousDown){
   assert.deepEqual(sample.ink,priorInk);
  }
  previousDown=expected.down;priorInk=sample.ink;
 }
 const end=paper.sample(620+SONNY_WRITING_DURATION,opts);
 assert.equal(end.ink.length,7);
 assert.ok(end.pen.y<mat.y+end.ink.at(-1).at(-1).y-8);
 assert.deepEqual(paper.sample(20000,opts),end);
 accept(paper,cut(3,'working','b',[]),{time:20000});
 assert.deepEqual(paper.sample(20000,opts).ink,[]);
 accept(paper,cut(4,'idle',null,[]),{time:21000});
 assert.deepEqual(paper.sample(21000,opts),{stage:'empty'});
});

test('a validated contiguous receipt batch preserves paper pickup while unproven skipped cuts stay settled',()=>{
 const pending=cut(10,'idle',null,['a','b']);
 const working=cut(13,'working','a',['b']);
 const live=createObservedPaper(anchors);
 accept(live,pending);
 accept(live,working,{continuedFrom:10});
 assert.equal(live.sample(0).stage,'handoff');
 assert.equal(live.sample(2100).stage,'writing');
 const skipped=createObservedPaper(anchors);
 accept(skipped,pending);
 accept(skipped,working,{continuedFrom:9});
 assert.equal(skipped.sample(0).stage,'writing');
});

const workCut=(seq,phase,item,pending,done)=>({...cut(seq,phase,item,pending,{completed:'current'}),completedItems:done});

test('a fast real order waits for its own receipt, prints, writes and sends one completed sheet',()=>{
 const model=createObservedPaper(anchors),id='000037';
 const base=workCut(1,'idle',null,[],[]),ready=workCut(2,'idle',null,[id],[]);
 const active=workCut(3,'working',id,[],[]),closed=workCut(4,'idle',null,[],[id]);
 accept(model,base);
 const carrier=model.deliveryStarted(id);
 accept(model,closed,{paperCuts:[ready,active,closed],continuedFrom:1});
 assert.deepEqual(model.sample(800),{stage:'empty'});
 model.deliveryEnded(id,carrier,true);
 const frames=[];
 for(let clock=1000;clock<14500;clock+=25){
  const frame=model.sample(clock);
  if(frame.item)assert.equal(frame.item,id);
  if(frames.at(-1)!==frame.stage)frames.push(frame.stage);
  if(clock%1000===0)accept(model,closed,{time:clock,continuedFrom:4,paperCuts:[]});
 }
 assert.deepEqual(frames,['print','handoff','writing','return-pen','dispatch','empty']);
 assert.equal(closed.dispatched,undefined);
 assert.deepEqual(closed.completedItems,[id]);
});

test('pending count keeps the source total while the canonical front-printed page replaces a stack sheet',()=>{
 const model=createObservedPaper(anchors),id='000011';
 accept(model,workCut(1,'idle',null,['old'],[]));
 const token=model.deliveryStarted(id);
 accept(model,workCut(2,'idle',null,['old',id],[]));
 assert.equal(model.visiblePendingCount(),1);
 assert.equal(model.sample(200).stage,'empty');
 model.deliveryEnded(id,token,true);
 const first=model.sample(300),middle=model.sample(750),rest=model.sample(1250);
 assert.equal(first.stage,'print');
 assert.equal(first.paper.tray,1);assert.notDeepEqual(first.paper,middle.paper);
 assert.equal(rest.stage,'tray');assert.equal(model.visiblePendingCount(),1);
 accept(model,workCut(3,'working',id,['old'],[]),{time:1350});
 assert.deepEqual(model.sample(1350).paper,rest.paper);
 assert.equal(model.visiblePendingCount(),1);
});

test('only a newly confirmed close sends a result, including completion without a reply or a witnessed work turn',()=>{
 const model=createObservedPaper(anchors);
 const before=workCut(1,'idle',null,[],['history']);
 accept(model,before);
 assert.deepEqual(model.sample(0),{stage:'empty'});
 const close=workCut(2,'idle',null,[],['history','done-now']);
 accept(model,close);
 assert.deepEqual(model.sample(0),{stage:'dispatch',item:'done-now',progress:0});
 accept(model,close,{time:2000,continuedFrom:2,paperCuts:[]});
 assert.ok(model.sample(2000).progress>0);
 accept(model,workCut(3,'stopped.owner',null,[],['history','done-now']),{time:2100});
 assert.deepEqual(model.sample(2100),{stage:'empty'});
 accept(model,workCut(4,'idle',null,[],['history','done-now']),{time:2200});
 assert.deepEqual(model.sample(2400),{stage:'empty'});
});

test('losing continuity clears active and queued sequences and ignores a late tube callback',()=>{
 const model=createObservedPaper(anchors);
 accept(model,workCut(8,'idle',null,[],[]));
 const old=model.deliveryStarted('old');
 accept(model,workCut(9,'working','old',[],[]));
 assert.equal(model.sample(1).stage,'empty');
 accept(model,workCut(12,'idle',null,[],['old']),{continuedFrom:null,paperCuts:[]});
 model.deliveryEnded('old',old,true);
 assert.deepEqual(model.sample(3000),{stage:'empty'});
 const active=workCut(13,'working','new',[],['old']);
 accept(model,active,{status:'stale'});accept(model,active,{paperCuts:[],continuedFrom:null});
 assert.equal(model.sample(3100).stage,'writing');
 const reduced=workCut(14,'idle',null,[],['old','new']);
 accept(model,reduced,{time:3200,animate:false});
 assert.deepEqual(model.sample(4000),{stage:'empty'});
});

test('two completed orders in one cut traverse the physical output in original order once',()=>{
 const model=createObservedPaper(anchors);
 const a=workCut(1,'idle',null,[],[]),b=workCut(2,'working','a',[],[]);
 const c=workCut(3,'working','b',[],['a']),d=workCut(4,'idle',null,[],['a','b']);
 accept(model,a);accept(model,d,{continuedFrom:1,paperCuts:[b,c,d]});
 const seen=[];
 for(let time=0;time<=20000;time+=25){
  const s=model.sample(time);
  if(s.stage==='dispatch'&&s.item!==seen.at(-1))seen.push(s.item);
 }
 assert.deepEqual(seen,['a','b']);
 assert.deepEqual(model.takeFinished(),['a','b']);
 assert.deepEqual(model.takeFinished(),[]);
 assert.deepEqual(model.sample(21000),{stage:'empty'});
});

test('STOP while the outlet is moving never yields a finished celebration',()=>{
 const m=createObservedPaper(anchors);
 accept(m,workCut(1,'idle',null,[],[]));
 accept(m,workCut(2,'idle',null,[],['one']));
 assert.equal(m.sample(10).stage,'dispatch');
 accept(m,workCut(3,'stopped.owner',null,[],['one']));
 m.sample(25000);assert.deepEqual(m.takeFinished(),[]);
});

test('a proven result with an inbound carrier displaces optional queue art at capacity',()=>{
 const model=createObservedPaper(anchors), ids=Array.from({length:8},(_,i)=>'queued'+i), id='urgent';
 accept(model,workCut(1,'idle',null,[],[]));
 accept(model,workCut(2,'idle',null,ids,[]));
 const token=model.deliveryStarted(id);
 accept(model,workCut(3,'idle',null,ids,[id]));
 model.deliveryEnded(id,token,true);
 const seen=new Set();
 for(let t=0;t<90000;t+=50){const s=model.sample(t);if(s.item===id)seen.add(s.stage);}
 assert.ok(seen.has('print')&&seen.has('dispatch'),[...seen].join(','));
});

test('a confirmed order keeps its identity and its receipt through a same-batch wait and close',()=>{
 const model=createObservedPaper(anchors),id='wait';
 const base=workCut(1,'idle',null,[],[]),ready=workCut(2,'idle',null,[id],[]);
 const active=workCut(3,'working',id,[],[]),wait=workCut(4,'waiting',id,[],[]);
 const closed=workCut(5,'idle',null,[],[id]);
 accept(model,base);const carrier=model.deliveryStarted(id);
 accept(model,wait,{continuedFrom:1,paperCuts:[ready,active,wait]});
 assert.deepEqual(model.sample(200),{stage:'empty'});
 accept(model,closed,{time:400,continuedFrom:4,paperCuts:[closed]});
 assert.deepEqual(model.sample(450),{stage:'empty'});
 model.deliveryEnded(id,carrier,true);
 const stages=new Set();
 for(let time=500;time<12500;time+=50)stages.add(model.sample(time).stage);
 assert.deepEqual([...stages],['print','handoff','writing','return-pen','dispatch','empty']);
});

test('completion during an arriving capsule waits for its print without inventing an unseen pen interval',()=>{
 const model=createObservedPaper(anchors),id='quick';
 accept(model,workCut(1,'idle',null,[],[]));
 const carrier=model.deliveryStarted(id);
 accept(model,workCut(2,'idle',null,[],[id]));
 assert.deepEqual(model.sample(100),{stage:'empty'});
 model.deliveryEnded(id,carrier,true);
 const stages=new Set();
 for(let time=200;time<10000;time+=40)stages.add(model.sample(time).stage);
 assert.deepEqual([...stages],['print','handoff','dispatch','empty']);
});

test('observed foley plays once per action and skips attach or reconnect history',()=>{
 const model=createObservedPaper(anchors),id='audible';
 accept(model,workCut(1,'working',id,[],[]));
 assert.equal(model.takeCue(id,'nib-0'),false);
 accept(model,workCut(2,'idle',null,[],[id]));
 assert.equal(model.takeCue(id,'nib-0'),false);
 assert.equal(model.takeCue(id,'output-roll'),true);
 assert.equal(model.takeCue(id,'output-roll'),false);
 accept(model,workCut(3,'idle',null,[],[id]),{status:'stale'});
 assert.equal(model.takeCue(id,'output-latch'),false);
 accept(model,workCut(4,'idle',null,[],[id]),{continuedFrom:null,paperCuts:[]});
 assert.equal(model.takeCue(id,'output-latch'),false);
 const open=workCut(5,'working','new',[],[id]);accept(model,open);
 assert.equal(model.takeCue('new','nib-0'),true);
 assert.equal(model.takeCue('new','nib-0'),false);
});
