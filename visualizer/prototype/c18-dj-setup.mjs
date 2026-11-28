import {DJ_GROUPS} from './automatic-dj-core.mjs';
import {emptyMusicManifest, readLocalDjManifest, saveLocalDjGroups} from './c18-dj-library.mjs';
import {prepareLocalTrack} from './c18-dj-prepare.mjs';

const form = document.querySelector('#setup');
const save = document.querySelector('#save');
const message = document.querySelector('#message');
const groupControls = new Map();
const titles = {calm:'Calm · idle desk',ramp:'Ramp · active work',high:'High · sustained queue'};
for (const group of DJ_GROUPS) {
  const fieldset = document.createElement('fieldset');
  const title = document.createElement('legend');
  title.textContent = titles[group];
  const count = document.createElement('p');
  const input = document.createElement('input');
  input.type = 'file';
  input.multiple = true;
  input.accept = '.wav,.mp3,.m4a,.aac,.ogg,.opus,.flac';
  input.setAttribute('aria-label','Choose '+group+' tracks');
  const clear = document.createElement('input');
  clear.type = 'checkbox';
  const label = document.createElement('label');
  label.append(clear, ' Clear this group');
  clear.addEventListener('change',()=>{input.disabled = clear.checked;});
  fieldset.append(title,count,input,label);
  document.querySelector('#groups').append(fieldset);
  groupControls.set(group,{fieldset,count,input,clear});
}
function showCounts(config) {
  for (const [group,{count}] of groupControls) {
    const size = config.groups[group].length;
    count.textContent = size + (size === 1 ? ' saved track' : ' saved tracks');
  }
}

try {
  const config = await readLocalDjManifest() ?? emptyMusicManifest();
  showCounts(config);
  if (!globalThis.indexedDB || !globalThis.crypto?.subtle) throw new Error('Local storage unavailable.');
  save.disabled = false;
} catch {
  message.textContent = 'Local music setup is unavailable here. Open Workshop on localhost in a supported browser.';
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (save.disabled) return;
  const changes = {};
  let group;
  try {
    save.disabled = true;
    for (const control of groupControls.values()) control.fieldset.disabled = true;
    let context;
    for (const [name,{input,clear}] of groupControls) {
      group = name;
      if (clear.checked) { changes[name] = []; continue; }
      if (!input.files.length) continue;
      if (input.files.length > 20) throw new Error('Choose up to 20 tracks per group.');
      const OfflineContext = globalThis.OfflineAudioContext ?? globalThis.webkitOfflineAudioContext;
      context ??= new OfflineContext(2, 1, 12000);
      const entries = [];
      for (const [index,file] of Array.from(input.files).entries()) {
        message.textContent = 'Checking '+name+' track '+(index+1)+' of '+input.files.length+'…';
        const entry = await prepareLocalTrack(file, context);
        if (!entries.some(prior=>prior.track.id === entry.track.id)) entries.push(entry);
      }
      changes[name] = entries;
    }
    if (!Object.keys(changes).length) { message.textContent = 'Choose tracks or clear a group first.'; return; }
    group = null;
    const config = await saveLocalDjGroups(changes);
    showCounts(config);
    form.reset();
    for (const {input} of groupControls.values()) input.disabled = false;
    message.textContent = 'Saved. Open or reload Workshop to use this selection.';
  } catch (error) {
    let issue = 'Check the 30-track limit and available browser storage.';
    if (group) issue = /^(Choose |Each selected )/.test(error.message) ? error.message : 'A selected audio file could not be read.';
    if (error.name === 'QuotaExceededError') issue = 'Browser storage is full.';
    message.textContent = (group ? group+' group. ' : '') + issue + ' Previous selections are intact.';
  } finally {
    for (const control of groupControls.values()) control.fieldset.disabled = false;
    save.disabled = false;
  }
});
