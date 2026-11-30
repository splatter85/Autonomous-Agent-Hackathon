import test from 'node:test';
import assert from 'node:assert/strict';
import {createPreviewState, applyPreviewEvent} from './preview-state.js';
import {importObservations} from './observations.js';
import {projectDemoWork, projectObservedWork, projectObservedWorkPage, projectStatusWorkPage, expandedWorkDetails, workRecordDetails, OBSERVATION_PAGE_SIZE, OBSERVATION_ROW_DETAILS} from './work-list.js';

const scope = {source:'fixture',run:'run-1',worker:'pixel',queue:'desk'};
const snapshot = facts => ({kind:'snapshot',seq:5,facts});
const observed = (...packets) => projectObservedWork(importObservations({version:1,scope,packets}));
const demo = (...events) => events.reduce((s,e,i)=>applyPreviewEvent(s,{id:String(i),...e}),createPreviewState());

test('approved work records preserve work row keys, original times, and current-only fixed links', () => {
  const view = importObservations({version: 1, scope, packets: [snapshot({activity: {phase: 'assigned', item: 'earlier'}})]});
  const workRecords = [{item: '000030', receivedAt: '2026-11-30T10:28:31.123456789+00:00', complete: true,
    completedAt: null, input: true, output: true}];
  const observation = {...view, workRecords, workRecordsQuality: 'current'};
  const rows = projectObservedWork(observation);
  assert.deepEqual(rows.slice(0, 2).map(row => row.id), ['work:earlier', 'work:000030']);
  assert.deepEqual(workRecordDetails(rows[1]), {current: true,
    times: [{label: 'Received', value: workRecords[0].receivedAt}, {label: 'Completed', value: null}],
    links: [{label: 'View input', href: '/work-artifacts/000030/input'}, {label: 'View output', href: '/work-artifacts/000030/output'}]});
  assert.equal(projectStatusWorkPage({observation}, 'completed').rows[0].id, 'work:000030');
  const stale = projectObservedWork({...observation, workRecordsQuality: 'stale'})[1];
  assert.equal(stale.completionQuality, 'stale');
  assert.deepEqual(workRecordDetails(stale).links, []);
});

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

test('paged work preserves every row, review namespace, totals and expanded details', () => {
  const received = Array.from({length:OBSERVATION_PAGE_SIZE + 3}, (_,i) => 'job-'+i);
  const reviews = Array.from({length:OBSERVATION_PAGE_SIZE}, (_,i) => 'job-'+i);
  const facts = {received, reviews, completed: {total: 10}};
  const view = importObservations({version:1,scope,packets:[snapshot(facts)]});
  const all = projectObservedWork(view);
  const pages = [0,1,2].map(page => projectObservedWorkPage(view, page));
  assert.deepEqual(pages.flatMap(page=>page.rows), all);
  assert.deepEqual(pages.map(page=>page.rows.length), [50,50,4]);
  assert.ok(pages.every(page=>page.total === 104 && page.pageCount === 3));
  assert.ok(pages[1].rows.find(row=>row.id === 'review:job-0').details.includes('Queue as of sequence 5'));
  assert.ok(pages[2].rows.at(-1).details.includes('Completed · 10'));
  assert.equal(projectObservedWorkPage(view,100).page,2);
  const empty = importObservations({version:1,scope,packets:[snapshot({received:[],completed:[],reviews:[]})]});
  assert.deepEqual(projectObservedWorkPage(empty), {rows:[],total:0,page:0,pageCount:0,pageSize:50});
});

test('current activity takes row priority while completion remains independently recorded', () => {
  const completed = snapshot({received:['job'],completed:['job'],reviews:['job']});
  const activity = {kind:'snapshot',seq:6,facts:{activity:{phase:'waiting.approval',item:'job'}}};
  const [work, review] = observed(completed,activity);
  assert.equal(work.status,'Waiting for approval');
  assert.equal(work.completed,true);
  assert.equal(work.completionQuality,'stale');
  assert.ok(work.details.includes('Completed (last known)'));
  assert.equal(review.id,'review:job');
  const [stale] = observed(completed,activity,{kind:'snapshot',seq:7,facts:{completed:['job']}});
  assert.equal(stale.status,'Completed');
  assert.equal(stale.completionQuality,'current');
  assert.ok(stale.details.includes('Reported activity · Waiting for approval (last known)'));
});

test('the worker completed phase does not read as verified item completion', () => {
  const activity = {phase:'completed',item:'job'};
  const report = importObservations({version:1,scope,packets:[snapshot({
    received:['job'],completed:[],reviews:[],activity
  })]});
  const [work] = projectObservedWork(report);
  assert.equal(report.completed,0);
  assert.equal(work.completed,false);
  assert.equal(work.status,'Reported activity · Completed');
  assert.ok(work.details.includes('Received'));
  const [verified] = observed(snapshot({received:['job'],completed:['job'],reviews:[],activity}));
  assert.equal(verified.status,'Completed');
  assert.equal(verified.completed,true);
});

