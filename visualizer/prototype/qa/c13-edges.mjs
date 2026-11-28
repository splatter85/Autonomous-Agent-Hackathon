import assert from 'node:assert/strict';

/** Browser regressions for interrupted work, decoded appearance transactions and in-flight motion settings. */
export async function repairEdges({openTab,resultFile,version}){
  const rows=[];
  const click=(tab,selector)=>tab.js('document.querySelector('+JSON.stringify(selector)+').click()',true);
  const completed=tab=>tab.poll('!pixelPreview.getMotion().busy',30000);
  async function run(name,options,check){
    const row={name,startUTC:new Date().toISOString()};
    let tab;
    try{
      tab=await openTab(options);
      row.evidence=await check(tab);assert.deepEqual(tab.errors,[]);row.pass=true;
    }catch(error){row.pass=false;row.finding=error.message;}
    finally{if(tab)await tab.close();}
    rows.push(row);
    console.log('Playback edge',row.pass?'PASS':'FINDING',name);
    await resultFile('c13-playback-edges.json',{browser:version,rows});
  }
  await run('Stop then Play retains an existing review and queued intake, and a cosmetic toggle preserves consultation',{},async t=>{
    await t.js("avQA.select({robot:'atlas',room:'bright',outcome:'review',reduced:true})");
    await click(t,'#play-cycle');await completed(t);
    const priorReviews=await t.js('pixelPreview.getState().reviews');
    assert.equal(priorReviews.length,1);
    await t.js(`document.querySelector('#reduced-motion').click();document.querySelector('#long-work').checked=true;
      document.querySelector('#outcome').value='local';document.querySelector('#play-cycle').click();`);
    await t.poll("pixelPreview.getState().phase==='working'",30000);
    const consultation=await t.js(`(async()=>{
      document.querySelector('#demo-director').click();
      await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame);
      const before=pixelPreview.getSensory().behavior;
      document.querySelector('#working-personality').click();
      await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame);
      const after=pixelPreview.getSensory().behavior,active=pixelPreview.getState().director;
      document.querySelector('#demo-intake').click();
      return {before,after,active};
    })()`);
    assert.deepEqual(consultation,{before:'consultation',after:'consultation',active:true});
    await t.poll('pixelPreview.getState().queued.length===1&&!!pixelPreview.getMotion().held.pen',30000);
    const before=await t.js('pixelPreview.getState()');
    await click(t,'#stop-cycle');
    const next=await t.js(`document.querySelector('#reduced-motion').click();document.querySelector('#outcome').value='review';
      document.querySelector('#play-cycle').click();
      ({active:pixelPreview.getState().activeItem,intakeDisabled:document.querySelector('#demo-intake').disabled})`);
    assert.deepEqual(next,{active:null,intakeDisabled:true});
    await completed(t);
    const after=await t.js('pixelPreview.getState()');
    for(const key of ['queued','completed','dispatched','delivered','departures'])assert.deepEqual(after[key],before[key],key);
    assert.equal(after.reviews.length,2);assert.deepEqual(after.reviews.slice(0,1),priorReviews);
    assert.deepEqual(after.received.slice(0,-1),before.received);
    const newItem=after.received.at(-1),newReview=after.reviews.at(-1);
    assert.ok(!before.received.includes(newItem));assert.ok(!priorReviews.includes(newReview));
    assert.deepEqual(after.history.filter(e=>e.type==='review.open'&&e.item===newItem).map(e=>e.reviewId),[newReview]);
    assert.ok(after.history.some(e=>e.type==='sample.interrupted'&&e.item===before.activeItem));
    return {consultation,interrupted:before.activeItem,retainedQueue:after.queued,reviews:after.reviews,received:after.received,newItem,newReview,
      completed:after.completed,dispatched:after.dispatched,delivered:after.delivered,departures:after.departures};
  });
  await run('paused cast swap keeps the lifted pen frozen, then resumes the same job with reduced motion',{},async t=>{
    await t.js("avQA.select({robot:'pixel',room:'bright',outcome:'local',reduced:false})");
    const frozen=await t.js(`(async()=>{
      const p=pixelPreview;document.querySelector('#play-cycle').click();
      const end=performance.now()+35000;
      do{
        await new Promise(requestAnimationFrame);
        if(p.getMotion().held.pen&&Math.abs(p.getSensory().cosmeticPenAngle)>2){
          document.querySelector('#pause-cycle').click();
          return {pen:p.getMotion().props.pen,grip:p.getAnchors().rightGrip,owner:p.getState().activeItem,epoch:p.sound.snapshot().epoch};
        }
      }while(performance.now()<end);
      throw Error('No active lifted pen to freeze');
    })()`);
    await click(t,'[data-character=atlas]');
    await t.poll("pixelPreview.getMotion().character==='atlas'");
    await click(t,'#reduced-motion');
    const swapped=await t.js(`({pen:pixelPreview.getMotion().props.pen,grip:pixelPreview.getAnchors().rightGrip,
      paused:pixelPreview.getMotion().paused,unusedPixelArms:document.querySelectorAll('#workstation image[href*="pixel-arm-viewer"]').length})`);
    assert.equal(swapped.paused,true);assert.equal(swapped.unusedPixelArms,0);
    assert.deepEqual(swapped.pen,frozen.pen);assert.deepEqual(swapped.grip,frozen.grip);
    await click(t,'#pause-cycle');await completed(t);
    const final=await t.js(`(()=>{const {received,completed,dispatched,delivered,departures,reviews,queued}=pixelPreview.getState();
      return {received,completed,dispatched,delivered,departures,reviews,queued,epoch:pixelPreview.sound.snapshot().epoch,held:pixelPreview.getMotion().held};})()`);
    assert.equal(final.epoch,frozen.epoch);assert.deepEqual(final.completed,[frozen.owner]);assert.deepEqual(final.held,{});
    assert.deepEqual(final.received,[frozen.owner]);
    for(const key of ['dispatched','delivered','departures','reviews','queued'])assert.deepEqual(final[key],[],key);
    return {frozen,swapped,final};
  });
  await run('reducing motion fades an active intake sound and completes the same dispatch',{},async t=>{
    await t.js("avQA.select({robot:'pixel',room:'bright',outcome:'dispatch',reduced:false})");
    const cut=await t.js(`(async()=>{
      const p=pixelPreview;document.querySelector('#play-cycle').click();
      const end=performance.now()+18000;
      do{
        await new Promise(requestAnimationFrame);
        const intake=p.sound.trace().find(c=>c.name==='intake'&&c.disposition==='played');
        if(p.sound.snapshot().active&&intake){
          const before=p.sound.snapshot();document.querySelector('#reduced-motion').click();
          const after=p.sound.snapshot();
          return {activeBefore:before.active,activeAfter:after.active,epoch:after.epoch,priorEpoch:before.epoch,busy:p.getMotion().busy,intakeCue:intake.id};
        }
      }while(performance.now()<end);
      throw Error('Missing active intake sound');
    })()`);
    assert.ok(cut.activeBefore>0);assert.equal(cut.activeAfter,0);assert.equal(cut.epoch,cut.priorEpoch);assert.equal(cut.busy,true);
    await completed(t);const state=await t.js('pixelPreview.getState()');
    assert.match(cut.intakeCue,/^intake-.+/);
    const item=cut.intakeCue.slice('intake-'.length);
    for(const key of ['received','completed','dispatched','delivered','departures'])assert.deepEqual(state[key],[item],key);
    assert.deepEqual(state.reviews,[]);assert.deepEqual(state.queued,[]);
    return {cut,item,received:state.received,completed:state.completed,dispatched:state.dispatched,delivered:state.delivered,
      departures:state.departures,reviews:state.reviews,queued:state.queued};
  });
  await run('failed room keeps the prior plate, permits retry, and discards a superseded decode',{
    sound:false,intercept:async t=>{
      await t.send('Network.enable');await t.send('Network.setCacheDisabled',{cacheDisabled:true});
      await t.send('Network.setBlockedURLs',{urls:['*study-registered.png*']});
    }
  },async t=>{
    await click(t,'[data-room=study]');
    await t.poll("!document.querySelector('#media-fallback').hidden&&document.querySelector('#media-fallback').textContent.includes('Teal study')");
    const appearance=()=>t.js(`({room:pixelPreview.getMotion().room,
      plate:document.querySelector('#scene-plate').getAttribute('href'),warning:!document.querySelector('#media-fallback').hidden})`);
    const failed=await appearance();assert.equal(failed.room,'bright');assert.match(failed.plate,/bright-room-intake-role-panels\.jpeg$/);assert.equal(failed.warning,true);
    await t.send('Network.setBlockedURLs',{urls:[]});await click(t,'[data-room=study]');
    await t.poll("pixelPreview.getMotion().room==='study'&&document.querySelector('#media-fallback').hidden");
    const recovered=await appearance();assert.match(recovered.plate,/study-registered\.png$/);
    // Keep only the completion of the next bright plate's real browser decode pending.
    await t.js(`window.avRepairGate={};const decode=HTMLImageElement.prototype.decode;
      HTMLImageElement.prototype.decode=async function(){
        await decode.call(this);
        if(this.src.endsWith('bright-room-intake-role-panels.jpeg')){
          await new Promise(resolve=>{avRepairGate.release=resolve;});
        }
      };`);
    await click(t,'[data-room=bright]');await t.poll("typeof avRepairGate.release==='function'");
    await click(t,'[data-room=study]');
    await t.js(`(async()=>{avRepairGate.release();await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame);})()`);
    const latest=await appearance();assert.deepEqual(latest,recovered);
    return {failed,recovered,latest};
  });
  return rows.filter(r=>!r.pass).length;
}
