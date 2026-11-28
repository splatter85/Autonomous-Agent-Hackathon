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

await import('../app.js');
const app = window.pixelPreview;
const stage = control('workstation');
function descendants(node) { return [node, ...node.children.flatMap(descendants)]; }
const scene = descendants(stage);
const props = new Map(scene.filter(el => el.dataset.prop).map(el => [el.dataset.prop, el]));
const lid = scene.find(el => el.attributes.has('data-capsule-lid'));
const contents = scene.find(el => el.attributes.has('data-capsule-contents'));
const propKeys = {paper:'active-paper', note:'review-note', pen:'pen', cap:'capsule-cap', capsule:'capsule'};
const expected = {
  dispatch:[1,1,1,0], local:[1,1,0,0], review:[1,0,0,1], split:[1,1,1,1]
};
function checkHolds(motion, seen) {
  const anchors = app.getAnchors();
  for (const [name, hold] of Object.entries(motion.held)) {
    const element = props.get(propKeys[name]);
    assert.equal(element.parentNode.dataset.gripLayer, hold.side, name + ' wrist ownership');
    const at = motion.props[name], r = at.rotation * Math.PI/180;
    const x = at.x + at.scale * (hold.point.x * Math.cos(r) - hold.point.y * Math.sin(r));
    const y = at.y + at.scale * (hold.point.x * Math.sin(r) + hold.point.y * Math.cos(r));
    const target = anchors[hold.side + 'Grip'];
    assert.ok(Math.hypot(x-target.x,y-target.y) < 1e-6, name + ' slipped inside the hand');
    seen.add(name);
  }
}
function start(outcome, reduced) {
  click('reset-preview');
  control('idle-motion').checked = false;
  control('reduced-motion').checked = reduced;
  control('outcome').value = outcome;
  click('play-cycle');
}
const record = process.argv.indexOf('--record-dispatch');
if (record !== -1) {
  const destination = process.argv[record+1];
  assert.ok(destination?.endsWith('.mp4'), 'Supply the path to a new .mp4');
  const {renderDispatch} = await import('./render-dispatch.mjs');
  await renderDispatch({stage,start,tick,app,pageURL,destination});
}
for (const reduced of [false,true]) {
  for (const [outcome, counts] of Object.entries(expected)) {
    start(outcome, reduced);
    const seen = new Set();
    const paperOwners = [];
    let handoffDistance;
    let previousPaper;
    let sawOpen = false, sawLoadedWhileOpen = false, sawClosedAfterLoad = false;
    let sawIncoming = false;
    const dockedCarrier = app.getMotion().props.capsule;
    let frame = 0;
    while (app.getMotion().busy && frame++ < 2200) {
      await tick();
      const m = app.getMotion();
      checkHolds(m, seen);
      if (props.get('incoming-capsule').getAttribute('display') === 'inline') {
        sawIncoming = true;
        assert.equal(app.getState().received.length,0,'Count advanced before arrival at INTAKE');
        assert.deepEqual(m.props.capsule,dockedCarrier,'Inbound transit moved the empty outbound carrier');
        assert.ok(!m.props.paper.visible,'A sheet appeared before the incoming carrier reached the terminal');
      }
      if (outcome === 'review') {
        const owner = m.held.paper?.side ?? 'desk';
        if (owner !== paperOwners.at(-1)) {
          if (owner === 'right' && previousPaper) {
            handoffDistance = Math.hypot(m.props.paper.x - previousPaper.x, m.props.paper.y - previousPaper.y);
          }
          paperOwners.push(owner);
        }
        previousPaper = m.props.paper;
      }
      sawOpen ||= lid.getAttribute('display') === 'none';
      sawLoadedWhileOpen ||= sawOpen && lid.getAttribute('display') === 'none' && contents.getAttribute('display') === 'inline';
      sawClosedAfterLoad ||= sawLoadedWhileOpen && lid.getAttribute('display') === 'inline';
    }
    assert.ok(frame < 2200, outcome + ' timed out');
    if (!reduced) assert.ok(sawIncoming,'Normal motion did not traverse the inbound tube');
    const state = app.getState();
    assert.equal(state.phase, 'idle', outcome + ' stopped with ' + control('activity').textContent);
    assert.deepEqual([state.received.length,state.completed.length,state.dispatched.length,state.reviews.length],counts);
    assert.equal(state.delivered.length, counts[2]);
    assert.equal(state.departures.length, counts[2]);
    assert.ok(seen.has('paper'), outcome + ' never picked up the paper');
    if (counts[1]) assert.ok(seen.has('pen'), outcome + ' never held its pen');
    if (counts[2]) {
      assert.ok(seen.has('cap') && seen.has('capsule') && sawClosedAfterLoad, 'Missing carrier load, cap or release');
    }
    if (outcome === 'review') {
      assert.deepEqual(paperOwners, ['desk','left','right','desk'], 'Flagged sheet must pass hand to hand');
      assert.ok(handoffDistance < 4, 'Flagged sheet jumped at the handoff: ' + handoffDistance);
      assert.ok(!seen.has('pen') && !seen.has('capsule'), 'Flagged intake went through a work or dispatch pose');
    }
    if (outcome === 'split') assert.ok(seen.has('note'), 'Review note must have its own handoff');
    assert.equal(Object.keys(app.getMotion().held).length,0);
    console.log(outcome, reduced?'reduced':'normal', counts.join('/'), frame + ' frames');
  }
}