test('authored pending rows preserve the reviewed revision without claiming a completed job', () => {
  const report = importObservations({version:2,scope,packets:[snapshot({
    received:[],completed:[],reviews:[],workerQueue:{queueId:'worker-queue',pending:[
      {submission:'mail-order',item:'job',revision:2},{submission:'desk-order',item:'job',revision:1}
    ]}
  })]});
  const [work] = projectObservedWorkPage(report).rows;
  assert.equal(work.status,'Pending assignment');
  assert.equal(work.completed,false);
  assert.deepEqual(work.details, ['Worker queue · mail-order · revision 2','Worker queue · desk-order · revision 1']);
});

test('an expansion with many submissions stays bounded and reports its exact overflow', () => {
  const pending = Array.from({length:2047},(_,i)=>({submission:'order-'+i,item:'job',revision:0}));
  const report = importObservations({version:2,scope,packets:[snapshot({
    received:[],completed:[],reviews:[],activity:{phase:'working',item:'job'},
    workerQueue:{queueId:'worker-queue',pending}
  })]});
  const [work] = projectObservedWorkPage(report).rows;
  assert.equal(report.workload.pending,2047);
  assert.equal(work.status,'Working');
  assert.equal(work.details[0],'Reported activity · Working');
  assert.equal(work.details.length,OBSERVATION_ROW_DETAILS+1);
  assert.equal(work.details.at(-1),'2028 more reported details');
});

const inspectDemo = (state, facet, page) => projectStatusWorkPage({demoState:state}, facet, page);
const inspectObservation = (view, facet, page) => projectStatusWorkPage({observation:view}, facet, page);
const observation = (...packets) => importObservations({version:2,scope,packets});

test('physical intake selects real pending and cumulative identities before paging, with distinct totals', () => {
  const names = Array.from({length:62}, (_, i) => 'received-' + i);
  const pending = [{item:'queued',submission:'first',revision:0},{item:'queued',submission:'second',revision:0}];
  const view = observation(snapshot({received:names,completed:['completion-only'],reviews:['orphan'],
    workerQueue:{queueId:'in',pending},activity:{phase:'working',item:'activity-only'}}));
  const first = inspectObservation(view, 'intake');
  const second = inspectObservation(view, 'intake', 2);
  assert.equal(first.total,63);
  assert.equal(first.pageCount,2);
  assert.match(first.summary,/Pending 2.*Received in total 62/);
  assert.deepEqual(first.details,['Worker queue as of sequence 5','Received as of sequence 5']);
  assert.deepEqual(first.rows[0].details,['Worker queue · first · revision 0','Worker queue · second · revision 0']);
  assert.equal(second.page,1);
  assert.equal(second.rows.at(-1).id,'work:received-61');
  const completed = inspectObservation(view,'completed');
  assert.deepEqual(completed.rows.map(row=>row.id),['work:completion-only']);
  assert.equal(completed.summary,'Completed 1');
});

test('physical facets keep anonymous totals, empty sets and unavailable evidence distinct', () => {
  const first = observation(snapshot({received:{total:9},completed:{total:2},reviews:[],director:false}));
  const intake = inspectObservation(first,'intake');
  assert.equal(intake.total,0);
  assert.match(intake.summary,/Pending unavailable.*Received in total 9/);
  assert.ok(intake.details.some(line=>line.includes('named receipts')));
  const completion = inspectObservation(first,'completed');
  assert.equal(completion.total,0);
  assert.equal(completion.summary,'Completed 2');
  assert.ok(completion.details.some(line=>line.includes('named completions')));
  assert.equal(inspectObservation(first,'dispatch').summary,'Dispatched unavailable');
  assert.equal(inspectObservation(first,'review').summary,'Unresolved review slips 0');
  assert.equal(inspectObservation(first,'director').summary,'Director inactive');
  assert.equal(inspectObservation(first,'continuity').summary,'Continuity unavailable');
});

test('physical dispatch preserves snapshot transfer identity and only accepted item bindings', () => {
  const first = snapshot({received:['same'],completed:['same'],reviews:['same'],
    dispatched:['same'],delivered:['received-only'],assignmentOrigins:[{item:'same',sender:'Owned by work'}]});
  const event = {kind:'event',seq:6,type:'dispatched',transfer:'out-2',item:'same'};
  const view = observation(first,event);
  const inspection = inspectObservation(view,'dispatch');
  assert.equal(inspection.summary,'Dispatched 2');
  const [unbound,bound] = inspection.rows;
  assert.deepEqual(inspection.rows.map(row=>row.id),['transfer:same','transfer:out-2']);
  assert.deepEqual([unbound.completed,unbound.origin,unbound.boundItem],[false,undefined,undefined]);
  assert.ok(expandedWorkDetails(unbound).includes('Work item unavailable'));
  assert.ok(!expandedWorkDetails(unbound).some(line=>line.includes('Owned by work')));
  assert.deepEqual([bound.completed,bound.boundItem,bound.origin.sender],[false,'same','Owned by work']);
  assert.ok(expandedWorkDetails(bound).includes('Work item · same'));
  assert.ok(expandedWorkDetails(bound).includes('Observation source · fixture'));
  assert.equal(inspectObservation(view,'review').rows[0].id,'review:same');
  const future = observation(first,{...event,seq:8});
  assert.deepEqual(inspectObservation(future,'dispatch').rows.map(row=>row.id),['transfer:same']);
  const stale = inspectObservation(observation(first,event,{kind:'disconnect'}),'dispatch');
  assert.ok(stale.rows.every(row=>row.status==='Dispatched (last known)'));
  assert.equal(stale.summary,'Dispatched 2 (last known)');
});

