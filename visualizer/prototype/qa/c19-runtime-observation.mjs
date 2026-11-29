/** Reproduce observation/ledger baseline defects using authored evidence. */
import {strict as assert} from 'node:assert';
import {createObservationState,applyObservation,observationView} from '../observations.js';
import {projectObservedWorkPage,expandedWorkDetails} from '../work-list.js';

const scope = {source:'fixture-source',run:'fixture-run',worker:'fixture-worker',queue:'fixture-review'};
const packet = (seq,facts) => ({kind:'snapshot',seq,facts});
const queue = names => ({
  queueId:'fixture-pending',
  pending:names.map(item=>({submission:'submission-'+item,item,revision:0}))
});
const first = applyObservation(createObservationState(scope,2),packet(1,{workerQueue:queue(['alpha','beta'])}));
let reordered;
try {
  const view = observationView(applyObservation(first,packet(1,{workerQueue:queue(['beta','alpha'])})));
  reordered = view.pending.map(({item})=>item);
} catch(error) {
  assert.match(error.message,/Conflicting snapshot/);
  reordered = 'rejected';
}

const cut = applyObservation(createObservationState(scope,2),packet(1,{
  received:['alpha'], completed:[], reviews:[], activity:{phase:'completed',item:'alpha'}
}));
const view = observationView(cut);
const row = projectObservedWorkPage(view).rows[0];
const result = {
  queueAtSameWatermark:{before:['alpha','beta'],after:reordered},
  activityIndependentOfResult:{
    label:row.status,completedMark:row.completed,aggregateCompleted:view.completed,details:expandedWorkDetails(row)
  }
};
console.log(JSON.stringify(result,null,2));
if (process.argv.includes('--verify')) {
  assert.equal(reordered,'rejected');
  assert.notEqual(row.status,'Completed');
  assert.equal(row.completed,false);
  assert.equal(view.completed,0);
}
