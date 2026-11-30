// Comprehensive audit inventory extends the production Studio registry.
import {STUDIO_EVENTS,STUDIO_MODULES} from '../../test-studio-catalog.mjs';
import {CAPTURE_RECIPES} from '../../test-studio-inspector.mjs';
import {weatherChoices} from '../../atmosphere.mjs';
export const CAST=['pixel','nexus','atlas','aureus'];
export const ROOMS=['bright','study','observatory','conservatory'];
export const CATEGORIES=[...STUDIO_MODULES.map(x=>x.id),'combined'];
export const COMPANIONS=['combined.source-interruption','combined.source-waiting','combined.rotation',
 'combined.prop-interaction','combined.work-interruption','combined.vehicle-retire','combined.workload-pace',
 'combined.atmosphere-off','combined.camera-interruption','combined.music'];
const coupled={
 'work.ik':['work.dispatch'],'work.workload':['combined.workload-pace'],'work.count':['work.split'],
 'work.travel':['work.dispatch','receiving.email'],'work.indicators':['work.consultation','work.continuity'],
 'work.contacts':['work.dispatch','office.thumbs'],'receiving.acknowledgment':['receiving.bolt-normal'],
 'receiving.admission':['combined.source-interruption'],'worker.inspection':['work.dispatch'],
 'worker.track':['work.dispatch'],'worker.working-blink':['work.extended'],
 'worker.waiting':['combined.source-waiting'],'worker.front-blink':['worker.idle-patient'],
 'worker.beat-nod':['combined.music'],'worker.recline-voice':['worker.idle-relax'],
 'worker.cast-rotation':['combined.rotation'],'office.prop-interaction':['combined.prop-interaction'],
 'office.prop-interrupt':['combined.work-interruption'],'office.vehicle-retire':['combined.vehicle-retire'],
 'environment.window-light':['environment.time-night','environment.time-dawn','environment.weather-cloudy'],
 'environment.motes':['combined.atmosphere-off'],'camera.wide':['combined.camera-interruption'],
 'audio.room-bed':[],'audio.weather-beds':[],
 'audio.music':['combined.music'],'audio.handoff':['combined.music'],'audio.punctuation':['combined.music']
};
export function inventory(){
 return STUDIO_EVENTS.map(row=>({...row,visual:row.action!=='audio',
   audit:row.action==='audio'?'audio-only; exercised by existing Studio regression':
     row.action?'direct-render':'coupled/source-owned',
   coveredBy:row.action?[row.id]:(coupled[row.id]??[]),
   coverageNote:row.id==='worker.waiting'?'Authored fixture waiting/source handling only; producer-only glance remains a separate gate.':
    row.id==='audio.handoff'?'Actual workload fades; beat-aligned EQ/echo and cue ducking use separate audio qualification.':
    ['audio.room-bed','audio.weather-beds'].includes(row.id)?'Inventory only here. See existing sound/weather regression; no visual or listening acceptance implied.':
    row.id==='audio.punctuation'?'Actual deck ownership gates are checked separately; physical listening remains an owner gate.':
    ['environment.time-auto','environment.weather-auto'].includes(row.id)?'Direct capture shows opening; complete natural cycles are in the extended ordinary-session companion.':null}));
}
export function eligibility(row,character,room){
 const authoredRoom=row.action==='outdoor'?row.args.room:row.action==='environment'&&row.args.setting==='room'?row.args.value:null;
 if(authoredRoom&&room!==authoredRoom)return 'This authored case requires '+authoredRoom+'; an explicit incompatible room is not silently relabeled.';
 if(row.id.startsWith('environment.weather-')&&!weatherChoices(room).includes(row.args.value))return 'Weather is not authored for this room.';
 if(character==='aureus'&&(row.id==='worker.idle-chin'||/^worker.reaction-/.test(row.id)||row.id.startsWith('pose.expression-')))
   return 'This cast intentionally has no authored expression/chin performance.';
 if(character==='atlas'&&row.id==='pose.tilt')return 'Atlas has a fixed shell; optic gaze is the supported motion.';
 return null;
}
const lifeDurations={thumbs:3200,hat:8800,popper:4200,blower:4500,fireworks:5600,
 'desk-pop':14500,'country-hat':10500,'smoke-break':20500,coffee:24000,birthday:44000,
 'passer-walking':8400,'passer-rolling':8400,cleaner:15500,'delivery-cart':16000,
 'cart-double-take-0':18000,'cart-double-take-1':18000};
