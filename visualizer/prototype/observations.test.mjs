import {readFile} from 'node:fs/promises';
import test from 'node:test';
import assert from 'node:assert/strict';
import {createObservationState, applyObservation, applyObservationBatch, recheckpointObservation,
  observationView, importObservations, importObservationText, ObservationCapacityError, ObservationReplayError,
  MAX_OBSERVATION_BYTES, MAX_OBSERVATION_IDENTITIES, MAX_OBSERVATION_PACKETS, MAX_OBSERVATION_WITNESS_MEMBERS} from './observations.js';

const example = JSON.parse(await readFile(new URL('./fixtures/observations-example.json', import.meta.url)));
const scope = example.scope;
const initial = () => createObservationState(scope);
const baseline = (facts = {}, seq = 0) => ({kind: 'snapshot', seq, facts: {
  received: [], completed: [], reviews: [], dispatched: [], delivered: [],
  director: false, continuity: false, activity: {phase: 'working', item: 'a'}, ...facts
}});
const event = (seq, type, fields) => ({kind: 'event', seq, type, ...fields});
const replay = (...packets) => packets.reduce(applyObservation, initial());
const view = (...packets) => observationView(replay(...packets));

test('import settles with two independent reviews and both roles active during explicit idle', () => {
  const result = importObservations(example);
  assert.equal(result.source, 'authored-example');
  assert.equal(result.cursor, 20);
  assert.deepEqual([result.received, result.completed, result.reviewCount], [1, 1, 2]);
  assert.deepEqual(result.reviews, ['existing-note', 'paper-a-note-1']);
  assert.deepEqual([result.director, result.continuity, result.activity], [true, true, 'Idle']);
  assert.deepEqual(result.dispatched, ['output-a']);
  assert.deepEqual(result.delivered, ['output-a']);
  assert.ok(!Object.hasOwn(result, 'cue'));
});

test('unknown, known empty and independently stale facets stay distinguishable', () => {
  assert.equal(view().availability, 'unavailable');
  assert.equal(view().reviewCount, null);
  const result = view(baseline({reviews: ['keep']}), {kind: 'snapshot', seq: 1, facts: {director: true, completed: []}},
    event(2, 'review.closed', {review: 'keep'}));
  assert.equal(result.reviewCount, 1);
  assert.equal(result.quality.reviews, 'stale');
  assert.equal(result.completed, 0);
  assert.equal(result.quality.completed, 'current');
  assert.equal(result.quality.continuity, 'stale');
  assert.equal(result.director, true);
  const fresh = view({kind: 'snapshot', seq: 0, facts: {}}, event(1, 'received', {item: 'a'}));
  assert.equal(fresh.received, null);
  assert.throws(() => view({kind: 'snapshot', seq: 0, facts: {}}, event(1, 'received', {item: 'a'}),
    baseline({}, 2)), /lost an identity/);
});

test('items, outgoing transfers, worker activity and review entries use separate identities', () => {
  const packets = [baseline({reviews: ['a-note', 'b-note']}), event(1, 'received', {item: 'a'}),
    event(2, 'received', {item: 'a'}), event(3, 'completed', {item: 'other'}),
    event(4, 'completed', {item: 'other'}), event(5, 'review.closed', {review: 'a-note'}),
    event(6, 'dispatched', {item: 'other', transfer: 'x'})];
  let state = replay(...packets);
  assert.equal(state.cue, null);
  let result = observationView(state);
  assert.deepEqual([result.received, result.completed, result.delivered.length], [1, 1, 0]);
  assert.deepEqual(result.reviews, ['b-note']);
  assert.deepEqual([result.activity, result.activeItem], ['Working', 'a']);
  const sending = event(7, 'dispatched', {item: 'a', transfer: 'y'});
  state = applyObservation(state, sending);
  assert.deepEqual(state.cue, {type: 'outbound', item: 'a', transfer: 'y'});
  state = applyObservation(state, sending);
  assert.equal(state.cue, null);
  state = applyObservation(state, event(8, 'delivered', {item: 'a', transfer: 'y'}));
  assert.equal(state.cue, null);
  assert.deepEqual(observationView(state).delivered, ['y']);
});

