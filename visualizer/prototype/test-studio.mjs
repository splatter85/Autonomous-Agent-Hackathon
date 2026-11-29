import {STUDIO_EVENTS, STUDIO_MODULES} from './test-studio-catalog.mjs';
import {CHARACTER_DISPLAY_NAMES} from './appearance.js';
import {ROOM_CHOICES} from './environment.js';
import {MACHINE_CHOICES, PIPE_CHOICES} from './receiving-equipment.mjs';

const $ = id => document.getElementById(id);
const viewer = $('viewer');
const eventsById = new Map(STUDIO_EVENTS.map(entry => [entry.id, entry]));
const modulesById = new Map(STUDIO_MODULES.map(module => [module.id, module.label]));
const roomNames = new Map(ROOM_CHOICES.map(room => [room.id, room.label]));
const searchText = new Map(STUDIO_EVENTS.map(entry => [entry.id, [
  entry.id, entry.label, modulesById.get(entry.module), ...entry.phases, ...entry.requires, entry.source,
].join(' ').toLowerCase()]));
const frameURL = './index.html?studio=1';
const sceneKeys = ['character', 'room', 'machine', 'inbound', 'outbound'];
const stagedFields = new Set();

let bridge = null;
let snapshot = null;
let supported = new Set();
let supportedKey = '';
let selectedId = null;
let pending = false;
let operation = 0;
let message = '';
let timer = null;
let connectionDeadline = 0;
let speedKey = null;
let visualSpeed = 1;
let catalogLocked = null;
let connectionError = false;
let commandError = false;

function textElement(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function setText(element, value) {
  if (element.textContent !== value) element.textContent = value;
}

function addSceneField(container, key, labelText, choices, defaultId) {
  const label = textElement('label', labelText);
  const select = document.createElement('select');
  select.id = 'scene-' + key;
  label.htmlFor = select.id;
  for (const choice of choices) select.add(new Option(choice.label, choice.id));
  select.value = defaultId;
  label.append(select);
  container.append(label);
}

const characters = Object.entries(CHARACTER_DISPLAY_NAMES).map(([id, label]) => ({id, label}));
addSceneField($('scene-fields'), 'character', 'Character', characters, 'pixel');
addSceneField($('scene-fields'), 'room', 'Room', ROOM_CHOICES, 'bright');
addSceneField($('style-fields'), 'machine', 'Intake machine', MACHINE_CHOICES, 'retro');
addSceneField($('style-fields'), 'inbound', 'Incoming pipe', PIPE_CHOICES, 'classic');
addSceneField($('style-fields'), 'outbound', 'Outgoing pipe', PIPE_CHOICES, 'classic');
$('reduced-motion').checked = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
for (const module of STUDIO_MODULES) $('module-filter').add(new Option(module.label, module.id));

function context() {
  const fields = Object.fromEntries(sceneKeys.map(key => [key, $('scene-' + key).value]));
  return {...fields, sound: $('sound').checked, reducedMotion: $('reduced-motion').checked,
    speed: visualSpeed};
}

function syncSceneFields(state) {
  if (!bridge || pending) return;
  const styles = state.styles || {};
  const values = {character: state.character, room: state.room, machine: styles.machine,
    inbound: styles.inbound, outbound: styles.outlet ?? styles.outbound};
  for (const key of sceneKeys) {
    if (values[key] && !stagedFields.has(key)) $('scene-' + key).value = values[key];
  }
  if (typeof state.sound === 'boolean' && !stagedFields.has('sound')) $('sound').checked = state.sound;
  if (typeof state.reducedMotion === 'boolean' && !stagedFields.has('reduced-motion')) {
    $('reduced-motion').checked = state.reducedMotion;
  }
}

for (const key of sceneKeys) $('scene-' + key).addEventListener('change', () => stagedFields.add(key));
for (const key of ['sound', 'reduced-motion']) $(key).addEventListener('change', () => stagedFields.add(key));

function playable(entry) {
  return !!entry.action && (!bridge || supported.has(entry.id));
}

function addDetail(list, label, value) {
  if (value) list.append(textElement('dt', label), textElement('dd', value));
}

function eventFacts(entry) {
  const list = document.createElement('dl');
  addDetail(list, 'Event ID', entry.id);
  addDetail(list, 'Module', modulesById.get(entry.module));
  addDetail(list, 'Phases', entry.phases.join(' → '));
  addDetail(list, 'Conditions', entry.requires.join(' · '));
  addDetail(list, 'Source', entry.source);
  return list;
}

function renderSelection() {
  const entry = eventsById.get(selectedId);
  $('event-details').hidden = !entry;
  if (entry) $('event-info').replaceChildren(...eventFacts(entry).children);
  for (const button of $('catalog-list').querySelectorAll('button[data-event-id]')) {
    if (button.dataset.eventId === selectedId) button.setAttribute('aria-current', 'true');
    else button.removeAttribute('aria-current');
  }
}

function entryRow(entry) {
  const row = document.createElement('li');
  if (playable(entry)) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'event-button';
    button.dataset.eventId = entry.id;
    button.disabled = !bridge || pending;
    button.setAttribute('aria-label', 'Play ' + entry.label);
    if (entry.requires.length) button.title = entry.requires.join(' ');
    if (entry.id === selectedId) button.setAttribute('aria-current', 'true');
    const icon = textElement('span', '▶', 'play-symbol');
    icon.setAttribute('aria-hidden', 'true');
    button.append(textElement('span', entry.label), icon);
    row.append(button);
  } else {
    const details = document.createElement('details');
    details.className = 'reference-entry';
    const summary = textElement('summary', entry.label);
    summary.append(textElement('span', 'Reference only', 'reference-label'));
    const note = entry.action ? 'Direct playback is unavailable in this session.' : 'Inspect this entry’s phases and conditions below.';
    details.append(summary, textElement('small', note), eventFacts(entry));
    row.append(details);
  }
  return row;
}

