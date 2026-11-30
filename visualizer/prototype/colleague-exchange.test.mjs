import test from 'node:test';
import assert from 'node:assert/strict';
import {birthdayOfficeRoute,colleagueFrame,officeEgress,OFFICE_WINGS} from './colleague-exchange.mjs';
import {createLifePolicy} from './living-workshop.mjs';
test('colleague has continuous eased arrival, stationary greeting, and exit',()=>{
 let previous=OFFICE_WINGS.left;
 for(let i=0;i<=1000;i++){
  const f=colleagueFrame(i/1000,'pixel',true);
  assert.ok(f.x>=previous-1e-8&&f.x<=OFFICE_WINGS.right);previous=f.x;
  assert.equal(f.opacity,1);
  if(i>=340&&i<=660){assert.equal(f.x,515);assert.equal(f.moving,false);}
 }
 assert.equal(previous,OFFICE_WINGS.right);
 assert.equal(colleagueFrame(0,'pixel',false).x,OFFICE_WINGS.left);
 assert.equal(colleagueFrame(1,'pixel',false).x,OFFICE_WINGS.right);
});
test('every birthday actor travels entirely from and back to its offstage wing',()=>{
 for(let i=0;i<4;i++){
  const entry=birthdayOfficeRoute(0,i),mark=birthdayOfficeRoute(.5,i),exit=birthdayOfficeRoute(1,i);
  assert.equal(entry.x,entry.wing);assert.equal(exit.x,exit.wing);
  assert.ok(entry.x < -100 || entry.x > 1636);
  assert.equal(mark.x,mark.target);assert.equal(mark.from,mark.to);
  const frames=Array.from({length:1001},(_,j)=>birthdayOfficeRoute(j/1000,i));
  for(let j=1;j<frames.length;j++)assert.ok(Math.abs(frames[j].x-frames[j-1].x)<20);
 }
});
test('busy departures start at the current position and finish beyond the nearer edge',()=>{
 for(const x of [0,250,760,768,1100,1536]){
  assert.equal(officeEgress(x,0).x,x);
  const mid=officeEgress(x,300),final=officeEgress(x,10000);
  assert.equal(mid.done,false);assert.equal(final.done,true);
  assert.equal(final.x,x<768?OFFICE_WINGS.left:OFFICE_WINGS.right);
  assert.ok((mid.x-x)*(final.x-x)>0);
 }
});
test('each Worker receives a distinct bounded non-hand pose and delayed answer',()=>{
 const delays=[],gazes=[];
 for(const c of ['pixel','nexus','atlas','aureus']){
  const frames=Array.from({length:101},(_,i)=>colleagueFrame(i/100,c,true,{gazeX:.1,gazeY:0,tilt:0}));
  assert.deepEqual(frames[0].pose,{});assert.deepEqual(frames.at(-1).pose,{});
  delays.push(frames[50].responseAt);gazes.push(Math.min(...frames.map(f=>f.pose.gazeX??.1)));
  for(const f of frames){assert.ok(f.responseAt>f.greetingAt);assert.ok(Object.keys(f.pose).every(k=>['gazeX','gazeY','tilt','view','viewWeights'].includes(k)));}
 }
 assert.equal(new Set(delays).size,4);assert.equal(new Set(gazes).size,4);
 assert.notEqual(colleagueFrame(.5,'pixel',true).voice,colleagueFrame(.5,'pixel',false).voice);
});
test('busy, occupied hands, stale and reduced states interrupt passing colleague',()=>{
 const calm={enabled:true,automatic:false,handsFree:true,fresh:true,room:'bright',character:'pixel',scope:'fixture'};
 for(const block of [{busy:true},{handsFree:false},{fresh:false},{reduced:true},{hidden:true},{paused:true},{stopped:true}]){
  const policy=createLifePolicy();policy.step(0,calm);policy.request('passer','p',{preview:true});assert.ok(policy.step(1,calm).background);
  assert.equal(policy.step(3500,{...calm,...block}).background,null);assert.equal(policy.step(3600,calm).background,null);
 }
 const policy=createLifePolicy();policy.step(0,calm);policy.request('passer','pending');policy.step(1,{...calm,busy:true});
 assert.equal(policy.snapshot().pending,null);
});
