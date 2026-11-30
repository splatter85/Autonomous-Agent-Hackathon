import test from 'node:test';
import assert from 'node:assert/strict';
import {sampleSeatedGroove,liftShoulderKeepingWrist} from './worker-groove.mjs';
const d=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
test('seated groove alternates actual shoulder owners on the supplied audio beat',()=>{
 const p={playing:true,confidence:.9,beat:0};
 const left=sampleSeatedGroove(p,{enabled:true}),right=sampleSeatedGroove({...p,beat:1},{enabled:true});
 assert(left.leftShoulderLift>5&&left.rightShoulderLift===0);
 assert(right.rightShoulderLift>5&&right.leftShoulderLift===0);
 const work=sampleSeatedGroove(p,{enabled:true,working:true});
 assert(work.leftShoulderLift<left.leftShoulderLift*.35);
 for(const character of ['pixel','nexus','atlas','aureus']){
  for(let beat=0;beat<8;beat+=.03){
   const s=sampleSeatedGroove({...p,beat},{enabled:true,character});
   assert(s.leftShoulderLift===0||s.rightShoulderLift===0);
   assert(s.leftShoulderLift<=8&&s.rightShoulderLift<=8);
  }
 }
});
test('the upper body rocks on both sides of the audio beat, more gently for Aureus and writing',()=>{
 const p={playing:true,confidence:.9,beat:0};
 const sample=(beat,character,options={})=>sampleSeatedGroove({...p,beat},{enabled:true,character,...options});
 const muted=sample(0,'aureus').torsoSway;
 assert(muted>.3);
 for(const character of ['pixel','nexus','atlas','aureus']){
  const left=sample(0,character).torsoSway;
  assert(Math.abs(sample(1,character).torsoSway+left)<1e-10);
  assert(Math.abs(sample(.5,character).torsoSway)<1e-10);
  assert(sample(.5,character,{cue:{side:'left',amount:1}}).torsoSway>0);
  assert(sample(0,character,{working:true}).torsoSway<left*.35);
  assert.equal(sample(0,character,{strength:0}).torsoSway,0);
  if(character!=='aureus'){
   assert(muted<left*.4);
   assert(sample(.25,'aureus').torsoSway/muted<sample(.25,character).torsoSway/left);
  }
 }
});
test('unreliable, silent and ineligible playback owns no Worker articulation',()=>{
 for(const p of [null,{playing:false,beat:0,confidence:1},{playing:true,beat:0,confidence:.4},{playing:true,beat:NaN,confidence:1},{playing:true,beat:0},{playing:true,beat:0,confidence:NaN}]){
  assert.deepEqual(sampleSeatedGroove(p,{enabled:true}),{leftShoulderLift:0,rightShoulderLift:0,headBob:0,torsoSway:0});
 }
 assert.equal(sampleSeatedGroove({playing:true,beat:0,confidence:1}).leftShoulderLift,0);
});
test('raising a shoulder preserves both measured link lengths and the original wrist target',()=>{
 for(const mirror of [-1,1])for(let angle=-1;angle<1;angle+=.1){
  const s={x:mirror*71,y:460},e={x:mirror*(113+angle*12),y:510+angle*5},w={x:mirror*42,y:550};
  for(let lift=0;lift<8;lift+=.25){
   const pose=liftShoulderKeepingWrist(s,e,w,lift);
   assert(Math.abs(d(s,e)-d(pose.shoulder,pose.elbow))<1e-7);
   assert(Math.abs(d(e,w)-d(pose.elbow,w))<1e-7);
   assert.equal(pose.shoulder.x,s.x);
   assert(pose.shoulder.y<=s.y);
   assert.deepEqual(w,{x:mirror*42,y:550});
  }
 }
});
test('reach-limited limbs reduce decorative lift instead of moving or stretching a work contact',()=>{
 const s={x:0,y:0},e={x:0,y:30},w={x:0,y:60};
 const limited=liftShoulderKeepingWrist(s,e,w,6);
 assert.equal(limited.lift,0);
 assert.deepEqual(limited.shoulder,s);
 assert.deepEqual(limited.elbow,e);
});
test('the shoulder can rock laterally while the elbow preserves both lengths',()=>{
 const s={x:0,y:0},e={x:-12,y:30},w={x:0,y:55};
 for(const x of [-3,3]){
  const posed=liftShoulderKeepingWrist(s,e,w,2,x);
  assert.deepEqual(posed.shoulder,{x,y:-2});
  assert(posed.elbow.x<0);
  assert(Math.abs(d(s,e)-d(posed.shoulder,posed.elbow))<1e-7);
  assert(Math.abs(d(e,w)-d(posed.elbow,w))<1e-7);
 }
 const fullyExtended={x:0,y:d(s,e)+d(e,w)};
 const limited=liftShoulderKeepingWrist(s,{x:0,y:d(s,e)},fullyExtended,2,3);
 assert.deepEqual(limited.shoulder,s);
});