function renderCatalog() {
  const terms = $('search').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const moduleId = $('module-filter').value;
  const filter = $('availability-filter').value;
  const visible = STUDIO_EVENTS.filter(entry => {
    if (moduleId && entry.module !== moduleId) return false;
    if (filter && (filter === 'play') !== playable(entry)) return false;
    return terms.every(term => searchText.get(entry.id).includes(term));
  });
  const groups = document.createDocumentFragment();
  for (const module of STUDIO_MODULES) {
    const entries = visible.filter(entry => entry.module === module.id);
    if (!entries.length) continue;
    const group = document.createElement('section');
    const heading = textElement('h3', module.label, 'module-heading');
    const list = document.createElement('ul');
    list.className = 'event-list';
    list.append(...entries.map(entryRow));
    group.append(heading, list);
    groups.append(group);
  }
  $('catalog-list').replaceChildren(groups);
  $('catalog-list').hidden = !visible.length;
  $('empty-results').hidden = !!visible.length;
  setText($('catalog-count'), visible.length + ' of ' + STUDIO_EVENTS.length);
  catalogLocked = !bridge || pending;
}

function speedOptions(capability) {
  if (Array.isArray(capability)) return capability.filter(value => Number.isFinite(value) && value > 0);
  return capability === true ? [0.5, 1, 2] : [];
}

