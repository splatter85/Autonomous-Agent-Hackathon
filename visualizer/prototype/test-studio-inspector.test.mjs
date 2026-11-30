import assert from 'node:assert/strict';
import test from 'node:test';
import {bookmark,CAPTURE_RECIPES,createCaptureClock,INSPECTION_VIEWS} from './test-studio-inspector.mjs';
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';

test('phase bookmarks belong to continuous finite scene owners and increase within a case',()=>{
  const cases=new Map(STUDIO_EVENTS.map(item=>[item.id,item]));
  for(const [id,marks] of Object.entries(CAPTURE_RECIPES)){
    assert.ok(['life','receiving','idle','wardrobe','dance'].includes(cases.get(id)?.action));
    let previous=0;
    for(const mark of marks){assert.ok(mark.ms>previous);previous=mark.ms;assert.equal(bookmark(id,mark.ms),mark);}
    assert.throws(()=>bookmark(id,previous+1),RangeError);
  }
  assert.throws(()=>bookmark('work.dispatch',5000),RangeError);
  assert.equal(INSPECTION_VIEWS.scene.box,null);
});
test('increments walk forward to the same exact bookmark at three rates',()=>{
  for(const dt of [8,16.67,60,120]){
    const clock=createCaptureClock();let now=13210.341;
    clock.arm(1500);clock.observe(now);
    const origin=now;
    const visited=[];
    while(!clock.state.reached){const step=clock.limit(dt);assert.ok(step>0&&step<=dt);now+=step;visited.push(now);clock.observe(now);}
    assert.ok(visited.length>=Math.ceil(1500/dt));
    assert.ok(Math.abs(now-origin-1500)<1e-6);
    assert.throws(()=>clock.next(100),RangeError);
    clock.next(3410);
    assert.equal(clock.state.reached,false);
    while(!clock.state.reached){now+=clock.limit(dt);clock.observe(now);}
    assert.ok(Math.abs(now-origin-3410)<1e-6);
    clock.clear();assert.equal(clock.state,null);assert.equal(clock.limit(dt),dt);
  }
});
test('foreground story bookmarks use the occurrence clock when the first rendered frame is late',()=>{
  const clock=createCaptureClock();clock.arm(2300);
  clock.observe(1056,1000);
  assert.equal(clock.state.elapsedMs,56);
  assert.equal(clock.limit(5000),2244);
  assert.equal(clock.observe(3300,1000),true);
  assert.equal(clock.state.elapsedMs,2300);
});
test('performer origin uses the already started time and cancellation disarms the stop',()=>{
  const clock=createCaptureClock();clock.arm(1400,100);
  assert.equal(clock.observe(800),false);assert.equal(clock.limit(800),700);
  assert.equal(clock.observe(1500),true);
  clock.clear();assert.equal(clock.observe(3000),false);
  clock.arm(40);assert.equal(clock.limit(60),60);
  assert.equal(clock.observe(1000),false);assert.equal(clock.limit(60),40);
});
