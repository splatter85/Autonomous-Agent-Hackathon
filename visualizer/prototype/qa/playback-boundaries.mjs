import assert from 'node:assert/strict';

/** Exercise the production listeners using the choreography fixture's controllable clock and image decoder. */
export async function checkPlaybackBoundaries({app,control,click,start,tick,media,imageDecodes}) {
  async function until(test,label) {
    for(let i=0;i<4000;i++){
      if(test())return;
      await tick();
    }
    throw Error('Timed out waiting for '+label+' during '+app.getMotion().phase);
  }
  function check(id,value) {
    const element=control(id);
    element.checked=value;element.dispatchEvent(new Event('change'));
  }
  function choose(kind,name) {
    const button=document.querySelectorAll('[data-'+kind+']').find(b=>b.dataset[kind]===name);
    button.dispatchEvent(new Event('click'));
  }
  function deferAsset(file) {
    let fulfill,reject,started=false;
    const promise=new Promise((yes,no)=>{fulfill=yes;reject=no;});
    imageDecodes.set(file,()=>{started=true;return promise;});
    return {
      started:()=>started,
      settle(ok){imageDecodes.delete(file);if(ok)fulfill();else reject(Error('Fixture image unavailable'));}
    };
  }
  const fallback=control('media-fallback');
  const state=()=>app.getState(),motion=()=>app.getMotion();

  control('long-work').checked=true;
  start('local',false);
  await until(()=>state().phase==='working','active paper');
  const interrupted=state().activeItem;
  click('demo-director');click('demo-intake');await tick();
  assert.equal(app.getSensory().behavior,'consultation');
  check('working-personality',false);await tick();
  assert.equal(state().director,true);
  assert.equal(app.getSensory().behavior,'consultation','Changing personality discarded a sourced reaction');
  check('working-personality',true);
  await until(()=>state().queued.length===1&&!!motion().held.pen,'queued assignment and held pen');
  const queued=state().queued;
  click('stop-cycle');
  control('outcome').value='review';check('reduced-motion',true);click('play-cycle');
  assert.equal(state().activeItem,null);
  assert.equal(control('demo-intake').disabled,true);
  await until(()=>!motion().busy,'review-only restart');
  assert.deepEqual(state().queued,queued);
  assert.equal(state().reviews.length,1);
  assert.equal(state().completed.length,0);
  assert.ok(state().history.some(e=>e.type==='sample.interrupted'&&e.item===interrupted));

  control('long-work').checked=false;
  start('local',false);
  await until(()=>Math.abs(app.getSensory().cosmeticPenAngle)>2,'lifted pen');
  click('pause-cycle');
  const frozen=motion().props.pen,grip=app.getAnchors().rightGrip;
  const epoch=app.sound.snapshot().epoch,owner=state().activeItem;
  const cast=deferAsset('aureus-parts.png'),room=deferAsset('study-registered.png');
  choose('character','aureus');choose('room','study');
  await until(()=>cast.started()&&room.started(),'pending appearance');
  assert.equal(motion().character,'pixel');assert.equal(motion().room,'bright');
  cast.settle(false);room.settle(false);
  await until(()=>fallback.textContent.includes('Aureus')&&fallback.textContent.includes('Teal study'),'independent failures');
  choose('character','aureus');
  await until(()=>motion().character==='aureus','same-choice cast retry');
  assert.equal(fallback.hidden,false);assert.match(fallback.textContent,/Teal study/);assert.doesNotMatch(fallback.textContent,/Aureus/);
  choose('room','study');await until(()=>motion().room==='study','same-choice room retry');
  assert.equal(fallback.hidden,true);

  const stale=deferAsset('nexus-parts.png');
  choose('character','nexus');await until(stale.started,'older cast request');
  choose('character','atlas');await until(()=>motion().character==='atlas','newer cast request');
  stale.settle(false);await tick();
  assert.equal(fallback.hidden,true);assert.equal(motion().character,'atlas');
  assert.deepEqual(motion().props.pen,frozen);
  assert.deepEqual(app.getAnchors().rightGrip,grip);
  assert.equal(motion().paused,true);
  const lateRoom=deferAsset('bright-room-intake-role-panels.jpeg');
  choose('room','bright');await until(lateRoom.started,'older room request');
  choose('room','study');lateRoom.settle(true);await tick();
  assert.equal(motion().room,'study');

  check('reduced-motion',true);await tick();
  assert.deepEqual(motion().props.pen,frozen);assert.equal(motion().paused,true);
  document.hidden=true;document.dispatchEvent(new Event('visibilitychange'));
  click('pause-cycle');
  for(const value of [false,true]){
    media.matches=value;media.dispatchEvent(Object.assign(new Event('change'),{matches:value}));
    await tick();assert.deepEqual(motion().props.pen,frozen);
    assert.equal(state().activeItem,owner);assert.equal(motion().busy,true);
  }
  document.hidden=false;document.dispatchEvent(new Event('visibilitychange'));
  await until(()=>!motion().busy,'reduced mode completion');
  assert.equal(app.sound.snapshot().epoch,epoch);
  assert.deepEqual(state().completed,[owner]);assert.deepEqual(state().received,[owner]);
  assert.deepEqual(motion().held,{});
  console.log('Stop-to-review, personality, atomic artwork retry, frozen pen and hot motion preferences passed.');
}
