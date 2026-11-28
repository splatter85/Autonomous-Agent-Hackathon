import test from 'node:test';
import assert from 'node:assert/strict';
import {importObservations} from './observations.js';
import {projectObservedWorkPage, compactWorkTitle, expandedWorkDetails} from './work-list.js';
import {CHARACTER_DISPLAY_NAMES} from './appearance.js';

const scope = {source:'fixture-publisher',run:'fixture-run',worker:'worker',queue:'review'};
const cut = (seq, facts) => ({kind:'snapshot',seq,facts});
const view = (packets, version=2) => importObservations({version,scope,packets});
const rows = packets => projectObservedWorkPage(view(packets)).rows;
const origin = {item:'mail-1',email:'dispatch@example.invalid',sender:'Fixture desk',source:'Fixture mailbox'};
const facts = {received:['mail-1'],completed:[],reviews:['mail-1']};

test('origin is scoped to the supplied item and source facts, independent of matching review IDs', () => {
  const [job, review] = rows([cut(5,{...facts,assignmentOrigins:[origin,{item:'invisible',sender:'Other'}]})]);
  assert.equal(compactWorkTitle(job),'mail-1 · dispatch@example.invalid');
  assert.deepEqual(expandedWorkDetails(job),['Email · dispatch@example.invalid','Sender · Fixture desk',
    'Assignment source · Fixture mailbox','Observation source · fixture-publisher','Received']);
  assert.equal(compactWorkTitle(review),'mail-1');
  assert.ok(!expandedWorkDetails(review).some(line=>line.includes('Fixture desk')));
  assert.equal(CHARACTER_DISPLAY_NAMES.nexus,'Sonny');
  assert.equal(CHARACTER_DISPLAY_NAMES.aureus,'C-3PO');
});

test('unknown sender, stale origins, empty replacement and data-only metadata stay truthful', () => {
  const baseline = cut(5,{...facts,assignmentOrigins:[origin]});
  const [stale] = rows([baseline,cut(6,facts)]);
  assert.match(compactWorkTitle(stale),/last known/);
  assert.ok(expandedWorkDetails(stale).includes('Sender · Fixture desk (last known)'));
  const [cleared] = rows([baseline,cut(6,{...facts,assignmentOrigins:[]})]);
  assert.deepEqual(expandedWorkDetails(cleared),['Sender unknown','Observation source · fixture-publisher','Received']);
  const [legacy] = projectObservedWorkPage(view([cut(5,facts)],1)).rows;
  assert.equal(compactWorkTitle(legacy),'mail-1');
  assert.ok(expandedWorkDetails(legacy).includes('Sender unknown'));
  assert.deepEqual(rows([cut(5,{received:[],completed:[],reviews:[],assignmentOrigins:[origin]})]),[]);
});

test('same-position origin snapshots reject disagreements and never reinterpret v1', () => {
  const baseline = cut(5,{...facts,assignmentOrigins:[origin]});
  assert.throws(()=>view([baseline,cut(5,{assignmentOrigins:[{...origin,sender:'Different'}]})]),/Conflicting/);
  assert.throws(()=>view([baseline],1),/Unexpected field/);
  for(const invalid of [[origin,origin],[{...origin,email:'line\nbreak@example.invalid'}],[{item:'mail-1'}]]) {
    assert.throws(()=>view([cut(2,{assignmentOrigins:invalid})]),TypeError);
  }
});
