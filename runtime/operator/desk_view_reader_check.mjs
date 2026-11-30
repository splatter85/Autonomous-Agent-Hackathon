// Feeds tools/desk_view.py publications to the viewer's own maintained reader (observation-feed.mjs).
// node desk_view_reader_check.mjs REPO SETUP.json PUBLICATIONS.json  -> JSON lines of reader states
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';

const [, , repo, setupFile, publicationsFile] = process.argv;
const {createObservationFeed} =
  await import(pathToFileURL(repo + '/visualizer/prototype/observation-feed.mjs').href);
const setup = await readFile(setupFile, 'utf8');
const publications = JSON.parse(await readFile(publicationsFile, 'utf8'));
const origin = 'http://127.0.0.1:8765';
const json = text => new Response(text, {headers: {'content-type': 'application/json'}});

// loadObservationSource also pins its own module origin, which is file:// under node; the setup's
// exact field set and identity are checked by createObservationFeed's own source validation below.
const source = JSON.parse(setup);
let calls = 0;
let clock = Date.parse(publications[0].generatedAt);
let finish;
const finished = new Promise(resolve => { finish = resolve; });
const states = [];
const feed = createObservationFeed(source, {
  origin, intervalMs: 5, timeoutMs: 5_000, now: () => clock,
  fetchImpl: async () => {
    if (calls >= publications.length) {
      finish();
      return new Promise(() => {});
    }
    const publication = publications[calls++];
    clock = Date.parse(publication.generatedAt) + 5;
    return json(JSON.stringify(publication));
  },
  onUpdate: state => {
    if (state.status === 'connecting') return;
    const view = state.view;
    states.push({call: calls, status: state.status, cues: state.cues ?? [], view: view && {
      received: view.received, completed: view.completed, reviewCount: view.reviewCount,
      receivedIdentitiesComplete: view.itemEvidence.received.complete,
      dispatched: view.dispatched, delivered: view.delivered, director: view.director,
      continuity: view.continuity, activity: view.activity, phase: view.phase, activeItem: view.activeItem,
      pending: view.pending, quality: view.quality}});
  }
});
feed.start();
await finished;
feed.stop();
console.log(JSON.stringify({source, states}));
