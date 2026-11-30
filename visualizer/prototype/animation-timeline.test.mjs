import test from 'node:test';
import assert from 'node:assert/strict';
import {createTimeline,formatTime} from './animation-timeline.mjs';

// A fake sample: a list of tween durations pulled through the timeline.
function harness(durations=[400,600,1000]) {
  let runs=0,index=0,elapsed=0,timeline;
  const rewind=()=>{runs++;index=0;elapsed=0;};
  timeline=createTimeline({restart:rewind});
  // Advance the fake sample as the page's frames would.
  const frame=()=>{
    while(index<durations.length){
      const give=timeline.take(durations[index]-elapsed);
      elapsed+=give;
      if(elapsed<durations[index])return;
      index++;elapsed=0;
    }
    if(index===durations.length){index++;timeline.finished();}
  };
  const settle=()=>{for(let i=0;i<20;i++)frame();};
  return {timeline,frame,settle,runs:()=>runs};
}

test('measures length, then rests at zero',()=>{
  const h=harness();h.timeline.begin();h.settle();
  const s=h.timeline.snapshot();
  assert.equal(s.length,2000);assert.equal(s.now,0);assert.equal(s.measuring,false);
  assert.equal(h.runs(),2);
});
test('scrubs forward without restarting',()=>{
  const h=harness();h.timeline.begin();h.settle();
  h.timeline.seek(700);h.settle();
  assert.equal(h.timeline.snapshot().now,700);assert.equal(h.runs(),2);
});
test('rewinds by restarting and replaying',()=>{
  const h=harness();h.timeline.begin();h.settle();
  h.timeline.seek(1500);h.settle();h.timeline.seek(300);h.settle();
  assert.equal(h.timeline.snapshot().now,300);assert.equal(h.runs(),3);
});
test('steps one frame either way and clamps',()=>{
  const h=harness();h.timeline.begin();h.settle();
  h.timeline.step(100);h.settle();h.timeline.step(-1000);h.settle();
  assert.equal(h.timeline.snapshot().now,0);
  h.timeline.seek(5000);h.settle();assert.equal(h.timeline.snapshot().now,2000);
});
test('play follows real time and stops at the end',()=>{
  const h=harness();h.timeline.begin();h.settle();
  h.timeline.play();h.timeline.tick(500);h.settle();assert.equal(h.timeline.snapshot().now,500);
  h.timeline.pause();h.timeline.tick(500);h.settle();assert.equal(h.timeline.snapshot().now,500);
  h.timeline.play();h.timeline.tick(5000);h.settle();
  assert.equal(h.timeline.snapshot().now,2000);assert.equal(h.timeline.snapshot().playing,false);
});
test('is inert when off',()=>{
  const t=createTimeline({restart(){}});assert.equal(t.take(100),null);
});
test('formats time',()=>assert.equal(formatTime(1234),'1.23 s'));