function renderStatus() {
  const state = snapshot || {};
  const capabilities = state.capabilities || {};
  const entry = eventsById.get(selectedId);
  const active = eventsById.get(state.activeId);
  syncSceneFields(state);
  const locked = !bridge || pending;
  $('transport').disabled = locked;
  $('context').disabled = locked;
  $('play').disabled = locked || !entry || !supported.has(entry.id);
  setText($('play'), entry && entry.id === state.activeId ? 'Replay' : 'Play');
  const pauseAction = state.paused ? 'resume' : 'pause';
  $('pause').disabled = locked || !capabilities[pauseAction] || (!state.paused && !state.running);
  setText($('pause'), state.paused ? 'Resume' : 'Pause');
  $('stop').disabled = locked || !capabilities.stop;
  $('reset').disabled = locked || !capabilities.reset;
  const speeds = active?.action === 'audio' ? [] : speedOptions(capabilities.speed);
  const nextSpeedKey = speeds.join(',');
  if (speedKey !== nextSpeedKey) {
    const previous = Number($('speed').value) || 1;
    const options = speeds.length ? speeds : [1];
    $('speed').replaceChildren(...options.map(speed => new Option(speed + '×', String(speed))));
    $('speed').value = options.includes(previous) ? String(previous) : String(options.includes(1) ? 1 : options[0]);
    speedKey = nextSpeedKey;
  }
  if (speeds.includes(state.speed)) {
    visualSpeed = state.speed;
    $('speed').value = String(state.speed);
  }
  $('speed').disabled = locked || !speeds.length;
  $('repeat').disabled = locked || !capabilities.repeat;
  $('repeat').checked = !!state.repeat;
  const unavailable = [];
  if (!capabilities.pause && !capabilities.resume && entry) unavailable.push('pause');
  if (!speeds.length && entry) unavailable.push('speed');
  if (!capabilities.repeat) unavailable.push('repeat');
  setText($('transport-note'), bridge && unavailable.length ? 'Unavailable here · ' + unavailable.join(', ') + '.' : '');
  const badge = connectionError || commandError || state.error ? 'Error' : !bridge ? 'Loading' : pending ? 'Preparing' :
    state.paused ? 'Paused' : state.running ? 'Playing' : 'Ready';
  setText($('transport-state'), badge);
  $('transport-state').dataset.state = badge;
  setText($('current-name'), (active || entry)?.label || 'Choose an animation');
  const scene = [CHARACTER_DISPLAY_NAMES[state.character], roomNames.get(state.room)].filter(Boolean).join(' · ');
  const phase = state.phase && (active || state.running || state.paused) ? state.phase : '';
  const line = [phase, scene].filter(Boolean).join(' · ');
  const fallback = entry ? 'Press Play to preview this animation.' : 'Select a play button in the animation library.';
  setText($('run-feedback'), message || state.error || line || fallback);
  if (catalogLocked !== locked) {
    for (const button of $('catalog-list').querySelectorAll('button[data-event-id]')) button.disabled = locked;
    catalogLocked = locked;
  }
}

function acceptStatus(state) {
  if (!state || state.source !== 'synthetic-only' || !Array.isArray(state.supportedIds)) {
    throw new Error('The workstation did not identify a synthetic test session.');
  }
  snapshot = state;
  const key = state.supportedIds.join('|');
  if (key !== supportedKey) {
    supportedKey = key;
    supported = new Set(state.supportedIds);
    if (!selectedId || !supported.has(selectedId)) {
      selectedId = STUDIO_EVENTS.find(entry => entry.action && supported.has(entry.id))?.id || null;
    }
    renderCatalog();
    renderSelection();
  }
  renderStatus();
}

function failConnection(reason) {
  ++operation;
  connectionError = true;
  pending = false;
  bridge = null;
  snapshot = null;
  supported = new Set();
  supportedKey = '';
  message = reason;
  $('stage-message').hidden = false;
  viewer.src = 'about:blank';
  setText($('stage-message-text'), reason);
  $('retry-viewer').hidden = false;
  renderStatus();
}

function readFrame() {
  if (connectionError || document.hidden) return;
  try {
    if (bridge) {
      acceptStatus(bridge.status());
      return;
    }
    const api = viewer.contentWindow?.visualizerStudio;
    if (api?.version === 1 && typeof api.status === 'function') {
      const state = api.status();
      if (!state.ready && state.error) {
        failConnection('The workstation could not start. ' + state.error);
        return;
      }
      if (state.ready) {
        bridge = api;
        supportedKey = '\u0000';
        message = '';
        acceptStatus(state);
        $('stage-message').hidden = true;
        return;
      }
    }
    if (Date.now() >= connectionDeadline) failConnection('The workstation did not become ready. Reload the preview to try again.');
  } catch (error) {
    failConnection(error?.message || 'The workstation could not be reached.');
  }
}