test('first delivery can depict one new transfer without manufacturing a dispatch fact', () => {
  let state = replay(baseline(), event(1, 'completed', {item: 'a'}));
  assert.equal(state.cue, null);
  state = applyObservation(state, event(2, 'delivered', {item: 'a', transfer: 'output'}));
  assert.equal(state.cue.type, 'outbound');
  assert.deepEqual(observationView(state).dispatched, []);
  state = applyObservation(state, event(3, 'dispatched', {item: 'a', transfer: 'output'}));
  assert.equal(state.cue, null);
  assert.equal(replay(baseline({dispatched: null}), event(1, 'delivered', {item: 'a', transfer: 'output'})).cue, null);
});

test('the first snapshot, a gap and reconnect reconcile without historical cues or an empty pile', () => {
  const old = baseline({reviews: ['r1', 'r2'], dispatched: ['past']}, 40);
  const gap = event(44, 'review.closed', {review: 'r1'});
  let state = replay(old, gap, event(41, 'review.closed', {review: 'r2'}), baseline({dispatched:['past']}, 43));
  assert.deepEqual([state.cursor, observationView(state).availability, observationView(state).reviewCount], [40, 'stale', 2]);
  state = applyObservation(state, baseline({reviews: ['r2'], dispatched: ['past']}, 44));
  assert.deepEqual([state.cue, observationView(state).availability, observationView(state).reviewCount], [null, 'current', 1]);
  state = applyObservation(state, {kind: 'disconnect'});
  state = applyObservation(state, event(45, 'delivered', {item: 'a', transfer: 'past'}));
  assert.deepEqual([state.cursor, observationView(state).reviewCount, observationView(state).availability], [44, 1, 'stale']);
  state = applyObservation(state, baseline({reviews: [], dispatched: ['past'], delivered: ['past']}, 45));
  assert.deepEqual([state.cue, observationView(state).reviewCount, observationView(state).availability], [null, 0, 'current']);
  state = applyObservation(state, event(46, 'delivered', {item: 'a', transfer: 'past'}));
  assert.equal(state.cue, null);
});

test('older packets cannot roll back current facts and duplicate conflicting events fail closed', () => {
  const open = event(8, 'review.open', {review: 'note'});
  const state = replay(baseline({}, 7), open, event(9, 'review.closed', {review: 'note'}), open);
  assert.deepEqual(observationView(state).reviews, []);
  assert.throws(() => applyObservation(state, event(8, 'review.open', {review: 'different'})), /Conflicting/);
  assert.throws(() => applyObservation(state, baseline({reviews: ['other']}, 9)), /Conflicting/);
  const disconnected = applyObservation(state, {kind: 'disconnect'});
  assert.throws(() => applyObservation(disconnected, baseline({reviews: ['other']}, 9)), /Conflicting/);
  const partial = applyObservation(state, {kind: 'snapshot', seq: 10, facts: {}});
  assert.equal(applyObservation(partial, baseline({reviews: ['other']}, 10)).facts.reviews.size, 1);
  assert.throws(() => replay(baseline({received: ['a']}), baseline({}, 3)), /lost an identity/);
  assert.equal(view(event(15, 'completed', {item: 'a'}), baseline({}, 14)).completed, null);
});

test('scope, shape and identities are validated and input/settled views are isolated', () => {
  for (const bad of [
    {version: 3, scope, packets: []},
    {scope, packets: []},
    {version: 1, scope: {...scope, run: ''}, packets: []},
    {version: 1, scope, packets: [baseline({reviews: ['a', 'a']})]},
    {version: 1, scope, packets: [event(1, 'appearance', {robot: 'Pixel'})]},
    {version: 1, scope, packets: [event(1, 'completed', {item: 'a', body: 'free text'})]},
    {version: 1, scope, packets: [baseline({director: 'true'})]},
    {version: 1, scope, packets: [event(1, 'activity', {value: {phase: 'idle', item: 'a'}})]}
  ]) assert.throws(() => importObservations(bad), TypeError);
  const state = replay(baseline({reviews: ['r']}));
  const first = observationView(state);
  first.reviews.push('tamper');
  first.scope.run = 'tamper';
  applyObservation(state, event(1, 'review.closed', {review: 'r'}));
  assert.deepEqual(observationView(state).reviews, ['r']);
  assert.equal(observationView(state).scope.run, scope.run);
});

