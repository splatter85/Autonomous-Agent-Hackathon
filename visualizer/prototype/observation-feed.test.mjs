import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {setImmediate as settle} from 'node:timers/promises';
import test from 'node:test';
import {createObservationFeed, loadObservationSource} from './observation-feed.mjs';
import {MAX_OBSERVATION_BYTES} from './observations.js';

const fixture = JSON.parse(await readFile(new URL('./fixtures/maintained-observation-fixture.json', import.meta.url)));
const origin = 'http://127.0.0.1:8000';
const source = {enabled: true, endpoint: '/prototype/fixtures/maintained-observation-fixture.json',
  provenance: fixture.provenance, producer: fixture.producer, version: fixture.version, scope: fixture.scope};
const fixtureTime = Date.parse(fixture.generatedAt);

function harness(respond, settings = source) {
  let time = fixtureTime;
  let sequence = 0;
  const timers = new Map();
  const calls = [];
  const updates = [];
  const feed = createObservationFeed(settings, {origin, now: () => time, intervalMs: 100, timeoutMs: 30,
    setTimer(callback, delay) {
      sequence += 1;
      timers.set(sequence, {callback, time: time + delay});
      return sequence;
    },
    clearTimer(id) { timers.delete(id); },
    onUpdate(state) { updates.push(state); },
    fetchImpl(url, options) {
      calls.push({url, options});
      return respond(calls.length, options.signal);
    }});
  async function advance(ms) {
    const target = time + ms;
    while (true) {
      const next = [...timers].sort((a, b) => a[1].time - b[1].time)[0];
      if (!next || next[1].time > target) break;
      const [id, event] = next;
      time = event.time;
      timers.delete(id);
      event.callback();
      await settle();
    }
    time = target;
  }
  return {feed, advance, calls, updates};
}

const json = value => new Response(JSON.stringify(value), {headers: {'content-type': 'application/json'}});
const report = (offset, packets, change) => ({...fixture, generatedAt: new Date(fixtureTime + offset).toISOString(),
  expiresAt: new Date(fixtureTime + offset + 1_000).toISOString(), packets, ...change});

test('only accepted producer heartbeats expose work records without producing occurrences', async () => {
  const workRecords = [{item: '000030', receivedAt: '2026-11-30T10:28:31.123456789+00:00', complete: true,
    completedAt: '2026-11-30T10:30:30Z', input: true, output: true}];
  const active = [{kind: 'snapshot', seq: 10, facts: {activity: {phase: 'assigned', item: '000030'}}}];
  const packets = [{kind: 'snapshot', seq: 11, facts: {}}];
  const snapshots = [report(0, active, {provenance: 'producer'}),
    report(100, packets, {provenance: 'producer', workRecords}),
    report(200, packets, {provenance: 'producer', workRecords: [...workRecords, ...workRecords]}),
    report(300, packets, {provenance: 'producer'})];
  const {feed, advance, updates} = harness(index => json(snapshots[index - 1]), {...source, provenance: 'producer'});
  feed.start();
  await settle();
  await advance(100);
  assert.deepEqual(feed.getState().view.workRecords, workRecords);
  assert.equal(feed.getState().view.workRecordsQuality, 'current');
  assert.equal(feed.getState().view.quality.activity, 'stale');
  assert.equal(feed.getState().view.completed, null);
  assert.equal(updates.at(-1).cue, null);
  await advance(100);
  assert.equal(feed.getState().view.workRecordsQuality, 'stale');
  await advance(100);
  assert.equal(feed.getState().view.workRecords, undefined);
  feed.stop();

  const replay = harness(() => json(report(0, packets, {workRecords})));
  replay.feed.start();
  await settle();
  assert.equal(replay.feed.getState().view, null);
  replay.feed.stop();
});

