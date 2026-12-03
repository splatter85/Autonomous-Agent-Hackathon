// Local optional-event policy. No timer, rendering loop, network, or work mutation.
import {GROUNDED} from './grounded-office.mjs';
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
export const BIRTHDAY_DISCOVERY_PROGRESS=.60;
const item=(id,label,group,threshold=.36,weight=1,rare=false)=>Object.freeze({id,label,group,threshold,weight,rare});
const deskMoment=(id,label,threshold,prop)=>Object.freeze({
 ...item(id,label,'Workshop',threshold),channel:'desk',stage:'foreground',prop,cooldownMs:210000
});
export const DISCOVERIES=Object.freeze([
 ...Object.entries(GROUNDED).map(([id,e])=>Object.freeze({...item(id,e.label,'Workshop',.32,e.veryRare?.18:.8,!!e.veryRare),story:true,grounded:true,requiresWindow:!!e.requiresWindow,requiresDoze:!!e.requiresDoze,cooldownMs:e.veryRare?900000:e.requiresDoze?600000:210000})),
 item('thumbs','A job well done','Workshop',.36),item('hat','Party hat routine','Workshop',.48),
 item('popper','Confetti surprise','Workshop',.46),item('blower','Party blower','Workshop',.42),
 item('fireworks','Workshop fireworks','Workshop',.45),item('desk-pop','Desk pop','Workshop',.49),
 item('passer-rolling','Rolling colleague','Workshop',.45,3),item('passer-walking','Walking colleague','Workshop',.45,3),
 item('coffee','Coffee break','Workshop',.56,2),item('birthday','Birthday gathering','Workshop',BIRTHDAY_DISCOVERY_PROGRESS,1,true),
 deskMoment('desk-top','A spin of the top',.56,'top'),
 deskMoment('desk-keepsake','A moment with a keepsake',.56,'keepsake'),
 deskMoment('wrist-check','Wrist articulation check',.52,null),
 item('balloon','Distant hot-air balloon','Bright studio',.42,2),item('birds','Passing flock of birds','Bright studio',.42,3),
 item('solo-bird','A passing bird','Bright studio',.42,2),item('airplane','Distant airplane','Bright studio',.42,.55,true),
 item('leaf','Drifting golden leaves','Teal study',.42,3),item('fireflies','Fireflies among the trees','Teal study',.50,1,true),
 item('satellite','Passing satellite','Orbit observatory',.44,2),item('meteor','Shooting star','Orbit observatory',.44,1,true),
 item('butterfly','Fluttering butterfly','Glasshouse atelier',.43,2),item('dragonfly','Dragonfly by the glass','Glasshouse atelier',.43,3),
 item('cleaner','A quiet cleaning round','Workshop',.34,1,true),
 item('delivery-cart','A passing delivery cart','Workshop',.40,1,true),
 Object.freeze({...deskMoment('duck-squeak','A confidential squeak',.47,'keepsake'),story:true,rare:true,weight:.65,cooldownMs:300000}),
 Object.freeze({...item('cart-double-take','The cart has second thoughts','Workshop',.66,.65,true),story:true,cooldownMs:360000}),
 Object.freeze({...item('smoke-break','Bell catches a smoke break','Workshop',.58,.45,true),story:true,cooldownMs:600000})
]);
const catalog=new Map(DISCOVERIES.map(e=>[e.id,e]));
const storyAllowed=(e,c)=>e?.grounded?(c.groundedEligible??c.comedyEligible)===true:c.comedyEligible===true;
const roomGroup={bright:'Bright studio',study:'Teal study',observatory:'Orbit observatory',conservatory:'Glasshouse atelier'};
const windowIds=new Set(DISCOVERIES.filter(e=>e.group!=='Workshop').map(e=>e.id));
const officeAuto=new Set(['passer-rolling','passer-walking','coffee','birthday','cleaner','delivery-cart','cart-double-take','smoke-break',...Object.keys(GROUNDED)]);
const showcaseSpecials=new Set(['thumbs','hat','popper','blower','fireworks','desk-pop']);
export const DIRECTOR_INTERVAL=250;
export const DISCOVERY_KEY='operator-workshop.discovery.v1';
export function officeDiscovery(task){
 if(!task)return null;
 return task.kind==='passer'?(task.walking?'passer-walking':'passer-rolling'):task.kind;
}
export function createEntertainmentDirector({random=Math.random,firstGap=[10000,18000],gap=[22000,38000],rareAfter=90000}={}){
 let nextAt=Infinity,lastEvaluation=-Infinity,scope=null,safeBefore=false,wasOccupied=false,reservation=null,serial=0,evaluations=0,started=null;
 const recent=[],lastPlayed=new Map();let dozeTried=false;
 const draw=([a,b])=>a+(b-a)*clamp(random(),0,.999999);
 const rest=(now,first=false)=>{nextAt=now+draw(first?firstGap:gap);};
 function interrupt(preserveDue=false){
  reservation=null;safeBefore=false;wasOccupied=false;if(!preserveDue)nextAt=Infinity;
 }
 function note(id,now){
  if(!catalog.has(id)||!Number.isFinite(now))return;
  reservation=null;lastPlayed.set(id,now);
  if(recent.at(-1)!==id){recent.push(id);if(recent.length>5)recent.shift();}
 }
 function step(now,c={}){
  if(!Number.isFinite(now))return null;
  if(!c.dozing)dozeTried=false;
  const safe=c.enabled===true&&c.idle===true&&c.handsFree===true&&!c.busy&&!c.hidden&&!c.paused&&!c.reduced&&!c.stopped&&!c.stale;
  const canResume=c.keepAmbientDue===true&&c.enabled&&!c.hidden&&!c.paused&&!c.reduced&&!c.stopped&&!c.stale;
  if(!safe){if(safeBefore||reservation||!canResume)interrupt(canResume);return null;}
  if(scope!==c.scope){interrupt();scope=c.scope;}
  if(reservation?.channel==='desk'&&c.deskEligible!==true)interrupt();
  if(catalog.get(reservation?.id)?.story&&!storyAllowed(catalog.get(reservation.id),c))interrupt();
  // Immediate invalidation; selection and history scans at most four times/sec.
  if(now-lastEvaluation<DIRECTOR_INTERVAL)return null;
  lastEvaluation=now;evaluations++;
  if(started===null)started=now;
  if(!safeBefore){safeBefore=true;if(!Number.isFinite(nextAt))rest(now,true);}
  if(c.occupied||c.pending){
   if(!wasOccupied&&!canResume)rest(now,false);
   wasOccupied=true;return null;
  }
  if(wasOccupied){wasOccupied=false;if(!canResume)rest(now,false);}
  if(reservation){if(now<reservation.expires)return null;reservation=null;rest(now,true);}
  const napOpportunity=c.dozing===true&&!dozeTried&&storyAllowed(catalog.get('boss-nap'),c)&&now-(lastPlayed.get('boss-nap')??-Infinity)>=600000;
  if(now<nextAt&&!napOpportunity)return null;
  const visibleRoom=roomGroup[c.room],windowAllowed=c.windowAllowed===true&&c.weather!=='storm';
  let candidates=DISCOVERIES.filter(e=>{
   if(e.story&&!storyAllowed(e,c))return false;
   if(e.requiresWindow&&(!windowAllowed||!visibleRoom))return false;
   if(e.requiresDoze&&(!c.dozing||dozeTried))return false;
   if(e.channel==='desk'){
    if(c.deskEligible!==true)return false;
   }else if(e.group==='Workshop'){
    if(!officeAuto.has(e.id)&&!(c.showcase===true&&showcaseSpecials.has(e.id)&&c.deskEligible===true))return false;
    if(['cleaner','delivery-cart','cart-double-take'].includes(e.id)&&c.peripheralEligible!==true)return false;
    if(e.id.startsWith('passer-')&&e.id!==(c.nextPasserWalking?'passer-walking':'passer-rolling'))return false;
    if(e.id==='birthday'&&c.birthdayUsed)return false;
   }else{
    if(!windowAllowed||e.group!==visibleRoom)return false;
    if(['fireflies','meteor'].includes(e.id)&&!(c.night>.43))return false;
    if(['balloon','birds','solo-bird','airplane','butterfly','dragonfly'].includes(e.id)&&!(c.daylight>.42))return false;
   }
   if(e.rare&&now-started<rareAfter)return false;
   return !recent.slice(-2).includes(e.id)&&now-(lastPlayed.get(e.id)??-Infinity)>=(e.cooldownMs??(e.rare?480000:150000));
  });
  if(napOpportunity){
   dozeTried=true;
   if(candidates.some(e=>e.id==='boss-nap')&&random()<.45)candidates=candidates.filter(e=>e.id==='boss-nap');
   else {candidates=candidates.filter(e=>e.id!=='boss-nap');if(now<nextAt)return null;}
  }
  if(!candidates.length){nextAt=now+10000;return null;}
  // Use the oldest eligible rendered event first in the disconnected demonstration.
  // Even a constant random value cannot starve a cameo. On observed desks only the
  // office colleagues rotate; real completions/celebrations and the other gates stay authoritative.
  if(c.showcase===true||c.keepAmbientDue===true){
   const visitors=candidates.filter(e=>officeAuto.has(e.id));
   const lastVisitor=Math.max(started,...Array.from(officeAuto,id=>lastPlayed.get(id)??-Infinity));
   if(visitors.length&&now-lastVisitor>=50000)candidates=visitors;
   if(c.showcase===true||candidates===visitors){
    const oldest=Math.min(...candidates.map(e=>lastPlayed.get(e.id)??-Infinity));
    candidates=candidates.filter(e=>(lastPlayed.get(e.id)??-Infinity)===oldest);
   }
  }
  const total=candidates.reduce((n,e)=>n+e.weight,0);
  let n=clamp(random(),0,.999999)*total,chosen=candidates.at(-1);
  for(const e of candidates){n-=e.weight;if(n<0){chosen=e;break;}}
  const channel=chosen.channel??(windowIds.has(chosen.id)?'window':'office');
  reservation={id:chosen.id,channel,expires:now+2500};rest(now,false);
  return {id:chosen.id,channel,kind:chosen.id.startsWith('passer-')?'passer':chosen.id,occurrence:'director-'+(++serial),
   ...(c.showcase===true&&showcaseSpecials.has(chosen.id)?{preview:true}:{})};
 }
 return {step,note,interrupt,snapshot:()=>({evaluations,nextAt:Number.isFinite(nextAt)?nextAt:null,reserved:reservation?.id??null,recent:[...recent],serial})};
}
function validDate(value){return typeof value==='number'&&Number.isSafeInteger(value)&&value>=0&&value<=8640000000000000;}
export function decodeDiscovery(raw){
 const result={};
 if(typeof raw!=='string'||raw.length>24000)return result;
 try{
  const data=JSON.parse(raw);if(data?.version!==1||!data.entries||typeof data.entries!=='object')return result;
  for(const e of DISCOVERIES){
   if(!Object.hasOwn(data.entries,e.id))continue;
   const v=data.entries[e.id];
   if(v&&Number.isSafeInteger(v.count)&&v.count>0&&v.count<=9999&&validDate(v.first)&&validDate(v.last)&&v.last>=v.first)result[e.id]={count:v.count,first:v.first,last:v.last};
  }
 }catch{}
 return result;
}
export function createDiscoveryJournal({storage,clock=Date.now,onChange=()=>{}}={}){
 if(storage===undefined){try{storage=globalThis.localStorage;}catch{}}
 let entries={},persistent=!!storage;
 try{entries=decodeDiscovery(storage?.getItem(DISCOVERY_KEY));}catch{persistent=false;}
 const seen=new Set();
 const snapshot=()=>({entries:Object.fromEntries(Object.entries(entries).map(([k,v])=>[k,{...v}])),discovered:Object.keys(entries).length,total:DISCOVERIES.length,persistent});
 function observe({id,occurrence,progress,preview=false,visible=true}={}){
  const spec=catalog.get(id);
  if(!spec||preview||!visible||typeof occurrence!=='string'||!occurrence||!Number.isFinite(progress)||progress<spec.threshold||progress>1)return false;
  const identity=id+'/'+occurrence;
  if(seen.has(identity))return false;
  const now=clock();if(!validDate(now))return false;
  seen.add(identity);if(seen.size>256)seen.delete(seen.values().next().value);
  const old=entries[id];
  entries[id]=old?{count:Math.min(9999,old.count+1),first:old.first,last:Math.max(old.last,now)}:{count:1,first:now,last:now};
  try{if(storage)storage.setItem(DISCOVERY_KEY,JSON.stringify({version:1,entries}));}catch{persistent=false;}
  onChange(snapshot(),{id,first:!old});return true;
 }
 return {observe,snapshot};
}
// Observe a renderer's actual frames, not scheduled requests. Layout visibility
// is checked only once per qualifying event (and at most 4 Hz if off-screen).
export function createEncounterTracker({director,journal,isVisible=()=>true}={}){
 const channels=new Map();
 function sample(channel,id,task,now){
  if(!task||!catalog.has(id)){channels.delete(channel);return;}
  const occurrence=String(task.id===id&&task.serial!==undefined?task.serial:task.id);
  let active=channels.get(channel);
  if(!active||active.occurrence!==occurrence||active.id!==id){
   active={id,occurrence,done:task.preview===true,nextCheck:-Infinity};
   channels.set(channel,active);
   director.note(id,now);
  }
  if(active.done||task.visible===false||(catalog.get(id).story&&task.payoff!==true)||task.progress<catalog.get(id).threshold||now<active.nextCheck)return;
  active.nextCheck=now+DIRECTOR_INTERVAL;
  if(isVisible()){
   const observed=journal.observe({id,occurrence:channel+'/'+occurrence,progress:task.progress,preview:task.preview===true,visible:true});
   active.done=true;
   return observed;
  }
 }
 return {sample,clear:()=>channels.clear()};
}
export function mountDiscoveryJournal({panel,count,groups,notice,journal}){
 const doc=panel.ownerDocument;
 const make=(tag,text,className)=>{const el=doc.createElement(tag);if(text!==undefined)el.textContent=text;if(className)el.className=className;return el;};
 let last='';
 function render(state,event){
  const key=JSON.stringify(state);
  if(key===last)return;last=key;
  count.textContent=state.discovered+' / '+state.total+' discoveries';
  groups.replaceChildren();
  for(const group of [...new Set(DISCOVERIES.map(e=>e.group))]){
   const list=DISCOVERIES.filter(e=>e.group===group),section=make('section',undefined,'discovery-group');
   section.append(make('h3',group+' · '+list.filter(e=>state.entries[e.id]).length+'/'+list.length));
   const ul=make('ul',undefined,'discovery-list');
   for(const e of list){
    const entry=state.entries[e.id],li=make('li',undefined,entry?'discovered':'undiscovered');
    const symbol=make('span',entry?'✓':'○','discovery-symbol');symbol.setAttribute('aria-hidden','true');li.append(symbol);
    li.append(make('span',entry?e.label:'Undiscovered event'));
    if(entry){li.append(make('small',entry.count+' seen'));li.title='Last seen '+new Date(entry.last).toLocaleDateString();}
    ul.append(li);
   }
   section.append(ul);groups.append(section);
  }
  const message=event?.first?'Discovered: '+catalog.get(event.id).label+'. ':'';
  notice.textContent=message+(state.persistent?'Saved in this browser.':'Session only — browser storage unavailable.');
 }
 render(journal.snapshot());return {render};
}