// Stop during an actual hold, wait several frames, then move the wrist manually.
for (const reduced of [false,true]) {
  start('dispatch', reduced);
  for (let i=0; i<500 && !app.getMotion().held.paper; i++) await tick();
  assert.ok(app.getMotion().held.paper);
  click('pause-cycle');
  const frozen = app.getMotion().props.paper;
  for (let i=0; i<8; i++) await tick();
  assert.deepEqual(app.getMotion().props.paper, frozen, 'Paused paper moved');
  const hideArt=control('hide-art'), paper=props.get('active-paper');
  hideArt.checked=true;
  hideArt.dispatchEvent(new Event('change'));
  assert.equal(paper.parentNode.dataset.layer,'props','A held prop disappeared with the hidden robot');
  assert.deepEqual(app.getMotion().props.paper,frozen);
  hideArt.checked=false;
  hideArt.dispatchEvent(new Event('change'));
  assert.equal(paper.parentNode.dataset.gripLayer,'left');
  assert.deepEqual(app.getMotion().props.paper,frozen);
  click('pause-cycle');
  await tick();
  click('stop-cycle');
  const stopped = app.getMotion().props.paper;
  for (let i=0; i<8; i++) await tick();
  assert.deepEqual(app.getMotion().props.paper, stopped, 'Stopped sample moved');
  click('reset-pose');
  checkHolds(app.getMotion(), new Set());
  assert.notDeepEqual(app.getMotion().props.paper, stopped, 'Held paper failed to follow manual pose');
  console.log('Pause, resume, stop and manual held-paper movement passed in', reduced?'reduced motion.':'normal motion.');
}

const {checkPlaybackBoundaries}=await import('./playback-boundaries.mjs');
await checkPlaybackBoundaries({app,control,click,start,tick,media,imageDecodes});

// A row's initial SVG move positions the pen. A writing stroke must deposit a line of its own.
const inkPath=props.get('active-paper').querySelector('[data-paper-shape="flat"]').children.at(-1);
const strokeIds=Array.from({length:12},(_,i)=>`nib-0-${Math.floor(i/4)}-${i%4}`);
for(const frameMs of [1000/60,32,43,60]){
  start('local',false);
  const epoch=app.sound.snapshot().epoch, lengths=new Map();
  let previousPath='',previousPoint=null,frames=0;
  while(app.getMotion().busy&&frames++<3000){
    await tick(frameMs);
    const path=inkPath.getAttribute('d');
    if(!path||path===previousPath)continue;
    const added=path.slice(previousPath.length);
    const id=inkPath.getAttribute('data-stroke-id');
    for(const [,command,x,y] of added.matchAll(/([ML])([-\d.]+) ([-\d.]+)/g)){
      const point={x:Number(x),y:Number(y)};
      if(command==='L'){
        assert.ok(previousPoint&&id,'New ink must have a stroke identity');
        lengths.set(id,(lengths.get(id)||0)+Math.hypot(point.x-previousPoint.x,point.y-previousPoint.y));
      }else if(!added.includes('L'))assert.equal(id,null,'A move alone does not paint a stroke');
      previousPoint=point;
    }
    previousPath=path;
  }
  assert.ok(frames<3000,'Writing cycle did not settle');
  const cues=app.sound.trace().filter(row=>row.epoch===epoch&&row.name==='nib').map(row=>row.id);
  assert.deepEqual(cues,strokeIds);
  assert.deepEqual([...lengths.keys()],strokeIds);
  for(const [id,travel] of lengths)assert.ok(travel>5,id+' must paint a substantial part of its 7 px stroke');
  console.log('Twelve distinct visible lines and matching nib cues passed at '+frameMs.toFixed(2)+' ms per frame.');
}
