// The desk's own work list (/work-list.json from tools/desk_view.py): one row per work-order number with
// source-backed In / Out stamps, the monitor's actual wake receipts, and links to the order's real files.
// Nothing is estimated: a stamp the desk did not record is left out rather than shown as a placeholder.

export const WORK_LIST_PATH = '/work-list.json';
export const WORK_LIST_PROFILE = 'hermes-desk-view.work-list.v1';
/** Seconds after an order is ready before a missing wake receipt is called out as waiting. */
export const WAKE_GRACE_S = 30;

const NUMBER = /^[0-9]{6,9}$/;
const STAMP = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/;
const KIND = /^(?:message|ticket|order|slip|report|reply|attachment-[1-9])$/;
const STATES = {done:'Done', 'no-work':'No work', working:'Working', waiting:'Waiting', held:'Held', ordered:'Order written', received:'Received'};
const OUT_LABELS = {'reply-delivered':'reply delivered', 'report-registered':'report filed'};
const GROUPS = [
  ['in', 'In', kind => kind === 'message' || kind === 'ticket' || kind.startsWith('attachment-')],
  ['work', 'Work', kind => kind === 'order' || kind === 'slip'],
  ['out', 'Out', kind => kind === 'report' || kind === 'reply'],
];
const ORDER = ['message', 'ticket', 'attachment-1', 'attachment-2', 'attachment-3', 'attachment-4', 'attachment-5',
  'attachment-6', 'attachment-7', 'attachment-8', 'attachment-9', 'order', 'slip', 'report', 'reply'];

const stamp = value => typeof value === 'string' && STAMP.test(value) && Number.isFinite(Date.parse(value)) ? value : null;

export function deskFileHref(number, kind) {
  if (!NUMBER.test(number) || !KIND.test(kind)) throw new RangeError('Unknown desk file');
  return '/desk-file/' + number + '/' + kind;
}

/** "Nov 30 09:14:05": month, day and a 24-hour clock in the viewer's own time zone (or the one given).
 * The exact UTC stamp stays on the element (datetime and title). */
export function formatClock(iso, {timeZone} = {}) {
  const format = new Intl.DateTimeFormat('en-US', {month:'short', day:'numeric', hour:'2-digit', minute:'2-digit',
    second:'2-digit', hourCycle:'h23', ...(timeZone ? {timeZone} : {})});
  const part = Object.fromEntries(format.formatToParts(new Date(iso)).map(({type, value}) => [type, value]));
  return part.month + ' ' + part.day + ' ' + part.hour + ':' + part.minute + ':' + part.second;
}

export function formatAge(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  if (whole < 60) return whole + 's';
  const minutes = Math.floor(whole / 60);
  if (minutes < 60) return minutes + 'm ' + String(whole % 60).padStart(2, '0') + 's';
  return Math.floor(minutes / 60) + 'h ' + String(minutes % 60).padStart(2, '0') + 'm';
}

function receipt(value) {
  if (!value || typeof value !== 'object') return null;
  return {wokenAt:stamp(value.wokenAt), settledAt:stamp(value.settledAt),
    state:['settled', 'working', 'woken', 'parked'].includes(value.state) ? value.state : null};
}

function wakeLine(name, record, clock) {
  if (!record || (!record.wokenAt && !record.state)) return null;
  const parts = [];
  if (record.wokenAt) parts.push({text:name + ' woken ' + clock(record.wokenAt), iso:record.wokenAt});
  if (record.state === 'settled' && record.settledAt) parts.push({text:'settled ' + clock(record.settledAt), iso:record.settledAt});
  else if (record.state === 'working') parts.push({text:name + ' working'});
  else if (record.state === 'woken') parts.push({text:'not started yet'});
  else if (record.state === 'parked') parts.push({text:'parked'});
  if (!parts.length) return null;  // a receipt with nothing provable to say draws no empty line
  return {role:name.toLowerCase(), waiting:false, parts};
}

