import assert from 'node:assert/strict';
import {setImmediate as flush} from 'node:timers/promises';
import test from 'node:test';
import {createStudioRuntime} from './test-studio-runtime.mjs';

function deferred() {
  let release;
  const promise=new Promise(resolve=>{release=resolve;});
  return {promise,release};
}

function fixture(initialize=async()=>{}) {
  const started=[],prepared=[],life={},wardrobe={};
  const svg={style:{},getAttribute:()=>null,setAttribute(){},append(){},
    ownerDocument:{createElementNS:()=>({setAttribute(){}})}};
  const runtime=createStudioRuntime({svg,initialize,transport:{speed:1,paused:false},
    time:()=>0,reset(){},prepare:async context=>{prepared.push(context);},setPaused(){},
    snapshot:()=>({character:'pixel',room:'bright',styles:{},life,wardrobe,sound:false}),
    wardrobe(){started.push('country-hat');return true;},
    life(args){started.push(args.kind);return true;}});
  return {api:runtime.api,frame:runtime.frame,afterFrame:runtime.afterFrame,life,wardrobe,started,prepared};
}

for(const command of ['stop','reset']) {
  test(command+' during boot wins over the waiting run and preserves its status',async()=>{
    const boot=deferred(),{api,started}=fixture(()=>boot.promise);
    const pending=api.run('office.coffee');
    const stopped=api.command(command);
    boot.release();
    const result=await pending;
    assert.equal(result.ready,true);
    assert.equal(result.generation,stopped.generation);
    assert.equal(result.phase,stopped.phase);
    assert.equal(result.running,false);
    assert.equal(result.capabilities.capture,false);
    assert.deepEqual(started,[]);
  });
}

test('only the newest pre-boot request is admitted; a rejected choice preserves that generation',async()=>{
  const boot=deferred(),{api,started}=fixture(()=>boot.promise);
  const old=api.run('office.coffee'),current=api.run('office.birthday');
  boot.release();
  await Promise.all([old,current]);
  const playing=api.status();
  assert.equal(playing.activeId,'office.birthday');
  assert.equal(playing.running,true);
  assert.deepEqual(started,['birthday']);
  await assert.rejects(api.run('unknown'),/no independent playback/);
  await assert.rejects(api.run('office.coffee',{captureAtMs:7700,sound:true}),/sound off/);
  await flush();
  assert.equal(api.status().generation,playing.generation);
  assert.equal(api.status().running,true);
});

test('failed story admission clears the capture clock and reports the reason',async()=>{
  const {api,frame,life}=fixture();
  await api.run('office.smoke-break',{captureAtMs:4680});
  life.storyError='The worker cannot reach a required mark.';
  frame(16,16);
  const state=api.status();
  assert.equal(state.running,false);
  assert.equal(state.capture,null);
  assert.equal(state.capabilities.capture,false);
  assert.equal(state.error,life.storyError);
  assert.equal(state.activeId,'office.smoke-break');
});

test('Country rehearsal follows its own clock and surfaces a failed reach',async()=>{
  const {api,frame,afterFrame,wardrobe,started,prepared}=fixture();
  await api.run('office.country-hat',{sound:true,captureAtMs:1600});
  assert.equal(prepared[0].sound,false);
  afterFrame(700);
  assert.equal(api.status().capture.elapsedMs,0);
  Object.assign(wardrobe,{state:'don',owner:'right',elapsedMs:40});
  afterFrame(940);
  wardrobe.elapsedMs=1600;afterFrame(2500);
  assert.equal(api.status().paused,true);
  assert.equal(api.status().capture.elapsedMs,1600);
  assert.equal(api.status().wardrobe.owner,'right');
  assert.deepEqual(started,['country-hat']);
  api.command('resume');
  wardrobe.error='Hat reach unavailable.';frame(2516,16);
  assert.equal(api.status().error,wardrobe.error);
  assert.equal(api.status().running,false);
  assert.equal(api.status().capture,null);
});

test('one desk-pop capture origin survives the foreground release and the board retraction',async()=>{
  const {api,frame,afterFrame,life}=fixture();
  await api.run('office.desk-pop',{captureAtMs:1880});
  const start=340.5,shot={id:'one',start,variant:2,stage:'raising',elapsedMs:0,fired:false};
  const board=(phase,visible)=>({phase,visible,count:1,started:start+1850,holdUntil:start+12650});
  Object.assign(life,{shot,foreground:'desk-pop',scoreboard:board('absent',false),deskPops:0});
  afterFrame(start);
  Object.assign(shot,{fired:true,shotTime:start+1850,shotElapsedMs:1850,stage:'flash',elapsedMs:1880});
  Object.assign(life,{scoreboard:board('descending',true),deskPops:1});frame(start+1880,16);afterFrame(start+1880);
  assert.equal(api.status().paused,true);assert.equal(api.status().deskPop.witness.count,1);
  api.command('capture-next',5000);
  Object.assign(life,{shot:null,foreground:null,scoreboard:board('holding',true)});
  frame(start+5000,16);afterFrame(start+5000);
  assert.equal(api.status().running,true);assert.equal(api.status().capture.elapsedMs,5000);
  assert.equal(api.status().deskPop.shot,null);assert.equal(api.status().deskPop.witness.id,'one');
  api.command('capture-next',13800);life.scoreboard=board('retracting',true);
  frame(start+13000,16);afterFrame(start+13000);
  life.scoreboard=board('absent',false);frame(start+13500,16);afterFrame(start+13500);
  assert.equal(api.status().running,true);assert.equal(api.status().paused,false);
  frame(start+13800,16);afterFrame(start+13800);
  assert.equal(api.status().capture.elapsedMs,13800);assert.equal(api.status().paused,true);
  assert.equal(api.status().deskPop.scoreboard.visible,false);
  api.command('resume');frame(start+13816,16);afterFrame(start+13816);
  assert.equal(api.status().running,false);
  api.command('reset');assert.equal(api.status().deskPop,null);
});

test('a canceled foreground cannot manufacture a stowed-board capture',async()=>{
  const {api,frame,afterFrame,life}=fixture();
  await api.run('office.desk-pop',{captureAtMs:13800});
  Object.assign(life,{foreground:'desk-pop',shot:{start:100,id:'canceled',stage:'raising',fired:false},
    scoreboard:{phase:'absent',visible:false},deskPops:0});
  frame(120,20);afterFrame(120);life.shot=null;life.foreground=null;frame(200,16);
  assert.equal(api.status().running,false);assert.ok(api.status().error.includes('interrupted'));
  assert.equal(api.status().capabilities.capture,false);assert.equal(api.status().capture,null);
});
