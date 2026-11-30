import test from 'node:test';
import assert from 'node:assert/strict';
import {createLifePolicy,partyConfettiFrame} from './living-workshop.mjs';

const calm={enabled:true,reduced:false,hidden:false,paused:false,stopped:false,fresh:true,pressure:0,busy:false,handsFree:true,character:'pixel',room:'bright',scope:'fixture'};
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
