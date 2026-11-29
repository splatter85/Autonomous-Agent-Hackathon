/** Exercise mixed authoritative facets with disposable C20 source identities. */
import assert from 'node:assert/strict';
import {writeFileSync, mkdirSync} from 'node:fs';
import {dirname} from 'node:path';
import {applyObservation, applyObservationBatch, createObservationState, observationView} from '../observations.js';
import {projectObservedWorkPage, expandedWorkDetails} from '../work-list.js';

const output = process.argv[2];
if (!output) throw new Error('Pass a new receipt path');
const scope = {source:'c20-fixture',run:'disposable',worker:'one',queue:'review-q'};
const queueId = 'pending-q';
const jobs = ['one','two','three'].map((item, i) => ({item, submission:'sub-' + i, revision:1}));
const initial = {kind:'snapshot', seq:10, facts:{
  received:['active'], completed:[], dispatched:[], delivered:[], reviews:[],
  director:false, continuity:false, activity:{phase:'working',item:'active'},
  workerQueue:{queueId,pending:jobs}, assignmentOrigins:[{item:'active',sender:'Fixture desk'}]
}};
const first = applyObservation(createObservationState(scope,2),initial);
const event = (seq,type,fields) => ({kind:'event',seq,type,...fields});
const role = (seq,role,active) => event(seq,'role',{role,active});
const results = [];
function verify(name, fn) {
  try { const detail = fn(); results.push({name,passed:true,detail}); }
  catch(error) { results.push({name,passed:false,error:String(error.stack)}); }
}
verify('All five changed permutations reject at the same cut, and a later cut can reorder', () => {
  const before = observationView(first);
  let rejected = 0;
  for (const i of [0,1,2]) for (const j of [0,1,2]) {
    if (i===j || (i===0&&j===1)) continue;
    const k = 3-i-j;
    const changed = {kind:'snapshot',seq:10,facts:{workerQueue:{queueId,pending:[jobs[i],jobs[j],jobs[k]]}}};
    assert.throws(()=>applyObservation(first,changed),/Conflicting/);
    assert.deepEqual(observationView(first),before);
    const later = observationView(applyObservation(first,{...changed,seq:11}));
    assert.deepEqual(later.pending,[jobs[i],jobs[j],jobs[k]]);
    rejected++;
  }
  assert.equal(rejected,5);
  return {rejected,acceptedLater:5};
});
verify('Concurrent roles, claim and transfer use independent occurrence and work identities', () => {
  const packets = [role(11,'director',true),role(12,'continuity',true),
    event(13,'queue.claim',{queueKind:'worker',queueId,...jobs[1]}),
    role(14,'director',false),event(15,'delivered',{transfer:'delivery-z',item:'active'})];
  const result = applyObservationBatch(first,packets);
  const final = observationView(result);
  assert.equal(final.director,false); assert.equal(final.continuity,true);
  assert.equal(final.received,1); assert.equal(final.completed,0);
  assert.deepEqual(final.delivered,['delivery-z']); assert.deepEqual(final.dispatched,[]);
  assert.equal(final.activeItem,'active'); assert.deepEqual(final.pending,[jobs[0],jobs[2]]);
  const replayed = applyObservationBatch(result,packets);
  assert.deepEqual(observationView(replayed),final); assert.equal(replayed.cue,null);
  const contradicted = [role(16,'continuity',false),role(14,'director',true)];
  assert.throws(()=>applyObservationBatch(result,contradicted));
  assert.deepEqual(observationView(result),final);
  return {cursor:final.cursor,queued:final.workload.pending,delivered:final.delivered};
});
verify('Disconnect preserves named attribution as last known, allows scoped recovery, and never invents completion', () => {
  const stale = observationView(applyObservation(first,{kind:'disconnect'}));
  assert.equal(stale.quality.assignmentOrigins,'stale');
  const details = expandedWorkDetails(projectObservedWorkPage(stale).rows.find(row=>row.id==='work:active'));
  assert.ok(details.some(line=>line.includes('Fixture desk')&&line.includes('last known')));
  const recovered = observationView(applyObservation(applyObservation(first,{kind:'disconnect'}),
    {kind:'snapshot',seq:20,facts:{...initial.facts,assignmentOrigins:[],activity:{phase:'completed',item:'active'}}}));
  const row = projectObservedWorkPage(recovered).rows.find(row=>row.id==='work:active');
  assert.equal(row.completed,false); assert.notEqual(row.status,'Completed'); assert.equal(recovered.completed,0);
  assert.ok(expandedWorkDetails(row).includes('Sender unknown'));
  return {stale:details,recovered:expandedWorkDetails(row)};
});
mkdirSync(dirname(output),{recursive:true});
writeFileSync(output,JSON.stringify({fixtureScope:scope,results},null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify(results.map(({name,passed})=>({name,passed}))));
if (results.some(result=>!result.passed)) process.exitCode=1;
