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

export const OBSERVATION_PAGE_SIZE = 50;
export const OBSERVATION_ROW_DETAILS = 20;

function observedWork(view, pageIndex, pageSize, detailLimit) {
  const evidence = view.itemEvidence;
  const origins = new Map((view.assignmentOrigins ?? []).map(entry => [entry.item, entry]));
  const received = new Map(evidence.received.items.map(item => [item.id, item.quality]));
  const completed = new Map(evidence.completed.items.map(item => [item.id, item.quality]));
  const transfersByItem = new Map();
  for (const entry of view.transferEvidence ?? []) {
    if (!transfersByItem.has(entry.item)) transfersByItem.set(entry.item, []);
    transfersByItem.get(entry.item).push(entry);
  }
  const pendingByItem = new Map();
  for (const entry of view.pending ?? []) {
    if (!pendingByItem.has(entry.item)) pendingByItem.set(entry.item, []);
    pendingByItem.get(entry.item).push(entry);
  }
  const ids = new Set([view.activeItem, ...pendingByItem.keys(), ...received.keys(), ...completed.keys(), ...transfersByItem.keys()]);
  ids.delete(null);
  const reviews = view.reviews ?? [];
  const includeTotals = !evidence.received.complete || !evidence.completed.complete || view.reviews == null;
  const total = ids.size + reviews.length + Number(includeTotals);
  const pageCount = Math.ceil(total / pageSize);
  const page = Math.max(0, Math.min(Number.isSafeInteger(pageIndex) ? pageIndex : 0, pageCount - 1));
  const start = page === 0 ? 0 : page * pageSize;
  const end = start + pageSize;
  const rows = [];
  let index = 0;
  for (const id of ids) {
    if (index >= end) break;
    if (index++ < start) continue;
    const details = [];
    let remaining = 0;
    const addDetail = detail => {
      if (details.length < detailLimit) details.push(detail);
      else remaining++;
    };
    let status;
    if (received.has(id)) {
      status = qualifiedLabel(received.get(id),'Received');
      addDetail(status);
    }
    if (completed.has(id)) {
      status = qualifiedLabel(completed.get(id),'Completed');
      addDetail(status);
    }
    const activity = id === view.activeItem && view.activity ? qualifiedLabel(view.quality.activity,view.activity) : null;
    if (activity) addDetail('Reported activity · '+activity);
    const pending = pendingByItem.get(id) ?? [];
    if (pending.length) {
      const quality = view.workload.pendingQuality;
      if (!status || quality === 'current') status = qualifiedLabel(quality, 'Pending assignment');
      const shown = Math.min(pending.length, detailLimit - details.length);
      for (let i = 0; i < shown; i++) {
        const {submission, revision} = pending[i];
        addDetail(qualifiedLabel(quality, 'Worker queue · '+submission+' · revision '+revision));
      }
      remaining += pending.length - shown;
    }
    if (activity && (!status || view.quality.activity === 'current')) {
      const completionUnconfirmed = view.phase === 'completed' && completed.get(id) !== 'current';
      status = completionUnconfirmed ? 'Reported activity · ' + activity : activity;
    }
    const transfers = transfersByItem.get(id) || [];
    const shown = Math.min(transfers.length, detailLimit - details.length);
    for (let i = 0; i < shown; i++) {
      const entry = transfers[i];
      const label = entry.stage === 'dispatched' ? 'Dispatched' : 'Delivered';
      addDetail(qualifiedLabel(entry.quality, label+' · '+entry.transfer));
    }
    remaining += transfers.length - shown;
    if (!status && transfers.length) {
      const quality = transfers.some(entry => entry.quality === 'current') ? 'current' : 'stale';
      status = qualifiedLabel(quality,'Transfer observed');
    }
    if (remaining) details.push(remaining+' more reported details');
    rows.push({...workRow(id,status,completed.has(id),false,details),completionQuality: completed.get(id) ?? null,
      origin: origins.get(id) ?? null, originQuality: view.quality.assignmentOrigins,
      observationSource: view.scope.source, detailOverflow: remaining});
  }
  for (let i = Math.max(0, start - ids.size); i < Math.min(reviews.length, end - ids.size); i++) {
    const id = reviews[i];
    const status = qualifiedLabel(view.quality.reviews,'Needs review');
    const seq = view.asOf.reviews;
    const details = ['Queue · '+view.scope.queue];
    if (seq !== null) details.push('Queue as of sequence '+seq);
    rows.push(reviewRow(id,status,details));
  }
  // Authoritative totals can be available without the underlying work IDs.
  // Keep those numbers on a single summary row without individual checkmarks.
  if (includeTotals && total - 1 >= start && total - 1 < end) {
    const details = [];
    for (const [facet,label,value] of [['received','Received',view.received],['completed','Completed',view.completed],
      ['reviews','Needs review',view.reviewCount]]) {
      details.push(qualifiedLabel(view.quality[facet],value == null ? label : label+' · '+value));
    }
    rows.push({id:'summary:observed',title:'Reported totals',status:'Summary',completed:false,review:false,details});
  }
  return {rows, total, page, pageCount, pageSize};
}

export function projectObservedWork(view) {
  return observedWork(view, 0, Infinity, Infinity).rows;
}

export function projectObservedWorkPage(view, pageIndex = 0) {
  return observedWork(view, pageIndex, OBSERVATION_PAGE_SIZE, OBSERVATION_ROW_DETAILS);
}

/** The observation producer is separate from the person or system sending an assignment. */
export function compactWorkTitle(entry, {demoTitle} = {}) {
  const title = demoTitle ?? entry.title;
  const origin = entry.origin;
  const label = origin?.email ?? origin?.sender ?? origin?.source;
  return label ? title + ' · ' + qualifiedLabel(entry.originQuality, label) : title;
}

export function expandedWorkDetails(entry, {demoTitle} = {}) {
  const prefix = [];
  if (demoTitle) prefix.push('Work item · ' + entry.title);
  if (!entry.details.includes(entry.status)) prefix.push(entry.status);
  if (entry.id.startsWith('work:')) {
    const origin = entry.origin;
    if (!origin?.sender && !origin?.email) prefix.push('Sender unknown');
    for (const [field, label] of [['email', 'Email'], ['sender', 'Sender'], ['source', 'Assignment source']]) {
      if (origin?.[field]) prefix.push(qualifiedLabel(entry.originQuality, label + ' · ' + origin[field]));
    }
    if (entry.observationSource) prefix.push('Observation source · ' + entry.observationSource);
  }
  const evidence = entry.detailOverflow ? entry.details.slice(0, -1) : entry.details;
  const lines = [...prefix, ...evidence];
  const excess = Math.max(0, lines.length - OBSERVATION_ROW_DETAILS) + (entry.detailOverflow ?? 0);
  return excess ? [...lines.slice(0, OBSERVATION_ROW_DETAILS), excess + ' more reported details'] : lines;
}
