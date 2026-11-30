import test from 'node:test';
import assert from 'node:assert/strict';
import {createAwareness,atlasOpticPose,atlasTravel,eyeFrameAt,createViewBlend} from './awareness.js';

const robots=['pixel','nexus','atlas','aureus'];
const frame={x:800,y:330,xx:1,xy:0,yx:0,yy:1};
const base=Object.freeze({view:'working',tilt:0,gazeX:0,gazeY:0,rightWrist:36,rightGrip:'pen'});
const nib={x:730,y:633,view:'working'};
const input={dtMs:16,base,eyeFrame:frame,target:nib,working:true,cosmetic:false};
const intake={id:'demo-17',kind:'intake',point:{x:290,y:165}};
function steps(a,n,extra={}) { let r; for(let i=0;i<n;i++)r=a.sample({...input,...extra}); return r; }

test('moving targets are projected onto the current local eye axes',()=>{
  const f=eyeFrameAt({a:0,b:2,c:-3,d:0,e:600,f:300},2,5);
  assert.deepEqual(f,{x:585,y:304,xx:0,xy:1,yx:-1,yy:0});
  const a=createAwareness({character:'atlas'});
  const r=steps(a,80,{eyeFrame:f,target:{x:585,y:800}});
  assert.ok(r.pose.gazeX>.9);
  assert.equal(r.pose.gazeY,0);
});

test('Pixel and Sonny follow painted tube travel and pitch down over the review sheet',()=>{
  for(const character of ['pixel','nexus']){
    const a=createAwareness({character});
    const follow=(x,y,contact)=>steps(a,40,{target:{x,y,contact}}).pose;
    const high=follow(100,70,'left'),low=follow(270,465,'left');
    assert.equal(high.viewWeights.left,1);
    assert.ok(high.gazeY<-.65&&high.tilt>6);
    assert.ok(low.gazeY>.5&&low.tilt< -5);
    a.observe({id:'role',kind:'director',point:{x:450,y:64}});
    const tray=follow(890,655,'sheet');
    assert.equal(tray.viewWeights.working,1);
    assert.ok(tray.gazeX>0&&tray.gazeY>.85&&tray.tilt< -7);
    const outlet=follow(1434,110,'right');
    assert.equal(outlet.viewWeights.right,1);
    assert.ok(outlet.gazeX>.9&&outlet.gazeY<-.7&&outlet.tilt< -7);
    assert.deepEqual(a.sample({...input,target:{x:1434,y:110,contact:'right'},reducedMotion:true}).pose,{});
  }
});

test('eyes lead head turns, source priority wins, then eyes reacquire the moving nib for all robots',()=>{
  for(const character of robots){
    const a=createAwareness({character,seed:'replay'});
    const original=steps(a,60);
    assert.ok(original.pose.gazeY>.8);
    assert.equal(a.observe(intake),true);
    assert.equal(a.observe(intake),false);
    assert.equal(a.observe({id:'continuity',kind:'continuity',point:nib}),false);
    const first=steps(a,4);
    assert.equal(first.label,'intake');
    assert.ok(first.pose.gazeX<original.pose.gazeX-.18,character);
    assert.equal(first.pose.viewWeights.working,1,character);
    const turn=steps(a,12);
    assert.ok((turn.pose.viewWeights.working||0)<1);
    assert.ok(Object.values(turn.pose.viewWeights).every(w=>w>=0&&w<=1));
    assert.ok(Math.abs(Object.values(turn.pose.viewWeights).reduce((sum,w)=>sum+w,0)-1)<1e-5);
    assert.equal(steps(a,15).pose.viewWeights.left,1);
    const reacquired=steps(a,72,{target:{...nib,x:870}});
    assert.equal(reacquired.label,null);
    assert.equal(reacquired.pose.viewWeights.working,1);
    assert.ok(reacquired.pose.gazeX>.24 && reacquired.pose.gazeY>.8,character);
    assert.equal(reacquired.penAngle,0);
    assert.deepEqual(Object.keys(reacquired.pose).sort(),['gazeX','gazeY','tilt','viewWeights']);
  }
});

