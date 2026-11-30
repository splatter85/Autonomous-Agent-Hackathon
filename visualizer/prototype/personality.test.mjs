import test from 'node:test';
import assert from 'node:assert/strict';
import {idlePose} from './personality.js';

const characters = ['pixel','nexus','atlas','aureus'];
const sample = (character,t,flags={}) => idlePose({
  character, elapsedSeconds:t, eligible:true, reducedMotion:false, ...flags
});

test('idle is explicit and interruptions immediately release a sleeping overlay', () => {
  for (const [robot,sleepTime] of [['pixel',80],['nexus',95],['atlas',77],['aureus',106]]) {
    assert.equal(sample(robot,sleepTime).label,'Dozing');
    assert.equal(sample(robot,sleepTime).pose.blink,true);
    for(const flags of [{eligible:false},{eligible:null},{reducedMotion:true},{reducedMotion:undefined}])
      assert.equal(sample(robot,sleepTime,flags),null);
    assert.equal(sample(robot,0),null);
  }
  for(const t of [-1,NaN,Infinity,'80']) assert.equal(sample('pixel',t),null);
  assert.equal(sample('unknown',90),null);
  assert.equal(idlePose(),null);
});

test('four deterministic performances use supported anatomy and contain only cosmetic pose fields', () => {
  const allowed=new Set(['blink','recline','lean','tilt','gazeX','gazeY','expression','idleHeadY']);
  const traces=[];
  for(const id of characters){
    const labels=new Set(), signature=[];
    let sawClosed=false, sawOpenWake=false;
    for(let i=0;i<1500;i++){
      const t=i/10;
      const result=sample(id,t);
      assert.deepEqual(sample(id,t),result);
      if(!result)continue;
      assert.deepEqual(Object.keys(result).sort(),['label','pose']);
      labels.add(result.label);
      const pose=result.pose;
      for(const [key,v] of Object.entries(pose)){
        assert.ok(allowed.has(key));
        if(typeof v==='number')assert.ok(Number.isFinite(v));
      }
      assert.ok(Math.abs(pose.gazeX??0)<=(id==='atlas'?1:.7) && Math.abs(pose.gazeY??0)<=(id==='atlas'?1:.73));
      assert.ok(Math.abs(pose.tilt??0)<4 && (pose.recline??0)<=11);
      if(id==='atlas') assert.deepEqual(Object.keys(pose).sort(),['blink','gazeX','gazeY']);
      if(id==='aureus') for(const key of ['expression','gazeX','gazeY'])assert.ok(!(key in pose));
      sawClosed ||= result.label==='Dozing' && pose.blink;
      sawOpenWake ||= result.label==='Waking' && !pose.blink;
      if(i%10===0)signature.push(result.label);
    }
    assert.deepEqual(labels,new Set(['Patient sitting','Relaxing','Dozing','Waking']));
    assert.ok(sawClosed && sawOpenWake);
    traces.push(signature.join('/'));
  }
  assert.equal(new Set(traces).size,4);
});

test('crossing glance and cycle boundaries preserves continuous numeric posture', () => {
  const cases={pixel:[9.5,19,74,85,112],nexus:[12,24,88,100,130],
    atlas:[6.8,13.6,20.4,67,85,108],aureus:[14.7,29.4,99,109,146]};
  for(const [id,boundaries] of Object.entries(cases)){
    for(const t of boundaries){
      const before=sample(id,t-.0001)?.pose??{}, after=sample(id,t+.0001)?.pose??{};
      for(const field of ['tilt','lean','gazeX','gazeY','recline','idleHeadY'])
        assert.ok(Math.abs((before[field]??0)-(after[field]??0))<.003,id+' '+t+' '+field);
    }
  }
});

test('idle glances recur at the character cadence and reverse direction',()=>{
  for(const [character,period,peak] of [['pixel',9.5,4.5],['nexus',12,4.5],['atlas',6.8,2.5],['aureus',14.7,4.5]]){
    const value=t=>{
      const pose=sample(character,t).pose;
      return character==='aureus'?pose.tilt:pose.gazeX;
    };
    assert.ok(value(peak)<-.1,character);
    assert.ok(value(period+peak)>.1,character);
    assert.equal(sample(character,period+peak,{eligible:false}),null);
    assert.equal(sample(character,period+peak,{reducedMotion:true}),null);
  }
});

test('Pixel makes small alternating eye and head movements between larger idle glances',()=>{
  const resting=sample('pixel',10).pose,first=sample('pixel',10.3).pose,second=sample('pixel',11.3).pose;
  assert.equal(resting.gazeX,0);
  assert.ok(first.gazeX>.2&&second.gazeX<-.15);
  assert.ok(first.gazeY>0&&second.gazeY<0);
  assert.ok(first.tilt>0&&second.tilt<0);
  assert.equal(resting.idleHeadY,undefined);
  assert.ok(second.idleHeadY < -1 && sample('pixel',40.1).pose.idleHeadY > 1);
  assert.equal(sample('pixel',78).pose.idleHeadY,undefined);
  for(const id of characters.slice(1))assert.equal(sample(id,11.3).pose.idleHeadY,undefined);
  assert.deepEqual(sample('pixel',10.3),sample('pixel',10.3));
  assert.equal(sample('pixel',10.3,{eligible:false}),null);
  assert.equal(sample('pixel',10.3,{reducedMotion:true}),null);
  for(const t of [10.05,10.17,10.57,10.82,11.05,11.17,11.59,11.84]){
    const before=sample('pixel',t-.0001).pose,after=sample('pixel',t+.0001).pose;
    for(const key of ['gazeX','gazeY','tilt'])assert.ok(Math.abs(before[key]-after[key])<.003);
  }
});

test('Atlas scans both sides of the room and varies elevation more frequently during awake idle',()=>{
 const samples=Array.from({length:640},(_,i)=>sample('atlas',2+i*.1)?.pose).filter(Boolean);
 assert.ok(samples.some(p=>p.gazeX>.95&&p.gazeY<-.2));
 assert.ok(samples.some(p=>p.gazeX<-.95&&p.gazeY<-.2));
 assert.ok(samples.some(p=>Math.abs(p.gazeX)>.9&&p.gazeY>.35));
 let visits=0,active=false;
 for(const p of samples){const next=Math.abs(p.gazeX)>.8;if(next&&!active)visits++;active=next;}
 assert.ok(visits>=7);
});
