import {CAPTURE_RECIPES, INSPECTION_VIEWS} from './test-studio-inspector.mjs';
import {STUDIO_EVENTS, STUDIO_MODULES} from './test-studio-catalog.mjs';
import {CHARACTER_DISPLAY_NAMES} from './appearance.js';
import {ROOM_CHOICES} from './environment.js';
import {DEFAULT_RECEIVING_STYLE_PRESET, RECEIVING_STYLE_PRESETS} from './receiving-equipment.mjs';
import {classifyStudioEntry, DEFAULT_LIBRARY_VIEW, LAUNCH_FAMILIES, matchesLaunchFamily, QUICK_SCENES, studioEntryContext} from './test-studio-ux.mjs';
import {mountStudioMusic} from './studio-music.mjs';
import {anchorMusicVolume,mountUIStyle,mountAudioPanel} from './music-volume-control.mjs';
import {mountSceneChoiceTiles} from './scene-menu.mjs';
import {createSimArrivalClock} from './sim-arrival-clock.mjs';

const $ = id => document.getElementById(id);
const viewer = $('viewer');
const volumeLayout=new AbortController();
const music=mountStudioMusic({controls:$('studio-music-controls'),volumeControl:$('studio-music-volume'),status:$('studio-music-status')});
const studioShell=document.querySelector('.studio-layout');
mountUIStyle(studioShell,$('studio-ui-style'),{signal:volumeLayout.signal});
mountAudioPanel($('studio-show-audio'),$('studio-music'),{signal:volumeLayout.signal});
let tubeThemeObserver=null;
viewer.addEventListener('load',()=>{
  tubeThemeObserver?.disconnect();
  const stage=viewer.contentDocument?.querySelector('#workstation');
  if(!stage)return;
  const sync=()=>{studioShell.dataset.autoMetal=stage.dataset.tube==='original'?'brass':stage.dataset.tube??'brass';};
  sync();tubeThemeObserver=new MutationObserver(sync);
  tubeThemeObserver.observe(stage,{attributes:true,attributeFilter:['data-tube']});
},{signal:volumeLayout.signal});
volumeLayout.signal.addEventListener('abort',()=>tubeThemeObserver?.disconnect(),{once:true});
$('studio-music-volume').hidden=false;
anchorMusicVolume({control:$('studio-music-volume'),frame:viewer.parentElement,
  layoutAnchor:document.querySelector('.preview-heading'),signal:volumeLayout.signal});
const eventsById = new Map(STUDIO_EVENTS.map(entry => [entry.id, entry]));
const modulesById = new Map(STUDIO_MODULES.map(module => [module.id, module.label]));
const roomNames = new Map(ROOM_CHOICES.map(room => [room.id, room.label]));
const searchText = new Map(STUDIO_EVENTS.map(entry => [entry.id, [
  entry.id, entry.label, modulesById.get(entry.module), ...entry.phases, ...entry.requires, entry.source,
].join(' ').toLowerCase()]));
const frameURL = './index.html?studio=1';
const sceneKeys = ['character', 'room', 'preset'];
const stagedFields = new Set(), sceneTileViews = new Map();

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
let renderedSceneKey = '';
let connectionError = false;
let launchPane = 'grid', launchFamily = '', launchEventOrigin = null;
let launchReturn = {pane:'grid', focus:null};
let commandError = false;
let captureJob=null, bookmarkId=null;
const automaticJobId='work.dispatch';
let automaticPlayback=null, arrivalNote='', sceneSettingVersion=0;
let arrivalState={running:false,rate:1,waiting:false,skipped:false};
const arrivals=createSimArrivalClock({rates:[1,2,3,4],offer:offerFakeJob,
  onChange(state){arrivalState=state;renderArrivals();}});
const captures=[];
const maxFrames=24;
const batches={office:['office.passer-walking','office.passer-rolling','office.coffee','office.birthday'],
  contact:['worker.idle-pen','receiving.bolt-normal'],
  entertainment:['office.hat','office.popper','office.blower','office.fireworks'],
  stories:['office.country-hat','office.smoke-break','office.desk-pop']};
for(const [key,view] of Object.entries(INSPECTION_VIEWS))$('inspection-view').add(new Option(view.label,key));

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
  sceneTileViews.set(key,mountSceneChoiceTiles(select,key==='outbound'?'outlet':key,{signal:volumeLayout.signal}));
}