export function profile(row){
 const key=row.id.split('.').slice(1).join('.');
 const work=row.action==='work'||row.id==='worker.attention-pen-adjust'||row.id==='camera.pen-work';
 const staticCase=row.action==='pose'||row.action==='environment'&&!['time','weather'].includes(row.args.setting);
 const dance=row.id.startsWith('dance.');
 const duration=row.id==='dance.worker-working'?180000:dance?45000:work?180000:lifeDurations[key]??(row.action==='receiving'?15000:
  row.action==='desk'?14000:row.action==='idle'?13000:row.action==='awareness'?5500:
  row.action==='outdoor'?24000:row.action==='camera'?26000:staticCase?600:10000);
 const known=CAPTURE_RECIPES[row.id];
 const points=known?known.map(x=>({ms:x.ms,label:x.label})):
  (staticCase?[{ms:192,label:'Applied appearance'}]:
   [.04,.18,.4,.62,.84].map((f,i)=>({ms:Math.round(Math.min(duration,work?45000:duration)*f),
     label:['Anticipation','Movement','Contact / central action','Peak / secondary motion','Recovery'][i]})));
 return {duration,staticCase,stepMs:staticCase?32:96,points,
   closeup:dance?(row.id.startsWith('dance.worker-')?'hands':'office'):/office\.(hat|country-hat)/.test(row.id)?'wardrobe':/office\.(desk-pop|fireworks|popper)/.test(row.id)?'effects':row.id==='office.smoke-break'?'story':
    row.module==='receiving'?'receiving':row.module==='outdoors'?'window':
     row.module==='office'&&/coffee|birthday|passer|cleaner|cart/.test(key)?'office':
     row.module==='pose'||row.module==='worker'?'face':'hands'};
}
export function makeCases({events,categories,cast,rooms,takes=[0],full=false}={}){
 const selected=STUDIO_EVENTS.filter(r=>r.action&&r.action!=='audio'&&(!events||events.includes(r.id))&&(!categories||categories.includes(r.module)));
 if(events){for(const id of events)if(!STUDIO_EVENTS.some(x=>x.id===id))throw Error('Unknown event: '+id);}
 if(categories){for(const id of categories)if(!CATEGORIES.includes(id))throw Error('Unknown category: '+id);}
 if(cast?.some(x=>!CAST.includes(x)))throw Error('Unknown character.');
 if(rooms?.some(x=>!ROOMS.includes(x)))throw Error('Unknown room.');
 if(takes.some(t=>!Number.isSafeInteger(t)||t<0||t>9))throw Error('Takes must be integers from 0 through 9.');
 const result=[];
 for(const [i,row]of selected.entries()){
  const multi=full&&(/^(work\.(dispatch|local|review|split)|worker\.(idle|wake|attention)|office\.(hat|country-hat|smoke-break|desk-pop|popper|blower))/.test(row.id));
  let defaultActor=CAST[i%CAST.length];
  if(eligibility(row,defaultActor,ROOMS[CAST.indexOf(defaultActor)]))defaultActor='pixel';
  const actors=cast??(multi?CAST:[defaultActor]);
  for(const actor of actors){
   const defaultRoom=ROOMS[CAST.indexOf(actor)];
   const eligibleRoom=row.id.startsWith('environment.weather-')&&!weatherChoices(defaultRoom).includes(row.args.value)?ROOMS.find(r=>weatherChoices(r).includes(row.args.value)):defaultRoom;
   const roomList=rooms??[row.args.room??(row.action==='environment'&&row.args.setting==='room'?row.args.value:eligibleRoom)];
   for(const room of roomList)for(const take of takes){
    result.push({id:row.id,action:row.id,category:row.module,label:row.label,source:row.source,
      character:actor,room,take,seed:(0.17+take*.273)%1,skip:eligibility(row,actor,room),row,profile:profile(row)});
   }
  }
 }
 return result;
}
