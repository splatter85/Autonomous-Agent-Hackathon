import test from 'node:test';
import assert from 'node:assert/strict';
import {SCENE_ANCHORS as A,getPaperRollContact} from './scene.js';
import {observedDispatchFrame} from './observed-dispatch.mjs';

const near=(a,b)=>Math.abs(a-b)<1e-6;
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);

test('one continuous page rolls at the mat, enters the open carrier, then leaves in the closed carrier',()=>{
 const phases=[];
 let prior;
 for(let i=0;i<=2000;i++){
  const f=observedDispatchFrame(i/2000);
  if(f.phase!==phases.at(-1))phases.push(f.phase);
  assert.equal(f.paper.visible,f.loaded<1);
  assert.equal(f.cap.visible,f.open);
  if(f.roll<1){
   assert.equal(distance(f.paper,A.writing),0);
   assert.equal(f.loaded,0);
  }
  if(f.phase==='roll'){
   const point=getPaperRollContact(f.roll);
   assert.equal(f.leftContact.grip,'sheet');
   assert.ok(near(f.leftContact.x,f.paper.x+point.x)&&near(f.leftContact.y,f.paper.y+point.y));
  }
  if(f.loaded>0&&f.loaded<1){
   assert.equal(f.roll,1);
   assert.equal(f.open,true);
   const mouthX=f.capsule.x-30;
   assert.ok(near(f.paper.y,f.capsule.y));
   assert.ok(near((f.paper.x+31-mouthX)/61,f.loaded));
  }
  if(f.outletProgress!==null){
   assert.equal(f.loaded,1);
   assert.equal(f.open,false);
   assert.equal(f.paper.visible,false);
   assert.equal(f.capsule.visible,i<2000);
   assert.equal(f.rightContact,null);
  }
  if(prior){
   assert.ok(prior.roll<=f.roll&&prior.loaded<=f.loaded);
   assert.ok(distance(prior.paper,f.paper)<2);
   assert.ok(distance(prior.capsule,f.capsule)<8);
   if(prior.leftContact&&f.leftContact)assert.ok(distance(prior.leftContact,f.leftContact)<4);
  }
  prior=f;
 }
 assert.deepEqual(phases,['retrieve','uncap','roll','align','insert','cap','carry','outlet','finished']);
 assert.equal(prior.outletProgress,1);
 assert.ok(near(prior.capsule.x,A.outboundRoute.at(-1)[0])&&near(prior.capsule.y,A.outboundRoute.at(-1)[1]));
});

test('dispatch sampler uses the registered storage, tray tools, packing mouth and tube locations',()=>{
 const delta={x:37,y:-21},translate=p=>({...p,x:p.x+delta.x,y:p.y+delta.y});
 const anchors={...A};
 for(const key of ['writing','capsuleStorage','capsulePacking','capRest','restingPen','outlet'])anchors[key]=translate(A[key]);
 anchors.outboundRoute=A.outboundRoute.map(([x,y])=>[x+delta.x,y+delta.y]);
 for(const t of [0,.10,.24,.34,.46,.56,.67,.71,.81,.85,.93,1]){
  const base=observedDispatchFrame(t),shifted=observedDispatchFrame(t,anchors);
  for(const name of ['paper','capsule','cap','leftContact','rightContact']){
   if(!base[name])continue;
   assert.ok(near(shifted[name].x,base[name].x+delta.x)&&near(shifted[name].y,base[name].y+delta.y));
  }
 }
});

test('the same winding edge remains registered before and after its extraction from the scene renderer',()=>{
 assert.deepEqual(getPaperRollContact(0),{x:-50,y:-32});
 assert.deepEqual(getPaperRollContact(1),{x:-25,y:0});
 const half=getPaperRollContact(.5);
 assert.ok(near(half.x,-38.82575757575758));
 assert.ok(near(half.y,-11.5));
});