/** The wake the desk is now waiting for, from receipts alone; only after the grace period is it a wait. */
function pendingWake(row, intake, worker, generatedAt, clock) {
  if (!['received', 'ordered', 'working'].includes(row.state) || row.outAt) return null;
  if (row.state === 'working' && !worker) return {role:'worker', waiting:false, parts:[{text:'Worker working on it (current task)'}]};
  const now = Date.parse(generatedAt);
  if (!worker && intake?.state === 'settled' && intake.settledAt && row.state !== 'received') {
    const age = (now - Date.parse(intake.settledAt)) / 1000;
    return age > WAKE_GRACE_S
      ? {role:'worker', waiting:true, parts:[{text:'Waiting for Worker wake · ' + formatAge(age) + ' since the order was written'}]}
      : {role:'worker', waiting:false, parts:[{text:'Worker wake due'}]};
  }
  if (!intake && !worker && row.inAt && row.state === 'received') {
    const age = (now - Date.parse(row.inAt)) / 1000;
    return age > WAKE_GRACE_S
      ? {role:'intake', waiting:true, parts:[{text:'Waiting for Intake wake · ' + formatAge(age) + ' since received'}]}
      : {role:'intake', waiting:false, parts:[{text:'Intake wake due'}]};
  }
  return null;
}

/** Rows ready to draw, or {available:false} when the list is missing or not the desk's own.
 * stale: the desk has stopped answering, so rows are last known and file links are withheld. */
export function projectDeskOrders(list, {timeZone, stale = false} = {}) {
  if (!list || typeof list !== 'object' || list.profile !== WORK_LIST_PROFILE || !Array.isArray(list.rows)) {
    return {available:false, unreadable:false, rows:[]};
  }
  const generatedAt = stamp(list.generatedAt);
  const clock = iso => formatClock(iso, {timeZone});
  const rows = [];
  for (const source of list.rows) {
    if (!source || typeof source !== 'object' || !NUMBER.test(source.number)) continue;
    const row = {number:source.number, state:Object.hasOwn(STATES, source.state) ? source.state : 'received',
      inAt:stamp(source.inAt), outAt:stamp(source.outAt)};
    const intake = receipt(source.intake), worker = receipt(source.worker);
    const times = [];
    if (row.inAt) times.push({label:'In', text:'In ' + clock(row.inAt), iso:row.inAt});
    if (row.outAt && Object.hasOwn(OUT_LABELS, source.outBasis)) {
      times.push({label:'Out', text:'Out ' + clock(row.outAt) + ' · ' + OUT_LABELS[source.outBasis], iso:row.outAt});
    }
    // A worker-started receipt is historical if the current objective now waits or is held.
    const workerDisplay = worker?.state==='working'&&['held','waiting'].includes(row.state)?{...worker,state:null}:worker;
    const wake = [wakeLine('Intake', intake, clock), wakeLine('Worker', workerDisplay, clock)].filter(Boolean);
    const pending = generatedAt ? pendingWake(row, intake, worker, generatedAt, clock) : null;
    if (pending) wake.push(pending);
    const files = new Set((Array.isArray(source.files) ? source.files : []).filter(kind => typeof kind === 'string' && KIND.test(kind)));
    const attachments = ORDER.filter(kind => kind.startsWith('attachment-') && files.has(kind)).length;
    const links = [];
    for (const [group, title, member] of stale ? [] : GROUPS) {
      const kinds = ORDER.filter(kind => files.has(kind) && member(kind));
      if (!kinds.length) continue;
      links.push({group, title, files:kinds.map(kind => ({kind, href:deskFileHref(row.number, kind),
        label:kind === 'message' ? 'email' : kind.startsWith('attachment-')
          ? (attachments > 1 ? 'attachment ' + kind.slice(11) : 'attachment') : kind}))});
    }
    rows.push({number:row.number, state:row.state, stateText:STATES[row.state], times, wake,
      waiting:wake.some(line => line.waiting), links});
  }
  return {available:true, unreadable:list.unreadable === true, stale:stale === true, generatedAt, rows};
}