const characters = Object.entries(CHARACTER_DISPLAY_NAMES).map(([id, label]) => ({id, label}));
addSceneField($('scene-fields'), 'character', 'Character', characters, 'pixel');
addSceneField($('scene-fields'), 'room', 'Room', ROOM_CHOICES, 'bright');
addSceneField($('style-fields'), 'preset', 'Equipment preset', RECEIVING_STYLE_PRESETS, DEFAULT_RECEIVING_STYLE_PRESET);
$('reduced-motion').checked = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
for (const module of STUDIO_MODULES) $('module-filter').add(new Option(module.label, module.id));

function context() {
  const fields = Object.fromEntries(sceneKeys.map(key => [key, $('scene-' + key).value]));
  const {preset, ...scene}=fields;
  const equipment=RECEIVING_STYLE_PRESETS.find(choice=>choice.id===preset);
  const parts=equipment?{machine:equipment.machine,inbound:equipment.inbound,outbound:equipment.outlet}:{};
  return {...scene,...parts, sound: $('sound').checked, reducedMotion: $('reduced-motion').checked,
    speed: visualSpeed};
}

function syncSceneFields(state) {
  if (!bridge || pending) return;
  const styles = state.styles || {};
  const preset=RECEIVING_STYLE_PRESETS.find(choice=>choice.machine===styles.machine &&
    choice.inbound===styles.inbound && choice.outlet===(styles.outlet ?? styles.outbound));
  const values = {character: state.character, room: state.room, preset: preset?.id};
  for (const key of sceneKeys) {
    if (values[key] && !stagedFields.has(key)) {
      const select=$('scene-' + key);
      if(select.value!==values[key]){select.value=values[key];sceneTileViews.get(key)?.();}
    }
  }
  if (typeof state.sound === 'boolean' && !stagedFields.has('sound')) $('sound').checked = state.sound;
  if (typeof state.reducedMotion === 'boolean' && !stagedFields.has('reduced-motion')) {
    $('reduced-motion').checked = state.reducedMotion;
  }
}

function stageSetting(key) {
  stagedFields.add(key);
  ++sceneSettingVersion;
  renderStatus();
}
for (const key of sceneKeys) $('scene-' + key).addEventListener('change', () => stageSetting(key));
for (const key of ['sound', 'reduced-motion']) $(key).addEventListener('change', () => stageSetting(key));

function entryView(entry, scene=context()) {
  return classifyStudioEntry(entry, {scene, supported:bridge ? supported : null});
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

function entryRow(entry, info, quick=false) {
  const row = document.createElement('li');
  if (info.verb) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'event-button';
    button.dataset.eventId = entry.id;
    button.disabled = !bridge || pending;
    button.setAttribute('aria-label', info.verb + ' ' + entry.label);
    if (entry.requires.length) button.title = entry.requires.join(' ');
    if (entry.id === selectedId) button.setAttribute('aria-current', 'true');
    const icon = textElement('span', '▶', 'play-symbol');
    icon.setAttribute('aria-hidden', 'true');
    const title = textElement('span', entry.label, 'event-title');
    const note = quick ? QUICK_SCENES[entry.id] : info.note;
    const copy = document.createElement('span');
    copy.append(title);
    if (note) copy.append(textElement('small', note, 'event-note'));
    icon.textContent=info.verb;
    button.append(copy, icon);
    row.append(button);
  } else {
    const details = document.createElement('details');
    details.className = 'reference-entry';
    const summary = textElement('summary', entry.label);
    summary.append(textElement('span', info.view==='conditions'?'Needs settings':'Reference only', 'reference-label'));
    details.append(summary, textElement('small', info.reason));
    if(info.view==='conditions'){
      const settings=textElement('button','Open scene settings','open-scene-settings');
      settings.type='button';
      details.append(settings);
    }
    details.append(eventFacts(entry));
    row.append(details);
  }
  return row;
}

function referenceNotes(entries, byId) {
  const guide=document.createElement('details');
  guide.className='reference-guide';
  const summary=textElement('summary','Read reference notes ('+entries.length+')');
  guide.append(summary,textElement('p','These are not playable cases.','reference-intro'));
  for(const entry of entries){
    const note=textElement('article','','reference-entry');
    note.append(textElement('h3',entry.label),textElement('small',byId.get(entry.id).reason),eventFacts(entry));
    guide.append(note);
  }
  return guide;
}

