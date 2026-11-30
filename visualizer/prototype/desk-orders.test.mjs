import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {projectDeskOrders, deskFileHref, formatAge, formatClock, WORK_LIST_PROFILE, WAKE_GRACE_S} from './desk-orders.mjs';

const UTC = {timeZone:'UTC'};
const list = (rows, generatedAt = '2026-11-30T09:00:00.000Z') => ({profile:WORK_LIST_PROFILE, generatedAt, rows, unreadable:false});
const settled = (woken, done) => ({wokenAt:woken, settledAt:done, state:'settled', attempts:1});
const text = row => [...row.times.map(t => t.text), ...row.wake.flatMap(line => line.parts.map(p => p.text))].join(' | ');

test('a finished order shows its number, source-backed In and Out, real wake receipts and real file links', () => {
  const {available, rows:[row]} = projectDeskOrders(list([{number:'000132', inAt:'2026-11-30T08:57:47.960Z', source:'email',
    intake:settled('2026-11-30T08:58:03.491Z', '2026-11-30T08:58:40.571Z'),
    worker:settled('2026-11-30T08:58:24.167Z', '2026-11-30T08:59:46.621Z'),
    outAt:'2026-11-30T08:59:14.000Z', outBasis:'reply-delivered', state:'done',
    files:['attachment-1', 'message', 'order', 'reply', 'report', 'slip']}]), UTC);
  assert.equal(available, true);
  assert.equal(row.number, '000132');
  assert.equal(row.stateText, 'Done');
  assert.deepEqual(row.times.map(t => [t.text, t.iso]), [['In Nov 30 08:57:47', '2026-11-30T08:57:47.960Z'],
    ['Out Nov 30 08:59:14 · reply delivered', '2026-11-30T08:59:14.000Z']]);
  assert.deepEqual(row.wake.map(line => line.parts.map(p => p.text).join(' · ')),
    ['Intake woken Nov 30 08:58:03 · settled Nov 30 08:58:40', 'Worker woken Nov 30 08:58:24 · settled Nov 30 08:59:46']);
  assert.equal(row.waiting, false);
  assert.deepEqual(row.links.map(g => [g.title, g.files.map(f => f.label)]),
    [['In', ['email', 'attachment']], ['Work', ['order', 'slip']], ['Out', ['report', 'reply']]]);
  assert.equal(row.links[0].files[0].href, '/desk-file/000132/message');
  assert.equal(row.links[2].files[1].href, '/desk-file/000132/reply');
});

test('nothing is invented: a missing stamp or file is left out, never a placeholder', () => {
  const {rows:[row]} = projectDeskOrders(list([{number:'000007', state:'ordered', files:[]}]), UTC);
  assert.deepEqual(row.times, []);
  assert.deepEqual(row.links, []);
  assert.deepEqual(row.wake, []);  // no In stamp and no receipts: no wait can be measured either
  const desk = projectDeskOrders(list([{number:'000013', inAt:'2026-11-30T06:03:58.982Z', source:'desk-drop',
    outAt:'2026-11-30T06:06:36.416Z', outBasis:'report-registered', state:'done', files:['ticket', 'attachment-1', 'attachment-2', 'report']}]), UTC).rows[0];
  assert.equal(desk.times[1].text, 'Out Nov 30 06:06:36 · report filed');
  assert.deepEqual(desk.links[0].files.map(f => f.label), ['ticket', 'attachment 1', 'attachment 2']);
  assert.ok(!/unknown|—|--:--/.test(text(desk)));
});

