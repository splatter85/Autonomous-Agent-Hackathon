import test from 'node:test';
import assert from 'node:assert/strict';
import {createPreviewState,applyPreviewEvent,counters} from './preview-state.js';

const event=(id,type,extra={})=>({id,type,item:'paper-a',...extra});
test('completion does not invent a dispatch',()=>{
  let s=applyPreviewEvent(createPreviewState(),event('in','intake'));
  s=applyPreviewEvent(s,event('done','work.completed'));
  assert.deepEqual(counters(s),{received:1,completed:1,reviewCount:0});
  assert.deepEqual(s.dispatched,[]);assert.equal(s.paper,'completed');
});
test('duplicate delivery and repeated item dispatch cannot create a second departure',()=>{
  let s=applyPreviewEvent(createPreviewState(),event('send','dispatch'));
  s=applyPreviewEvent(s,event('delivered','delivery'));assert.equal(s.phase,'delivered');
  const old=s;s=applyPreviewEvent(s,event('delivered','delivery'));assert.equal(s,old);
  s=applyPreviewEvent(s,event('resent-event','dispatch'));assert.equal(s.phase,'delivered');assert.equal(s.dispatched.length,1);
});
test('safe result can be sent while a separate unresolved review note remains',()=>{
  let s=applyPreviewEvent(createPreviewState(),event('note','review.open',{reviewId:'note-a',retainedNote:true}));
  s=applyPreviewEvent(s,event('done','work.completed'));s=applyPreviewEvent(s,event('send','dispatch'));
  assert.equal(s.completed.length,1);assert.equal(s.dispatched.length,1);assert.deepEqual(s.reviews,['note-a']);
  s=applyPreviewEvent(s,event('rest','idle'));assert.deepEqual(s.reviews,['note-a']);
});
test('resolving one review identity preserves other entries and never completes work',()=>{
  let s=createPreviewState();for(const id of ['a','b'])s=applyPreviewEvent(s,event(id,'review.open',{reviewId:id}));
  s=applyPreviewEvent(s,event('close','review.closed',{reviewId:'a'}));assert.deepEqual(s.reviews,['b']);assert.equal(s.completed.length,0);assert.equal(s.dispatched.length,0);
});
test('flagged intake is allowed only with an established review route',()=>{
  assert.throws(()=>applyPreviewEvent(createPreviewState(),event('bad','intake',{flagged:true})),/established review route/);
  let s=applyPreviewEvent(createPreviewState(),event('flag','intake',{flagged:true,reviewRoute:true,reviewId:'note-a'}));
  s=applyPreviewEvent(s,event('route','review.open',{reviewId:'note-a'}));assert.equal(s.intake,'off');assert.equal(s.reviews.length,1);assert.equal(s.completed.length,0);
});
test('role panels are independent',()=>{
  let s=createPreviewState();s=applyPreviewEvent(s,event('d','role',{role:'director',active:true}));s=applyPreviewEvent(s,event('c','role',{role:'continuity',active:true}));
  s=applyPreviewEvent(s,event('d-off','role',{role:'director',active:false}));assert.equal(s.director,false);assert.equal(s.continuity,true);assert.equal(s.received.length,0);
});
test('original state and input event are never mutated',()=>{
  const before=createPreviewState(),e=event('one','intake');const copy=structuredClone(before);const ec=structuredClone(e);applyPreviewEvent(before,e);assert.deepEqual(before,copy);assert.deepEqual(e,ec);
});
test('unrelated completion, dispatch, delivery and review do not replace active paper',()=>{
  let s=applyPreviewEvent(createPreviewState(),event('start-a','work.started'));
  for(const [i,type] of ['work.completed','dispatch','delivery','review.open'].entries()){
    s=applyPreviewEvent(s,event('b-'+i,type,{item:'paper-b',reviewId:'note-b'}));
    assert.equal(s.activeItem,'paper-a');assert.equal(s.phase,'working');assert.equal(s.paper,'working');
  }
  assert.equal(s.completed.length,1);assert.equal(s.dispatched.length,1);assert.equal(s.reviews.length,1);
});
test('an intake redelivery neither replays arrival nor reopens a resolved note',()=>{
  let s=applyPreviewEvent(createPreviewState(),event('first','intake',{flagged:true,reviewRoute:true,reviewId:'note-a'}));
  assert.equal(s.reviews.length,0,'membership begins at the separately evidenced review entry');
  s=applyPreviewEvent(s,event('entry','review.open',{reviewId:'note-a'}));
  s=applyPreviewEvent(s,event('resolve','review.closed',{reviewId:'note-a'}));
  const phase=s.phase;s=applyPreviewEvent(s,event('redelivery','intake',{flagged:true,reviewRoute:true,reviewId:'note-a'}));
  assert.equal(s.reviews.length,0);assert.equal(s.phase,phase);assert.equal(s.received.length,1);assert.equal(s.paper,null);
});

