// Synthetic studio views and capture recipes use the canonical scene's coordinate system.
import {SMOKE_BOOKMARKS} from './office-stories.mjs';

const passage = [[1500,'Approach'],[3400,'Greeting'],[4450,'Worker reply']];
const danceMarks=[[1000,'Shuffle entrance'],[4200,'Formation planted'],[6200,'Phrase accents'],[8300,'Formation transition'],[10500,'New formation'],[16000,'Finale'],[18500,'Rhythmic exit'],[20500,'Floor cleared']];
const danceRecipes=Object.fromEntries(['side-pocket','walk-up','corner-answer','switchframe','prism-relay','compass-turn','formation-two','formation-three','formation-four','entrance-left','entrance-right','entrance-split'].map(id=>['dance.'+id,danceMarks]));
danceRecipes['dance.worker-idle']=[[1000,'Left shoulder'],[1500,'Right shoulder'],[2250,'Shoulder exchange'],[3500,'Right shoulder'],[8100,'Settled']];
danceRecipes['dance.worker-working']=[[15000,'Approaching the writing passage'],[16000,'Early writing passage'],[16500,'Writing motion'],[17000,'Registered pen and paper']];
danceRecipes['dance.interrupt-work']=[[6000,'Dancing'],[9800,'Before work'],[10016,'Work priority'],[11600,'Clear floor and incoming work']];
for (const id of ['cascade-together','together-cascade','cascade-cascade'])
  danceRecipes['dance.travel-'+id]=danceMarks;
for (const id of ['none','amber-arc','rose-fan','velvet-mist','prism-cross','relay-blades','neon-tide'])
  danceRecipes['dance.fx-'+id]=danceMarks;
const storyPassages={
  'late-arrival':[[1000,'The missing dancer'],[2500,'Hurrying in'],[4500,'The group notices'],[5600,'Catching the count'],[6250,'Back together']],
  'wrong-count':[[3500,'Prepare'],[4600,'Wrong count'],[5200,'Partner notices'],[5900,'Hold'],[6500,'Correct the step'],[7200,'Shared count']],
  solo:[[3100,'Prepare the solo'],[4200,'Spotlight'],[5200,'Solo accent'],[6200,'Answer'],[7150,'Final solo accent']],
  'bell-investigate':[[3200,'Bell arrives'],[5000,'Inspect the group'],[5800,'Bell investigates'],[6700,'Release'],[8000,'Roll away']],
  'bell-interrupt':[[3200,'Bell approaches'],[5000,'The dancers notice'],[5800,'Bell interrupts'],[6700,'Release'],[8000,'Roll away']],
  'bell-join':[[3200,'Bell approaches'],[5000,'The dancers notice'],[5800,'Bell joins the count'],[6700,'Release'],[8000,'Roll away']],
  'worker-answer':[[4200,'Offer the phrase'],[5250,'Left shoulder answers'],[6250,'Right shoulder answers'],[7100,'Shared ending']]
};
for (const [id,passage] of Object.entries(storyPassages))
  danceRecipes['dance.story-'+id]=[...passage,[10500,'Second formation'],[16000,'Finale'],[18500,'Exit'],[20500,'Clear floor']];