test('authoritative totals display exactly even without item history, with no inferred increments', () => {
  const start = baseline({received: {total: 48}, completed: {total: 33}}, 6);
  const current = view(start);
  assert.deepEqual([current.received, current.completed, current.quality.received], [48, 33, 'current']);
  const item = event(7, 'received', {item: 'uncertain'});
  const pending = view(start, item);
  assert.deepEqual([pending.received, pending.quality.received, pending.quality.completed], [48, 'stale', 'current']);
  const refreshed = view(start, item, {kind: 'snapshot', seq: 8, facts: {received: {total: 49}}});
  assert.deepEqual([refreshed.received, refreshed.quality.received], [49, 'current']);
  assert.throws(() => view(start, baseline({received: {total: 47}}, 9)), /lost an identity/);
  assert.deepEqual([pending.asOf.received, pending.asOf.completed], [6, 7]);
});

test('gapped and historical events retain their position and transfer-to-item binding', () => {
  const gap = event(3, 'role', {role: 'director', active: true});
  assert.throws(() => view(baseline(), gap, event(3, 'role', {role: 'director', active: false})), /Conflicting/);
  assert.throws(() => view(baseline({}, 10), event(3, 'role', {role: 'director', active: true}),
    event(3, 'role', {role: 'director', active: false})), /Conflicting/);
  assert.throws(() => view(baseline(), event(1, 'dispatched', {item: 'a', transfer: 'x'}),
    event(2, 'delivered', {item: 'b', transfer: 'x'})), /different item/);
  assert.throws(() => view(baseline(), event(3, 'delivered', {item: 'a', transfer: 'x'}), baseline({}, 5)),
    /lost an identity/);
});

test('snapshot and occurrence at one inclusive watermark agree in either arrival order', () => {
  const close = event(2, 'review.closed', {review: 'old'});
  const wrongQueue = {kind: 'snapshot', seq: 2, facts: {reviews: ['old']}};
  const partial = {kind: 'snapshot', seq: 1, facts: {}};
  assert.throws(() => view(baseline({reviews: ['old']}), partial, close, wrongQueue), /contradicts/);
  assert.throws(() => view(wrongQueue, close), /contradicts/);
  assert.throws(() => view(baseline(), event(3, 'role', {role: 'director', active: true}), baseline({}, 3)), /contradicts/);
  assert.deepEqual(view(baseline({reviews: ['old']}), partial, close, {
    kind: 'snapshot', seq: 2, facts: {reviews: []}
  }).reviews, []);
  assert.throws(() => view(baseline({completed: {total: 1}}, 7),
    event(6, 'completed', {item: 'a'}), event(5, 'completed', {item: 'b'})), /contradicts/);
  const late = view(baseline({completed: {total: 1}}, 7), event(10, 'completed', {item: 'later'}),
    event(6, 'completed', {item: 'before'}));
  assert.deepEqual([late.completed, late.quality.completed], [1, 'stale']);
});

test('named work lists expose only authoritative identities and remain isolated', () => {
  const state=replay(baseline({received:['a'],completed:['a']}));
  const named=observationView(state);
  assert.deepEqual(named.receivedItems,['a']);
  assert.deepEqual(named.completedItems,['a']);
  named.completedItems.push('invented');
  assert.deepEqual(observationView(state).completedItems,['a']);
  const totals=view(baseline({received:{total:7},completed:{total:3}}));
  assert.equal(totals.receivedItems,null);
  assert.equal(totals.completedItems,null);
  const unknown=observationView(createObservationState(scope));
  assert.equal(unknown.receivedItems,null);
});

test('named evidence survives a later absolute total and remains independent of aggregate coverage', () => {
  const named = baseline({received:['a'], completed:['a']}, 5);
  const totals = baseline({received:{total:6}, completed:{total:4}}, 7);
  let result = view(named, totals);
  assert.deepEqual(result.itemEvidence.completed, {items:[{id:'a',quality:'current'}], complete:false});
  assert.equal(result.completed, 4);
  assert.equal(result.completedItems, null);
  const done = event(8, 'completed', {item:'new'});
  result = view(named, totals, done);
  assert.equal(result.quality.completed, 'stale');
  assert.deepEqual(result.itemEvidence.completed, {
    items:[{id:'a',quality:'stale'}, {id:'new',quality:'current'}], complete:false
  });
  const blank = {kind:'snapshot',seq:0,facts:{}};
  const partial = view(blank, event(1, 'received', {item:'job'}));
  assert.equal(partial.received, null);
  assert.deepEqual(partial.itemEvidence.received, {items:[{id:'job',quality:'current'}], complete:false});
});

