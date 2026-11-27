import test from 'node:test';
import assert from 'node:assert/strict';
import {createPreviewState, applyPreviewEvent} from './preview-state.js';
import {importObservations} from './observations.js';
import {projectDemoWork, projectObservedWork} from './work-list.js';

const scope = {source:'fixture',run:'run-1',worker:'pixel',queue:'desk'};
const snapshot = facts => ({kind:'snapshot',seq:5,facts});
const observed = (...packets) => projectObservedWork(importObservations({version:1,scope,packets}));
const demo = (...events) => events.reduce((s,e,i)=>applyPreviewEvent(s,{id:String(i),...e}),createPreviewState());

test('linked unresolved notes stay named alongside a separately completed and delivered job', () => {
  const state = demo({type:'intake',item:'job'},
    {type:'review.open',item:'job',reviewId:'slip-one',retainedNote:true},
    {type:'review.open',item:'job',reviewId:'slip-two'},
    {type:'work.completed',item:'job'}, {type:'dispatch',item:'job'},
    {type:'delivery',item:'job'}, {type:'idle'});
  const [work] = projectDemoWork(state);
  assert.equal(work.id,'work:job');
  assert.deepEqual([work.completed,work.review,work.status],[true,true,'Completed · Needs review']);
  assert.ok(work.details.includes('Unresolved review slip · slip-one'));
  assert.ok(work.details.includes('Unresolved review slip · slip-two'));
  let cleared = applyPreviewEvent(state,{id:'resolve-1',type:'review.closed',reviewId:'slip-one'});
  assert.ok(!projectDemoWork(cleared)[0].details.includes('Unresolved review slip · slip-one'));
  cleared=applyPreviewEvent(cleared,{id:'resolve-2',type:'review.closed',reviewId:'slip-two'});
  assert.equal(projectDemoWork(cleared)[0].status,'Completed');
});

test('an orphan or re-opened review cannot acquire a job by text or old ownership', () => {
  const state=demo({type:'intake',item:'a'},
    {type:'review.open',item:'a',reviewId:'a'},
    {type:'review.closed',reviewId:'a'},{type:'review.open',reviewId:'a'},
    {type:'delivery',item:'other'});
  const rows=projectDemoWork(state);
  assert.equal(rows.find(r=>r.id==='work:a').review,false);
  assert.equal(rows.find(r=>r.id==='review:a').review,true);
  assert.equal(rows.find(r=>r.id==='work:other').completed,false);
});

test('absolute totals and matching export IDs never invent item-level completion or ownership', () => {
  const rows=observed(snapshot({received:{total:9},completed:{total:4},reviews:['job-1'],
    activity:{phase:'working',item:'job-1'},delivered:['job-1'],dispatched:[]}));
  assert.deepEqual(rows.map(r=>r.id),['work:job-1','review:job-1','summary:observed']);
  assert.equal(rows[0].completed,false);
  assert.equal(rows[0].review,false);
  assert.equal(rows[1].completed,false);
  assert.deepEqual(rows[2].details,['Received · 9','Completed · 4','Needs review · 1']);
});

test('identity-backed completion persists with field-specific freshness and independent review rows', () => {
  const rows=observed(snapshot({received:['one','two'],completed:['two'],reviews:['two']}),
    {kind:'snapshot',seq:6,facts:{received:['one','two'],reviews:['two']}});
  assert.equal(rows.find(r=>r.id==='work:two').status,'Completed (last known)');
  assert.equal(rows.find(r=>r.id==='work:one').status,'Received');
  assert.equal(rows.find(r=>r.id==='review:two').status,'Needs review');
  assert.ok(!rows.some(r=>r.id==='summary:observed'));
});

test('empty, unavailable and stale queues remain distinguishable from each other', () => {
  assert.deepEqual(observed(snapshot({received:[],completed:[],reviews:[]})),[]);
  const missing=observed(snapshot({received:[],completed:[]}));
  assert.ok(missing[0].details.includes('Needs review unavailable'));
  const stale=observed(snapshot({reviews:['note']}),{kind:'disconnect'});
  assert.equal(stale.find(r=>r.id==='review:note').status,'Needs review (last known)');
});