danceRecipes['dance.story-work-interruption']=danceRecipes['dance.interrupt-work'];
export const CAPTURE_RECIPES = Object.freeze(Object.fromEntries(Object.entries({
  ...danceRecipes,
  'office.thumbs': [[400,'Raise'],[1400,'Approval'],[2200,'Lower'],[2600,'Recovery']],
  'office.hat': [[800,'Lift'],[2400,'Approach crown'],[3200,'Crown contact'],[4000,'Wearing'],[6500,'Remove'],[8000,'Stow']],
  'office.popper': [[400,'Reach to wrapper'],[543,'Before lift'],[545,'Lift from desk'],[1190,'Turn the wrist'],[1290,'Brace the grip'],[1360,'Release at rim'],[1750,'Free paper flight'],[2400,'Lower the tube'],[2787,'Before setdown'],[2789,'Tube back on desk'],[3120,'Withdraw the hand'],[3320,'Recovery']],
  'office.blower': [[600,'Raise'],[1500,'Bellows contact'],[2400,'Ribbon'],[3500,'Lower']],
  'office.fireworks': [[720,'Retrieve props'],[1568,'Ignition effect'],[2400,'Anticipation'],[2912,'Rocket flies'],[3312,'Sharp report'],[4160,'Return to rest']],
  'office.desk-pop': [[1880,'Flash'],[1970,'Recoil and casing'],[2250,'Falling fragments'],[3300,'Drifting dust'],
    [5000,'Scoreboard lowered'],[12300,'Scoreboard holding'],[13000,'Scoreboard retracting'],[13800,'Scoreboard stowed']],
  'office.country-hat': [[1600,'Approach the crown'],[2400,'Seat the brim'],[4600,'Wear the hat'],[8000,'Remove the hat'],[9600,'Hat stowed']],
  'office.smoke-break': SMOKE_BOOKMARKS.map(point=>[point.ms,point.label]),
  'office.passer-walking': passage,
  'office.passer-rolling': passage,
  'office.coffee': [[4800,'Copier contact'],[7700,'First sip'],[12700,'Second sip']],
  'office.birthday': [[7600,'Cake arrival'],[10800,'Raising banner'],[15800,'Gathering']],
  'receiving.bolt-normal': [[3000,'Carrying sheet'],[4920,'Feeder contact'],[5500,'Roller release']],
  'worker.idle-pen': [[1400,'Reach and grip'],[3200,'Pen taps'],[6100,'Lower pen']]
}).map(([id,items])=>[id,Object.freeze(items.map(([ms,label])=>Object.freeze({ms,label}))) ])));

export const INSPECTION_VIEWS = Object.freeze({
  scene:     {label:'Production camera', box:null},
  theater:   {label:'Ceiling lights and full stage', box:'0 0 1536 865'},
  ensemble:  {label:'Dancers and floor', box:'0 240 1536 585.3'},
  wardrobe:  {label:'Worker and headwear', box:'225 -64 1120 630.73'},
  worker:    {label:'Worker and desk', box:'345 170 830 467.42'},
  face:      {label:'Face and expression', box:'460 120 770 433.59'},
  hands:     {label:'Hands and prop contacts', box:'440 320 720 405.33'},
  effects:   {label:'Effects and hanging board', box:'215 -45 1110 625.1'},
  receiving: {label:'Feeder and courier', box:'0 345 490 275.95'},
  office:    {label:'Passer and copier', box:'222 362 545 306.92'},
  gathering: {label:'Birthday gathering', box:'330 185 900 506.84'},
  story:     {label:'Worker and Bell', box:'410 145 900 506.84'}
});

export function bookmark(id,ms) {
  const point = CAPTURE_RECIPES[id]?.find(item=>item.ms===ms);
  if (!point) throw new RangeError('Choose a listed phase for this animation.');
  return point;
}

// Only the final increment can shorten. Every preceding native frame runs both
// the original animation policy and its renderer, including all grip transitions.
export function createCaptureClock() {
  let origin=null, current=null, target=null, reached=false;
  return {
    clear(){origin=null;current=null;target=null;reached=false;},
    arm(ms,start=null){target=ms;origin=start;current=start;reached=false;},
    next(ms){
      if(!reached||ms<=target)throw new RangeError('Choose a later phase in this run.');
      target=ms;reached=false;
    },
    limit(dt){
      if(target===null||current===null||reached)return dt;
      return Math.min(dt,Math.max(0,origin+target-current));
    },
    observe(now,start=null){
      if(target===null||reached)return false;
      if(origin===null)origin=Number.isFinite(start)?start:now;
      current=now;
      if(now+0.000001<origin+target)return false;
      reached=true;
      return true;
    },
    get state(){return target===null?null:{targetMs:target,elapsedMs:current===null?0:current-origin,reached};}
  };
}

const allowedLayers={
  theater:['[data-layer="office-life"]'],
  ensemble:['[data-layer="office-life"]'],
  worker:['[data-layer="chair"]','[data-layer="robot-body"]','[data-layer="foreground-arms"]','[data-layer="desk-props"]','[data-layer="props"]','[data-layer="intake-paper"]'],
  wardrobe:['[data-layer="chair"]','[data-layer="robot-body"]','[data-layer="foreground-arms"]','[data-layer="desk-props"]','[data-layer="props"]'],
  face:['[data-layer="chair"]','[data-layer="robot-body"]','[data-layer="foreground-arms"]','[data-layer="desk-props"]','[data-layer="props"]'],
  hands:['[data-layer="robot-body"]','[data-layer="foreground-arms"]','[data-layer="desk-props"]','[data-layer="props"]','[data-layer="intake-paper"]'],
  effects:['[data-layer="robot-body"]','[data-layer="foreground-arms"]','[data-layer="desk-props"]','[data-layer="props"]','[data-layer="office-life"]'],
  receiving:['[data-layer="office-life"]','[data-receiving-layer]'],
  office:['[data-layer="office-life"]'], gathering:['[data-layer="office-life"]'],
  story:['[data-layer="office-life"]','[data-layer="chair"]','[data-layer="robot-body"]','[data-layer="foreground-arms"]','[data-layer="desk-props"]','[data-layer="props"]']
};

