// Shared by the observed desk, the simulation and the Studio. Pure registry,
// one lifecycle and one variant sequence; no independent timers or job writes.
import {AMBIENT_OFFICE_EVENTS,createAmbientOfficeEncounters} from './office-ambient-encounters.mjs';
import {COPIER_INCIDENT,createCopierIncident} from './copier-incident.mjs';
import {OFFICE_SCRAMBLE,createOfficeScramble} from './office-scramble.mjs';
export const GROUNDED=Object.freeze({...AMBIENT_OFFICE_EVENTS,'copier-overrun':COPIER_INCIDENT,'office-showdown':OFFICE_SCRAMBLE});
export function variantDeck(random=Math.random){
 const bags=new Map(),prev=new Map();
 return (kind,requested)=>{
  const size=GROUNDED[kind]?.variants.length??1;
  if(Number.isInteger(requested)&&requested>=0&&requested<size)return requested;
  let bag=bags.get(kind);
  if(!bag?.length){
   bag=Array.from({length:size},(_,i)=>i);
   for(let i=size-1;i>0;i--){const j=Math.min(i,Math.floor(Math.max(0,random())*(i+1)));[bag[i],bag[j]]=[bag[j],bag[i]];}
   if(size>1&&bag.at(-1)===prev.get(kind))[bag[0],bag[size-1]]=[bag[size-1],bag[0]];
   bags.set(kind,bag);
  }
  const n=bag.pop();prev.set(kind,n);return n;
 };
}
export function createGroundedOffice(options){
 const ambient=createAmbientOfficeEncounters(options),copier=createCopierIncident(options),showdown=createOfficeScramble(options);let active=null;
 ambient.installCooler?.();
 function clear(){active?.renderer.clear();active=null;}
 return {sample(task,context){
  const renderer=task.kind==='copier-overrun'?copier:task.kind==='office-showdown'?showdown:ambient;
  if(active?.id!==task.id){clear();active={renderer,id:task.id,kind:task.kind};}
  // The renderer has a pre-existing internal stage name. Keep the discovery
  // and Studio IDs stable; normalize the private name at this boundary only.
  const input=renderer===copier?{...task,kind:'copier-incident'}:task;
  const result=renderer.sample(input,{...context,basePose:context.pose,quiet:context.quiet===true});
  return result??{};
 },clear,dispose(){clear();ambient.dispose();copier.dispose();showdown.dispose();},snapshot:()=>active?{id:active.id,kind:active.kind,frame:active.renderer.snapshot()}:null};
}