function renderCatalog() {
  const terms = $('search').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const moduleId = $('module-filter').value;
  const filter = $('availability-filter').value;
  const scene = context();
  const byId = new Map(STUDIO_EVENTS.map(entry => [entry.id, entryView(entry,scene)]));
  const eligible = STUDIO_EVENTS.filter(entry => filter?filter === byId.get(entry.id).view:!!byId.get(entry.id).verb);
  const visible = eligible.filter(entry => {
    if ((moduleId && entry.module !== moduleId) || !matchesLaunchFamily(launchFamily,entry)) return false;
    return terms.every(term => searchText.get(entry.id).includes(term));
  });
  const groups = document.createDocumentFragment();
  const byVisibleId=new Map(visible.map(entry=>[entry.id,entry]));
  const quick = filter===DEFAULT_LIBRARY_VIEW&&!launchFamily&&!moduleId&&!terms.length?
    Object.keys(QUICK_SCENES).map(id=>byVisibleId.get(id)).filter(Boolean):[];
  if(quick.length){
    const group=document.createElement('section');
    const list=document.createElement('ul');
    list.className='event-list quick-list';
    list.append(...quick.map(entry=>entryRow(entry,byId.get(entry.id),true)));
    group.append(textElement('h3','Start here','module-heading'),list);
    groups.append(group);
  }
  const featured=new Set(quick.map(entry=>entry.id));
  if(filter==='reference'&&visible.length)groups.append(referenceNotes(visible,byId));
  for (const module of filter==='reference'?[]:STUDIO_MODULES) {
    const entries = visible.filter(entry => entry.module === module.id&&!featured.has(entry.id));
    if (!entries.length) continue;
    const group = document.createElement('section');
    const heading = textElement('h3', module.label, 'module-heading');
    const list = document.createElement('ul');
    list.className = 'event-list';
    list.append(...entries.map(entry=>entryRow(entry,byId.get(entry.id))));
    group.append(heading, list);
    groups.append(group);
  }
  $('catalog-list').replaceChildren(groups);
  $('catalog-list').hidden = !visible.length;
  $('empty-results').hidden = !!visible.length;
  const kinds={play:['animation','animations'],tools:['tool','tools'],conditions:['needs settings','need settings'],reference:['reference','references']};
  const kind=(kinds[filter]??['entry','entries'])[visible.length===1?0:1];
  setText($('catalog-count'), visible.length+' '+kind);
  setText($('library-hint'), ({
    play:'Pick a scene to run. Use Hands-on tools for poses, lighting, or sound effects.',
    tools:'Apply a scene change, audition an effect, or check a status. These are not full animations.',
    conditions:'These cases need different scene settings before they can run.',
    reference:'These entries explain effects that happen during another scene or in a live desk.',
  })[filter]??'Show all runnable scenes and tools for the current settings.');
  setText($('empty-hint'), filter==='conditions'&&!terms.length&&!moduleId&&!launchFamily?
    'No cases need different settings for the current scene.':'Nothing matches here. Try another search, or use Show to look in Tools or Needs settings.');
  catalogLocked = !bridge || pending;
}

function speedOptions(capability) {
  if (Array.isArray(capability)) return capability.filter(value => Number.isFinite(value) && value > 0);
  return capability === true ? [0.5, 1, 2] : [];
}

function arrivalsAvailable() {
  return !!bridge && snapshot?.ready===true && snapshot.source==='synthetic-only' &&
    supported.has(automaticJobId) && !document.hidden;
}

function renderArrivals() {
  const toggle=$('studio-arrival-toggle');
  toggle.disabled=!arrivalState.running&&!arrivalsAvailable();
  toggle.dataset.running=String(arrivalState.running);
  setText(toggle,arrivalState.running?'Stop fake jobs':'Start fake jobs');
  $('studio-arrival-rate').disabled=!arrivalState.running&&!arrivalsAvailable();
  const text=!arrivalState.running?arrivalNote||'Off. Synthetic only.':
    arrivalState.waiting ? 'One fake job waiting'+(arrivalState.skipped?'; extra arrivals skipped.':'.'):
    'Fake jobs on.';
  setText($('studio-arrival-status'),text);
}

