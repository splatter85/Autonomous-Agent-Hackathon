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
  const started=[];
  const svg={style:{},getAttribute:()=>null,setAttribute(){},append(){},
    ownerDocument:{createElementNS:()=>({setAttribute(){}})}};
  const runtime=createStudioRuntime({svg,initialize,transport:{speed:1,paused:false},
    time:()=>0,reset(){},prepare:async()=>{},setPaused(){},
    snapshot:()=>({character:'pixel',room:'bright',styles:{},life:{},sound:false}),
    life(args){started.push(args.kind);return true;}});
  return {api:runtime.api,started};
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