test('disabled setup stays inert on a remote origin and endpoint is a fixed loopback GET', async () => {
  assert.deepEqual(JSON.parse(await readFile(new URL('./observation-source.json', import.meta.url))), {enabled: false});
  const uncalled = () => { throw new Error('Unexpected fetch'); };
  assert.equal(await loadObservationSource({origin: 'https://example.test', fetchImpl: uncalled}), null);
  assert.throws(() => createObservationFeed(source, {origin: 'https://example.test', fetchImpl: uncalled}), /loopback/);
  for (const endpoint of ['https://example.test/a', '//other/a', '/foo/../a', '/foo/%2e%2e/a', '/foo/a?key=x']) {
    assert.throws(() => createObservationFeed({...source, endpoint}, {origin, fetchImpl: uncalled}), /pinned/);
  }
  const testFeed = harness(() => json(fixture));
  testFeed.feed.start();
  assert.equal(testFeed.updates[0].status, 'connecting');
  await settle();
  const [call] = testFeed.calls;
  assert.equal(call.url, origin + source.endpoint);
  assert.deepEqual({method: call.options.method, mode: call.options.mode, credentials: call.options.credentials,
    cache: call.options.cache, redirect: call.options.redirect},
  {method: 'GET', mode: 'same-origin', credentials: 'omit', cache: 'no-store', redirect: 'error'});
  const state = testFeed.feed.getState();
  assert.equal(state.provenance, 'fixture');
  assert.equal(state.status, 'current');
  assert.equal(state.generatedAt, fixture.generatedAt);
  assert.equal(state.view.workload.pending, 1);
  assert.equal(state.view.workload.active, 1);
  assert.equal(state.view.completed, null);
  assert.equal(state.view.quality.completed, 'unavailable');
  testFeed.feed.stop();
});

test('retained contradictions reject an entire polled batch and a covering snapshot quietly recovers', async () => {
  const initial = [{kind: 'snapshot', seq: 10, facts: {reviews: ['fixture-review-a']}}];
  const after = [{kind: 'event', seq: 11, type: 'role', role: 'director', active: true}];
  const contradicted = [{kind: 'event', seq: 12, type: 'completed', item: 'fiction'},
    {kind: 'event', seq: 10, type: 'review.closed', review: 'fixture-review-a'}];
  const recovery = [{kind: 'snapshot', seq: 13, facts: {reviews: ['fixture-review-a'], director: false}}];
  const records = [report(0, initial), report(100, after), report(200, contradicted),
    report(300, recovery, {recheckpoint: true})];
  const {feed, advance} = harness(index => json(records[index - 1]));
  feed.start();
  await settle();
  await advance(100);
  assert.equal(feed.getState().view.cursor, 11);
  await advance(100);
  const stale = feed.getState();
  assert.equal(stale.status, 'stale');
  assert.equal(stale.view.cursor, 11);
  assert.equal(stale.view.completed, null);
  assert.equal(stale.view.reviewCount, 1);
  assert.equal(stale.view.quality.reviews, 'stale');
  await advance(100);
  assert.equal(feed.getState().status, 'current');
  assert.equal(feed.getState().view.cursor, 13);
  assert.equal(feed.getState().view.director, false);
  feed.stop();
});

test('heartbeat repeats cannot extend original expiry and mismatched provenance can never attach', async () => {
  const samples = [
    report(0, fixture.packets, {expiresAt: new Date(fixtureTime + 150).toISOString()}),
    report(0, fixture.packets, {expiresAt: new Date(fixtureTime + 150).toISOString()}),
    report(0, fixture.packets, {expiresAt: new Date(fixtureTime + 250).toISOString()})
  ];
  const {feed, advance} = harness(index => json(samples[index - 1]));
  feed.start();
  await settle();
  await advance(149);
  assert.equal(feed.getState().status, 'current');
  await advance(1);
  assert.equal(feed.getState().status, 'stale');
  await advance(50);
  assert.equal(feed.getState().expiresAt, samples[0].expiresAt);
  feed.stop();

  for (const testResponse of [{provenance: 'producer'}, {producer: 'another-publisher'},
    {scope: {...fixture.scope, run: 'another-run'}}, {generatedAt: '2026-02-30T06:00:00Z'}]) {
    const testFeed = harness(() => json({...fixture, ...testResponse}));
    testFeed.feed.start();
    await settle();
    assert.equal(testFeed.feed.getState().status, 'unavailable');
    assert.equal(testFeed.feed.getState().view, null);
    testFeed.feed.stop();
  }
});

