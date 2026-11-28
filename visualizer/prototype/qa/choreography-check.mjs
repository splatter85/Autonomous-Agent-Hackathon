// Regression fixture that exercises the real app, rig and contact solver.
import assert from 'node:assert/strict';
import {bootTestApplication} from './application-test-fixture.mjs';

const {app, stage, scene, props, control, click, tick, media, imageDecodes, pageURL} = await bootTestApplication();
const lid = scene.find(el => el.attributes.has('data-capsule-lid'));
const contents = scene.find(el => el.attributes.has('data-capsule-contents'));
const propKeys = {paper:'active-paper', note:'review-note', pen:'pen', cap:'capsule-cap', capsule:'capsule'};
const expected = {
  dispatch:[1,1,1,0], local:[1,1,0,0], review:[1,0,0,1], split:[1,1,1,1]
};
function checkHolds(motion, seen) {
  const anchors = app.getAnchors();
  for (const [name, hold] of Object.entries(motion.held)) {
    const element = props.get(propKeys[name]);
    assert.equal(element.parentNode.dataset.gripLayer, hold.side, name + ' wrist ownership');
    const at = motion.props[name], r = at.rotation * Math.PI/180;
    const x = at.x + at.scale * (hold.point.x * Math.cos(r) - hold.point.y * Math.sin(r));
    const y = at.y + at.scale * (hold.point.x * Math.sin(r) + hold.point.y * Math.cos(r));
    const target = anchors[hold.side + 'Grip'];
    assert.ok(Math.hypot(x-target.x,y-target.y) < 1e-6, name + ' slipped inside the hand');
    seen.add(name);
  }
}
function start(outcome, reduced) {
  click('reset-preview');
  control('idle-motion').checked = false;
  control('reduced-motion').checked = reduced;
  control('outcome').value = outcome;
  click('play-cycle');
}
const record = process.argv.indexOf('--record-dispatch');
if (record !== -1) {
  const destination = process.argv[record+1];
  assert.ok(destination?.endsWith('.mp4'), 'Supply the path to a new .mp4');
  const {renderDispatch} = await import('./render-dispatch.mjs');
  await renderDispatch({stage,start,tick,app,pageURL,destination});
}
for (const reduced of [false,true]) {
  for (const [outcome, counts] of Object.entries(expected)) {
    start(outcome, reduced);
    const seen = new Set();
    const paperOwners = [];
    let handoffDistance;
    let previousPaper;
    let sawOpen = false, sawLoadedWhileOpen = false, sawClosedAfterLoad = false;
    let sawIncoming = false;
    const dockedCarrier = app.getMotion().props.capsule;
    let frame = 0;
    while (app.getMotion().busy && frame++ < 2200) {
      await tick();
      const m = app.getMotion();
      checkHolds(m, seen);
      if (props.get('incoming-capsule').getAttribute('display') === 'inline') {
        sawIncoming = true;
        assert.equal(app.getState().received.length,0,'Count advanced before arrival at INTAKE');
        assert.deepEqual(m.props.capsule,dockedCarrier,'Inbound transit moved the empty outbound carrier');
        assert.ok(!m.props.paper.visible,'A sheet appeared before the incoming carrier reached the terminal');
      }
      if (outcome === 'review') {
        const owner = m.held.paper?.side ?? 'desk';
        if (owner !== paperOwners.at(-1)) {
          if (owner === 'right' && previousPaper) {
            handoffDistance = Math.hypot(m.props.paper.x - previousPaper.x, m.props.paper.y - previousPaper.y);
          }
          paperOwners.push(owner);
        }
        previousPaper = m.props.paper;
      }
      sawOpen ||= lid.getAttribute('display') === 'none';
      sawLoadedWhileOpen ||= sawOpen && lid.getAttribute('display') === 'none' && contents.getAttribute('display') === 'inline';
      sawClosedAfterLoad ||= sawLoadedWhileOpen && lid.getAttribute('display') === 'inline';
    }
    assert.ok(frame < 2200, outcome + ' timed out');
    if (!reduced) assert.ok(sawIncoming,'Normal motion did not traverse the inbound tube');
    const state = app.getState();
    assert.equal(state.phase, 'idle', outcome + ' stopped with ' + control('activity').textContent);
    assert.deepEqual([state.received.length,state.completed.length,state.dispatched.length,state.reviews.length],counts);
    assert.equal(state.delivered.length, counts[2]);
    assert.equal(state.departures.length, counts[2]);
    assert.ok(seen.has('paper'), outcome + ' never picked up the paper');
    if (counts[1]) assert.ok(seen.has('pen'), outcome + ' never held its pen');
    if (counts[2]) {
      assert.ok(seen.has('cap') && seen.has('capsule') && sawClosedAfterLoad, 'Missing carrier load, cap or release');
    }
    if (outcome === 'review') {
      assert.deepEqual(paperOwners, ['desk','left','right','desk'], 'Flagged sheet must pass hand to hand');
      assert.ok(handoffDistance < 4, 'Flagged sheet jumped at the handoff: ' + handoffDistance);
      assert.ok(!seen.has('pen') && !seen.has('capsule'), 'Flagged intake went through a work or dispatch pose');
    }
    if (outcome === 'split') assert.ok(seen.has('note'), 'Review note must have its own handoff');
    assert.equal(Object.keys(app.getMotion().held).length,0);
    console.log(outcome, reduced?'reduced':'normal', counts.join('/'), frame + ' frames');
  }
}

