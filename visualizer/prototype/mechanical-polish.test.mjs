import test from 'node:test';
import assert from 'node:assert/strict';
import {travelProgress,travelTime,capsulePose,documentStroke,stampContact,stampImpression,STAMP_GRIP,STAMP_MARK} from './mechanical-polish.mjs';
import {routePoint,solveContact} from './motion.js';
import {SCENE_ANCHORS} from './scene.js';
import {synthesizeCue} from './sound.js';
test('carrier easing preserves endpoint, distance and monotonic progression',()=>{
 for(const route of [SCENE_ANCHORS.intakeRoute,SCENE_ANCHORS.outboundRoute]){
  let prior=-1;
  for(let i=0;i<=100;i++){
   const t=i/100,p=capsulePose(route,t),reference=routePoint(route,p.progress);
   assert.ok(p.progress>prior);prior=p.progress;
   assert.equal(p.x,reference.x);assert.equal(p.y,reference.y);
   assert.ok(Math.abs(travelTime(p.progress)-t)<1e-8);
   assert.ok(Number.isFinite(p.rotation));
  }
  assert.equal(capsulePose(route,.2,{reduced:true}).progress,.2);
 }
 assert.ok(travelProgress(.25)<.25);assert.ok(travelProgress(.75)>.75);
});
test('generic marks only trace finite points inside sheet boundaries',()=>{
 for(let row=0;row<3;row++)for(let i=0;i<5;i++){
  const {x,y}=documentStroke(row,i);
  assert.ok(x>-40&&x<40&&y>-25&&y<20);
 }
 assert.throws(()=>documentStroke(3,0));
});
test('impression is admitted only for a flat paper with landed pad',()=>{
 const paper={visible:true,x:716,y:630,rotation:0,scale:1};
 const contact=stampContact(paper);
 assert.deepEqual(contact,{x:748,y:650});
 assert.deepEqual(stampImpression(paper,{...contact,rotation:0,scale:1,visible:true}),STAMP_MARK);
 assert.equal(stampImpression(paper,{...contact,y:contact.y-6,rotation:0,scale:1,visible:true}),null);
 assert.equal(stampContact({...paper,rotation:9}),null);
 assert.equal(STAMP_GRIP.y,-34);
});
test('new mechanical sound recipes are original, distinct and finite',()=>{
 for(const name of ['valve-hiss','latch-click','stamp-thunk']){
  const a=synthesizeCue(name),b=synthesizeCue(name,{variant:1});
  assert.notDeepEqual(a.samples,b.samples);
  assert.ok(a.samples.every(x=>Number.isFinite(x)&&Math.abs(x)<.81));
 }
});