function offerFakeJob() {
  if(!arrivalsAvailable()||pending||captureJob||automaticPlayback)return false;
  const api=bridge;
  let state;
  try { state=api.status(); } catch { return false; } // The regular connection observer reports the failure.
  if(state.source!=='synthetic-only'||!state.ready||state.running||state.paused||state.error||
    !Number.isSafeInteger(state.generation))return false;
  const owner={api,generation:state.generation+1,preparing:true,settingsVersion:sceneSettingVersion};
  automaticPlayback=owner;
  // Directly invoke an existing synthetic Studio action. Do not change the
  // selected library tile or lock the manual playback controls.
  void Promise.resolve().then(()=>{
    if(automaticPlayback!==owner||bridge!==api)return null;
    return api.run(automaticJobId,studioEntryContext(eventsById.get(automaticJobId),context()));
  }).then(result=>{
    if(automaticPlayback!==owner||bridge!==api||!result)return;
    owner.preparing=false;
    if(owner.settingsVersion===sceneSettingVersion)stagedFields.clear();
    acceptStatus(result);
  }).catch(()=>{
    if(automaticPlayback!==owner||bridge!==api)return;
    automaticPlayback=null;arrivalNote='Fake jobs paused. Try a manual preview first.';
    arrivals.stop();
  });
  return true;
}

function observeFakeJob(state) {
  const owned=automaticPlayback;
  if(owned){
    if(state.generation!==owned.generation){
      // A deliberate manual Play/Stop may have advanced the synthetic child.
      // While an admission microtask is pending its old generation is expected.
      if(!owned.preparing||state.generation!==owned.generation-1)automaticPlayback=null;
    }else if(!owned.preparing&&!state.running&&!state.paused){
      automaticPlayback=null;
      if(state.error){arrivalNote='Fake jobs paused. Try a manual preview first.';arrivals.stop();}
    }
  }
  if(arrivalState.running&&!automaticPlayback)arrivals.ready();
}

function stopFakeJobs({cancelPlayback=false}={}) {
  const owned=automaticPlayback;
  automaticPlayback=null;
  arrivalNote='';
  arrivals.stop();
  if(cancelPlayback&&owned&&bridge===owned.api&&!captureJob){
    try {
      const state=bridge.status();
      if(state.source==='synthetic-only'&&state.generation===owned.generation)acceptStatus(bridge.command('stop'));
    } catch { arrivalNote='Fake jobs are off. Preview Stop was not confirmed.'; }
  }
  renderArrivals();
}

function renderStatus() {
  const state = snapshot || {};
  const capabilities = state.capabilities || {};
  const entry = eventsById.get(selectedId);
  const active = eventsById.get(state.activeId);
  syncSceneFields(state);
  const settings=context();
  const sceneKey=JSON.stringify([settings.character,settings.room,settings.reducedMotion,settings.sound]);
  if(sceneKey!==renderedSceneKey){
    renderedSceneKey=sceneKey;
    renderCatalog();
    renderSelection();
  }
  setText($('scene-summary'),stagedFields.size?'Changes pending':'');
  setText($('setting-hint'),stagedFields.size?
    'Changes are ready. They apply when you run or replay a scene or tool.':
    'Changes apply the next time you run a scene or tool.');
  const locked = !bridge || pending;
  const info=entryView(entry,settings);
  $('transport').disabled = !bridge;
  $('context').disabled = locked;
  $('play').disabled = locked || !info.verb;
  setText($('play'), info.verb==='Play'&&entry?.id===state.activeId?'Replay':info.verb??'Play');
  const pauseAction = state.paused ? 'resume' : 'pause';
  $('pause').disabled = locked || !capabilities[pauseAction] || (!state.paused && !state.running);
  setText($('pause'), state.paused ? 'Resume' : 'Pause');
  $('stop').disabled = !bridge || !capabilities.stop;
  $('reset').disabled = !bridge || !capabilities.reset;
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
  const transportNote=!bridge?'Playback controls are available when the preview is ready.':
    info.view==='conditions'?info.reason:
    active?.action==='audio'?'Sound effects run once at normal speed. Use Music for background tracks.':
    !state.running?'Start a scene to use Pause or Repeat. Visual speed applies to animations, not music.':
    !capabilities.repeat?'This scene does not repeat.': '';
  setText($('transport-note'),transportNote);
  renderInspector(state);
  const badge = connectionError || commandError || state.error ? 'Error' : !bridge ? 'Loading' : pending ? 'Preparing' :
    state.paused ? 'Paused' : state.running ? 'Playing' : 'Ready';
  setText($('transport-state'), badge);
  $('transport-state').dataset.state = badge;
  setText($('current-name'), (active || entry)?.label || 'Choose an animation');
  const scene = [CHARACTER_DISPLAY_NAMES[state.character], roomNames.get(state.room)].filter(Boolean).join(' · ');
  const phase = state.phase && (active || state.running || state.paused) ? state.phase : '';
  const line = [phase, scene].filter(Boolean).join(' · ');
  const fallback = entry ? info.reason || 'Run the selected case or choose another in the library.' : 'Pick a tile or search for an event.';
  setText($('run-feedback'), message || state.error || line || fallback);
  if (catalogLocked !== locked) {
    for (const button of $('catalog-list').querySelectorAll('button[data-event-id]')) button.disabled = locked;
    catalogLocked = locked;
  }
  renderArrivals();
}

