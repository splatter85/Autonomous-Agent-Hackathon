import {sceneArtwork} from './environment.js';

const ns='http://www.w3.org/2000/svg';
const room=sceneArtwork('room','bright');
const portrait=Object.freeze({
  pixel:'recovered-20261127/pixel-head-selector-happy.jpeg',
  nexus:'continuation-20261127/cast-and-room/nexus-portrait.png',
  atlas:'continuation-20261127/cast-and-room/atlas-portrait.png',
  aureus:'continuation-20261127/cast-and-room/aureus-portrait.png',
});
const pipePhoto=Object.freeze({legacy:'legacy',classic:'retro',industrial:'industrial',transit:'smart'});
const methods=Object.freeze({
  preset:[0,70,1536,670],
  machine:[105,406,410,260],
  inbound:[18,135,355,270],
  outlet:[1000,303,445,285],
});
const image=(path,y=0,height=865)=>({path,y,height,width:1536});

export function describeSceneChoice(kind,id) {
  if(kind==='character')return Object.hasOwn(portrait,id)?{photo:portrait[id]}:null;
  if(kind==='room'){
    const photo=sceneArtwork(kind,id);
    return photo?{photo}:null;
  }
  if(kind==='desk'||kind==='tube'){
    const layer=sceneArtwork(kind,id);
    if(!layer&&id!=='original')return null;
    const isDesk=kind==='desk';
    return {crop:isDesk?[310,686,410,142]:[22,103,235,165],
      layers:[image(room),...(layer?[image(layer,isDesk?521:0,isDesk?344:641)]:[])]};
  }
  if(!Object.hasOwn(methods,kind))return null;
  const photo=kind==='inbound'||kind==='outlet'
    ? Object.hasOwn(pipePhoto,id)&&pipePhoto[id]
    : ['legacy','retro','industrial','smart'].includes(id)&&id;
  return photo?{crop:methods[kind],layers:[image('equipment-photographic/'+photo+'.webp')]}:null;
}

function sceneThumb(doc,entry){
  if(entry.photo){
    const img=doc.createElement('img');
    img.src='../assets/'+entry.photo;
    img.alt='';
    img.loading='lazy';
    img.decoding='async';
    img.className='scene-choice-thumbnail';
    return img;
  }
  const svg=doc.createElementNS(ns,'svg');
  svg.classList.add('scene-choice-thumbnail');
  svg.setAttribute('viewBox',entry.crop.join(' '));
  svg.setAttribute('preserveAspectRatio','xMidYMid meet');
  svg.setAttribute('aria-hidden','true');
  svg.setAttribute('focusable','false');
  for(const layer of entry.layers){
    const img=doc.createElementNS(ns,'image');
    for(const [key,value] of Object.entries({x:0,y:layer.y,width:layer.width,height:layer.height,
      preserveAspectRatio:'none',href:'../assets/'+layer.path})) img.setAttribute(key,value);
    svg.append(img);
  }
  return svg;
}

// These buttons are a visual front end to the existing select. The normal
// change listeners still own real capabilities, buffering, and preferences.
export function mountSceneChoiceTiles(select,kind,{signal}={}){
  const label=select?.closest('label');
  const entries=select?[...select.options].filter(option=>!option.disabled&&describeSceneChoice(kind,option.value)):[];
  if(!label||!entries.length)return ()=>{};
  const doc=select.ownerDocument, section=doc.createElement('div'), title=doc.createElement('span'),
    group=doc.createElement('div'), current=doc.createElement('span');
  section.className='scene-choice-group';
  title.className='scene-choice-title';
  title.id=select.id+'-choice-label';
  title.textContent=select.getAttribute('aria-label')||[...label.childNodes].find(node=>node.nodeType===3)?.textContent.trim()||kind;
  group.className='scene-choice-list';
  group.setAttribute('role','group');
  group.setAttribute('aria-labelledby',title.id);
  current.className='scene-choice-current';
  current.setAttribute('role','status');
  const buttons=new Map();
  for(const option of entries){
    const button=doc.createElement('button'), caption=doc.createElement('span');
    button.className='scene-choice';
    button.type='button';
    button.dataset.sceneChoice=option.value;
    button.setAttribute('aria-pressed','false');
    caption.textContent=option.text;
    button.append(sceneThumb(doc,describeSceneChoice(kind,option.value)),caption);
    group.append(button);
    buttons.set(option.value,button);
  }
  const sync=()=>{
    for(const [value,button] of buttons){
      button.setAttribute('aria-pressed',String(value===select.value));
      button.disabled=select.disabled;
    }
    const fallback=select.selectedOptions[0];
    const state=!buttons.has(select.value)&&fallback&&!fallback.hidden?fallback.text:'';
    current.hidden=!state;
    if(current.textContent!==state)current.textContent=state;
  };
  group.addEventListener('click',event=>{
    const button=event.target.closest('button[data-scene-choice]');
    if(!button||select.matches(':disabled')||button.dataset.sceneChoice===select.value)return;
    select.value=button.dataset.sceneChoice;
    select.dispatchEvent(new doc.defaultView.Event('change',{bubbles:true}));
    sync();
  }, {signal});
  select.addEventListener('change',sync,{signal});
  section.append(title,current,group);
  label.after(section);
  label.hidden=true;
  sync();
  return sync;
}