function loadFrame() {
  ++operation;
  bridge = null;
  snapshot = null;
  selectedId = null;
  supported = new Set();
  supportedKey = '';
  connectionError = false;
  commandError = false;
  pending = false;
  message = '';
  connectionDeadline = Date.now() + 30000;
  $('stage-message').hidden = false;
  setText($('stage-message-text'), 'Loading the workstation…');
  $('retry-viewer').hidden = true;
  renderCatalog();
  renderSelection();
  renderStatus();
  viewer.src = frameURL;
}

async function perform(action, value) {
  if (!bridge || pending) return;
  const token = ++operation;
  const previousFocus = document.activeElement;
  commandError = false;
  pending = true;
  message = action === 'play' ? 'Preparing ' + eventsById.get(selectedId).label + '…' : '';
  renderStatus();
  try {
    const result = action === 'play' ? await bridge.run(selectedId, context()) : await bridge.command(action, value);
    if (token !== operation) return;
    if (action === 'play') stagedFields.clear();
    message = action === 'stop' ? 'Preview stopped.' : action === 'reset' ? 'Preview reset.' : '';
    acceptStatus(result || bridge.status());
  } catch (error) {
    if (token !== operation) return;
    commandError = true;
    message = error?.message || 'The workstation could not run this action. Choose another animation or reset the preview.';
    try {
      acceptStatus(bridge.status());
    } catch (statusError) {
      failConnection(statusError?.message || 'The workstation could not report its state.');
    }
  } finally {
    if (token === operation) {
      pending = false;
      renderStatus();
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected && document.activeElement === document.body) {
        const nextFocus = previousFocus.matches(':disabled') ? $('play') : previousFocus;
        if (!nextFocus.matches(':disabled')) nextFocus.focus({preventScroll: true});
      }
    }
  }
}

$('catalog-list').addEventListener('click', event => {
  const button = event.target.closest('button[data-event-id]');
  if (!button || button.disabled || !supported.has(button.dataset.eventId)) return;
  selectedId = button.dataset.eventId;
  renderSelection();
  if (matchMedia('(max-width: 840px)').matches && viewer.getBoundingClientRect().bottom < 1) {
    $('preview-heading').focus({preventScroll: true});
    $('preview-heading').scrollIntoView({block: 'start'});
  }
  void perform('play');
});
$('search').addEventListener('input', renderCatalog);
for (const id of ['module-filter', 'availability-filter']) $(id).addEventListener('change', renderCatalog);
$('clear-filters').addEventListener('click', () => {
  for (const id of ['search', 'module-filter', 'availability-filter']) $(id).value = '';
  renderCatalog();
  $('search').focus();
});
$('play').addEventListener('click', () => void perform('play'));
$('pause').addEventListener('click', () => void perform(snapshot?.paused ? 'resume' : 'pause'));
for (const action of ['stop', 'reset']) $(action).addEventListener('click', () => void perform(action));
$('speed').addEventListener('change', () => void perform('speed', Number($('speed').value)));
$('repeat').addEventListener('change', () => void perform('repeat', $('repeat').checked));
$('retry-viewer').addEventListener('click', loadFrame);
viewer.addEventListener('load', readFrame);
function startPolling() {
  clearInterval(timer);
  timer = setInterval(readFrame, 250);
}
window.addEventListener('pagehide', () => clearInterval(timer));
window.addEventListener('pageshow', startPolling);
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    if (!bridge && !connectionError) connectionDeadline = Date.now() + 30000;
    readFrame();
  }
});
if (matchMedia('(max-width: 840px)').matches) document.querySelector('.context-card').open = false;
loadFrame();
startPolling();
