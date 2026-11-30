import test from 'node:test';
import assert from 'node:assert/strict';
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
