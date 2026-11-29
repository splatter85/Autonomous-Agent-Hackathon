import {DJ_GROUPS, MUSIC_FOLDERS, MUSIC_FOLDER_LIMIT} from './music-tags.mjs';
import {emptyMusicManifest, readLocalDjManifest, saveLocalDjGroups} from './c18-dj-library.mjs';
import {isSupportedMusicFile, prepareLocalTrack} from './c18-dj-prepare.mjs';

const form = document.querySelector('#setup');
const save = document.querySelector('#save');
const message = document.querySelector('#message');
const groupControls = new Map(), paceInputs = new Map();
let paceChanged = false;

for (const [group, title] of Object.entries(MUSIC_FOLDERS)) {
  const fieldset = document.createElement('fieldset');
  const legend = document.createElement('legend');
  legend.textContent = title;
  const count = document.createElement('p');
  const input = document.createElement('input');
  input.type = 'file';
  input.multiple = true;
  input.setAttribute('webkitdirectory','');
  input.setAttribute('aria-label','Choose '+title+' folder');
  const clear = document.createElement('input');
  clear.type = 'checkbox';
  const label = document.createElement('label');
  label.append(clear,' Clear saved '+title+' tracks');
  clear.addEventListener('change',()=>{input.disabled=clear.checked;});
  fieldset.append(legend,count,input,label);
  document.querySelector('#groups').append(fieldset);
  groupControls.set(group,{fieldset,count,input,clear});
  if (group==='country') {
    const paces=document.createElement('fieldset');
    const prompt=document.createElement('legend');
    prompt.textContent='Play Country-only tracks during';
    paces.append(prompt);
    for (const pace of DJ_GROUPS) {
      const box=document.createElement('input');
      box.type='checkbox';
      box.addEventListener('change',()=>{paceChanged=true;});
      const option=document.createElement('label');
      option.append(box,' '+MUSIC_FOLDERS[pace]);paces.append(option);
      paceInputs.set(pace,box);
    }
    fieldset.append(paces);
  }
}

function showConfig(config) {
  for (const [group,{count}] of groupControls) {
    const size=group==='country'?(config.country?.tracks.length??0):config.groups[group].length;
    count.textContent=size+(size===1?' saved track':' saved tracks');
  }
  const during=config.country?.during??DJ_GROUPS;
  for (const [pace,input] of paceInputs) input.checked=during.includes(pace);
  paceChanged=false;
}

try {
  const config=await readLocalDjManifest()??emptyMusicManifest();
  showConfig(config);
  if (!globalThis.indexedDB || !globalThis.crypto?.subtle) throw new Error('Local storage unavailable.');
  save.disabled=false;
} catch {
  message.textContent='Local music setup is unavailable here. Open Workshop on localhost in a supported browser.';
}

form.addEventListener('submit',async event=>{
  event.preventDefault();
  if (save.disabled) return;
  const changes={};
  let group;
  try {
    save.disabled=true;
    for (const control of groupControls.values()) control.fieldset.disabled=true;
    let context;
    for (const [name,{input,clear}] of groupControls) {
      group=name;
      if (clear.checked) { changes[name]=[];continue; }
      if (!input.files.length) continue;
      const files=Array.from(input.files).filter(isSupportedMusicFile);
      if (!files.length) throw new Error('Choose a folder containing supported audio files.');
      if (files.length>MUSIC_FOLDER_LIMIT) throw new Error('Choose a folder with up to 20 audio files.');
      const OfflineContext=globalThis.OfflineAudioContext??globalThis.webkitOfflineAudioContext;
      context??=new OfflineContext(2,1,12000);
      const entries=[];
      for (const [index,file] of files.entries()) {
        message.textContent='Checking '+MUSIC_FOLDERS[name]+' track '+(index+1)+' of '+files.length+'…';
        const entry=await prepareLocalTrack(file,context);
        if (!entries.some(prior=>prior.track.id===entry.track.id)) entries.push(entry);
      }
      changes[name]=entries;
    }
    if (!Object.keys(changes).length && !paceChanged) {
      message.textContent='Choose or clear a folder, or change the Country playback settings.';
      return;
    }
    group=null;
    const countryDuring=paceChanged?[...paceInputs].filter(([,input])=>input.checked).map(([pace])=>pace):undefined;
    const config=await saveLocalDjGroups(changes,{countryDuring});
    form.reset();showConfig(config);
    for (const {input} of groupControls.values()) input.disabled=false;
    message.textContent='Saved. Open or reload Workshop to use this selection.';
  } catch (error) {
    let issue='Check the 30-track limit and available browser storage.';
    if (group) issue=/^(Choose |Each selected )/.test(error.message)?error.message:'A selected audio file could not be read.';
    if (error.name==='QuotaExceededError') issue='Browser storage is full.';
    message.textContent=(group?MUSIC_FOLDERS[group]+' folder. ':'')+issue+' Previous selections are intact.';
  } finally {
    for (const control of groupControls.values()) control.fieldset.disabled=false;
    save.disabled=false;
  }
});
