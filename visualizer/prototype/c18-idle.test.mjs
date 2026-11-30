import test from 'node:test';
import assert from 'node:assert/strict';
import {createCastRotation,createIdlePerformance,idleEvidence,restingEvidence,ambientEvidence,workPace} from './c18-idle.mjs';
import {pixelContact} from './motion.js';

const parking={x:816,y:634,rotation:131};
const necks={pixel:[768,434],nexus:[770,281],atlas:[770,473],aureus:[776,322]};

function stage() {
  const events=[],moves=[],scene={deskPropsLayer:{},placeProp(name,layer){this.owner=layer;}};
  const act=createIdlePerformance({scene,restingPen:parking,putPen:p=>moves.push(p),onCue:e=>events.push(e)});
  const gripLayer={};
  function frame(time,character='pixel',flags={}) {
    const [x,y]=necks[character];
    const sample=act.sample({time,character,scope:'test',eligible:true,quiet:true,neck:{x,y},...flags});
    if(sample) act.updateContact(pixelContact(sample.pose,'right'),gripLayer);
    return sample;
  }
  return {frame,act,scene,events,moves,gripLayer};
}

test('fresh explicit idle, review, saved exports and verified queue sizes have separate meanings',()=>{
  const observation={quality:{activity:'current'},phase:'idle',activeItem:null,
    workload:{pendingQuality:'current',pending:0},reviewCount:3};
  assert.equal(idleEvidence({observation,feedCurrent:true}),true);
  assert.equal(idleEvidence({observation,feedCurrent:false}),false);
  for(const phase of ['reviewing','working',null,'waiting','stopped'])
    assert.equal(idleEvidence({observation:{...observation,phase},feedCurrent:true}),false);
  assert.equal(idleEvidence({observation:{...observation,quality:{activity:'stale'}},feedCurrent:true}),false);
  for(const pendingQuality of ['stale','unavailable']) {
    const workload={pendingQuality,pending:4};
    assert.equal(idleEvidence({observation:{...observation,workload},feedCurrent:true}),false);
    assert.equal(workPace({observation:{...observation,phase:'working',activeItem:'item',workload},feedCurrent:true}),1);
  }
  const working={...observation,phase:'working',activeItem:'item',workload:{pendingQuality:'current',pending:4}};
  assert.equal(workPace({observation:working,feedCurrent:true}),1.55);
  assert.equal(workPace({observation:working}),1);
  assert.equal(idleEvidence({demoState:{phase:'idle',activeItem:null,queued:[],history:[]}}),false);
});

test('rendered grip controls pen ownership and each contact fires once per rig',()=>{
  for(const character of Object.keys(necks)) {
    const s=stage();
    s.frame(0,character);
    for(let ms=32000;ms<=37600;ms+=10) s.frame(ms,character);
    assert.equal(s.scene.owner,s.gripLayer);
    assert.equal(s.events.length,15);
    assert.equal(new Set(s.events.map(e=>e.id)).size,15);
    for(let i=1;i<s.events.length;i++) assert.ok(Math.abs(s.events[i].at-s.events[i-1].at-130)<=10);
    for(const event of s.events) {
      assert.equal(event.robotId,character);assert.equal(event.decorative,true);
      assert.equal(event.cue,'pen-tap');
      assert.ok(Math.hypot(event.position.x-775,event.position.y-607)<=2);
    }
    s.frame(39000,character);
    assert.equal(s.act.ownsPen,false);assert.equal(s.scene.owner,s.scene.deskPropsLayer);
    assert.deepEqual(s.moves.at(-1),{visible:true,...parking,scale:1});
  }
});

test('pen taps pivot at a steady pinch with the nib landing on the desk',()=>{
  for(const character of Object.keys(necks)) {
    const s=stage();s.frame(0,character);
    const up=s.frame(34500,character).pose,upGrip=pixelContact(up,'right'),upPen=s.moves.at(-1);
    const down=s.frame(34640,character).pose,downGrip=pixelContact(down,'right'),downPen=s.moves.at(-1);
    assert.ok(Math.hypot(upGrip.x-downGrip.x,upGrip.y-downGrip.y)<1,character);
    assert.ok(Math.abs(up.rightShoulder-down.rightShoulder)<3,character);
    assert.ok(Math.abs(up.rightWrist-down.rightWrist)>8,character);
    assert.ok(upPen.y<downPen.y-2,character);
    assert.ok(Math.abs(downPen.rotation-140)<.1,character);
    assert.ok(Math.hypot(downPen.x-775,downPen.y-607)<2,character);
    assert.equal(s.events.filter(e=>e.cue==='pen-tap').length,1);
  }
});

test('all pen contacts survive slow and irregular frame intervals',()=>{
  for(const increments of [[1000/30],[40],[50],[60],[40,60,45,55],[60,41,59,44,56]]) {
    for(const character of Object.keys(necks)) {
      const s=stage();let time=0,i=0;
      while(time<=39000) { s.frame(time,character);time+=increments[i++%increments.length]; }
      const taps=s.events.filter(e=>e.cue==='pen-tap');
      assert.equal(taps.length,15,`${character}: ${increments}`);
      assert.equal(new Set(taps.map(e=>e.id)).size,15);
      for(const event of taps) assert.ok(Math.hypot(event.position.x-775,event.position.y-607)<=2);
    }
  }
});