test('delivery-only evidence never fabricates a dispatch record or second departure',()=>{
 let s=applyPreviewEvent(createPreviewState(),event('delivered-only','delivery'));
 assert.deepEqual(s.dispatched,[]);assert.deepEqual(s.delivered,['paper-a']);assert.deepEqual(s.departures,['paper-a']);assert.equal(s.phase,'delivered');
 s=applyPreviewEvent(s,event('late-dispatch','dispatch'));assert.equal(s.phase,'delivered');assert.equal(s.departures.length,1);
});
test('explicit idle ends active worker correlation while preserving completed paper and review facts',()=>{
 let s=applyPreviewEvent(createPreviewState(),event('in','intake'));
 s=applyPreviewEvent(s,event('done','work.completed'));s=applyPreviewEvent(s,event('idle','idle'));
 assert.equal(s.activeItem,null);assert.equal(s.paper,'completed');assert.equal(s.completed.length,1);
});

test('a fresh incoming assignment during writing is queued without stealing the active paper',()=>{
 let s=applyPreviewEvent(createPreviewState(),event('in','intake'));
 s=applyPreviewEvent(s,event('start','work.started'));
 const current={active:s.activeItem,phase:s.phase,paper:s.paper,status:s.status};
 s=applyPreviewEvent(s,event('overlap','intake',{item:'paper-b'}));
 assert.deepEqual({active:s.activeItem,phase:s.phase,paper:s.paper,status:s.status},current);
 assert.deepEqual(s.queued,['paper-b']);assert.deepEqual(counters(s),{received:2,completed:0,reviewCount:0});
 const seen=s;s=applyPreviewEvent(s,event('overlap','intake',{item:'paper-b'}));assert.equal(s,seen);
 s=applyPreviewEvent(s,event('again','intake',{item:'paper-b'}));assert.deepEqual(s.queued,['paper-b']);
 s=applyPreviewEvent(s,event('done','work.completed'));assert.deepEqual(s.completed,['paper-a']);
 s=applyPreviewEvent(s,event('idle','idle'));assert.deepEqual(s.queued,['paper-b']);assert.equal(s.activeItem,null);
 s=applyPreviewEvent(s,event('start-b','work.started',{item:'paper-b'}));assert.deepEqual(s.queued,[]);assert.equal(s.activeItem,'paper-b');
});

test('an explicitly queued demonstration arrival after a work stop never starts work or adds a completion',()=>{
 let s=applyPreviewEvent(createPreviewState(),event('queued','intake',{item:'paper-b',queued:true}));
 assert.equal(s.phase,'idle');assert.equal(s.activeItem,null);assert.equal(s.paper,null);
 assert.deepEqual(s.queued,['paper-b']);assert.deepEqual(s.completed,[]);assert.deepEqual(s.dispatched,[]);
});

test('starting another sample retires only the interrupted work owner',()=>{
 let state=createPreviewState();
 state=applyPreviewEvent(state,event('first','intake'));
 state=applyPreviewEvent(state,event('start','work.started'));
 state=applyPreviewEvent(state,event('queue','intake',{item:'overlap',queued:true}));
 state=applyPreviewEvent(state,event('entry','review.open',{item:'other',reviewId:'prior'}));
 state=applyPreviewEvent(state,event('other-stop','sample.interrupted',{item:'unrelated'}));
 assert.equal(state.activeItem,'paper-a');
 state=applyPreviewEvent(state,event('stop','sample.interrupted'));
 assert.equal(state.activeItem,null);assert.equal(state.paper,null);
 assert.deepEqual(state.queued,['overlap']);assert.deepEqual(state.reviews,['prior']);
 assert.deepEqual(state.received,['paper-a','overlap']);assert.deepEqual(state.completed,[]);
 state=applyPreviewEvent(state,event('flag','intake',{item:'paper-b',flagged:true,reviewRoute:true,reviewId:'new'}));
 state=applyPreviewEvent(state,event('file','review.open',{item:'paper-b',reviewId:'new'}));
 assert.equal(state.activeItem,'paper-b');assert.equal(state.phase,'review');
 assert.deepEqual(state.queued,['overlap']);assert.deepEqual(state.reviews,['prior','new']);
 assert.deepEqual(state.history.map(e=>e.id),['first','start','queue','entry','other-stop','stop','flag','file']);
});