test('Atlas blue lens tracks in side and down views without traversing the stationary opening',()=>{
  for(const view of ['left','right','working','thinking','front']){
    const weights={[view]:1};
    for(let yi=0;yi<=10;yi++)for(let xi=0;xi<=10;xi++){
      const x=(xi-5)/5,y=(yi-5)/5;
      const travel=atlasTravel(weights,x,y);
      assert.ok(Math.abs(travel.x)<=30&&Math.abs(travel.y)<=11);
      // The dark pupil (radius ~12) and an uninterrupted 28 px blue core
      // stay inside the narrower central aperture rectangle x501..641 y321..401.
      assert.ok(571.5+travel.x-28>=501 && 571.5+travel.x+28<=641);
      assert.ok(361.5+travel.y-28>=321 && 361.5+travel.y+28<=401);
    }
    assert.ok(atlasTravel(weights,1,0).x-atlasTravel(weights,-1,0).x>=21);
    assert.ok(atlasTravel(weights,0,1).y-atlasTravel(weights,0,-1).y>=9);
  }
});

test('Atlas expressions use distinct optic poses, keep the gaze readable, and give blink the lid',()=>{
  const expressions=['neutral','focused','curious','happy','concerned','sleepy','surprised','delighted','determined','wake'];
  const front=expressions.map(expression=>atlasOpticPose({expression}));
  assert.equal(new Set(front.map(pose=>JSON.stringify(pose))).size,expressions.length);
  assert.equal(atlasOpticPose({expression:'sleepy'}).lid,'drowsy');
  assert.equal(atlasOpticPose({expression:'sleepy',blink:true}).lid,'closed');
  assert.deepEqual(atlasOpticPose({expression:'unknown'}),front[0]);
  for(const expression of expressions)for(const view of ['front','left','right','working','thinking']){
    const weights={[view]:1};
    assert.ok(atlasOpticPose({weights,expression,gazeX:1}).x-atlasOpticPose({weights,expression,gazeX:-1}).x>=16);
    for(const gazeX of [-1,0,1])for(const gazeY of [-1,0,1])for(const headBob of [0,1]){
      const {x,y,scale}=atlasOpticPose({weights,gazeX,gazeY,expression,headBob});
      assert.ok(Math.abs(x)+28*scale<=69.5);
      assert.ok(Math.abs(y)+28*scale<=39.5+1e-9);
    }
  }
});

test('role attention requires distinct accepted inputs, with short quiet Continuity and explicit consultation',()=>{
  const a=createAwareness({});
  assert.equal(a.observe({kind:'role',point:frame,id:'bad'}),false);
  assert.equal(a.observe({kind:'consultation',point:{},id:'bad'}),false);
  assert.equal(a.observe({kind:'continuity',point:frame,id:'c'}),true);
  assert.equal(steps(a,20).label,'continuity');
  assert.equal(steps(a,20).label,null);
  assert.equal(a.observe({kind:'director',point:frame,id:'d'}),true);
  assert.equal(steps(a,12).label,'director');
  assert.equal(a.observe({kind:'consultation',point:frame,id:'q'}),true);
  assert.equal(steps(a,60).label,'consultation');
  assert.equal(steps(a,60).label,null);
  assert.equal(steps(a,240,{cosmetic:false,working:false}).label,null);
});

test('seeded working cadence is reproducible, distinct across characters and runs, and independent of source events',()=>{
  function trace(character,seed,working){
    const a=createAwareness({character,seed}),timeline=[];
    for(let i=0;i<1200;i++){
      const r=a.sample({...input,working,cosmetic:true,dtMs:50});
      if(r.label||r.pose.blink||r.cue)timeline.push([i,r.label,!!r.pose.blink,r.cue]);
    }
    return {timeline,idleRate:a.idleSeconds(1)};
  }
  const traces=robots.map(robot=>trace(robot,42,true));
  for(const [i,robot] of robots.entries()){
    assert.deepEqual(trace(robot,42,true),traces[i]);
    assert.notDeepEqual(trace(robot,43,true),traces[i]);
    assert.ok(traces[i].timeline.some(([,label])=>['look-up','thinking'].includes(label)));
    assert.ok(traces[i].timeline.some(([,label,blink])=>blink&&!label));
    assert.deepEqual(trace(robot,42,false).timeline,[]);
  }
  assert.equal(new Set(traces.map(t=>JSON.stringify(t))).size,4);
});