test('the accepted cut gates named rows and does not count an anonymous remainder twice', () => {
  const start = baseline({completed:{total:2}}, 5);
  const gap = event(8, 'completed', {item:'later'});
  const before = event(3, 'completed', {item:'old'});
  let result = view(start, gap, before);
  assert.deepEqual(result.itemEvidence.completed, {items:[{id:'old',quality:'stale'}], complete:false});
  const covered = {kind:'snapshot',seq:8,facts:{completed:{total:3}}};
  result = view(start, gap, before, covered);
  assert.deepEqual(result.itemEvidence.completed.items.map(e=>e.id).sort(), ['later','old']);
  assert.equal(result.itemEvidence.completed.complete, false);
  assert.equal(view(start, before, event(4,'completed',{item:'also-old'})).itemEvidence.completed.complete, true);
  assert.equal(view(start, gap, before, covered, {kind:'disconnect'}).itemEvidence.completed.items.every(e=>e.quality==='stale'), true);
  assert.deepEqual(view(gap).itemEvidence.completed, {items:[],complete:false});
});

test('transfer stages need an accepted item binding, including when a snapshot already names the transfer', () => {
  const start = baseline({dispatched:['x','unbound']}, 5);
  const delivered = event(8, 'delivered', {item:'job', transfer:'x'});
  assert.deepEqual(view(start).transferEvidence, []);
  assert.deepEqual(view(start, delivered).transferEvidence, []);
  assert.deepEqual(view(start, delivered, baseline({dispatched:['x','unbound']}, 7)).transferEvidence, []);

  const covered = baseline({dispatched:['x','unbound'], delivered:['x']}, 8);
  const expected = [
    {item:'job', transfer:'x', stage:'dispatched', firstSeen:5, quality:'current'},
    {item:'job', transfer:'x', stage:'delivered', firstSeen:8, quality:'current'}
  ];
  assert.deepEqual(view(start, delivered, covered, delivered).transferEvidence, expected);
  assert.deepEqual(view(start, covered, delivered).transferEvidence, expected);
  assert.deepEqual(view(start, covered).transferEvidence, []);
});

test('transfer facts track their own coverage through partial refresh, disconnect and a repeated stage', () => {
  const start = {kind:'snapshot', seq:5, facts:{}};
  const dispatch = event(6, 'dispatched', {item:'job', transfer:'x'});
  const delivery = event(7, 'delivered', {item:'job', transfer:'x'});
  const partial = {kind:'snapshot',seq:8,facts:{delivered:['x']}};
  assert.deepEqual(view(start, dispatch).transferEvidence, [
    {item:'job', transfer:'x', stage:'dispatched', firstSeen:6, quality:'current'}
  ]);
  const stages = (...packets) => view(start, dispatch, delivery, ...packets)
    .transferEvidence.map(entry => [entry.stage, entry.quality]);
  assert.deepEqual(stages(partial), [['dispatched','stale'],['delivered','current']]);
  assert.deepEqual(stages(partial, {kind:'disconnect'}), [['dispatched','stale'],['delivered','stale']]);
  assert.deepEqual(stages(partial, event(9,'dispatched',{item:'job',transfer:'x'}), dispatch),
    [['dispatched','current'],['delivered','current']]);
});