function acceptStatus(state) {
  if (!state || state.source !== 'synthetic-only' || !Array.isArray(state.supportedIds)) {
    throw new Error('The workstation did not identify a synthetic test session.');
  }
  snapshot = state;
  music.observe(state);
  const key = state.supportedIds.join('|');
  if (key !== supportedKey) {
    supportedKey = key;
    supported = new Set(state.supportedIds);
    if (!selectedId || !supported.has(selectedId)) {
      selectedId = STUDIO_EVENTS.find(entry => entryView(entry).view===DEFAULT_LIBRARY_VIEW)?.id || null;
    }
    renderCatalog();
    renderSelection();
  }
  renderStatus();
  observeFakeJob(state);
}

function failConnection(reason) {
  stopFakeJobs();
  cancelCapture(false);
  ++operation;
  connectionError = true;
  pending = false;
  bridge = null;
  music.observe(null);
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
  stopFakeJobs();
  cancelCapture(false);
  ++operation;
  bridge = null;
  music.observe(null);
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
  const interrupts = action === 'stop' || action === 'reset';
  if (!bridge || (pending && !interrupts)) return;
  const entry=eventsById.get(selectedId);
  const settings=context();
  if(action==='play'){
    const info=entryView(entry,settings);
    if(!info.verb){message=info.reason;renderStatus();return;}
  }
  if(action==='play'||interrupts)automaticPlayback=null;
  if(interrupts)arrivals.clearWaiting();
  const token = ++operation;
  const previousFocus = document.activeElement;
  commandError = false;
  pending = true;
  message = action === 'play' ? 'Preparing ' + eventsById.get(selectedId).label + '…' : '';
  renderStatus();
  try {
    const result = action === 'play' ? await bridge.run(selectedId, studioEntryContext(entry,settings)) : await bridge.command(action, value);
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
  const settings=event.target.closest('.open-scene-settings');
  if(settings){
    showLaunchPane('scene',{from:settings});
    return;
  }
  const button = event.target.closest('button[data-event-id]');
  if (!button || button.disabled || !supported.has(button.dataset.eventId)) return;
  selectedId = button.dataset.eventId;
  renderSelection();
  if (matchMedia('(max-width: 900px)').matches && viewer.getBoundingClientRect().bottom < 1) {
    $('preview-heading').focus({preventScroll: true});
    $('preview-heading').scrollIntoView({block: 'start'});
  }
  void perform('play');
});
function showLaunchPane(pane, {focus=true, from=null}={}) {
  if (['scene','capture'].includes(pane) && ['grid','events'].includes(launchPane)) {
    launchReturn={pane:launchPane, focus:from};
  }
  launchPane=pane;
  $('launch-family-grid').hidden=pane!=='grid';
  $('launch-event-results').hidden=pane!=='events';
  $('launch-scene-panel').hidden=pane!=='scene';
  $('launch-capture-panel').hidden=pane!=='capture';
  $('launch-back').hidden=pane==='grid';
  for (const control of document.querySelectorAll('button[data-launch-pane]')) {
    control.setAttribute('aria-expanded', String(control.dataset.launchPane===pane));
  }
  setText($('catalog-heading'), ({
    grid:'Launch Grid', events: LAUNCH_FAMILIES[launchFamily] || 'All events',
    scene:'Scene settings', capture:'Capture'
  })[pane]);
  const details=pane==='scene'?$('scene-settings'):pane==='capture'?$('inspection-panel'):null;
  if(details) details.open=true;
  if(focus) $('catalog-heading').focus({preventScroll:true});
}

function openEvents(family, {from=null, focus=true, preserveSearch=false}={}) {
  launchFamily=family;
  launchEventOrigin=from;
  $('module-filter').value='';
  $('availability-filter').value=family?'':DEFAULT_LIBRARY_VIEW;
  if(!preserveSearch) $('search').value='';
  $('launch-event-results').querySelector('.launch-results-body').scrollTop=0;
  showLaunchPane('events',{focus});
  renderCatalog();
}

