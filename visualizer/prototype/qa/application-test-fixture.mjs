// Non-browser integration fixture. Runs the real application listeners, rig
// and solver. A local DOM adapter supplies only the controls and SVG tree.
// Run with Node and the development runtime's @napi-rs/canvas available.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
globalThis.DOMMatrix = require('@napi-rs/canvas').DOMMatrix;
const pageURL = new URL('../index.html', import.meta.url);
const controls = [];

class Element extends EventTarget {
  constructor(tagName) {
    super();
    this.tagName = tagName;
    this.localName = tagName;
    this.textContent = '';
    this.children = [];
    this.attributes = new Map();
    this.dataset = {};
    this.ownerDocument = document;
  }
  setAttribute(name, value) {
    this.attributes.set(name, String(value));
    if (['id','value'].includes(name)) this[name] = String(value);
    if (['disabled','checked','hidden'].includes(name)) this[name] = true;
    if (name.startsWith('data-')) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      this.dataset[key] = String(value);
    }
  }
  getAttribute(name) { return this.attributes.get(name) ?? null; }
  get src() { return new URL(this.getAttribute('src'),pageURL).href; }
  set src(value) { this.setAttribute('src',value); }
  matches(selector) {
    if (selector.startsWith('#')) return this.id===selector.slice(1);
    const attribute=/^\[([\w-]+)(?:="([^"]+)")?\]$/.exec(selector);
    if (attribute) return attribute[2]===undefined ? this.attributes.has(attribute[1]) : this.getAttribute(attribute[1])===attribute[2];
    return this.localName===selector;
  }
  closest(selector) { for(let el=this;el;el=el.parentNode)if(el.matches(selector))return el;return null; }
  querySelectorAll(selector) {
    return this.children.flatMap(child=>[...(child.matches(selector)?[child]:[]),...child.querySelectorAll(selector)]);
  }
  querySelector(selector) {
    const [head,child]=selector.split(' ');
    const first=this.querySelectorAll(head)[0];
    return child?first?.querySelector(child):first;
  }
  removeAttribute(name) { this.attributes.delete(name); }
  append(child) { this.insertBefore(child, null); }
  appendChild(child) { this.append(child); return child; }
  insertBefore(child, before) {
    child.remove();
    this.children.splice(before ? this.children.indexOf(before) : this.children.length, 0, child);
    child.parentNode = this;
  }
  remove() {
    if (!this.parentNode) return;
    const siblings = this.parentNode.children;
    siblings.splice(siblings.indexOf(this), 1);
    this.parentNode = null;
  }
  replaceChildren(...children) {
    for (const child of [...this.children]) child.remove();
    for (const child of children) this.append(child);
  }
}

globalThis.document = Object.assign(new EventTarget(),{
  baseURI: pageURL.href,
  hidden:false,
  createElement: name => new Element(name),
  createElementNS: (_, name) => new Element(name),
  querySelector(selector) {
    if (selector.startsWith('#')) return controls.find(el => el.id === selector.slice(1));
    return controls.find(el => el.tagName === selector);
  },
  querySelectorAll(selector) {
    const match = /^\[([\w-]+)\]$/.exec(selector);
    assert.ok(match, 'Unimplemented selector in the fixture: ' + selector);
    return controls.filter(el => el.attributes.has(match[1]));
  }
});

// Read the controls from the application itself; a missing ID fails startup.
for (const tag of readFileSync(pageURL, 'utf8').matchAll(/<([\w-]+)\b([^<>]*)>/g)) {
  const el = new Element(tag[1]);
  for (const attr of tag[2].matchAll(/([\w:-]+)(?:\s*=\s*"([^"]*)")?/g)) {
    el.setAttribute(attr[1], attr[2] ?? '');
  }
  if(el.tagName==='img'&&controls.at(-1)?.tagName==='button')controls.at(-1).append(el);
  controls.push(el);
}

globalThis.window = {};
const media=Object.assign(new EventTarget(),{matches:false});
globalThis.matchMedia=()=>media;
const imageDecodes=new Map();
globalThis.Image=class {
  decode() {
    const asset=new URL(this.src,pageURL).pathname.split('/').at(-1);
    return imageDecodes.get(asset)?.()??Promise.resolve();
  }
};
const frames = [];
let elapsed = 0;
globalThis.requestAnimationFrame = callback => frames.push(callback);
async function tick(frameMs=32) {
  elapsed += frameMs;
  for (const callback of frames.splice(0)) callback(elapsed);
  await new Promise(resolve => setImmediate(resolve));
}
const control = id => document.querySelector('#' + id);
const click = id => {
  assert.ok(!control(id).disabled, 'Disabled control: ' + id);
  control(id).dispatchEvent(new Event('click'));
};

export async function bootTestApplication({clock = false, AudioContext} = {}) {
  if (clock) Object.defineProperty(globalThis, 'performance', {configurable: true, value: {now: () => elapsed}});
  if (AudioContext) globalThis.AudioContext = AudioContext;
  await import('../app.js');
  const app = window.pixelPreview;
  const stage = control('workstation');
  function descendants(node) { return [node, ...node.children.flatMap(descendants)]; }
  const scene = descendants(stage);
  const props = new Map(scene.filter(el => el.dataset.prop).map(el => [el.dataset.prop, el]));
  return {app, stage, scene, props, controls, control, click, tick, media, imageDecodes, pageURL, now: () => elapsed};
}

export function renderedTransform(element) {
  const ancestors = [];
  for (let current = element; current; current = current.parentNode) ancestors.unshift(current);
  let matrix = new DOMMatrix();
  for (const ancestor of ancestors) {
    const attribute = ancestor.getAttribute('transform') ?? '';
    for (const [,name,raw] of attribute.matchAll(/([A-Za-z]+)\(([^)]+)\)/g)) {
      const values = raw.trim().split(/[ ,]+/).map(Number);
      if (name === 'translate') matrix = matrix.translate(values[0],values[1] ?? 0);
      else if (name === 'rotate') {
        const [degree,x=0,y=0] = values;
        matrix = matrix.translate(x,y).rotate(degree).translate(-x,-y);
      } else if (name === 'scale') matrix = matrix.scale(values[0],values[1] ?? values[0]);
      else if (name === 'matrix') matrix = matrix.multiply(new DOMMatrix(values));
      else assert.fail('Unexpected rendered SVG transform '+name);
    }
  }
  return matrix;
}