test('interruptions park a borrowed pen and suppress the remainder of the interrupted phrase',()=>{
  for(const flags of [{quiet:false},{eligible:false}]) {
    const s=stage();s.frame(0);
    for(let ms=32000;ms<=35000;ms+=10) s.frame(ms);
    assert.equal(s.act.ownsPen,true);
    const before=s.events.length;assert.ok(before>0 && before<15);
    assert.equal(s.frame(35010,'pixel',flags),null);assert.equal(s.act.ownsPen,false);
    for(let ms=35020;ms<=38000;ms+=10) s.frame(ms);
    assert.equal(s.events.length,before);assert.equal(s.act.ownsPen,false);
    assert.equal(s.scene.owner,s.scene.deskPropsLayer);
  }
});

test('support uses registered reach and a shuffled rotation never immediately repeats',()=>{
  for(const [id,label] of [['pixel','Chin in hand'],['nexus','Patient sitting'],
    ['atlas','Resting a forearm on the desk'],['aureus','Patient sitting']]) {
    const s=stage();s.frame(0,id);assert.equal(s.frame(11000,id).label,label);
  }
  let current='pixel';const draw=createCastRotation({random:()=>.61}),seen=new Set();
  for(let i=0;i<3;i++){const next=draw.next(current);assert.notEqual(next,current);seen.add(next);current=next;}
  assert.equal(seen.size,3);
});

test('wake cue coincides with the opening frame and is consumed once',()=>{
  for(const [id,wake,cue] of [['pixel',85000,'wake-soft'],['nexus',100000,'wake-alarm'],['atlas',85000,'wake-bird']]) {
    const s=stage();s.frame(0,id);
    assert.equal(s.frame(wake-500,id).pose.blink,true);
    const opened=s.frame(wake+16,id);
    assert.equal(opened.label,'Waking');assert.equal(opened.pose.blink,false);
    if(cue==='wake-alarm') assert.ok(opened.pose.gazeX<0);
    if(cue==='wake-bird') assert.ok(opened.pose.gazeX>0);
    s.frame(wake+80,id);assert.deepEqual(s.events.map(e=>e.cue),[cue]);
  }
});


test('Pixel raises the forearm before leaning his cheek against the hand and leaves the pose smoothly',()=>{
  const s=stage();s.frame(0);
  const approach=s.frame(9000).pose,rest=s.frame(11000).pose,release=s.frame(16600).pose;
  assert.ok(approach.rightElbow>50 && approach.tilt<2);
  assert.equal(rest.tilt,12);
  assert.equal(rest.restHeadTilt,6);
  assert.equal(rest.restHeadDrop,12);
  assert.equal(rest.restDeskWeight,1);
  for(const t of [10300,11200,11300]){
    const planted=s.frame(t).pose;
    assert.equal(planted.idleHeadY,undefined);
    assert.equal(planted.gazeX,0);
    assert.equal(planted.gazeY,0);
    assert.equal(planted.tilt,12);
  }
  const grip=pixelContact(rest,'right');
  assert.ok(grip.x>915 && grip.x<945 && grip.y>445 && grip.y<465);
  assert.equal(approach.restDeskWeight,0);
  assert.equal(release.tilt,0);
  assert.equal(release.restHeadTilt,0);
  assert.equal(release.restHeadDrop,0);
  assert.equal(release.restDeskWeight,0);
  assert.ok(release.rightElbow>0 && release.rightElbow<40);
  assert.equal(s.frame(17500).pose.rightElbow,undefined);
});

test('Sonny rests a hand on the desktop only after the complete native contact path is admitted',()=>{
  const admitted={resolveContact:(_side,contact)=>({contact,error:0})};
  const s=stage();
  s.frame(0,'nexus',admitted);
  const reach=s.frame(11000,'nexus',admitted);
  assert.equal(reach.label,'Resting a hand on the desk');
  assert.deepEqual(reach.pose.rightContact,{x:910,y:588,angle:-17});
  s.frame(11200,'nexus',{...admitted,quiet:false});
  assert.equal(s.frame(13000,'nexus',admitted).pose.rightContact,undefined);
  assert.equal(s.frame(17500,'nexus',admitted).pose.rightContact,undefined);

  const rejected={resolveContact:(_side,contact)=>({contact,error:contact.x>880&&contact.x<890?6:0})};
  const retry=stage();
  retry.frame(0,'nexus',rejected);
  assert.equal(retry.frame(11000,'nexus',rejected).pose.rightContact,undefined);
});

test('a desk with Run off counts as resting for colleague life, never an owner stop or unverified queue',()=>{
  const observation={quality:{activity:'current'},phase:'stopped',activeItem:null,workload:{pendingQuality:'current',pending:0}};
  assert.equal(restingEvidence({observation,feedCurrent:true}),true);assert.equal(ambientEvidence({observation,feedCurrent:true}),true);
  assert.equal(idleEvidence({observation,feedCurrent:true}),false);
  for(const bad of [{feedCurrent:false},{observation:{...observation,phase:'stopped.owner'}},{observation:{...observation,activeItem:'3'}},{observation:{...observation,workload:{pendingQuality:'stale',pending:0}}},{observation:{...observation,workload:{pendingQuality:'current',pending:2}}},{observation:{...observation,quality:{activity:'stale'}}}])
    assert.equal(ambientEvidence({observation,feedCurrent:true,...bad}),false);
  assert.equal(restingEvidence({}),false);
});
