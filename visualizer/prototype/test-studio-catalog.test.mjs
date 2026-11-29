import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {STUDIO_EVENTS, STUDIO_MODULES} from './test-studio-catalog.mjs';
import {SOUND_CUES} from './sound.js';
import {ROOM_EVENTS, TIME_PRESETS, WEATHER_PRESETS} from './atmosphere.mjs';
import {ROOM_CHOICES, DESK_CHOICES, TUBE_CHOICES} from './environment.js';
import {MACHINE_CHOICES, PIPE_CHOICES} from './receiving-equipment.mjs';
import {COURIER_VARIANTS, courierFrame} from './receiving-couriers.mjs';
import {DISCOVERIES} from './entertainment-director.mjs';

const byId = new Map(STUDIO_EVENTS.map(row=>[row.id,row]));
const actions = action => STUDIO_EVENTS.filter(row=>row.action===action);
const ids = choices => choices.map(choice=>choice.id);
function sameMembers(actual,expected) {
  assert.deepEqual([...actual].sort(),[...expected].sort());
}

test('registry rows are immutable, addressable and point at real source owners', async () => {
  const files = new Map();
  const modules = new Set(ids(STUDIO_MODULES));
  assert.equal(modules.size,STUDIO_MODULES.length);
  assert.equal(byId.size,STUDIO_EVENTS.length);
  assert.ok(Object.isFrozen(STUDIO_MODULES) && Object.isFrozen(STUDIO_EVENTS));
  for (const row of STUDIO_EVENTS) {
    assert.ok(modules.has(row.module) && row.id.startsWith(row.module+'.'),row.id);
    assert.ok(row.label.trim(),row.id);
    for (const value of [row,row.args,row.phases,row.requires]) assert.ok(Object.isFrozen(value),row.id);
    assert.ok(row.action===null || /^[a-z]+$/.test(row.action),row.id);
    if (row.action===null) assert.ok(row.requires.length && row.phases.length,row.id);
    const [file,symbol] = row.source.split('#');
    assert.match(file,/^[a-z][\w-]*\.(mjs|js)$/);
    if (!files.has(file)) files.set(file,await readFile(new URL(file,import.meta.url),'utf8'));
    assert.ok(symbol && files.get(file).includes(symbol),row.id+' -> '+row.source);
  }
  for (const {id} of STUDIO_MODULES) assert.ok(STUDIO_EVENTS.some(row=>row.module===id && row.action),id);
});

test('every explicit courier has an authentic unique choreography, and neutral has no actor', () => {
  const physical = actions('receiving').filter(row=>row.args.route==='desk-drop');
  const expected = Object.entries(COURIER_VARIANTS).flatMap(([courier,variants])=>
    Object.keys(variants).map(variant=>courier+'/'+variant));
  sameMembers(physical.map(({args})=>args.courier+'/'+args.variant),expected);
  for (const {args} of physical) {
    const entry = courierFrame({...args,progress:.1});
    const contact = courierFrame({...args,progress:.60});
    assert.equal(entry.phase,'entry');
    assert.equal(contact.phase,'contact');
    assert.equal(contact.courier,args.courier);
    assert.equal(contact.variant,args.variant);
  }
  assert.deepEqual(byId.get('receiving.unknown').args,{route:'unknown'});
  assert.deepEqual(byId.get('receiving.email').args,{route:'email'});
});

test('all discovery and equipment owners have a corresponding inventory selection', () => {
  const storyKinds = new Set(actions('desk').map(row=>row.args.kind));
  for (const row of actions('life')) {
    storyKinds.add(row.args.kind==='passer'?'passer-'+row.args.locomotion:row.args.kind);
  }
  for (const {id,group} of DISCOVERIES) {
    if (group==='Workshop') assert.ok(storyKinds.has(id),id);
    else assert.equal(byId.get('outdoors.'+id)?.args.kind,id);
  }
  for (const kind of ['duck-squeak','cart-double-take']) {
    sameMembers(STUDIO_EVENTS.filter(row=>row.args.kind===kind && row.module==='office').map(row=>row.args.variant),[0,1]);
  }
  const settings = actions('environment');
  for (const [setting,expected] of [['room',ids(ROOM_CHOICES)],['desk',ids(DESK_CHOICES)],['tube',ids(TUBE_CHOICES)],
    ['machine',ids(MACHINE_CHOICES)],['inbound',ids(PIPE_CHOICES)],['outlet',ids(PIPE_CHOICES)],
    ['time',Object.keys(TIME_PRESETS)],['weather',WEATHER_PRESETS]]) {
    sameMembers(settings.filter(row=>row.args.setting===setting).map(row=>row.args.value),expected);
  }
  for (const [room,events] of Object.entries(ROOM_EVENTS)) {
    sameMembers(actions('outdoor').filter(row=>row.args.room===room).map(row=>row.args.kind),ids(events));
  }
  sameMembers(actions('audio').map(row=>row.args.cue),SOUND_CUES);
});

test('the four work outcomes and their separately triggered interventions stay distinct', () => {
  const work = actions('work');
  sameMembers(work.filter(row=>row.args.long===false).map(row=>row.args.outcome),['dispatch','local','review','split']);
  sameMembers(work.filter(row=>row.args.intervention).map(row=>row.args.intervention),['incoming','director','continuity','resolve-review']);
  assert.deepEqual(byId.get('work.extended').args,{outcome:'dispatch',long:true});
  assert.ok(!byId.get('work.review').phases.includes('Write three rows with four strokes each'));
  assert.ok(byId.get('work.split').phases.includes('Prepare separate note'));
});

test('pose choices cover the canonical manual controls and fixed-shell restrictions', async () => {
  const html = await readFile(new URL('index.html',import.meta.url),'utf8');
  for (const kind of ['preset','view','expression']) {
    const expected = Array.from(html.matchAll(new RegExp('data-'+kind+'="([^"]+)"','g')),m=>m[1]);
    sameMembers(actions('pose').filter(row=>row.args.kind===kind).map(row=>row.args.value),expected);
  }
  for (const match of html.matchAll(/data-pose="([^"]+)"/g)) {
    assert.ok(actions('pose').some(row=>row.args.kind===match[1]),match[1]);
  }
  assert.match(byId.get('pose.tilt').requires.join(' '),/Atlas/);
  assert.match(byId.get('worker.idle-chin').requires.join(' '),/C-3PO/);
  sameMembers(actions('idle').filter(row=>row.args.kind==='wake').map(row=>row.args.wake),['spontaneous','alarm','bird']);
});