test('delayed contradictions keep their explicit watermark across unrelated events and omissions', () => {
  const snapshot = facts => ({kind: 'snapshot', seq: 10, facts});
  const listed = snapshot({reviews: ['slip']});
  const closed = event(10, 'review.closed', {review: 'slip'});
  const role = event(11, 'role', {role: 'director', active: true});
  const omitted = {kind: 'snapshot', seq: 12, facts: {}};
  const inspect = (...packets) => importObservations({version: 1, scope, packets});
  for (const packets of [[listed, closed, role], [listed, role, omitted, closed],
    [closed, role, omitted, listed], [listed, role, omitted, snapshot({reviews: []})]]) {
    assert.throws(() => inspect(...packets), /contradicts|Conflicting/);
  }
  const accepted = replay(listed, role);
  assert.throws(() => applyObservationBatch(accepted, [omitted, closed]), /contradicts/);
  assert.equal(observationView(accepted).reviewCount, 1);
  assert.equal(observationView(accepted).quality.reviews, 'current');
  assert.equal(inspect(snapshot({reviews: []}), role, closed).reviewCount, 0);
  assert.equal(inspect(listed, role, event(12, 'review.closed', {review: 'slip'})).reviewCount, 0);
});

test('complementary same-cut packets retain fresh facets and explicit reconnection refreshes only supplied facts', () => {
  const first = {kind:'snapshot',seq:10,facts:{reviews:['r']}};
  const second = {kind:'snapshot',seq:10,facts:{director:true}};
  for (const packets of [[first,second],[second,first]]) {
    const result = view(...packets);
    assert.deepEqual([result.reviewCount,result.director,result.quality.reviews,result.quality.director],
      [1,true,'current','current']);
  }
  const refresh = view(first, second, {kind:'disconnect'}, second);
  assert.deepEqual([refresh.reviewCount,refresh.director,refresh.quality.reviews,refresh.quality.director],
    [1,true,'stale','current']);
});

test('same-cut events complement omitted snapshot facts in both orders', () => {
  const prior = baseline({director:false,continuity:true,reviews:['old'],received:['first'],activity:{phase:'idle'}},9);
  const changes = [
    [event(10,'role',{role:'director',active:true}), 'director', result => result.director, true],
    [event(10,'activity',{value:{phase:'working',item:'job'}}), 'activity', result => result.activeItem, 'job'],
    [event(10,'review.closed',{review:'old'}), 'reviews', result => result.reviews, []],
    [event(10,'received',{item:'next'}), 'received', result => result.receivedItems, ['first','next']]
  ];
  const omitted = {kind:'snapshot',seq:10,facts:{continuity:true}};
  for (const [change,facet,read,expected] of changes) {
    for (const packets of [[change,omitted],[omitted,change]]) {
      const result = view(prior,...packets);
      assert.deepEqual([read(result),result.quality[facet],result.asOf[facet]], [expected,'current',10]);
      assert.equal(result.quality.continuity,'current');
    }
  }
  const role = changes[0][0];
  const wrong = {kind:'snapshot',seq:10,facts:{director:false}};
  const previous = replay(prior);
  for (const packets of [[role,wrong],[wrong,role]]) {
    assert.throws(() => applyObservationBatch(previous, packets), /contradicts/);
    assert.equal(observationView(previous).director,false);
  }
  const unrelated = event(11,'role',{role:'continuity',active:true});
  assert.throws(() => view(prior,wrong,unrelated,role), /contradicts/);
  for (const packets of [[role,omitted],[omitted,role]]) {
    const initialized = view(...packets);
    assert.deepEqual([initialized.director,initialized.quality.director,initialized.asOf.director],
      [true,'current',10]);
  }
  const disconnected = view(prior,role,{kind:'disconnect'},omitted,role);
  assert.deepEqual([disconnected.director,disconnected.quality.director,disconnected.quality.continuity],
    [true,'stale','current']);
  const noBase = view(baseline({reviews:['old']},8),omitted,changes[2][0]);
  assert.deepEqual([noBase.reviews,noBase.quality.reviews],[['old'],'stale']);
});

test('historical cumulative cuts validate already known and subsequently delivered facts', () => {
  const first = {kind: 'snapshot', seq: 7, facts: {received: ['job']}};
  const later = {kind: 'snapshot', seq: 10, facts: {received: []}};
  const progressed = event(11, 'role', {role: 'continuity', active: true});
  assert.throws(() => view(first, later, progressed), /lost an identity/);
  assert.throws(() => view(later, progressed, first), /lost an identity/);
  assert.throws(() => view(later, progressed, event(7, 'received', {item: 'job'})), /contradicts/);
});