test('a late Worker wake reads as waiting, from receipts and the desk clock, not as missing animation', () => {
  const intake = settled('2026-11-30T08:58:00.000Z', '2026-11-30T08:58:30.000Z');
  const row = at => projectDeskOrders(list([{number:'000140', inAt:'2026-11-30T08:57:50.000Z', intake, state:'ordered',
    files:['message', 'order']}], at), UTC).rows[0];
  const early = row('2026-11-30T08:58:40.000Z');
  assert.equal(early.waiting, false);
  assert.match(text(early), /Worker wake due/);
  const late = row(new Date(Date.parse('2026-11-30T08:58:30.000Z') + (WAKE_GRACE_S + 95) * 1000).toISOString());
  assert.equal(late.waiting, true);
  assert.match(text(late), /Waiting for Worker wake · 2m 05s since the order was written/);
  assert.equal(late.wake.at(-1).role, 'worker');

  const woken = projectDeskOrders(list([{number:'000140', inAt:'2026-11-30T08:57:50.000Z', intake, state:'ordered',
    worker:{wokenAt:'2026-11-30T09:01:10.000Z', state:'working'}}], '2026-11-30T09:02:00.000Z'), UTC).rows[0];
  assert.equal(woken.waiting, false);
  assert.match(text(woken), /Worker woken Nov 30 09:01:10 \| Worker working/);

  const received = projectDeskOrders(list([{number:'000141', inAt:'2026-11-30T08:57:50.000Z', state:'received'}],
    '2026-11-30T08:59:00.000Z'), UTC).rows[0];
  assert.match(text(received), /Waiting for Intake wake · 1m 10s since received/);
  for (const state of ['done', 'no-work']) {
    const quiet = projectDeskOrders(list([{number:'000142', inAt:'2026-11-30T07:00:00.000Z', state}]), UTC).rows[0];
    assert.equal(quiet.wake.length, 0, state);
  }
});

test('hostile or foreign input is dropped, and file links can only name the fixed route', () => {
  assert.equal(projectDeskOrders(null).available, false);
  assert.equal(projectDeskOrders({profile:'other', rows:[]}).available, false);
  const {rows} = projectDeskOrders(list([{number:'../owner', state:'done'}, {number:'12345', state:'done'},
    {number:'000001', state:'<b>', inAt:'yesterday', outAt:'2026-11-30T08:00:00Z', outBasis:'guess',
      files:['../../owner/x', 'message', 'attachment-0', 'attachment-10', '__proto__']}]), UTC);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].stateText, 'Received');
  assert.deepEqual(rows[0].times, []);
  assert.deepEqual(rows[0].links.flatMap(g => g.files.map(f => f.href)), ['/desk-file/000001/message']);
  assert.throws(() => deskFileHref('000001', '../mail.json'));
  assert.throws(() => deskFileHref('1', 'message'));
  assert.equal(formatAge(3725), '1h 02m');
});

test('the Viewer opens the work list from ?work=open and links each real file in a new tab', () => {
  const app = readFileSync(new URL('./app.js', import.meta.url), 'utf8');
  const html = readFileSync(new URL('./index.html', import.meta.url), 'utf8');
  assert.match(app, /get\('work'\)==='open'\)openWorkInspection\('all'/);
  assert.match(app, /a\.target='_blank';a\.rel='noopener noreferrer'/);
  assert.match(html, /<div id="desk-orders" class="desk-orders"[^>]*hidden><\/div>\s*<div id="work-list">/);
});

test('every stamp shows its date as well as its time, in the viewer zone, with the exact UTC kept', () => {
  assert.equal(formatClock('2026-11-30T09:14:05.120Z', UTC), 'Nov 30 09:14:05');
  assert.equal(formatClock('2026-12-01T00:00:01.000Z', UTC), 'Dec 1 00:00:01');
  assert.equal(formatClock('2026-11-30T23:30:00.000Z', {timeZone:'America/Chicago'}), 'Nov 30 17:30:00');
  assert.equal(formatClock('2026-12-01T03:30:00.000Z', {timeZone:'America/Chicago'}), 'Nov 30 21:30:00');
});

test('a receipt with nothing provable draws no line, and a stale list keeps times but withholds links', () => {
  const row = projectDeskOrders(list([{number:'000150', inAt:'2026-11-30T08:57:50.000Z', state:'done',
    intake:{state:'settled'}, worker:{attempts:1}, files:['message', 'reply']}]), UTC).rows[0];
  assert.deepEqual(row.wake, []);
  assert.equal(row.links.length, 2);
  const stale = projectDeskOrders(list([{number:'000150', inAt:'2026-11-30T08:57:50.000Z', state:'done',
    files:['message', 'reply']}]), {...UTC, stale:true});
  assert.equal(stale.stale, true);
  assert.deepEqual(stale.rows[0].links, []);
  assert.equal(stale.rows[0].times[0].text, 'In Nov 30 08:57:50');
});