for (const tile of document.querySelectorAll('button[data-launch-family]')) {
  tile.addEventListener('click',()=>openEvents(tile.dataset.launchFamily,{from:tile}));
}
for (const button of document.querySelectorAll('button[data-launch-pane]')) {
  button.addEventListener('click',()=>{
    const pane=button.dataset.launchPane;
    if(pane==='events') openEvents('',{from:button});
    else showLaunchPane(pane,{from:button});
  });
}
$('launch-back').addEventListener('click',()=>{
  if(launchPane==='scene'||launchPane==='capture') {
    const next=launchReturn;
    showLaunchPane(next.pane,{focus:false});
    if(next.focus?.isConnected && !next.focus.closest('[hidden]')) next.focus.focus({preventScroll:true});
    else $('catalog-heading').focus({preventScroll:true});
    return;
  }
  const tile=launchEventOrigin;
  launchFamily='';
  $('search').value='';
  showLaunchPane('grid',{focus:false});
  (tile ?? $('catalog-heading')).focus({preventScroll:true});
  renderCatalog();
});
showLaunchPane('grid',{focus:false});

const studioLayout=document.querySelector('.studio-layout'), cinemaButton=$('studio-cinema');
let cinemaFocus=null;
function setStudioCinema(enabled){
  if((studioLayout.dataset.cinema==='true')===enabled)return;
  if(enabled){
    cinemaFocus=document.activeElement;
    studioLayout.dataset.cinema='true';
    cinemaButton.textContent='Exit cinema';
    cinemaButton.title='Restore the editing layout (Esc)';
    cinemaButton.focus({preventScroll:true});
    window.scrollTo(0,0);
  }else{
    delete studioLayout.dataset.cinema;
    cinemaButton.textContent='Cinema mode';
    cinemaButton.title='Enlarge the preview in this window';
    const restore=cinemaFocus instanceof HTMLElement&&cinemaFocus.isConnected&&
      cinemaFocus!==document.body&&cinemaFocus.getClientRects().length&&!cinemaFocus.matches(':disabled');
    (restore?cinemaFocus:cinemaButton).focus({preventScroll:true});
    cinemaFocus=null;
  }
}
function escapeStudioCinema(event){
  if(studioLayout.dataset.cinema!=='true'||event.key!=='Escape'||event.defaultPrevented)return;
  event.preventDefault();
  setStudioCinema(false);
}
cinemaButton.addEventListener('click',()=>setStudioCinema(studioLayout.dataset.cinema!=='true'),{signal:volumeLayout.signal});
document.addEventListener('keydown',escapeStudioCinema,{signal:volumeLayout.signal});
viewer.addEventListener('load',()=>{
  // Escape also works when the embedded SVG, rather than its toolbar, has focus.
  viewer.contentDocument?.addEventListener('keydown',escapeStudioCinema,{signal:volumeLayout.signal});
},{signal:volumeLayout.signal});

