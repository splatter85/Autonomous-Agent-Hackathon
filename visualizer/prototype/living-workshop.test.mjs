import test from 'node:test';
import assert from 'node:assert/strict';
import {atlasPartyHatElbow,birthdayRetirementOpacity,coffeeCupFrame,coffeePlacement,coffeeRetirementPose,createLifePolicy,partyConfettiFrame,partyPopperAtGrip,partyPopperFrame} from './living-workshop.mjs';
import {OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
import {pixelContact} from './motion.js';

const calm={enabled:true,reduced:false,hidden:false,paused:false,stopped:false,fresh:true,pressure:0,busy:false,handsFree:true,character:'pixel',room:'bright',scope:'fixture'};
test('Atlas party hat opens its elbow through the raised reach, not at the desk',()=>{
 assert.equal(atlasPartyHatElbow(0),0);
 assert.equal(atlasPartyHatElbow(.12),0);
 assert.ok(atlasPartyHatElbow(.28)>0&&atlasPartyHatElbow(.28)<.5);
 assert.ok(atlasPartyHatElbow(.4)>.5&&atlasPartyHatElbow(.4)<1);
 assert.equal(atlasPartyHatElbow(.55),1);
 assert.equal(atlasPartyHatElbow(1),1);
});
test('coffee colleagues reach the taller copier ledges without stretching or stepping abruptly',()=>{
 for(const [i,shoulderX,shoulderY,wristSign] of [[0,23,-83,1],[1,-29,-80,-1]]){
  const entry=coffeePlacement(0,i),atLedge=coffeePlacement(.5,i),exit=coffeePlacement(1,i);
  assert.equal(entry.y,exit.y);assert.equal(entry.x,exit.x);
  assert.ok(i===0?entry.x<=-175:entry.x>=1536+175,'whole actor clears the stage before removal');
  assert.equal(atLedge.settled,true);assert.equal(atLedge.y,OFFICE_AISLE_FLOOR_Y);assert.equal(entry.y,atLedge.y);
  assert.ok(i===0?atLedge.hand.x>atLedge.x:atLedge.hand.x<atLedge.x);
  assert.equal(coffeePlacement(.15,i).settled,false);
  assert.equal(coffeePlacement(.84,i).settled,false);
  assert.ok(Math.abs(coffeePlacement(.1601,i).y-coffeePlacement(.1599,i).y)<.01);
  assert.ok(Math.abs(coffeePlacement(.8301,i).y-coffeePlacement(.8299,i).y)<.01);
  const a=-atLedge.angle*Math.PI/180;
  const dx=(atLedge.hand.x-atLedge.x)/atLedge.scale,dy=(atLedge.hand.y-atLedge.y)/atLedge.scale;
  const handX=dx*Math.cos(a)-dy*Math.sin(a),handY=dx*Math.sin(a)+dy*Math.cos(a);
  assert.ok(Math.hypot(handX-wristSign*3-shoulderX,handY-1-shoulderY)<60,
    'wrist must stay inside the two 30-unit articulated arm segments');
 }
});
test('each coffee mug stays visibly below shoulder through carry and the entire short nod',()=>{
 for(const [i,sx,sy,sign] of [[0,-23,-83,-1],[1,29,-80,1]]){
  let prior=null,high=0,tilted=0;
  for(let k=0;k<=1000;k++){
   const t=k/1000,{hand,lift,side,headTilt}=coffeeCupFrame(t,i),{angle}=coffeePlacement(t,i);
   assert.equal(side,i?'right':'left');
   assert.ok(Math.abs(headTilt)<=6);
   const cupTurn=lift*6*Math.PI/180,bodyTurn=angle*Math.PI/180;
   for(const x of [-22,7])for(const y of [-12,10]){
    const cx=hand.x+sign*(x*Math.cos(cupTurn)-y*Math.sin(cupTurn)),cy=hand.y+x*Math.sin(cupTurn)+y*Math.cos(cupTurn);
    const relativeY=(cx-sx)*Math.sin(bodyTurn)+(cy-sy)*Math.cos(bodyTurn);
    assert.ok(relativeY>1,'rim must not climb up to the shoulder');
   }
   if(prior)assert.ok(Math.hypot(prior.x-hand.x,prior.y-hand.y)<.45);
   prior=hand;
   if(lift>.98)high++;
   if(lift>.05)tilted++;
  }
  assert.ok(high>7&&high<21,'held nod lasts less than half a second');
  assert.ok(tilted<60,'rising, nodding, returning is a short beat');
 }
});
test('retiring coffee colleagues release the support hand but take the cup with them',()=>{
 for(const index of [0,1]){
  const cup=coffeeCupFrame(index?.542:.322,index);
  const near={side:index?'left':'right',mode:'grip',hand:{x:18,y:-100}};
  const rest={x:22,y:-40},state={cup,near,index};
  assert.deepEqual(coffeeRetirementPose(state,rest,0),{cup,near,release:0});
  const mid=coffeeRetirementPose(state,rest,180);
  assert.ok(mid.near.hand.y>-100&&mid.near.hand.y<-40);
  assert.equal(mid.cup.side,cup.side);
  assert.ok(mid.cup.lift<cup.lift&&mid.cup.lift>0);
  const clear=coffeeRetirementPose(state,rest,600);
  assert.deepEqual(clear.near,{side:near.side,mode:'relax',hand:rest});
  assert.deepEqual(clear.cup,coffeeCupFrame(0,index));
 }
});
test('a retired party gradually clears its physical fixtures and then owns no residual props',()=>{
 assert.equal(birthdayRetirementOpacity(0),1);
 assert.ok(birthdayRetirementOpacity(128)>.6);
 assert.ok(birthdayRetirementOpacity(300)<.5);
 assert.equal(birthdayRetirementOpacity(480),0);
 assert.equal(birthdayRetirementOpacity(600),0);
});
test('one actual render trigger counts one fictional desk pop, duplicates are quiet',()=>{
 const p=createLifePolicy();p.step(0,calm);assert.equal(p.request('desk-pop','one',{preview:true}),true);
 p.step(0,calm);assert.equal(p.step(1849,calm).deskPops,0);assert.equal(p.recordDeskPop('one'),null);
 assert.equal(p.step(1850,calm).deskPops,0,'time alone never counts');
 assert.equal(p.recordDeskPop('wrong'),null);assert.equal(p.recordDeskPop('one'),1);assert.equal(p.recordDeskPop('one'),null);
 assert.equal(p.request('desk-pop','one',{preview:true}),false);assert.equal(p.step(3999,calm).deskPops,1);
 assert.equal(p.step(4500,calm).foreground,null);assert.equal(p.snapshot().pending,null);
});
test('work and hand ownership cancel a gesture before the gag',()=>{
 for(const block of [{busy:true},{handsFree:false},{hidden:true},{paused:true},{reduced:true},{stopped:true},{fresh:false}]){
  const p=createLifePolicy();p.step(0,calm);p.request('desk-pop','one',{preview:true});p.step(0,calm);
  assert.equal(p.step(1400,{...calm,...block}).foreground,null);assert.equal(p.step(5000,calm).deskPops,0);
 }
});
test('birthday is a finite scene and every interrupted phase clears owned scenes',()=>{
 for(const fraction of [.05,.15,.25,.45,.74,.86,.97]){
  const p=createLifePolicy();p.step(0,calm);p.request('birthday','party',{preview:true});p.step(0,calm);
  assert.equal(p.step(42000*fraction,calm).background.kind,'birthday');
  assert.equal(p.step(42000*fraction+1,{...calm,room:'study'}).background,null);
  assert.equal(p.step(42000*fraction+2,calm).background,null);
 }
 const p=createLifePolicy();p.step(0,calm);p.request('birthday','party',{preview:true});p.step(0,calm);assert.equal(p.step(42000,calm).background,null);
});
test('pressure suppresses optional life and never creates operational fields',()=>{
 const p=createLifePolicy();p.step(0,calm);p.request('coffee','coffee',{preview:true});p.step(0,calm);
 const high=p.step(1000,{...calm,pressure:1,busy:true,handsFree:false});assert.equal(high.background,null);assert.equal(high.pace,1.15);
 for(const key of ['completed','received','reviews','activeItem','pending'])assert.equal(key in high,false);
 assert.equal(p.step(200000,{...calm,pressure:1}).background,null);
});
test('Aureus suppresses face reactions; saved/stale context is quiet',()=>{
 const p=createLifePolicy();p.step(0,{...calm,character:'aureus'});p.request('arrival','a');
 assert.equal(p.step(20,{...calm,character:'aureus'}).reaction,null);
 assert.equal(p.step(40,{...calm,fresh:false}).reaction,null);
});
test('ordinary opportunities are sparse with no catch-up after hiding',()=>{
 const p=createLifePolicy();assert.equal(p.step(44000,calm).background,null);assert.ok(p.step(45000,calm).background);
 p.step(46000,{...calm,hidden:true});assert.equal(p.step(100000, {...calm,hidden:true}).background,null);
 assert.equal(p.step(100001,calm).background,null);assert.equal(p.step(144999,calm).background,null);
});
test('safe wait does not take a Worker hand and pending decorative requests expire',()=>{
 const p=createLifePolicy();p.step(0,calm);p.request('completion','done');
 assert.equal(p.step(1,{...calm,busy:true}).foreground,null);assert.equal(p.step(45001,{...calm,busy:true}).foreground,null);
 assert.equal(p.snapshot().pending,null);
});
test('arrival reactions interrupt celebrations and defer queued office life',()=>{
 const p=createLifePolicy();p.step(0,calm);p.request('hat','hat',{preview:true});assert.equal(p.step(0,calm).foreground.kind,'hat');
 p.request('coffee','coffee',{preview:true});p.request('arrival','new-work');
 const arrived=p.step(1,{...calm,busy:true,handsFree:false,pressure:.25});
 assert.equal(arrived.foreground,null);assert.equal(arrived.background,null);assert.equal(arrived.reaction.kind,'arrival');
 assert.equal(p.step(1300,calm).background.kind,'coffee');
});
test('natural ambient endings preserve the randomized quiet interval',()=>{
 const p=createLifePolicy({seed:14741});assert.equal(p.step(45000,calm).background.kind,'coffee');
 assert.equal(p.step(68000,calm).background,null);assert.equal(p.step(113001,calm).background,null);
});

test('expired or canceled desk pops cannot be committed; admitted variants vary',()=>{
 const p=createLifePolicy();p.step(0,calm);p.request('desk-pop','old',{preview:true});const first=p.step(0,calm).foreground.variant;
 p.step(4100,calm);assert.equal(p.recordDeskPop('old'),null);assert.equal(p.snapshot().deskPops,0);
 p.request('desk-pop','next',{preview:true});const second=p.step(4100,calm).foreground.variant;assert.notEqual(first,second);
 p.step(5950,calm);p.cancel();assert.equal(p.recordDeskPop('next'),null);
 p.request('desk-pop','visible',{preview:true});p.step(6000,calm);p.step(7850,calm);assert.equal(p.recordDeskPop('visible'),1);
 p.cancel();assert.equal(p.snapshot().deskPops,1);p.resetDeskPops();assert.equal(p.snapshot().deskPops,0);
});

test('party confetti starts together at the rim and spreads along distinct paper flights',()=>{
 assert.equal(partyConfettiFrame(.399),null);
 const released=partyConfettiFrame(.4),airborne=partyConfettiFrame(.6);
 assert.equal(released.pieces.length,12);
 assert.ok(released.pieces.every(({x,y})=>x===0&&y===0));
 const airborneLeft=airborne.pieces.filter(piece=>piece.x<0),airborneRight=airborne.pieces.filter(piece=>piece.x>0);
 assert.equal(airborneLeft.length,5);
 assert.equal(airborneRight.length,7);
 assert.ok(airborne.pieces.every(piece=>piece.y<0&&piece.scaleY>=.4&&piece.scaleY<=1));
 assert.equal(new Set(airborne.pieces.map(piece=>piece.angle)).size,12);
});

test('party popper transfers at the exact desktop coordinate only after the fingers close',()=>{
 for(const [t,from,to] of [[.16,'desk','hand'],[.82,'hand','desk']]){
  const a=partyPopperFrame(t-.0001),b=partyPopperFrame(t),c=partyPopperFrame(t+.0001);
  assert.deepEqual([a.owner,b.owner,c.owner],[from,to,to]);
  for(const frame of [a,b,c]){
   assert.ok(frame.pose.rightGripAmount>.99999);
   const hand=partyPopperAtGrip(pixelContact(frame.pose,'right'));
   assert.ok(Math.hypot(hand.x-frame.placement.x,hand.y-frame.placement.y)<.0001);
   assert.ok(Math.abs(hand.rotation-frame.placement.rotation)<.0001);
  }
 }
 assert.equal(partyPopperFrame(.115).pose.rightGrip,'open');
 assert.equal(partyPopperFrame(.14).pose.rightGrip,'popper','not the broad carrier grip');
 assert.equal(partyPopperFrame(.14).owner,'desk','fingers close before lifting');
 assert.equal(partyPopperFrame(.85).pose.rightGrip,'popper','ease pressure off the planted tube before withdrawing');
 assert.equal(partyPopperFrame(.87).pose.rightGrip,'open');
 assert.equal(partyPopperFrame(1),null);
});

test('party popper tilts with a real fist, clears the countertop, and recoils after release',()=>{
 const setup=partyPopperFrame(.16),raised=partyPopperFrame(.4),kick=partyPopperFrame(.418);
 const planted=partyPopperAtGrip(pixelContact(setup.pose,'right'));
 const firing=partyPopperAtGrip(pixelContact(raised.pose,'right'));
 const rebound=partyPopperAtGrip(pixelContact(kick.pose,'right'));
 assert.ok(Math.abs(raised.pose.rightWrist)<=10,'the raised hand stays nearly aligned to its wrist socket');
 assert.ok(raised.pose.rightElbow>45,'the forearm, not a bent wrist, carries the lifted angle');
 assert.ok(Math.abs(planted.rotation)<.01,'the tube stands on the desktop');
 assert.ok(firing.y<planted.y-60&&firing.rotation>=10&&firing.rotation<=22,'held popper aims upward and away from the face');
 assert.ok(rebound.y>firing.y&&rebound.y-firing.y<8);
 for(const grip of [{x:901,y:485,angle:-28},{x:938,y:468,angle:-12},{x:940,y:460,angle:15}]){
  const art=partyPopperAtGrip(grip);
  assert.ok(Math.abs(art.rotation-(grip.angle+40))<.000001);
  assert.deepEqual([art.x,art.y],[grip.x,grip.y]);
 }
});

test('party popper anticipates and withdraws visibly without moving the desk contact',()=>{
 const braced=partyPopperFrame(.365), release=partyPopperFrame(.4), returning=partyPopperFrame(.915);
 const joint=frame=>partyPopperAtGrip(pixelContact(frame.pose,'right'));
 assert.ok(joint(braced).rotation<joint(release).rotation-5,'brace rotates distinct from the release');
 assert.equal(joint(returning).scale,1);
 assert.equal(returning.pose.rightGrip,'open');
 assert.equal(returning.owner,'desk');
 const clear=joint(returning), foot=returning.placement;
 assert.ok(clear.y<foot.y-7,'open hand clears the rim before returning to rest');
 assert.deepEqual(foot,release.placement,'desktop point is invariant while the hand is away');
});

test('party confetti falls and fades all the way out before the hand routine completes',()=>{
 const airborne=partyConfettiFrame(.60),falling=partyConfettiFrame(.81),end=partyConfettiFrame(.9199);
 assert.equal(airborne.opacity,1);
 assert.ok(falling.opacity<airborne.opacity&&falling.opacity>end.opacity);
 assert.ok(end.opacity<.001);
 assert.ok(falling.pieces.every(({y},i)=>y>airborne.pieces[i].y));
 assert.equal(partyConfettiFrame(.92),null);
 assert.equal(partyConfettiFrame(1),null);
 assert.equal(partyConfettiFrame(NaN),null);
});

test('the blower inlet docks at the lips while the palm stays to camera right',async()=>{
 const {blowerMouthGrip}=await import('./living-workshop.mjs');
 for(const name of ['nexus','aureus']){
  const mouth={x:777.25,y:247.75};
  const grip=blowerMouthGrip(name,mouth);
  assert.equal(grip.x-52,mouth.x);assert.equal(grip.y,mouth.y);
  assert.ok(grip.angle>45&&grip.angle<90);
  assert.deepEqual(blowerMouthGrip(name,{x:mouth.x+20,y:mouth.y-15}),{x:grip.x+20,y:grip.y-15,angle:grip.angle});
  for(const point of [null,{x:NaN,y:233},{x:777,y:Infinity}])assert.equal(blowerMouthGrip(name,point),null);
 }
 for(const name of ['pixel','atlas','unknown'])assert.equal(blowerMouthGrip(name,{x:777,y:247}),null);
});

test('both head-prop gestures release ownership to incoming work',()=>{
 for(const [kind,ms] of [['hat',3200],['blower',1900]]){
  const p=createLifePolicy();p.step(0,calm);
  assert.equal(p.request(kind,kind,{preview:true}),true);p.step(0,calm);
  assert.equal(p.step(ms,calm).foreground.kind,kind);
  p.request('arrival',kind+'-work');
  assert.equal(p.step(ms+1,{...calm,busy:true,handsFree:false}).foreground,null);
  assert.equal(p.step(ms+20,calm).foreground,null,'canceled head prop does not remount');
 }
});
