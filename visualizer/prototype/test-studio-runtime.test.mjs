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
