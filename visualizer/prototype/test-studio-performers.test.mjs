import test from 'node:test';
import assert from 'node:assert/strict';
import {createStudioPerformers} from './test-studio-performers.mjs';
import {createIdlePerformance} from './c18-idle.mjs';
import {createAwareness} from './awareness.js';
import {SCENE_ANCHORS} from './scene.js';
import {idlePose} from './personality.js';

function fixture(character='pixel') {
  const phases=[], poses=[], cues=[], pen=[];
  const context={character,time:7000,pose:{view:'front',tilt:0},neck:{x:768,y:425},
    eyeFrame:{x:768,y:405,xx:1,xy:0,yx:0,yy:1}};
  const idlePerformance=createIdlePerformance({scene:{deskPropsLayer:{},placeProp(){}},
    restingPen:SCENE_ANCHORS.restingPen,putPen:value=>pen.push(value),onCue:event=>cues.push(event.cue)});
  const performer=createStudioPerformers({idlePerformance,getContext:()=>context,onPose:p=>poses.push(p),
    onPhase:p=>phases.push(p),onCue:name=>cues.push(name)});
  function advance(ms) {
    for (let elapsed=0;elapsed<ms;elapsed+=20) {
      context.time+=20;
      if (!performer.frame(context.time,20)) return false;
    }
    return true;
  }
  return {performer,context,phases,poses,cues,pen,idlePerformance,advance};
}
const cast=['pixel','nexus','atlas','aureus'];

test('sleep and each wake select the corresponding canonical pass for every worker', () => {
  for (const character of cast) {
    const f=fixture(character);
    f.performer.start('idle',{kind:'sleep'});
    f.advance(40);
    assert.equal(f.poses.at(-1).blink,true,character);
    f.performer.clear();
    for (const [wake,cue] of [['spontaneous','wake-soft'],['alarm','wake-alarm'],['bird','wake-bird']]) {
      f.cues.length=0;
      f.performer.start('idle',{kind:'wake',wake});
      f.advance(3800);
      assert.deepEqual(f.cues,[cue],character+' '+wake);
      assert.deepEqual(f.poses.at(-1),{});
      assert.equal(f.performer.frame(f.context.time,0),false);
    }
  }
});

test('patient, fidget, relax and doze use the existing cast-specific pose samples', () => {
  for (const [index,character] of cast.entries()) {
    const relax=[19,26,23,22][index],doze=[74,88,67,99][index];
    for (const [kind,offset] of [['patient',2],['fidget',4],['relax',relax],['doze',doze]]) {
      const f=fixture(character);
      f.performer.start('idle',{kind});
      f.advance(300);
      const expected=idlePose({character,eligible:true,reducedMotion:false,elapsedSeconds:offset+.3});
      for (const key of ['blink','gazeY','recline']) {
        if (expected.pose[key]!==undefined) assert.equal(f.poses.at(-1)[key],expected.pose[key],character+'/'+kind+'/'+key);
      }
      f.performer.clear();
      assert.deepEqual(f.poses.at(-1),{});
    }
  }
});

test('clear and replacement return the canonical idle pen and release the overlay', () => {
  const f=fixture('pixel');
  f.performer.start('idle',{kind:'pen'});
  f.advance(2600);
  assert.equal(f.idlePerformance.ownsPen,true);
  f.performer.start('awareness',{kind:'consultation'});
  assert.equal(f.idlePerformance.ownsPen,false);
  assert.equal(f.pen.at(-1).x,SCENE_ANCHORS.restingPen.x);
  f.performer.clear();
  assert.deepEqual(f.poses.at(-1),{});
  assert.equal(f.performer.frame(f.context.time,0),false);
});

test('the completion frame owns overlay restoration exactly once', () => {
  const f=fixture();
  f.performer.start('idle',{kind:'patient'});
  assert.equal(f.performer.frame(f.context.time+2000,20),true);
  assert.deepEqual(f.poses.at(-1),{});
  assert.equal(f.performer.frame(f.context.time+2020,20),false);
  const previous=f.poses.length;
  f.performer.clear();
  assert.equal(f.poses.length,previous);
});

test('role and receipt rehearsal traces match the canonical registered targets', () => {
  for (const kind of ['intake','director','consultation','continuity']) {
    const f=fixture();
    const sampler=createAwareness({character:'pixel',seed:0});
    sampler.observe({id:'reference',kind,point:SCENE_ANCHORS[kind==='consultation'?'director':kind]});
    f.performer.start('awareness',{kind});
    for (let i=0;i<6;i++) {
      const expected=sampler.sample({base:f.context.pose,eyeFrame:f.context.eyeFrame,dtMs:20,working:false,cosmetic:true});
      f.advance(20);
      assert.deepEqual(f.poses.at(-1),expected.pose,kind);
    }
    assert.deepEqual(f.cues,[]);
  }
});

test('natural awareness pre-roll lands on a real beat for all four workers', () => {
  for (const character of cast) {
    for (const kind of ['look-up','thinking']) {
      const f=fixture(character);
      f.performer.start('awareness',{kind});
      f.advance(3400);
      assert.deepEqual(f.cues,kind==='thinking'?['hum']:[],character+'/'+kind);
      assert.ok(f.poses.some(p=>Math.abs(p.gazeX??0)>.1),character+'/'+kind);
      assert.ok(f.poses.some(p=>(p.gazeY??0)<-.4),character+'/'+kind);
      assert.ok(f.phases.some(p=>p.includes('Returning to rest')));
      assert.deepEqual(f.poses.at(-1),{});
    }
  }
});

test('unsupported cuts fail without displacing a supported active preview', () => {
  const f=fixture('aureus');
  f.performer.start('idle',{kind:'patient'});
  assert.throws(()=>f.performer.start('idle',{kind:'chin'}),/C-3PO/);
  assert.throws(()=>f.performer.start('idle',{kind:'wake',wake:'fictional'}),/wake/);
  assert.throws(()=>f.performer.start('awareness',{kind:'pen-adjust'}),/held pen/);
  assert.throws(()=>f.performer.start('awareness',{kind:'fictional'}),/attention/);
  assert.equal(f.advance(80),true);
});

test('hand-supported rest uses the active rig’s registered neck and contact solver', () => {
  const registrations={pixel:[768,434],nexus:[770,281],atlas:[770,473]};
  for (const [character,[x,y]] of Object.entries(registrations)) {
    const f=fixture(character);
    f.context.neck={x,y};
    f.context.resolveContact=(_side,contact)=>({contact,error:0});
    f.performer.start('idle',{kind:'chin'});
    f.advance(2300);
    const label=character==='atlas'?'Resting against one hand':'Chin in hand';
    assert.ok(f.phases.some(p=>p.includes(label)),character);
    if (character==='nexus') assert.deepEqual(f.poses.at(-1).rightContact,{x:x+30,y:y-6,angle:145});
  }
});