test('only a qualified free nib can play with the held pen and the transform settles exactly',()=>{
  const a=createAwareness({character:'pixel',seed:57});
  const pen={cosmetic:true,penClear:true,penHeld:true,penProgress:.25};
  assert.ok(Math.abs(steps(a,1,pen).penAngle)>1);
  for(const flags of [{penHeld:false},{penClear:false},{working:false},{cosmetic:false},
    {penProgress:0},{penProgress:1},{reducedMotion:true}]){
    assert.equal(steps(a,1,{...pen,...flags}).penAngle,0);
  }
});

test('reset and reduced motion discard reactions; long frame gaps cannot replay a sequence',()=>{
  const a=createAwareness({});
  a.observe(intake);
  assert.equal(steps(a,1).label,'intake');
  assert.deepEqual(steps(a,1,{reducedMotion:true}),{pose:{},label:null,penAngle:0,cue:null});
  assert.equal(steps(a,1).label,null);
  a.reset();assert.ok(a.observe(intake));
  assert.equal(steps(a,1,{dtMs:180000}).label,'intake');
  a.reset();assert.equal(steps(a,1).label,null);
});

test('qualified pen window retains the initiating performer and returns to the ordinary grip at either end',()=>{
  const a=createAwareness({character:'pixel',seed:57});
  const b=createAwareness({character:'aureus',seed:57});
  const initiated=a.penAngleAt;
  assert.notEqual(initiated(.25),b.penAngleAt(.25));
  const sample=steps(a,1,{cosmetic:true,penHeld:true,penClear:true,penProgress:.25});
  assert.equal(initiated(.25),sample.penAngle);
  for(const at of [null,NaN,Infinity,-1,0,1,2]) assert.equal(initiated(at),0);
});

test('head blend assigns weight to each registered silhouette and singles out the settled pose',()=>{
  const doc={createElementNS:(_,tag)=>element(tag)};
  function element(tag) {
    const values=new Map();
    return {tag,ownerDocument:doc,children:[],
      getAttribute:name=>values.get(name),setAttribute:(name,value)=>values.set(name,String(value)),
      appendChild(child){this.children.push(child);return child;}};
  }
  const parent=element('g'),defs=element('defs');
  const layers={front:element('g'),left:element('g'),working:element('g')};
  const paint=createViewBlend({defs,parent,layers,id:'head-blend',bounds:{x:-10,y:-10,width:20,height:20}});
  paint({front:.2,left:.3,working:.5},'front');
  const weights=Object.values(layers).map(layer=>Number(layer.getAttribute('opacity')));
  assert.deepEqual(weights,[.2,.3,.5]);
  const filter=defs.children.find(child=>child.tag==='filter');
  const merges=filter.children.filter(child=>child.tag==='feComposite');
  assert.equal(merges.length,2);
  for (const merge of merges) {
    assert.equal(merge.getAttribute('operator'),'arithmetic');
    assert.equal(merge.getAttribute('k2'),'1');
    assert.equal(merge.getAttribute('k3'),'1');
  }
  paint(null,'left');
  assert.deepEqual(Object.values(layers).map(layer=>layer.getAttribute('display')),['none','inline','none']);
  assert.equal(Number(layers.left.getAttribute('opacity')),1);
  const single=parent.children[0].children.find(child=>child.tag==='use');
  assert.equal(single.getAttribute('href'),'#head-blend-left');
  assert.equal(single.getAttribute('display'),'inline');
});
