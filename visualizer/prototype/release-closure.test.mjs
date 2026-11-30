import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync, existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

// The exported Viewer contains only visualizer/release-files.txt. A module, stylesheet or page that a
// released file loads but the list omits works from the source tree and breaks a cold export.
const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const listed = new Set(readFileSync(path.join(root, 'release-files.txt'), 'utf8').split(/\r?\n/)
  .map(line => line.trim()).filter(line => line && !line.startsWith('#')));

function references(name, text) {
  const found = [];
  if (/\.(?:m?js)$/.test(name) || name.endsWith('.html')) {
    for (const match of text.matchAll(/(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s*)['"](\.{1,2}\/[^'"]+)['"]/g)) found.push(match[1]);
  }
  if (name.endsWith('.html')) {
    for (const match of text.matchAll(/<(?:script|img|source|iframe)\b[^>]*\bsrc="([^"]+)"/g)) found.push(match[1]);
    for (const match of text.matchAll(/<link\b[^>]*\brel="(?:stylesheet|modulepreload)"[^>]*\bhref="([^"]+)"/g)) found.push(match[1]);
  }
  if (name.endsWith('.css')) {
    for (const match of text.matchAll(/url\(([^)]+)\)/g)) found.push(match[1].trim().replace(/^['"]|['"]$/g, ''));
  }
  return found.filter(ref => !/^(?:[a-z]+:|\/\/|#|\/)/i.test(ref)).map(ref => ref.split(/[?#]/)[0]);
}

test('every file a released page, module or stylesheet loads is itself in release-files.txt', () => {
  assert.ok(listed.has('prototype/index.html') && listed.has('prototype/app.js'));
  const missing = [];
  for (const name of listed) {
    if (!/\.(?:html|m?js|css)$/.test(name)) continue;
    const file = path.join(root, name);
    assert.ok(existsSync(file), 'listed but absent: ' + name);
    for (const ref of references(name, readFileSync(file, 'utf8'))) {
      const target = path.posix.normalize(path.posix.join(path.posix.dirname(name), ref));
      if (!listed.has(target)) missing.push(name + ' -> ' + target);
    }
  }
  assert.deepEqual(missing, []);
});

test('the Work panel and celebration modules ship with the Viewer', () => {
  for (const name of ['prototype/desk-orders.mjs', 'prototype/work-list.js', 'prototype/observation-feed.mjs',
    'prototype/rocket-performance.mjs', 'prototype/celebration-reach.mjs', 'prototype/desk-pop-shot.mjs']) {
    assert.ok(listed.has(name), name);
  }
});

test('the published soundtrack includes the exact configured media, not only its catalog', () => {
 const name='prototype/automatic-dj.config.json';
 assert.ok(listed.has(name));
 const config=JSON.parse(readFileSync(path.join(root,name),'utf8'));
 assert.ok(config.groups.calm.length && config.groups.ramp.length && config.groups.high.length);
 assert.ok(config.country.tracks.length && config['boy-band'].tracks.length);
 for(const track of config.tracks){
  assert.match(track.src,/^music\/local-[A-Za-z0-9_-]+\.mp3$/);
  const asset=path.posix.join('prototype',track.src);
  assert.ok(listed.has(asset),'track missing from Viewer export: '+asset);
  const bytes=readFileSync(path.join(root,asset));
  assert.equal('local-'+createHash('sha256').update(bytes).digest('base64url'),track.id,'unexpected audio: '+asset);
 }
});

test('dynamically selected rooms and equipment still ship in the Viewer export', () => {
 for(const asset of ['assets/recovered-20261127/bright-room-intake-role-panels.jpeg',
  'assets/continuation-20261127/cast-and-room/study-registered.png',
  ...['observatory','conservatory','slate','maple','nickel','copper'].map(name=>'assets/c18-environments/'+name+'.webp'),
  ...['retro','industrial','smart','legacy','copier'].map(name=>'assets/equipment-photographic/'+name+'.webp')]){
  assert.ok(listed.has(asset),'dynamic asset missing from Viewer export: '+asset);
  assert.ok(existsSync(path.join(root,asset)),'listed but absent: '+asset);
 }
});