$('search').addEventListener('input',()=>{
  if(launchPane!=='events') {
    openEvents('',{focus:false, preserveSearch:true});
    return;
  }
  $('launch-event-results').querySelector('.launch-results-body').scrollTop=0;
  renderCatalog();
});
for (const id of ['module-filter', 'availability-filter']) $(id).addEventListener('change', renderCatalog);
$('clear-filters').addEventListener('click', () => {
  for (const id of ['search', 'module-filter']) $(id).value = '';
  $('availability-filter').value=DEFAULT_LIBRARY_VIEW;
  renderCatalog();
  $('search').focus();
});
$('play').addEventListener('click', () => void perform('play'));
$('pause').addEventListener('click', () => void perform(snapshot?.paused ? 'resume' : 'pause'));
for (const action of ['stop', 'reset']) $(action).addEventListener('click', () => {
  cancelCapture(false);
  void perform(action);
});
$('speed').addEventListener('change', () => void perform('speed', Number($('speed').value)));
$('repeat').addEventListener('change', () => void perform('repeat', $('repeat').checked));
$('studio-arrival-rate').addEventListener('change',()=>arrivals.setRate(Number($('studio-arrival-rate').value)));
$('studio-arrival-toggle').addEventListener('click',()=>{
  if(arrivalState.running){stopFakeJobs({cancelPlayback:true});return;}
  if(!arrivalsAvailable())return;
  arrivalNote='';arrivals.start();
});
$('retry-viewer').addEventListener('click', loadFrame);
viewer.addEventListener('load', readFrame);
function startPolling() {
  clearInterval(timer);
  timer = setInterval(readFrame, 250);
}
window.addEventListener('pagehide', event => {clearInterval(timer);stopFakeJobs({cancelPlayback:true});cancelCapture(true);music.stop();if(!event.persisted){volumeLayout.abort();music.dispose();}});
window.addEventListener('pageshow', startPolling);
document.addEventListener('visibilitychange', () => {
  if(document.hidden){stopFakeJobs({cancelPlayback:true});cancelCapture(true);}
  if (!document.hidden) {
    if (!bridge && !connectionError) connectionDeadline = Date.now() + 30000;
    readFrame();
  }
});
function batchIds(){
  return $('batch-set').value==='selected'?(CAPTURE_RECIPES[selectedId]?[selectedId]:[]):batches[$('batch-set').value]??[];
}
function renderInspector(state){
  const available=!!bridge&&typeof bridge.capture==='function';
  const locked=!available||pending;
  const inspection=state.inspection??{view:'scene',solo:false};
  $('inspection-view').disabled=locked;
  $('inspection-view').value=inspection.view;
  $('inspection-solo').checked=inspection.solo;
  $('inspection-solo').disabled=locked||inspection.view==='scene';
  const marks=CAPTURE_RECIPES[selectedId]??[];
  if(bookmarkId!==selectedId){
    bookmarkId=selectedId;
    const choices=marks.length?marks.map(mark=>new Option(mark.label+' · '+(mark.ms/1000)+' s',String(mark.ms))):[new Option('Current frame only','')];
    $('capture-bookmark').replaceChildren(...choices);
  }
  $('capture-bookmark').disabled=locked||!marks.length;
  $('capture-phase').disabled=locked||!marks.length;
  $('capture-current').disabled=locked||!state.activeId||!!state.error||(!state.running&&!state.capabilities?.capture);
  $('batch-set').disabled=locked;
  $('capture-batch').disabled=locked||!batchIds().length;
  $('cancel-batch').hidden=!captureJob;
  $('capture-downloads').hidden=!captures.length;
}
function cancelCapture(stop){
  if(!captureJob)return;
  ++operation;captureJob=null;pending=false;
  music.setCapture(false);
  if(stop&&bridge)bridge.command('stop');
  setText($('capture-feedback'),'Capture canceled. Completed frames are available below.');
  renderStatus();
}
function guardCapture(job){
  if(job!==captureJob||job.token!==operation)throw new Error('Capture canceled.');
}
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function waitBookmark(job,run){
  const deadline=Date.now()+110000;
  while(true){
    guardCapture(job);
    const state=bridge.status();
    if(run.generation!==state.generation||!state.running||state.error)throw new Error(state.error||'The animation ended before its capture phase.');
    if(state.capture?.reached&&state.paused)return;
    if(Date.now()>deadline)throw new Error('The animation did not reach its capture phase.');
    await sleep(60);
  }
}
function filename(metadata,index){
  return String(index+1).padStart(2,'0')+'-'+metadata.eventId+'-'+Math.round(metadata.elapsedMs)+'ms-'+metadata.room+'-'+metadata.inspection.view+'.png';
}
function pinFrame(frame){
  const {blob,metadata}=frame;
  const name=filename(metadata,captures.length),url=URL.createObjectURL(blob);
  const figure=document.createElement('figure'),img=new Image();
  const label=(metadata.bookmark??metadata.phase)+' · '+(metadata.elapsedMs/1000).toFixed(2)+' s';
  img.alt=eventsById.get(metadata.eventId).label+' · '+label;img.src=url;
  const link=textElement('a','Download PNG');link.download=name;link.href=url;
  const caption=textElement('figcaption',eventsById.get(metadata.eventId).label+' · '+label);
  figure.append(img,caption,link);$('capture-gallery').append(figure);
  captures.push({name,url,img,metadata});
}
async function captureFrames(kind){
  if(!bridge||pending)return;
  const ids=kind==='batch'?batchIds():[selectedId];
  const amount=kind==='batch'?ids.reduce((sum,id)=>sum+CAPTURE_RECIPES[id].length,0):1;
  if(!amount||captures.length+amount>maxFrames){
    setText($('capture-feedback'),'Clear captured frames before adding more. The tray holds '+maxFrames+'.');return;
  }
  const job={token:++operation}, settings={...context(),sound:false};
  automaticPlayback=null;
  captureJob=job;pending=true;commandError=false;music.setCapture(true);
  const previousFocus=document.activeElement;
  renderStatus();
  try{
    if(kind==='current'){
      if(bridge.status().running&&!bridge.status().paused)bridge.command('pause');
      setText($('capture-feedback'),'Saving the paused frame…');
      const frame=await bridge.capture();guardCapture(job);pinFrame(frame);
    }else{
      if($('sound').checked)stagedFields.add('sound');
      for(const id of ids){
        if(id!==selectedId){selectedId=id;renderSelection();renderStatus();}
        const marks=kind==='batch'?CAPTURE_RECIPES[id]:[CAPTURE_RECIPES[id].find(m=>m.ms===Number($('capture-bookmark').value))];
        for(const [i,mark] of marks.entries()){
          guardCapture(job);
          const state=bridge.status();
          setText($('capture-feedback'),eventsById.get(id).label+' · '+mark.label+'…');
          // Batches always replay the first sample. Only later samples in their
          // own run reuse that state so cups, paper and pen travel continuously.
          const forward=i>0;
          const run=forward?bridge.command('capture-next',mark.ms):await bridge.run(id,{...settings,captureAtMs:mark.ms});
          await waitBookmark(job,run);
          const frame=await bridge.capture();guardCapture(job);pinFrame(frame);
        }
      }
    }
    setText($('capture-feedback'),amount+' '+(amount===1?'frame':'frames')+' captured.');
  }catch(err){
    if(captureJob===job){
      if(bridge)bridge.command('stop');
      setText($('capture-feedback'),err.message||'The frame could not be captured.');
    }
  }finally{
    if(captureJob===job){
      pending=false;captureJob=null;music.setCapture(false);
      if(bridge)acceptStatus(bridge.status());
      if(document.activeElement===document.body&&previousFocus instanceof HTMLElement&&previousFocus.isConnected&&!previousFocus.matches(':disabled'))previousFocus.focus({preventScroll:true});
    }
  }
}
function download(blob,name){
  const link=document.createElement('a'),url=URL.createObjectURL(blob);link.href=url;link.download=name;
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
async function downloadSheet(){
  const frames=captures.slice();if(!frames.length)return;
  const button=$('download-sheet');button.disabled=true;
  try{
    const cols=Math.min(3,frames.length),w=512,h=354;
    const canvas=document.createElement('canvas');canvas.width=w*cols;canvas.height=h*Math.ceil(frames.length/cols);
    const ctx=canvas.getContext('2d');ctx.fillStyle='#fffefa';ctx.fillRect(0,0,canvas.width,canvas.height);
    await Promise.all(frames.map(({img})=>img.decode()));
    frames.forEach(({img,metadata},index)=>{
      const x=w*(index%cols),y=h*Math.floor(index/cols);
      ctx.drawImage(img,x+5,y+5,w-10,283);
      ctx.fillStyle='#25332e';ctx.font='bold 15px Arial';ctx.fillText(eventsById.get(metadata.eventId).label,x+8,y+308,w-16);
      ctx.font='13px Arial';ctx.fillText((metadata.bookmark??metadata.phase)+' · '+(metadata.elapsedMs/1000).toFixed(2)+' s',x+8,y+327,w-16);
      ctx.fillText(metadata.room+' · '+INSPECTION_VIEWS[metadata.inspection.view].label+(metadata.inspection.solo?' · solo':''),x+8,y+344,w-16);
    });
    const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
    if(!blob)throw new Error('The contact sheet could not be encoded.');
    download(blob,'studio-contact-sheet.png');
  }catch(error){setText($('capture-feedback'),error.message);}finally{button.disabled=false;}
}
$('inspection-view').addEventListener('change',()=>void perform('inspect',{view:$('inspection-view').value,solo:$('inspection-solo').checked}));
$('inspection-solo').addEventListener('change',()=>void perform('inspect',{view:$('inspection-view').value,solo:$('inspection-solo').checked}));
$('batch-set').addEventListener('change',()=>renderInspector(snapshot??{}));
for(const [id,kind] of [['capture-phase','phase'],['capture-current','current'],['capture-batch','batch']])$(id).addEventListener('click',()=>void captureFrames(kind));
$('cancel-batch').addEventListener('click',()=>{cancelCapture(true);if(bridge)acceptStatus(bridge.status());});
$('download-sheet').addEventListener('click',()=>void downloadSheet());
$('download-record').addEventListener('click',()=>download(new Blob([JSON.stringify({version:1,source:'synthetic-only',frames:captures.map(({name,metadata})=>({name,...metadata}))},null,2)],{type:'application/json'}),'studio-frames.json'));
$('clear-captures').addEventListener('click',()=>{
  for(const item of captures)URL.revokeObjectURL(item.url);captures.length=0;
  $('capture-gallery').replaceChildren();setText($('capture-feedback'),'Frames cleared.');renderInspector(snapshot??{});
});
loadFrame();
startPolling();
