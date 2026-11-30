import test from 'node:test';
import assert from 'node:assert/strict';
import {createSimArrivalClock,SIM_ARRIVAL_RATES} from './sim-arrival-clock.mjs';

function synthetic(){
 const pending=new Map(), dated=[], changes=[];
 let next=0,ready=true;
 const clock=createSimArrivalClock({
  offer(){dated.push(ready);return ready;},
  onChange(value){changes.push(value);},
  setTimer(fn,ms){pending.set(++next,{fn,ms});return next;},
  clearTimer(id){pending.delete(id);}
 });
 function tick(){
  assert.equal(pending.size,1);
  const [id,{fn}]=pending.entries().next().value;
  pending.delete(id);fn();
 }
 return {clock,pending,dated,changes,tick,ready:value=>{ready=value;}};
}

test('Synthetic rates 1x–8x pace recurring arrivals, not animations',()=>{
 const {clock,pending,dated,tick}=synthetic();
 assert.equal(clock.setRate(9),false);
 assert.equal(dated.length,0);
 for(const rate of SIM_ARRIVAL_RATES){
  clock.setRate(rate);
  assert.equal(pending.size,0,'selecting a speed before Start never schedules work');
  const before=dated.length;
  assert.equal(clock.start(),true);
  assert.equal(clock.start(),false);
  assert.equal(pending.size,1);
  assert.equal(dated.length,before+1);
  assert.equal([...pending.values()][0].ms,60000/rate);
  tick();assert.equal(dated.length,before+2);
  const stale=[...pending.values()][0].fn;
  assert.equal(clock.stop(),true);
  stale();assert.equal(dated.length,before+2);
  assert.equal(pending.size,0);
 }
});

test('Only one arrival can wait for a busy preview; Stop cancels it and changing pace never submits one',()=>{
 const {clock,pending,changes,dated,tick,ready}=synthetic();
 clock.start();
 ready(false);tick();
 assert.deepEqual(changes.at(-1),{running:true,rate:1,waiting:true,skipped:false});
 tick();tick();
 assert.deepEqual(dated,[true,false]); // Occupied intervals created no work.
 assert.deepEqual(changes.at(-1),{running:true,rate:1,waiting:true,skipped:true});
 clock.setRate(8);
 assert.equal(dated.length,2);assert.equal([...pending.values()][0].ms,7500);
 ready(true);
 assert.equal(clock.ready(),true);assert.equal(clock.ready(),false);
 assert.deepEqual(dated,[true,false,true]);
 assert.deepEqual(changes.at(-1),{running:true,rate:8,waiting:false,skipped:false});
 ready(false);tick();
 clock.stop();ready(true);
 assert.equal(clock.ready(),false);assert.equal(pending.size,0);
 assert.deepEqual(dated,[true,false,true,false]);
});