test('timeout, stop and restart never overlap a request or accept its late response', async () => {
  let release;
  const {feed, advance, calls, updates} = harness(index => index === 1
    ? new Promise(resolve => { release = resolve; }) : json(fixture));
  feed.start();
  feed.start();
  await advance(150);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].options.signal.aborted, true);
  assert.equal(feed.getState().status, 'unavailable');
  feed.stop();
  feed.start();
  assert.equal(calls.length, 1);
  release(json({...fixture, packets: [{kind: 'snapshot', seq: 10, facts: {completed: {total: 999}}}]}));
  await settle();
  await advance(0);
  assert.equal(calls.length, 2);
  assert.equal(feed.getState().view.completed, null);
  feed.stop();
  const afterStop = updates.length;
  await advance(500);
  assert.equal(updates.length, afterStop);
  assert.equal(feed.getState().status, 'stale');
});

test('oversize streamed bodies, HTTP failure and invalid UTF-8 cannot replace accepted facts', async () => {
  const oversized = new Response(new Uint8Array(2_000_001), {headers: {'content-type': 'application/json'}});
  const invalid = new Response(new Uint8Array([0xc3]), {headers: {'content-type': 'application/json'}});
  const replies = [json(fixture), oversized, invalid, new Response(null, {status: 404})];
  const {feed, advance} = harness(index => replies[index - 1]);
  feed.start();
  await settle();
  await advance(300);
  assert.equal(feed.getState().status, 'stale');
  assert.equal(feed.getState().view.workload.pending, 1);
  assert.equal(feed.getState().view.workload.pendingQuality, 'stale');
  feed.stop();
});

test('streamed valid JSON at the byte limit is accepted and one byte over is rejected atomically', async () => {
  const atLimit = report(100, [{kind: 'snapshot', seq: 11, facts: {completed: ['first']}}]);
  const overLimit = report(200, [{kind: 'snapshot', seq: 12, facts: {completed: ['first', 'second']}}]);
  function stream(publication, size) {
    const text = JSON.stringify(publication).padEnd(size, ' ');
    assert.deepEqual(JSON.parse(text), publication);
    const bytes = new TextEncoder().encode(text);
    assert.equal(bytes.length, size);
    const response = new Response(new ReadableStream({
      start(controller) {
        controller.enqueue(bytes.subarray(0, 128));
        controller.enqueue(bytes.subarray(128));
        controller.close();
      }
    }), {headers: {'content-type': 'application/json'}});
    assert.equal(response.headers.has('content-length'), false);
    return response;
  }

  const replies = [json(fixture), stream(atLimit, MAX_OBSERVATION_BYTES),
    stream(overLimit, MAX_OBSERVATION_BYTES + 1)];
  const {feed, advance} = harness(index => replies[index - 1]);
  feed.start();
  try {
    await settle();
    await advance(100);
    const accepted = feed.getState();
    assert.equal(accepted.status, 'current');
    assert.equal(accepted.view.cursor, 11);
    assert.deepEqual(accepted.view.completedItems, ['first']);
    assert.equal(accepted.expiresAt, atLimit.expiresAt);

    await advance(100);
    const stale = feed.getState();
    assert.equal(stale.status, 'stale');
    assert.equal(stale.view.cursor, accepted.view.cursor);
    assert.deepEqual(stale.view.completedItems, accepted.view.completedItems);
    assert.equal(stale.view.quality.completed, 'stale');
    assert.equal(stale.generatedAt, accepted.generatedAt);
    assert.equal(stale.expiresAt, accepted.expiresAt);
  } finally {
    feed.stop();
  }
});

