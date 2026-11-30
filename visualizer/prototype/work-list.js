// Project the settled facts into expandable rows. Work, queue entries and
// transfers have distinct identities, even when two sources use the same text.
function workRow(id, status, completed, review, details) {
  return {id:'work:'+id, title:id, status, completed, review, details};
}

function reviewRow(id, status, details) {
  return {id:'review:'+id, title:id, status, completed:false, review:true, details};
}

export function projectDemoWork(state) {
  return demoWork(state);
}

function trackReviewOwner(owners, event) {
  if (event.type === 'review.open' && event.item) owners.set(event.reviewId, event.item);
  else if (event.type === 'review.open' || event.type === 'review.closed') owners.delete(event.reviewId);
}

function demoWork(state, selected = null) {
  const received = new Set(state.received);
  const completed = new Set(state.completed);
  const dispatched = new Set(state.dispatched);
  const delivered = new Set(state.delivered);
  const events = new Map();
  const owners = new Map();

  for (const event of state.history) {
    if (event.item && event.label && (!selected || selected.has(event.item))) {
      if (!events.has(event.item)) events.set(event.item, new Set());
      events.get(event.item).add(event.label);
    }
    trackReviewOwner(owners, event);
  }

  const pending = new Map();
  const separate = [];
  for (const review of state.reviews) {
    const item = owners.get(review);
    if (selected && !selected.has(item)) continue;
    if (item) {
      if (!pending.has(item)) pending.set(item, []);
      pending.get(item).push(review);
    } else {
      separate.push(reviewRow(review,'Needs review',['Unresolved review slip · '+review]));
    }
  }

  const ids = selected ?? new Set([state.activeItem, ...[...received].reverse(), ...completed,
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
  return selected ? rows : [...rows,...separate];
}

function qualifiedLabel(quality, label) {
  if (quality === 'unavailable') return label+' unavailable';
  if (quality === 'stale') return label+' (last known)';
  return label;
}

export const OBSERVATION_PAGE_SIZE = 50;
export const OBSERVATION_ROW_DETAILS = 20;

function observedWork(view, pageIndex, pageSize, detailLimit, selected = null) {
  const evidence = view.itemEvidence;
  const origins = new Map((view.assignmentOrigins ?? []).map(entry => [entry.item, entry]));
  const received = new Map(evidence.received.items.map(item => [item.id, item.quality]));
  const completed = new Map(evidence.completed.items.map(item => [item.id, item.quality]));
  const records = new Map((view.workRecords ?? []).map(record => [record.item, record]));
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
  const ids = selected ?? new Set([view.activeItem, ...pendingByItem.keys(), ...received.keys(), ...completed.keys(), ...transfersByItem.keys(), ...records.keys()]);
  ids.delete(null);
  const reviews = selected ? [] : view.reviews ?? [];
  const includeTotals = !selected && (!evidence.received.complete || !evidence.completed.complete || view.reviews == null);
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
    const workRecord = records.get(id);
    const receivedQuality = received.get(id) ?? (workRecord ? view.workRecordsQuality : null);
    const completionQuality = completed.get(id) ?? (workRecord?.complete ? view.workRecordsQuality : null);
    if (receivedQuality) {
      status = qualifiedLabel(receivedQuality,'Received');
      addDetail(status);
    }
    if (completionQuality) {
      status = qualifiedLabel(completionQuality,'Completed');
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
    rows.push({...workRow(id,status,!!completionQuality,false,details),completionQuality,
      workRecord, workRecordsQuality: view.workRecordsQuality,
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
  if (entry.id.startsWith('work:') || entry.boundItem) {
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

export function workRecordDetails(entry) {
  const record = entry.workRecord;
  if (!record) return {times: [], links: []};
  const current = entry.workRecordsQuality === 'current';
  const times = [{label: 'Received', value: record.receivedAt}];
  if (record.complete) times.push({label: 'Completed', value: record.completedAt});
  const links = [];
  if (current && /^[0-9]{1,128}$/.test(record.item) && entry.id === 'work:' + record.item) {
    if (record.input) links.push({label: 'View input', href: `/work-artifacts/${record.item}/input`});
    if (record.output) links.push({label: 'View output', href: `/work-artifacts/${record.item}/output`});
  }
  return {times, links, current};
}

const statusTitles = {
  intake: 'Intake', completed: 'Completed work', dispatch: 'Dispatch', review: 'Needs review',
  director: 'Director', continuity: 'Continuity'
};

function statusPage(keys, pageIndex) {
  const total = keys.length;
  const pageSize = OBSERVATION_PAGE_SIZE;
  const pageCount = Math.ceil(total / pageSize);
  const requested = Number.isSafeInteger(pageIndex) ? pageIndex : 0;
  const page = Math.max(0, Math.min(requested, pageCount - 1));
  return {rows: keys.slice(page * pageSize, (page + 1) * pageSize), total, page, pageCount, pageSize};
}

function statusCount(view, facet, label, value) {
  return value == null ? label + ' unavailable' : qualifiedLabel(view?.quality[facet], label + ' ' + value);
}

function statusWatermark(details, view, facet, label) {
  const position = view?.asOf[facet];
  if (position != null) details.push(label + ' as of sequence ' + position);
}

function dispatchPage(view, pageIndex) {
  const bindings = new Map();
  for (const record of view.transferEvidence) {
    if (record.stage === 'dispatched') bindings.set(record.transfer, record);
  }
  // The reported membership can lack bindings. Conversely a witnessed event can
  // name a transfer while the independent aggregate remains unavailable or stale.
  const ids = new Set([...(view.dispatched ?? []), ...bindings.keys()]);
  const origins = new Map((view.assignmentOrigins ?? []).map(origin => [origin.item, origin]));
  const page = statusPage([...ids], pageIndex);
  page.rows = page.rows.map(transfer => {
    const binding = bindings.get(transfer);
    const status = qualifiedLabel(binding?.quality ?? view.quality.dispatched, 'Dispatched');
    const details = ['Transfer · ' + transfer];
    if (binding) details.push('Work item · ' + binding.item);
    else details.push('Work item unavailable', 'Observation source · ' + view.scope.source);
    return {id:'transfer:' + transfer, title:transfer, status, completed:false, review:false, details,
      boundItem:binding?.item, origin:origins.get(binding?.item), originQuality:view.quality.assignmentOrigins,
      observationSource:view.scope.source};
  });
  return page;
}

function reviewPage(view, demo, pageIndex) {
  const page = statusPage((view ? view.reviews : demo.reviews) ?? [], pageIndex);
  const owners = new Map();
  if (!view) {
    for (const event of demo.history) trackReviewOwner(owners, event);
  }
  page.rows = page.rows.map(id => {
    const details = ['Unresolved review slip · ' + id];
    if (view) {
      details.push('Queue · ' + view.scope.queue, 'Observation source · ' + view.scope.source);
      statusWatermark(details, view, 'reviews', 'Queue');
    } else if (owners.has(id)) {
      details.push('Work item · ' + owners.get(id));
    }
    return reviewRow(id, qualifiedLabel(view?.quality.reviews, 'Needs review'), details);
  });
  return page;
}

function statusItems(view, demo, facet, pageIndex) {
  const pending = new Set(facet === 'intake'
    ? (view ? (view.pending ?? []).map(entry => entry.item) : demo.queued) : []);
  const field = facet === 'intake' ? 'received' : facet;
  const recorded = view ? view.itemEvidence[field].items.map(entry => entry.id) : demo[field];
  const ids = new Set([...pending, ...recorded]);
  for (const record of view?.workRecords ?? []) {
    if (facet === 'intake' || record.complete) ids.add(record.item);
  }
  if (view) return observedWork(view, pageIndex, OBSERVATION_PAGE_SIZE, OBSERVATION_ROW_DETAILS, ids);

  const page = statusPage([...ids], pageIndex);
  page.rows = demoWork(demo, new Set(page.rows));
  for (const row of page.rows) {
    if (pending.has(row.title)) {
      row.status = 'Pending assignment';
      row.details.unshift('Pending in the worker queue');
    } else if (facet === 'dispatched') {
      row.status = 'Dispatched';
    }
    const excess = row.details.length - OBSERVATION_ROW_DETAILS;
    if (excess > 0) {
      row.details = [...row.details.slice(0, OBSERVATION_ROW_DETAILS), excess + ' more reported details'];
      row.detailOverflow = excess;
    }
  }
  return page;
}

/** Inspect the accepted projection synchronously, without emitting a work event.
 * Select membership before paging. Counts describe their own source cut and
 * can differ from the number of named rows, for example after an aggregate cut. */
export function projectStatusWorkPage({observation: view = null, demoState: demo}, facet, pageIndex = 0) {
  if (!Object.hasOwn(statusTitles, facet)) throw new RangeError('Unknown workshop indicator');
  const title = statusTitles[facet];
  const details = [];
  let summary, emptyText, page;
  switch (facet) {
    case 'intake': {
      const queued = view ? view.workload.pending : demo.queued.length;
      const received = view ? view.received : demo.received.length;
      summary = statusCount(view, 'workerQueue', 'Pending', queued) + ' · ' +
        statusCount(view, 'received', 'Received in total', received);
      statusWatermark(details, view, 'workerQueue', 'Worker queue');
      statusWatermark(details, view, 'received', 'Received');
      if (view && received != null && !view.itemEvidence.received.complete) {
        details.push('The reported received total and the named receipts have different coverage.');
      }
      emptyText = 'No named pending assignments or receipts.';
      page = statusItems(view, demo, facet, pageIndex);
      break;
    }
    case 'completed': {
      const completed = view ? view.completed : demo.completed.length;
      summary = statusCount(view, 'completed', 'Completed', completed);
      statusWatermark(details, view, 'completed', 'Completed');
      if (view && completed != null && !view.itemEvidence.completed.complete) {
        details.push('The reported completion total and the named completions have different coverage.');
      }
      emptyText = 'No named completion records.';
      page = statusItems(view, demo, facet, pageIndex);
      break;
    }
    case 'dispatch': {
      const count = view ? view.dispatched?.length : demo.dispatched.length;
      summary = statusCount(view, 'dispatched', 'Dispatched', count);
      statusWatermark(details, view, 'dispatched', 'Dispatch');
      emptyText = 'No named dispatch records.';
      page = view ? dispatchPage(view, pageIndex) : statusItems(null, demo, 'dispatched', pageIndex);
      break;
    }
    case 'review': {
      const count = view ? view.reviewCount : demo.reviews.length;
      summary = statusCount(view, 'reviews', 'Unresolved review slips', count);
      statusWatermark(details, view, 'reviews', 'Review queue');
      emptyText = 'No named unresolved review slips.';
      page = reviewPage(view, demo, pageIndex);
      break;
    }
    default: {
      const active = view ? view[facet] : demo[facet];
      summary = active == null ? title + ' unavailable' :
        qualifiedLabel(view?.quality[facet], title + (active ? ' active' : ' inactive'));
      statusWatermark(details, view, facet, title);
      emptyText = '';
      page = statusPage([], pageIndex);
    }
  }
  return {...page, title, summary, details, emptyText};
}
