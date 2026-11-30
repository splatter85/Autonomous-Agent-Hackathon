/** A single optical indicator; native phases require live evidence and demo pulses are local only. */
export const PREVIEW_PULSE_MS=3400;
const PHASES={
 waiting:'Awaiting Intake',reading:'Intake reading',checked:'Intake checked',flagged:'Intake flagged',
 'demo-checked':'Preview: paper received','demo-flagged':'Preview: intake flagged'
};
const STOPPED=new Set(['stopped','stopped.owner']);

export function createIntakeLamp(){
 let previewKey=null,preview=null,deadline=0;
 return ({source=null,status=null,observation=null,state=null,epoch=0,hidden=false,
    reduced=false,deliveryPending=()=>false,now=Date.now()}={})=>{
  let phase='';
  if(source||observation){
   // A settled import, fixture source, or disconnected producer should never
   // display a new "reading" cue or inherit a still-running preview pulse.
   previewKey=null;preview=null;
   const activity=observation?.intakeActivity;
   if(!hidden&&source?.provenance==='producer'&&status==='current'&&activity&&
      ['reading','waiting','checked','flagged'].includes(activity.phase)&&activity.deadline>now&&
      observation.receivedItems?.includes(activity.item)&&!STOPPED.has(observation.phase)&&
      !deliveryPending(activity.item))phase=activity.phase;
  }else{
   const active=state?.intake;
   if(active==='green'||active==='red'){
    const key=JSON.stringify([epoch,state?.received?.at(-1),active]);
    if(key!==previewKey){
     previewKey=key;
     preview=active==='red'?'demo-flagged':'demo-checked';deadline=now+PREVIEW_PULSE_MS;
    }
   }
   if(hidden||STOPPED.has(state?.phase))preview=null;
   if(preview&&now<deadline)phase=preview;
  }
  return {phase,steady:reduced,label:PHASES[phase]??''};
 };
}

export function paintIntakeLamp(el,{phase,steady,label}){
 const display=phase?'inline':'none';
 if(el.getAttribute('display')!==display)el.setAttribute('display',display);
 if(el.getAttribute('data-intake-phase')===(phase||null)&&
    el.getAttribute('data-intake-steady')===(phase?String(steady):null))return;
 if(!phase){
  for(const name of ['data-intake-phase','data-intake-steady','aria-label','role'])el.removeAttribute(name);
  return;
 }
 el.setAttribute('data-intake-phase',phase);
 el.setAttribute('data-intake-steady',String(steady));
 el.setAttribute('role','img');
 el.setAttribute('aria-label',label);
}