test('Nexus alternates a visible socket lift from its active rest with exact original link lengths',()=>{
 const s={x:664.86,y:320.64},e={x:648.697,y:477.944},w={x:648,y:561.3};
 const positions=[];
 for(const beat of [0,1]){
  const groove=sampleSeatedGroove({playing:true,confidence:1,beat},{enabled:true,character:'nexus'});
  const posed=liftShoulderKeepingWrist(s,e,w,groove.leftShoulderLift-groove.shoulderRestDrop);
  assert(Math.abs(d(s,e)-d(posed.shoulder,posed.elbow))<1e-7);
  assert(Math.abs(d(e,w)-d(posed.elbow,w))<1e-7);
  positions.push(posed.shoulder.y);
 }
 assert(Math.abs(positions[1]-positions[0]-4.5)<1e-7);
 assert.deepEqual(liftShoulderKeepingWrist(s,e,w,0).shoulder,s);
});


test('authored Worker answer changes shoulder ownership inside the existing contact-safe budget',()=>{
 const p={playing:true,confidence:1,beat:1};
 for(const character of ['pixel','nexus','atlas','aureus'])for(const working of [false,true]){
  const plain=sampleSeatedGroove(p,{enabled:true,character,working});
  assert(plain.rightShoulderLift>0);
  const answer=sampleSeatedGroove(p,{enabled:true,character,working,cue:{side:'left',amount:1}});
  assert.equal(answer.leftShoulderLift,plain.rightShoulderLift);
  assert.equal(answer.rightShoulderLift,0);
  if(character==='nexus')assert.equal(answer.shoulderRestDrop,plain.shoulderRestDrop);
  for(let amount=0;amount<=1;amount+=.05){
   const sample=sampleSeatedGroove(p,{enabled:true,character,working,cue:{side:'left',amount}});
   assert(sample.leftShoulderLift+sample.rightShoulderLift<=plain.rightShoulderLift+1e-10);
  }
  assert.deepEqual(sampleSeatedGroove(p,{enabled:true,character,working,cue:{side:'left',amount:0}}),plain);
 }
});
test('an authored answer cannot override playback eligibility, confidence or input bounds',()=>{
 const p={playing:true,confidence:1,beat:1},cue={side:'left',amount:1};
 for(const bad of [null,{...p,playing:false},{...p,confidence:.71},{...p,beat:NaN}])
  assert.deepEqual(sampleSeatedGroove(bad,{enabled:true,cue}),{leftShoulderLift:0,rightShoulderLift:0,headBob:0,torsoSway:0});
 assert.deepEqual(sampleSeatedGroove(p,{enabled:false,cue}),{leftShoulderLift:0,rightShoulderLift:0,headBob:0,torsoSway:0});
 const plain=sampleSeatedGroove(p,{enabled:true});
 for(const bad of [{side:'up',amount:1},{side:'left',amount:NaN},{side:'left',amount:-5}])
  assert.deepEqual(sampleSeatedGroove(p,{enabled:true,cue:bad}),plain);
 const capped=sampleSeatedGroove(p,{enabled:true,cue:{side:'left',amount:99}});
 assert.equal(capped.leftShoulderLift,plain.rightShoulderLift);
 assert.equal(capped.rightShoulderLift,0);
});