// Keeping definitions in place preserves masks and filters used by the visible
// layers. The override changes display only; original DOM and contact owners stay live.
export function createInspector(svg) {
  let current={view:'scene',solo:false}, canonical=svg.getAttribute('viewBox');
  const soloBackground='#182421', originalBackground=svg.style.backgroundColor;
  const ns='http://www.w3.org/2000/svg';
  const sheet=svg.ownerDocument.createElementNS(ns,'style');
  sheet.setAttribute('data-studio-inspection-style','');
  svg.append(sheet);
  const inlineAssets=new Map();

  function viewBox(canonicalBox){
    canonical=canonicalBox;
    return INSPECTION_VIEWS[current.view].box??canonical;
  }
  function set({view,solo=false}={}){
    if(!Object.hasOwn(INSPECTION_VIEWS,view))throw new RangeError('Choose an inspection view.');
    current={view,solo:!!solo&&view!=='scene'};
    svg.setAttribute('data-studio-view',view);
    svg.setAttribute('data-studio-solo',String(current.solo));
    svg.style.backgroundColor=current.solo?soloBackground:originalBackground;
    const layers=allowedLayers[view]??[];
    sheet.textContent=current.solo?
      '[data-scene] > :not(defs):not(style)'+layers.map(selector=>':not('+selector+')').join('')+'{display:none!important}':'';
    svg.setAttribute('viewBox',viewBox(canonical));
    return {...current};
  }

  async function inline(href){
    const url=new URL(href,svg.baseURI);
    if(url.origin!==new URL(svg.baseURI).origin)throw new Error('External artwork cannot be captured.');
    if(!inlineAssets.has(url.href)){
      const pending=fetch(url.href,{credentials:'same-origin'}).then(async response=>{
        if(!response.ok)throw new Error('Could not read captured artwork ('+response.status+').');
        const blob=await response.blob();
        return new Promise((resolve,reject)=>{
          const reader=new FileReader();
          reader.onload=()=>resolve(reader.result);
          reader.onerror=()=>reject(new Error('Could not read the captured artwork.'));
          reader.readAsDataURL(blob);
        });
      }).catch(error=>{inlineAssets.delete(url.href);throw error;});
      inlineAssets.set(url.href,pending);
    }
    return inlineAssets.get(url.href);
  }
  async function capture(){
    // Freeze synchronously in an inert document. Live-document SVG clones can
    // start duplicate image requests before we replace their external hrefs.
    const serializer=new XMLSerializer();
    const frozen=new DOMParser().parseFromString(serializer.serializeToString(svg),'image/svg+xml');
    if(frozen.querySelector('parsererror'))throw new Error('Could not copy the observed frame.');
    const copy=frozen.documentElement;
    const background=current.solo?soloBackground:getComputedStyle(svg.parentElement).backgroundColor;
    copy.setAttribute('width','1536');copy.setAttribute('height','865');
    const attrNS='http://www.w3.org/1999/xlink';
    await Promise.all(Array.from(copy.querySelectorAll('image'),async element=>{
      const href=element.getAttribute('href')||element.getAttributeNS(attrNS,'href');
      if(!href||href.startsWith('#')||href.startsWith('data:'))return;
      const data=await inline(href);
      element.setAttribute('href',data);element.removeAttributeNS(attrNS,'href');
    }));
    const source=new Blob([serializer.serializeToString(copy)],{type:'image/svg+xml;charset=utf-8'});
    const url=URL.createObjectURL(source);
    try{
      const image=new Image();image.src=url;await image.decode();
      const canvas=svg.ownerDocument.createElement('canvas');canvas.width=1536;canvas.height=865;
      const ctx=canvas.getContext('2d');ctx.fillStyle=background;ctx.fillRect(0,0,1536,865);ctx.drawImage(image,0,0);
      return await new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(blob):reject(new Error('Could not encode the frame.')),'image/png'));
    }finally{URL.revokeObjectURL(url);}
  }
  return {viewBox,set,capture,get state(){return {...current};}};
}
