// Project the settled facts into expandable rows. Work, queue entries and
// transfers have distinct identities, even when two sources use the same text.
function workRow(id, status, completed, review, details) {
  return {id:'work:'+id, title:id, status, completed, review, details};
}

function reviewRow(id, status, details) {
  return {id:'review:'+id, title:id, status, completed:false, review:true, details};
}

export function projectDemoWork(state) {
  const received = new Set(state.received);
  const completed = new Set(state.completed);
  const dispatched = new Set(state.dispatched);
  const delivered = new Set(state.delivered);
  const events = new Map();
  const owners = new Map();

  for (const event of state.history) {
    if (event.item && event.label) {
      if (!events.has(event.item)) events.set(event.item, new Set());
      events.get(event.item).add(event.label);
    }
    if (event.type === 'review.open') {
      if (event.item) owners.set(event.reviewId,event.item);
      else owners.delete(event.reviewId);
    }
    if (event.type === 'review.closed') owners.delete(event.reviewId);
  }

  const pending = new Map();
  const separate = [];
  for (const review of state.reviews) {
    const item = owners.get(review);
    if (item) {
      if (!pending.has(item)) pending.set(item, []);
      pending.get(item).push(review);
    } else {
      separate.push(reviewRow(review,'Needs review',['Unresolved review slip · '+review]));
    }
  }

  const ids = new Set([state.activeItem, ...[...received].reverse(), ...completed,
    ...dispatched, ...delivered, ...events.keys(), ...pending.keys()]);
  ids.delete(null);
  const rows = [];
  for (const id of ids) {
    const notes = pending.get(id) || [];
    const details = [...(events.get(id) || [])];
    for (const note of notes) details.push('Unresolved review slip · '+note);
    let status = received.has(id) ? 'Received' : 'Work observed';
    if (state.activeItem === id && state.phase === 'working') status = 'In progress';
    if (dispatched.has(id)) status = 'Dispatched';
    if (delivered.has(id)) status = 'Delivered';
    if (completed.has(id)) status = 'Completed';
    if (notes.length) status = completed.has(id) ? 'Completed · Needs review' : 'Needs review';
    // Older demonstration history did not retain per-item event fields.
    if (!details.length) {
      if (received.has(id)) details.push('Received at INTAKE');
      if (completed.has(id)) details.push('Completion recorded');
      if (dispatched.has(id)) details.push('Dispatch recorded');
      if (delivered.has(id)) details.push('Delivery confirmed');
    }
    rows.push(workRow(id,status,completed.has(id),notes.length>0,details));
  }
  return [...rows,...separate];
}

function qualifiedLabel(quality, label) {
  if (quality === 'unavailable') return label+' unavailable';
  if (quality === 'stale') return label+' (last known)';
  return label;
}

export function projectObservedWork(view) {
  const evidence = view.itemEvidence;
  const received = new Map(evidence.received.items.map(item => [item.id, item.quality]));
  const completed = new Map(evidence.completed.items.map(item => [item.id, item.quality]));
  const transfersByItem = new Map();
  for (const entry of view.transferEvidence ?? []) {
    if (!transfersByItem.has(entry.item)) transfersByItem.set(entry.item, []);
    transfersByItem.get(entry.item).push(entry);
  }
  const ids = new Set([view.activeItem, ...received.keys(), ...completed.keys(), ...transfersByItem.keys()]);
  ids.delete(null);
  const rows = [];
  for (const id of ids) {
    const details = [];
    let status;
    if (received.has(id)) {
      status = qualifiedLabel(received.get(id),'Received');
      details.push(status);
    }
    if (id === view.activeItem && view.activity) {
      status = qualifiedLabel(view.quality.activity,view.activity);
      details.push('Reported activity · '+status);
    }
    if (completed.has(id)) {
      status = qualifiedLabel(completed.get(id),'Completed');
      details.push(status);
    }
    const transfers = transfersByItem.get(id) || [];
    for (const entry of transfers) {
      const label = entry.stage === 'dispatched' ? 'Dispatched' : 'Delivered';
      details.push(qualifiedLabel(entry.quality, label+' · '+entry.transfer));
    }
    if (!status && transfers.length) {
      const quality = transfers.some(entry => entry.quality === 'current') ? 'current' : 'stale';
      status = qualifiedLabel(quality,'Transfer observed');
    }
    rows.push(workRow(id,status,completed.has(id),false,details));
  }
  for (const id of view.reviews || []) {
    const status = qualifiedLabel(view.quality.reviews,'Needs review');
    const seq = view.asOf.reviews;
    const details = ['Queue · '+view.scope.queue];
    if (seq !== null) details.push('Queue as of sequence '+seq);
    rows.push(reviewRow(id,status,details));
  }
  // Authoritative totals can be available without the underlying work IDs.
  // Keep those numbers on a single summary row without individual checkmarks.
  if (!evidence.received.complete || !evidence.completed.complete || view.reviews == null) {
    const details = [];
    for (const [facet,label,value] of [['received','Received',view.received],['completed','Completed',view.completed],
      ['reviews','Needs review',view.reviewCount]]) {
      details.push(qualifiedLabel(view.quality[facet],value == null ? label : label+' · '+value));
    }
    rows.push({id:'summary:observed',title:'Reported totals',status:'Summary',completed:false,review:false,details});
  }
  return rows;
}