test('physical dispatch can name an accepted event when the independent dispatch total is unknown', () => {
  const view = observation(snapshot({completed:[],reviews:[]}),
    {kind:'event',seq:6,type:'dispatched',item:'job',transfer:'tx'});
  const page = inspectObservation(view,'dispatch');
  assert.equal(page.summary,'Dispatched unavailable');
  assert.equal(page.rows[0].id,'transfer:tx');
  assert.equal(page.rows[0].status,'Dispatched');
});

test('physical role summaries preserve each role watermark and never synthesize work history', () => {
  const view = observation(snapshot({director:true,continuity:true,reviews:['old']}),
    {kind:'snapshot',seq:6,facts:{continuity:false,reviews:[]}});
  const director = inspectObservation(view, 'director');
  const continuity = inspectObservation(view, 'continuity');
  assert.deepEqual([director.summary,director.details,director.rows],
    ['Director active (last known)',['Director as of sequence 5'],[]]);
  assert.deepEqual([continuity.summary,continuity.details,continuity.rows],
    ['Continuity inactive',['Continuity as of sequence 6'],[]]);
  assert.equal(director.emptyText,'');
  assert.equal(inspectObservation(view,'review').total,0);
});

test('physical demonstration views distinguish local completion, dispatch, delivery and owned review slips', () => {
  const state = demo({type:'intake',item:'local'}, {type:'work.completed',item:'local'}, {type:'idle'},
    {type:'intake',item:'sent'}, {type:'work.completed',item:'sent'}, {type:'dispatch',item:'sent'},
    {type:'review.open',reviewId:'slip',item:'sent'}, {type:'review.open',reviewId:'same'},
    {type:'delivery',item:'receipt-only'}, {type:'intake',item:'in-queue',queued:true},
    {type:'role',role:'continuity',active:true});
  const before = structuredClone(state);
  const intake = inspectDemo(state,'intake');
  assert.match(intake.summary,/Pending 1.*Received in total 3/);
  assert.equal(intake.rows[0].status,'Pending assignment');
  assert.deepEqual(inspectDemo(state,'dispatch').rows.map(row=>[row.id,row.status]),[['work:sent','Dispatched']]);
  assert.deepEqual(inspectDemo(state,'completed').rows.map(row=>row.id),['work:local','work:sent']);
  const reviews = inspectDemo(state,'review');
  assert.equal(reviews.rows.length,2);
  assert.ok(reviews.rows[0].details.includes('Work item · sent'));
  assert.ok(!reviews.rows[1].details.some(line=>line.startsWith('Work item')));
  assert.equal(inspectDemo(state,'continuity').summary,'Continuity active');
  assert.deepEqual(inspectDemo(state,'director').rows,[]);
  assert.deepEqual(state,before);
});

test('physical inspection pages transfer and review identities and bounds detailed intake expansion', () => {
  const ids = Array.from({length:54}, (_, i) => 'identity-' + i);
  const pending = ids.map((submission,i)=>({submission,item:'one',revision:i}));
  const view = observation(snapshot({dispatched:ids,delivered:[],reviews:ids,
    workerQueue:{queueId:'desk',pending},assignmentOrigins:[{item:'one',source:'source A'}]}));
  for (const facet of ['dispatch','review']) {
    const pages = [0,1].map(i=>inspectObservation(view,facet,i));
    assert.deepEqual(pages.map(page=>page.rows.length),[50,4]);
    assert.deepEqual(pages.flatMap(page=>page.rows.map(row=>row.title)),ids);
    assert.equal(inspectObservation(view,facet,-1).page,0);
  }
  const [job] = inspectObservation(view,'intake').rows;
  const expanded = expandedWorkDetails(job);
  assert.equal(expanded.length,OBSERVATION_ROW_DETAILS+1);
  assert.equal(expanded.at(-1),'38 more reported details');
});

test('physical inspection does not promote stale independent totals when later accepted IDs exist', () => {
  const view = observation(snapshot({received:[],completed:[],reviews:[]}),
    {kind:'snapshot',seq:6,facts:{received:{total:1},completed:{total:1}}},
    {kind:'event',seq:7,type:'completed',item:'late'});
  const page = inspectObservation(view,'completed');
  assert.equal(page.summary,'Completed 1 (last known)');
  assert.ok(page.details.includes('Completed as of sequence 6'));
  assert.deepEqual(page.rows.map(row=>[row.id,row.completionQuality]),[['work:late','current']]);
});