test('newer response times cannot refresh a rollback or replace the initial snapshot', async () => {
  const initial = [{kind: 'snapshot', seq: 10, facts: {completed: {total: 3}}}];
  const backward = [{kind: 'snapshot', seq: 9, facts: {completed: {total: 3}}}];
  const missingBaseline = harness(() => json(report(0, [
    {kind: 'event', seq: 9, type: 'completed', item: 'early-event'}, ...initial
  ])));
  missingBaseline.feed.start();
  await settle();
  assert.equal(missingBaseline.feed.getState().status, 'unavailable');
  missingBaseline.feed.stop();

  const samples = [report(0, initial), report(100, backward),
    report(200, [{kind: 'snapshot', seq: 9, facts: {completed: {total: 2}}}]),
    report(300, initial)];
  const {feed, advance} = harness(index => json(samples[index - 1]));
  feed.start();
  await settle();
  await advance(200);
  const stale = feed.getState();
  assert.equal(stale.status, 'stale');
  assert.equal(stale.view.completed, 3);
  assert.equal(stale.view.cursor, 10);
  assert.equal(stale.generatedAt, samples[0].generatedAt);
  assert.equal(stale.expiresAt, samples[0].expiresAt);
  await advance(100);
  assert.equal(feed.getState().status, 'current');
  feed.stop();
});


test('retained receipt batches emit each new arrival once and cold or recovering readers stay quiet', async () => {
  const settings={...source,version:2};
  const facts=items=>({received:items,completed:[],reviews:[],dispatched:[],delivered:[],
    workerQueue:{queueId:settings.scope.queue,pending:[]},activity:{phase:'idle',item:null}});
  const snap=(seq,items)=>({kind:'snapshot',seq,facts:facts(items)});
  const received=(seq,item,kind='mailpit')=>({kind:'event',seq,type:'received',item,
    capture:{source:kind,receivedAt:'2026-11-29T12:00:00.123456+00:00'}});
  const base=snap(1,[]), a=received(2,'one'), b=received(3,'two','desk-drop');
  const batch=[base,a,b,snap(4,['one','two'])];
  const growth=[...batch,received(5,'three'),snap(6,['one','two','three'])];
  const records=[
    report(0,[base],{version:2,recheckpoint:true}),
    report(100,batch,{version:2,recheckpoint:true}),
    report(200,batch,{version:2,recheckpoint:true}),
    null,
    report(400,growth,{version:2,recheckpoint:true}),
    report(500,[...growth,received(7,'four'),snap(8,['one','two','three','four'])],{version:2,recheckpoint:true})
  ];
  const live=harness(index=>records[index-1]===null?Promise.reject(Error('offline')):json(records[index-1]),settings);
  live.feed.start();await settle();
  for(let i=0;i<5;i++)await live.advance(100);
  const emitted=live.updates.flatMap(u=>u.cues??[]);
  assert.deepEqual(emitted.map(c=>c.item),['one','two','four']);
  assert.deepEqual(emitted.map(c=>c.capture.source),['mailpit','desk-drop','mailpit']);
  assert.equal(live.feed.getState().view.received,4);
  assert.equal(Object.hasOwn(live.feed.getState(),'cues'),false);
  assert.ok(live.updates.some(u=>u.status==='stale'));
  live.feed.stop();

  const cold=harness(()=>json(report(0,batch,{version:2,recheckpoint:true})),settings);
  cold.feed.start();await settle();
  assert.equal(cold.feed.getState().view.received,2);
  assert.equal(cold.updates.flatMap(u=>u.cues??[]).length,0);
  assert.ok(cold.updates.every(u=>!u.cue));
  cold.feed.stop();
});

test('a malformed late receipt rejects the entire batch before any animation and checkpoint gaps are quiet', async()=>{
  const settings={...source,version:2};
  const facts=items=>({received:items,completed:[],activity:{phase:'idle',item:null}});
  const snap=(seq,items)=>({kind:'snapshot',seq,facts:facts(items)});
  const event=(seq,item,capture)=>({kind:'event',seq,type:'received',item,...(capture?{capture}:{})});
  const base=snap(1,[]);
  const records=[
    report(0,[base],{version:2,recheckpoint:true}),
    report(100,[base,event(2,'one'),event(3,'two',{source:'mailpit',receivedAt:'invalid'}),snap(4,['one','two'])],{version:2,recheckpoint:true}),
    report(200,[snap(10,['one','two']),event(11,'three'),snap(12,['one','two','three'])],{version:2,recheckpoint:true}),
    report(300,[snap(12,['one','two','three']),event(13,'four'),snap(14,['one','two','three','four'])],{version:2,recheckpoint:true})
  ];
  const h=harness(index=>json(records[index-1]),settings);
  h.feed.start();await settle();await h.advance(100);
  assert.equal(h.feed.getState().status,'stale');
  assert.equal(h.feed.getState().view.received,0);
  assert.equal(h.updates.flatMap(u=>u.cues??[]).length,0);
  await h.advance(100);
  assert.equal(h.feed.getState().view.received,3);
  assert.equal(h.updates.flatMap(u=>u.cues??[]).length,0);
  await h.advance(100);
  assert.deepEqual(h.updates.flatMap(u=>u.cues??[]).map(c=>[c.item,c.capture]),[['four',null]]);
  h.feed.stop();
});

