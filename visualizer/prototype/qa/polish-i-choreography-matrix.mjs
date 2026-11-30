// Six separate H audit runs keep each requested cast, room and formation explicit.
import assert from 'node:assert/strict';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {runAudit} from './animation-audit/run.mjs';

const cases = [
  ['side-pocket', 'boy-band', 'pixel', 'bright', 2, 'line', 'left'],
  ['walk-up', 'boy-band', 'nexus', 'study', 3, 'chevron', 'right'],
  ['corner-answer', 'boy-band', 'atlas', 'observatory', 4, 'stagger', 'split'],
  ['switchframe', 'k-pop', 'aureus', 'conservatory', 4, 'chevron', 'right'],
  ['prism-relay', 'k-pop', 'pixel', 'bright', 2, 'stagger', 'split'],
  ['compass-turn', 'k-pop', 'nexus', 'study', 3, 'line', 'left']
];
const [destination, ...requested] = process.argv.slice(2);
if (!destination) throw Error('Pass a new evidence directory, optionally followed by one or more routine IDs.');
const selected = requested.length ? cases.filter(row => requested.includes(row[0])) : cases;
assert.ok(selected.length && requested.every(id => selected.some(row => row[0] === id)), 'Unknown routine selection');
const root = path.resolve(destination);
await mkdir(root, {recursive: true});
assert.deepEqual(await readdir(root), [], 'Choose a new evidence directory.');
const results = [], errors = [];
const json = async file => JSON.parse(await readFile(file, 'utf8'));

for (const [routine, genre, cast, room, count, formation, entrance] of selected) {
  const options = {routine, genre, cast, room, count, formation, entrance};
  const folder = path.join(root, routine);
  try {
    await runAudit([folder, '--event=dance.' + routine, '--cast=' + cast, '--room=' + room,
      '--dance-count=' + count, '--dance-formation=' + formation, '--dance-entrance=' + entrance, '--motion']);
    const audit = await json(path.join(folder, 'audit.json'));
    assert.ok(audit.completed && audit.cases.length === 1 && audit.motion.length === 1);
    const film = audit.motion[0], metadata = await json(path.join(film.folder, 'motion.json'));
    const rendered = await json(path.join(film.folder, metadata.paintedFrames.file));
    const active = rendered.frames.filter(frame => frame.active && frame.actors.length);
    assert.ok(active.length > 60, 'Expected a continuous native actor occurrence.');
    assert.ok(active.every(frame => frame.routineId === routine || frame.routineId === 'dance.' + routine),
      'The rendered routine must match the selected routine.');
    assert.ok(active.every(frame => frame.genre === genre), 'The displayed genre must match the content folder.');
    assert.ok(active.some(frame => frame.count === count && frame.actors.length === count),
      'The requested number of colleagues never appeared together.');
    assert.ok(active.some(frame => frame.formation === formation && frame.entrance === entrance),
      'The requested formation and ingress never shared an active performance.');
    assert.ok(film.settled && !film.truncated, 'The film must retain recovery and natural exit.');
    assert.equal(rendered.frames.at(-1).active, false, 'Performance still active after Studio completion.');
    const stills = await json(path.join(audit.cases[0].folder, 'receipt.json'));
    assert.ok(stills.completed && stills.cleanup.transientNodes === stills.cleanup.baselineTransientNodes);
    assert.ok(stills.frames.every(frame => JSON.stringify(frame.facts) === JSON.stringify(stills.frames[0].facts)),
      'A fictional performance changed observed work facts.');
    const footWitnesses = new Set(active.flatMap(frame => frame.actors
      .filter(actor => actor.feet.length === 2 && actor.feet.every(foot => foot.contact))
      .map(actor => actor.kind)));
    const phases = [...new Set(active.map(frame => frame.phase))];
    const decoded = await json(path.join(folder, 'motion-index.json'));
    assert.equal(decoded.length, 1);
    assert.ok(decoded[0].frames > 50 && decoded[0].videoSha256 && decoded[0].sheets.length > 1);
    results.push({...options, phases, footWitnesses: [...footWitnesses], activeFrames: active.length,
      recordedFrames: rendered.frames.length, activeMs: active.at(-1).at - active[0].at,
      stills: stills.frames.length, decodedFrames: decoded[0].frames,
      sha256: decoded[0].videoSha256, video: film.video, sourceHashes: audit.sources,
      firstActive: active[0].at, lastActive: active.at(-1).at});
  } catch (error) {
    errors.push({...options, message: error.message});
    console.error(routine, error.message);
  }
  await writeFile(path.join(root, 'matrix.json'), JSON.stringify({selected, results, errors,
    complete: results.length === selected.length && !errors.length,
    review: 'Capture and transport checks. Independent visual inspection is recorded separately.'}, null, 2) + '\n');
}
if (errors.length) throw Error(errors.length + ' choreography matrix cases failed. Evidence retained in ' + root);
