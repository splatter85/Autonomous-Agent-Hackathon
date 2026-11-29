import test from 'node:test';
import assert from 'node:assert/strict';
import {selectPresentationShot} from './presentation-shots.mjs';

const stage = {character:'pixel', room:'bright'};
const work = {kind:'pen-work', id:'demo-4/run-1'};
const duck = {kind:'duck-squeak', id:'director-12', stage:'prepare', visible:true, owner:'hand', depth:'front'};
const balloon = {id:'balloon', serial:3, progress:.4};
const shot = fields => selectPresentationShot({...stage, ...fields});

test('sampled work and visible character action take precedence over the window', () => {
  const all = {work, desk:duck, windowEvent:balloon};
  assert.deepEqual([shot(all).id, shot(all).priority], ['work/pen-work/demo-4/run-1', 3]);
  assert.deepEqual([shot({...all, work:null}).id, shot({...all, work:null}).priority], ['desk/duck-squeak/director-12', 2]);
  assert.equal(shot({windowEvent:balloon}).priority, 1);
  for (const skipped of [{kind:'tube-travel', id:'demo'}, {kind:'paper-read', id:'demo'}, {...work, id:' '}]) {
    assert.equal(shot({...all, work:skipped}), null);
  }
  assert.equal(shot({desk:{...duck, interrupted:true}, windowEvent:balloon}), null);
});

test('a cast holds one framing while its work or character action changes pose', () => {
  const targets = [
    // Bounds include the source crown estimate, outboard arm links and the
    // document edges in the qualified four-cast workstation.
    ['pixel',  [532, 193, 916, 664]], ['nexus',  [524, 124, 924, 665]],
    ['atlas',  [445, 336, 965, 665]], ['aureus', [445, 172, 933, 665]]
  ];
  for (const [character, [left, top, right, bottom]] of targets) {
    const writing = shot({character, work});
    const acting = shot({character, desk:duck});
    assert.deepEqual(shot({character, work:{...work, nib:{x:729, y:630}}}), writing);
    for (const {rect} of [writing, acting]) {
      assert.equal(rect.height, rect.width * 865 / 1536);
      assert.ok(rect.x >= 0 && rect.y >= 0 && rect.x + rect.width <= 1536 && rect.y + rect.height <= 865);
      assert.ok(rect.x < left && rect.y < top && rect.x + rect.width > right && rect.y + rect.height > bottom, character);
      assert.ok(Object.isFrozen(rect));
    }
    assert.deepEqual(acting, shot({character, desk:{...duck, stage:'listen', position:{x:912, y:423}}}));
    assert.notEqual(acting.id, shot({character, desk:{...duck, id:'director-13'}}).id);
  }
  assert.equal(shot({character:'constructor', work}), null);
  assert.equal(shot({room:'unknown', desk:duck}), null);
});

test('duck, keepsake and wrist admission requires the performed beat and its real owner', () => {
  for (const stage of ['prepare','squeeze','listen','check-room','reconsider','compose']) {
    assert.equal(shot({desk:{...duck, stage}}).kind, 'duck-squeak');
  }
  for (const change of [{stage:'storage-reach'}, {stage:'put-away'}, {depth:'behind'}, {owner:'desk'},
    {owner:'storage'}, {visible:false}, {interrupted:true}, {id:''}, {kind:'desk-top'}]) {
    assert.equal(shot({desk:{...duck,...change}}), null);
  }
  assert.equal(shot({desk:{...duck, kind:'desk-keepsake', stage:'inspect', preview:true}}).kind, 'desk-keepsake');
  const wrist = {kind:'wrist-check', id:'desk-preview-1', stage:'raise', owner:'robot', visible:true};
  assert.equal(shot({desk:wrist}).kind, 'wrist-check');
  assert.equal(shot({desk:{...wrist, stage:'check'}}).id, shot({desk:wrist}).id);
  assert.equal(shot({desk:{...wrist, stage:'lower'}}), null);
  assert.equal(shot({desk:{...wrist, owner:'hand'}}), null);
});

test('each room has an untracked window frame only while its own named event is visible', () => {
  for (const [room, id] of [['bright','birds'],['study','fireflies'],['observatory','meteor'],['conservatory','dragonfly']]) {
    const visible = {id, serial:3, progress:.12};
    const opening = shot({room, windowEvent:visible});
    assert.equal(opening.id, `window/${room}/${id}/3`);
    assert.equal(opening.kind, 'window-event');
    assert.equal(opening.rect.y, 0);
    // Leave both count housings and the pending plaque inside the frame.
    assert.ok(opening.rect.x <= 160 && opening.rect.x + opening.rect.width >= 1370 && opening.rect.height >= 687);
    assert.deepEqual(opening, shot({room, windowEvent:{...visible, progress:.75, preview:true}}));
    for (const change of [{progress:.119}, {progress:.751}, {progress:NaN}, {serial:0}, {id:'rain'}]) {
      assert.equal(shot({room, windowEvent:{...visible,...change}}), null);
    }
  }
  assert.equal(shot({room:'bright', windowEvent:{...balloon, id:'meteor'}}), null);
  assert.equal(shot({}), null);
});

test('receiving visits require a currently performed, admitted route and mask competing window beats',()=>{
  for(const route of ['desk-drop','email']){
    const receiving={id:'arrival.3',route,visible:true,allowCamera:true,progress:.23};
    const at=shot({receiving,windowEvent:balloon});
    assert.equal(at.kind,'receiving');
    assert.equal(at.id,'receiving/'+route+'/arrival.3');
    assert.ok(at.priority>shot({windowEvent:balloon}).priority&&at.priority<shot({desk:duck}).priority);
    assert.deepEqual(shot({receiving:{...receiving,progress:.76}}),at);
    for(const change of [{id:' '},{route:'unknown'},{visible:false},{visible:undefined},
      {allowCamera:false},{allowCamera:undefined},{progress:.229},{progress:.761},{progress:NaN}])
      assert.equal(shot({receiving:{...receiving,...change},windowEvent:balloon}),null);
    assert.equal(shot({work,desk:duck,receiving}).kind,'pen-work');
    assert.equal(shot({desk:duck,receiving}).kind,'duck-squeak');
    assert.equal(shot({desk:{...duck,visible:false},receiving}),null);
    assert.equal(shot({work:{id:'arrival.4',kind:'ink'},receiving}),null);
    for(const character of ['pixel','nexus','atlas','aureus']){
      const {rect}=shot({character,receiving});
      assert.equal(rect.x,0);assert.ok(rect.y<=124);
      assert.ok(rect.y+rect.height>665&&rect.x+rect.width>965);
      assert.ok(rect.x<=25&&rect.x+rect.width>=167&&rect.y+rect.height>541);
    }
  }
});
