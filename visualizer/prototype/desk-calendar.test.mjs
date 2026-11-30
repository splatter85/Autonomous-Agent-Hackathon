import {test} from 'node:test';
import assert from 'node:assert/strict';
import {CALENDAR_PATH,isDeskCalendarSource,projectCalendar} from './desk-calendar.mjs';
import {WORK_LIST_PROFILE} from './desk-orders.mjs';

const event={title:'Receiving review',start_utc:'2026-11-30T23:00:00Z',end_utc:'2026-12-01T00:05:00Z',timezone:'America/Chicago',order_id:'000042'};
const desk={producer:'hermes-desk-view',provenance:'producer',endpoint:'/observations.json'};
test('only the attached loopback desk can fetch; never a demo, import, studio fixture or foreign host',()=>{
  assert.equal(CALENDAR_PATH,'/api/desk-calendar');
  for(const hostname of ['127.0.0.1','[::1]'])assert.ok(isDeskCalendarSource(desk,{protocol:'http:',hostname}));
  for(const source of [null,{...desk,provenance:'fixture'},{...desk,producer:'other'}])
    assert.equal(isDeskCalendarSource(source,{protocol:'http:',hostname:'127.0.0.1'}),false);
  assert.equal(isDeskCalendarSource(desk,{protocol:'https:',hostname:'example.org'}),false);
});
test('unavailable, malformed and empty are distinct; invalid or reversed time is not booked',()=>{
  assert.equal(projectCalendar({status:'unavailable',events:[event]}),null);
  assert.equal(projectCalendar({status:'ready',events:null}),null);
  assert.equal(projectCalendar({status:'ready',events:[{...event,end_utc:event.start_utc}]}),null);
  assert.deepEqual(projectCalendar({status:'ready',events:[]}),[]);
});
test('sort real events; format Chicago time across UTC midnight; preserve literal titles; link only verified work',()=>{
  const later={...event,start_utc:'2026-12-01T23:00:00Z',end_utc:'2026-12-02T08:00:00Z',order_id:'000001',title:'<draft>'};
  const rows=projectCalendar({status:'ready',events:[later,event]},{profile:WORK_LIST_PROFILE,rows:[{number:'000042'}]});
  assert.deepEqual(rows.map(e=>e.order),['000042',null]);
  assert.match(rows[0].day,/November 30, 2026/);assert.match(rows[0].time,/5:00/);assert.match(rows[0].until,/6:05/);
  assert.equal(rows[1].title,'<draft>');assert.match(rows[1].until,/December 2/);
  for(const work of [null,{profile:'replay',rows:[{number:'000042'}]}, {profile:WORK_LIST_PROFILE,unreadable:true,rows:[{number:'000042'}]}])
    assert.equal(projectCalendar({status:'ready',events:[event]},work)[0].order,null);
});
test('unsupported timezone falls back to labeled UTC; midnight remains clock time (not fabricated all-day)',()=>{
  const [row]=projectCalendar({status:'ready',events:[{...event,start_utc:'2026-11-30T00:00:00Z',timezone:'Unknown/Zone'}]});
  assert.equal(row.zone,'UTC');assert.match(row.time,/12:00/);assert.doesNotMatch(row.time,/all.day/i);
});