// Stop during an actual hold, wait several frames, then move the wrist manually.
for (const reduced of [false,true]) {
  start('dispatch', reduced);
  for (let i=0; i<500 && !app.getMotion().held.paper; i++) await tick();
  assert.ok(app.getMotion().held.paper);
  click('pause-cycle');
  const frozen = app.getMotion().props.paper;
  for (let i=0; i<8; i++) await tick();
  assert.deepEqual(app.getMotion().props.paper, frozen, 'Paused paper moved');
  const hideArt=control('hide-art'), paper=props.get('active-paper');
  hideArt.checked=true;
  hideArt.dispatchEvent(new Event('change'));
  assert.equal(paper.parentNode.dataset.layer,'props','A held prop disappeared with the hidden robot');
  assert.deepEqual(app.getMotion().props.paper,frozen);
  hideArt.checked=false;
  hideArt.dispatchEvent(new Event('change'));
  assert.equal(paper.parentNode.dataset.gripLayer,'left');
  assert.deepEqual(app.getMotion().props.paper,frozen);
  click('pause-cycle');
  await tick();
  click('stop-cycle');
  const stopped = app.getMotion().props.paper;
  for (let i=0; i<8; i++) await tick();
  assert.deepEqual(app.getMotion().props.paper, stopped, 'Stopped sample moved');
  click('reset-pose');
  checkHolds(app.getMotion(), new Set());
  assert.notDeepEqual(app.getMotion().props.paper, stopped, 'Held paper failed to follow manual pose');
  console.log('Pause, resume, stop and manual held-paper movement passed in', reduced?'reduced motion.':'normal motion.');
}

const {checkPlaybackBoundaries}=await import('./playback-boundaries.mjs');
await checkPlaybackBoundaries({app,control,click,start,tick,media,imageDecodes});

// A row's initial SVG move positions the pen. A writing stroke must deposit a line of its own.
const inkPath=props.get('active-paper').querySelector('[data-paper-shape="flat"]').children.at(-1);
const strokeIds=Array.from({length:12},(_,i)=>`nib-0-${Math.floor(i/4)}-${i%4}`);
for(const frameMs of [1000/60,32,43,60]){
  start('local',false);
  const epoch=app.sound.snapshot().epoch, lengths=new Map();
  let previousPath='',previousPoint=null,frames=0;
  while(app.getMotion().busy&&frames++<3000){
    await tick(frameMs);
    const path=inkPath.getAttribute('d');
    if(!path||path===previousPath)continue;
    const added=path.slice(previousPath.length);
    const id=inkPath.getAttribute('data-stroke-id');
    for(const [,command,x,y] of added.matchAll(/([ML])([-\d.]+) ([-\d.]+)/g)){
      const point={x:Number(x),y:Number(y)};
      if(command==='L'){
        assert.ok(previousPoint&&id,'New ink must have a stroke identity');
        lengths.set(id,(lengths.get(id)||0)+Math.hypot(point.x-previousPoint.x,point.y-previousPoint.y));
      }else if(!added.includes('L'))assert.equal(id,null,'A move alone does not paint a stroke');
      previousPoint=point;
    }
    previousPath=path;
  }
  assert.ok(frames<3000,'Writing cycle did not settle');
  const cues=app.sound.trace().filter(row=>row.epoch===epoch&&row.name==='nib').map(row=>row.id);
  assert.deepEqual(cues,strokeIds);
  assert.deepEqual([...lengths.keys()],strokeIds);
  for(const [id,travel] of lengths)assert.ok(travel>5,id+' must paint a substantial part of its 7 px stroke');
  console.log('Twelve distinct visible lines and matching nib cues passed at '+frameMs.toFixed(2)+' ms per frame.');
}