test('one shared UTF-8 and structured capacity rejects oversize input before returning a view', () => {
  const json = JSON.stringify({version: 1, scope, packets: []});
  const template = json.replace('[]', ' [ ]');
  const atLimit = '\uFEFF'+template+' '.repeat(MAX_OBSERVATION_BYTES - 3 - template.length);
  assert.equal(new TextEncoder().encode(atLimit).length, MAX_OBSERVATION_BYTES);
  assert.equal(importObservationText(atLimit).availability, 'unavailable');
  assert.throws(() => importObservationText(atLimit+' '), ObservationCapacityError);
  assert.throws(() => importObservationText(json+'é'.repeat(MAX_OBSERVATION_BYTES / 2)), ObservationCapacityError);
  const packets = Array(MAX_OBSERVATION_PACKETS).fill({kind:'disconnect'});
  assert.equal(importObservations({version: 1, scope, packets}).availability, 'unavailable');
  assert.throws(() => importObservations({version: 1, scope, packets:[...packets,{kind:'disconnect'}]}), ObservationCapacityError);

  const received = Array.from({length:MAX_OBSERVATION_IDENTITIES}, (_, i) => 'job'+i);
  const snapshot = (seq, facts) => ({kind:'snapshot', seq, facts});
  assert.equal(view(snapshot(0, {received})).received, MAX_OBSERVATION_IDENTITIES);
  assert.throws(() => view(snapshot(0, {received:[...received, 'overflow']})), ObservationCapacityError);
  const full = replay(snapshot(0, {received}));
  assert.throws(() => applyObservation(full, event(1, 'review.open', {review:'overflow'})), ObservationCapacityError);
  assert.equal(observationView(full).received, MAX_OBSERVATION_IDENTITIES);
  const fullWitness = Array.from({length: MAX_OBSERVATION_WITNESS_MEMBERS / MAX_OBSERVATION_IDENTITIES},
    (_, i) => snapshot(i, {received}));
  assert.equal(view(...fullWitness).cursor, fullWitness.length - 1);
  assert.throws(() => view(...fullWitness, snapshot(fullWitness.length, {received})), ObservationCapacityError);
});

test('bounded history accepts a covering recheckpoint and rejects older packets without losing cumulative identity', () => {
  const snapshot = (seq, facts) => ({kind:'snapshot', seq, facts});
  const packets = [snapshot(0, {received:['first'], delivered:[], dispatched:[]}),
    event(1, 'dispatched', {item:'first', transfer:'out'}),
    ...Array.from({length:MAX_OBSERVATION_PACKETS - 2}, (_, i) => event(i+2, 'role', {role:'director', active:false}))];
  const full = applyObservationBatch(initial(), packets);
  const next = MAX_OBSERVATION_PACKETS;
  assert.equal(full.cue, null);
  assert.throws(() => applyObservation(full, event(next, 'received', {item:'next'})), ObservationCapacityError);
  assert.throws(() => recheckpointObservation(full, snapshot(next-1, {})), ObservationReplayError);
  assert.throws(() => recheckpointObservation(full, snapshot(next, {received:[]})), /lost an identity/);
  const covered = recheckpointObservation(full, snapshot(next, {received:['first'], dispatched:['out']}));
  assert.deepEqual(observationView(covered).transferEvidence, [
    {item:'first', transfer:'out', stage:'dispatched', firstSeen:1, quality:'current'}
  ]);
  assert.throws(() => applyObservation(covered, packets[1]), ObservationReplayError);
  const resumed = applyObservation(covered, event(next+1, 'received', {item:'next'}));
  assert.deepEqual(observationView(resumed).receivedItems, ['first','next']);
  assert.equal(observationView(full).cursor, next-1);
});

const queue = (seq, pending) => ({kind:'snapshot', seq, facts:{workerQueue:{queueId:'worker-pending',pending}}});
const order = (submission, item = submission, revision = 1) => ({submission, item, revision});
const queueEvent = (seq, type, entry) => event(seq, 'queue.'+type, {queueKind:'worker',queueId:'worker-pending',...entry});
const readQueue = (...packets) => importObservations({version:2,scope,packets});