test('named receipts and completions remain rows beside a partially identified total', () => {
  const initial=snapshot({received:['old'],completed:['old'],reviews:[]});
  const totals={kind:'snapshot',seq:6,facts:{received:{total:6},completed:{total:4},reviews:[]}};
  const recent={kind:'event',seq:7,type:'received',item:'new'};
  const rows=observed(initial, totals, recent);
  assert.deepEqual(rows.map(row=>row.id),['work:old','work:new','summary:observed']);
  assert.equal(rows[0].status,'Completed');
  assert.equal(rows[1].status,'Received');
  assert.equal(rows[1].completed,false);
  assert.ok(rows[2].details.includes('Received · 6 (last known)'));
  assert.ok(rows[2].details.includes('Completed · 4'));
  const finished=observed(initial, totals, recent, {kind:'event',seq:8,type:'completed',item:'new'});
  assert.equal(finished.find(row=>row.id==='work:new').status,'Completed');
  assert.ok(finished.find(row=>row.id==='summary:observed').details.includes('Completed · 4 (last known)'));
});

test('a future named completion stays out of the work list until a snapshot reaches the gap', () => {
  const initial=snapshot({received:[],completed:{total:3},reviews:['later']});
  const gap={kind:'event',seq:8,type:'completed',item:'later'};
  assert.deepEqual(observed(initial,gap).map(row=>row.id),['review:later','summary:observed']);
  const rows=observed(initial,gap,{kind:'snapshot',seq:8,facts:{completed:{total:4}}});
  assert.equal(rows.find(row=>row.id==='work:later').completed,true);
  assert.equal(rows.find(row=>row.id==='review:later').completed,false);
  assert.equal(rows.find(row=>row.id==='summary:observed').completed,false);
});

test('expanded work shows separate named transfer stages without changing completion, review or identity', () => {
  const start = snapshot({received:['job'], completed:['job'], reviews:['job'], dispatched:[], delivered:[]});
  const dispatch = {kind:'event',seq:6,type:'dispatched',item:'job',transfer:'output-a'};
  const delivery = {kind:'event',seq:7,type:'delivered',item:'job',transfer:'output-a'};
  const arrived = {kind:'event',seq:8,type:'delivered',item:'other',transfer:'receipt-only'};
  const rows = observed(start, dispatch, delivery, arrived, dispatch);
  const job = rows.find(row => row.id === 'work:job');
  assert.deepEqual(job.details, ['Received','Completed','Dispatched · output-a','Delivered · output-a']);
  assert.deepEqual([job.completed,job.review], [true,false]);
  const other = rows.find(row => row.id === 'work:other');
  assert.deepEqual([other.completed,other.status,other.details], [false,'Transfer observed',['Delivered · receipt-only']]);
  assert.equal(rows.find(row => row.id === 'review:job').review, true);

  const stale = observed(start, dispatch, delivery, arrived, {kind:'disconnect'});
  assert.deepEqual(stale.find(row => row.id === 'work:other').details, ['Delivered · receipt-only (last known)']);
  assert.equal(stale.find(row => row.id === 'work:other').status, 'Transfer observed (last known)');
});

test('snapshot-only transfer IDs cannot acquire a work row through matching text or another run', () => {
  const cut = snapshot({received:['match'],completed:[],reviews:[],dispatched:['match'],delivered:['match']});
  assert.deepEqual(observed(cut)[0].details, ['Received']);
  const binding = {kind:'event',seq:4,type:'delivered',item:'other',transfer:'match'};
  const linked = observed(cut, binding);
  assert.deepEqual(linked.find(row => row.id === 'work:match').details, ['Received']);
  assert.deepEqual(linked.find(row => row.id === 'work:other').details, ['Delivered · match','Dispatched · match']);
  const independent = importObservations({version:1,scope:{...scope,run:'run-2'},packets:[cut]});
  assert.deepEqual(projectObservedWork(independent).map(row => row.id), ['work:match']);
});