test('retained tails compact indefinitely without replaying arrivals or overflowing witness history',async()=>{
  const settings={...source,version:2};
  const snap=(seq,items)=>({kind:'snapshot',seq,facts:{received:items,activity:{phase:'idle',item:null}}});
  const tail=[snap(1,[])],items=[],records=[report(0,[...tail],{version:2,recheckpoint:true})];
  let seq=1;
  for(let i=1;i<=160;i++){
    const item='item-'+i;items.push(item);
    tail.push({kind:'event',seq:++seq,type:'received',item},snap(++seq,[...items]));
    if(tail.length>15)tail.splice(0,tail.length-15);
    records.push(report(i*100,[...tail],{version:2,recheckpoint:true}));
  }
  const h=harness(index=>json(records[index-1]),settings);
  h.feed.start();await settle();
  for(let i=1;i<records.length;i++)await h.advance(100);
  assert.equal(h.feed.getState().status,'current');
  assert.equal(h.feed.getState().view.received,160);
  assert.equal(h.updates.flatMap(u=>u.cues??[]).length,160);
  h.feed.stop();
});


test('batch continuity is transient and any sequence gap suppresses all its presentation cues',async()=>{
 const settings={...source,version:2};
 const snap=(seq,items)=>({kind:'snapshot',seq,facts:{received:items,activity:{phase:'idle',item:null}}});
 const event=(seq,item)=>({kind:'event',seq,type:'received',item});
 const records=[
  report(0,[snap(1,[])],{version:2,recheckpoint:true}),
  report(100,[snap(1,[]),event(2,'one'),snap(3,['one'])],{version:2,recheckpoint:true}),
  report(200,[snap(3,['one']),event(4,'two'),snap(8,['one','two']),event(9,'three'),snap(10,['one','two','three'])],{version:2,recheckpoint:true})
 ];
 const h=harness(index=>json(records[index-1]),settings);
 h.feed.start();await settle();await h.advance(100);
 assert.equal(h.updates.at(-1).continuedFrom,1);
 assert.deepEqual(h.updates.at(-1).cues.map(c=>c.item),['one']);
 assert.equal(Object.hasOwn(h.feed.getState(),'continuedFrom'),false);
 await h.advance(100);
 assert.equal(h.feed.getState().view.received,3);
 assert.equal(h.updates.at(-1).continuedFrom,null);
 assert.deepEqual(h.updates.at(-1).cues,[]);
 assert.equal(h.updates.at(-1).cue,null);
 h.feed.stop();
});

test('only an accepted contiguous live poll releases its intermediate worker cuts',async()=>{
 const settings={...source,version:2,provenance:'producer'};
 const make=(seq,phase,item,pending,done)=>({kind:'snapshot',seq,facts:{
  activity:{phase,item},received:[],completed:done,
  workerQueue:{queueId:settings.scope.queue,pending:pending.map(item=>({item,submission:item,revision:1}))}}});
 const base=make(20,'idle',null,[],[]),ready=make(21,'idle',null,['a'],[]);
 const active=make(22,'working','a',[],[]),closed=make(23,'idle',null,[],['a']);
 const records=[[base],[base,ready,active,closed],[closed],[make(29,'idle',null,[],['a','historical'])]];
 const h=harness(n=>json(report((n-1)*100,records[n-1],{version:2,provenance:'producer',recheckpoint:true})),settings);
 h.feed.start();await settle();
 assert.deepEqual(h.updates.at(-1).paperCuts,[]);
 await h.advance(100);
 assert.deepEqual(h.updates.at(-1).paperCuts.map(c=>[c.cursor,c.phase,c.activeItem,c.completedItems]),[
  [21,'idle',null,[]],[22,'working','a',[]],[23,'idle',null,['a']]]);
 assert.equal(Object.hasOwn(h.feed.getState(),'paperCuts'),false);
 await h.advance(100);assert.deepEqual(h.updates.at(-1).paperCuts,[]);
 await h.advance(100);assert.deepEqual(h.updates.at(-1).paperCuts,[]);
 assert.deepEqual(h.feed.getState().view.completedItems,['a','historical']);
 h.feed.stop();
});