test('authored v2 workload follows pending entries, duplicate/revision, specific claim and independent worker activity', () => {
  const jobs = Array.from({length:5}, (_, i) => order('submission-'+i, 'job-'+i));
  const revised = {...jobs[1], revision:2};
  const start = {kind:'snapshot', seq:0, facts:{...queue(0, []).facts,
    received:['active-a'], activity:{phase:'working',item:'active-a'}}};
  let state = applyObservation(createObservationState(scope,2), start);
  for (const [i, job] of jobs.entries()) {
    state = applyObservation(state, queueEvent(i+1, 'enter', job));
    assert.deepEqual(state.cue,{type:'intake',item:job.item,submission:job.submission});
  }
  state = applyObservation(state, queueEvent(6,'enter',revised));
  assert.equal(state.cue, null);
  state = applyObservation(state, queueEvent(7,'enter',jobs[0]));
  assert.equal(state.cue, null);
  assert.deepEqual(observationView(state).workload,{pending:5,pendingQuality:'current',active:1,activeQuality:'current'});
  assert.equal(observationView(state).pending[1].revision, 2);
  const claim = queueEvent(8,'claim',jobs[0]);
  state = applyObservation(state, claim);
  assert.deepEqual(observationView(state).pending.map(entry=>entry.submission), jobs.slice(1).map(entry=>entry.submission));
  assert.equal(observationView(state).activeItem,'active-a');
  assert.equal(observationView(state).received,1);
  state = applyObservation(state, claim);
  assert.equal(observationView(state).workload.pending,4);
  state = applyObservation(state, event(9,'activity',{value:{phase:'assigned',item:jobs[0].item}}));
  assert.equal(observationView(state).activeItem, jobs[0].item);
  assert.equal(observationView(state).completed, null);
  assert.equal(view({kind:'snapshot',seq:0,facts:{activity:start.facts.activity}}).workload.pending, null);
  assert.throws(() => view(queue(0, [])), /Unexpected field/);
});

test('a same-sequence Worker queue cannot revise the order of pending submissions', () => {
  const jobs = [order('s1', 'a'), order('s2', 'b')];
  const original = applyObservation(createObservationState(scope,2), queue(10, jobs));
  const reversed = [...jobs].reverse();
  const repeated = applyObservation(original, queue(10, jobs));
  assert.deepEqual(observationView(repeated).pending, jobs);
  assert.throws(() => applyObservation(original, queue(10, reversed)), /Conflicting snapshot/);
  assert.deepEqual(observationView(original).pending, jobs);
  assert.deepEqual(observationView(applyObservation(original, queue(11, reversed))).pending, reversed);
});

test('v2 proves queue binding and terminal consistency across delayed events and reconnection', () => {
  const entry = order('s1', 'a');
  const enter = queueEvent(11, 'enter', entry);
  const claim = queueEvent(12, 'claim', entry);
  const gap = queueEvent(15, 'enter', order('s2', 'b'));
  assert.throws(() => readQueue(queue(10, []), enter, claim, queueEvent(13, 'enter', entry)), /terminal regression/);
  assert.throws(() => readQueue(queue(10, []), enter, claim, queueEvent(13, 'leave', entry)), /terminal regression/);
  assert.throws(() => readQueue(queue(10, []), enter, queueEvent(12, 'claim', {...entry, revision:2})), /does not match/);
  assert.throws(() => readQueue(queue(10, [entry]), event(11, 'role', {role:'director',active:true}),
    queueEvent(10, 'claim', entry)), /contradicts/);
  assert.throws(() => readQueue(queue(10, [entry]), queueEvent(11, 'enter', {...entry, item:'other'})), /binding/);
  const known = applyObservationBatch(createObservationState(scope,2), [queue(10, []), enter, claim]);
  const stale = applyObservation(known,gap);
  assert.deepEqual(observationView(stale).workload,{pending:0,pendingQuality:'stale',active:null,activeQuality:'unavailable'});
  assert.equal(stale.cue,null);
  const covered = recheckpointObservation(stale,queue(15,[order('s2','b')]));
  assert.equal(observationView(covered).workload.pending,1);
  assert.equal(covered.cue,null);
  assert.throws(() => applyObservation(covered,enter), ObservationReplayError);
  assert.throws(() => applyObservation(covered,queueEvent(16,'enter',entry)), /terminal regression/);
  assert.equal(observationView(covered).workload.pending,1);
});