test('the terminal paper cut includes a same-watermark covering snapshot',async()=>{
 const settings={...source,version:2,provenance:'producer'};
 const facts={received:[],activity:{phase:'idle',item:null}};
 const base={kind:'snapshot',seq:1,facts};
 const receipt={kind:'event',seq:2,type:'received',item:'quick'};
 const cut={kind:'snapshot',seq:2,facts:{...facts,received:['quick'],completed:['quick']}};
 const records=[[base],[base,receipt,cut]];
 const h=harness(n=>json(report((n-1)*100,records[n-1],{version:2,provenance:'producer',recheckpoint:true})),settings);
 h.feed.start();await settle();await h.advance(100);
 assert.deepEqual(h.updates.at(-1).paperCuts.map(c=>[c.cursor,c.completedItems]),[[2,['quick']]]);
 h.feed.stop();
});

test('a pinned live desk quietly reattaches after restart; foreign desks and stale setup are refused',async()=>{
 const desk='a'.repeat(24), run=g=>'hd-'+desk+'-g'+g.repeat(16);
 const settings={...source,version:2,endpoint:'/observations.json',provenance:'producer',producer:'hermes-desk-view',
  scope:{...source.scope,run:run('1')}};
 const fresh={...settings,scope:{...settings.scope,run:run('2')}};
 const foreign={...settings,scope:{...settings.scope,run:'hd-'+'b'.repeat(24)+'-g'+'3'.repeat(16)}};
 const snap=(seq,received)=>({kind:'snapshot',seq,facts:{received,completed:[],activity:{phase:'idle',item:null}}});
 const packet=(n,s,ps)=>report(n*100,ps,{scope:s.scope,producer:s.producer,provenance:s.provenance,version:2,recheckpoint:true});
 const responses=[packet(0,settings,[snap(55,['old'])]),packet(1,fresh,[snap(1,[])]),settings,
                  packet(2,fresh,[snap(1,[])]),fresh,packet(3,foreign,[snap(2,['wrong'])])];
 const h=harness(n=>json(responses[n-1]),settings);
 h.feed.start();await settle();assert.equal(h.feed.getState().view.cursor,55);
 await h.advance(100);assert.equal(h.feed.getState().status,'stale');
 await h.advance(100);assert.equal(h.feed.getState().status,'current');assert.equal(h.feed.getState().view.cursor,1);
 assert.equal(h.updates.flatMap(s=>s.cues??[]).length,0);
 assert.equal(h.updates.filter(s=>s.status==='connecting').length,2);
 await h.advance(100);assert.equal(h.feed.getState().status,'stale');assert.equal(h.feed.getState().view.received,0);
 assert.equal(h.calls.length,6);
 h.feed.stop();
});

test('a delayed capture for a job already proven complete cannot produce an arrival',async()=>{
 const settings={...source,version:2,provenance:'producer'};
 const snap=(seq,received)=>({kind:'snapshot',seq,facts:{received,completed:['late'],activity:{phase:'idle',item:null}}});
 const base=snap(1,[]), late={kind:'event',seq:2,type:'received',item:'late',
  capture:{source:'mailpit',receivedAt:'2026-11-29T12:00:00Z'}};
 const records=[[base],[base,late,snap(3,['late'])]];
 const h=harness(n=>json(report((n-1)*100,records[n-1],{version:2,provenance:'producer',recheckpoint:true})),settings);
 h.feed.start();await settle();await h.advance(100);
 assert.equal(h.feed.getState().status,'current');assert.equal(h.feed.getState().view.received,1);
 assert.deepEqual(h.updates.at(-1).cues,[]);assert.equal(h.updates.at(-1).cue,null);h.feed.stop();
});
