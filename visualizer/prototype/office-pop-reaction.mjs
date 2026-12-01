// The optional supervisor reacts only to a witnessed, existing comic beat.
// All dialogue is ordinary office fiction; it cannot influence desk work or counts.
import {BACKGROUND_COLLEAGUE_SCALE,OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
import {mountBoss} from './office-boss.mjs';
export const BELL_LINES=Object.freeze([
 'That was not the lunch bell.','I said clear your queue, not the room.','Fantastic. My coffee has a lid now.',
 'I am putting the ceiling on payroll.','The quiet room is filing a grievance.','Was the email marked urgent or LOUD?',
 'We had almost made it to Tuesday.','Please stop stress-testing Accounting.','Does anyone remember indoor voices?',
 'New policy: surprise me with a spreadsheet.','I just got the fern to trust us again.','The copier has requested a transfer.',
 'Nobody tell the new thermostat.','Why is my coffee on the wall?','That meeting could have been a whisper.',
 'Cleanup is not a team-building exercise.','Even the clock took a second off.','I can hear the silence resigning.',
 'I am moving my desk one floor up. Actually, down.','That is not how we open a ticket.'
]);
const ns='http://www.w3.org/2000/svg',clamp=x=>Math.max(0,Math.min(1,x));
const ease=x=>{x=clamp(x);return x*x*(3-2*x);};
export function createBellProgram(random=Math.random){
 const shuffle=arr=>{for(let i=arr.length-1;i>0;i--){let j=Math.min(i,Math.floor(clamp(random())*(i+1)));[arr[i],arr[j]]=[arr[j],arr[i]];}return arr;};
 let visits=[],lines=[],previous=null;
 return ()=>{if(!visits.length)visits=shuffle([true,true,true,true,false]);if(!visits.pop())return null;
  if(!lines.length){lines=shuffle([...BELL_LINES]);if(lines.at(-1)===previous)[lines[0],lines[lines.length-1]]=[lines.at(-1),lines[0]];}
  return previous=lines.pop();};
}
function el(p,tag,a){const n=p.ownerDocument.createElementNS(ns,tag);for(const [k,v]of Object.entries(a??{}))n.setAttribute(k,String(v));p.append(n);return n;}
export function createPopOfficeReaction(scene,random=Math.random,overlay=scene.officeLayer.ownerSVGElement){
 let active=null;const next=createBellProgram(random);
 function clear(){active?.root?.remove();active?.bubble?.remove();active=null;}
 function trigger(event){clear();const line=next();if(!line)return;active={id:event.id,at:event.time,line,root:null};}
 function sample(time){
  if(!active)return;const e=time-active.at;
  if(e>=7800){clear();return;}if(e<1150)return;
  if(!active.root){
   const root=el(scene.officeLayer,'g',{'data-bell-visit':'desk-pop','aria-hidden':'true'}),boss=mountBoss(root),bubble=el(overlay??scene.propsLayer??scene.officeLayer,'g',{'data-bell-line':active.line,'pointer-events':'none','aria-hidden':'true'});
   const lines=[''];for(const word of active.line.split(' ')){if((lines.at(-1)+' '+word).trim().length>27)lines.push(word);else lines[lines.length-1]=(lines.at(-1)+' '+word).trim();}
   const h=lines.length*24+16,w=Math.max(...lines.map(x=>x.length))*12+24;
   el(bubble,'rect',{x:0,y:0,width:w,height:h,rx:11,fill:'#202e35',stroke:'#e9d39d','stroke-width':2});
   el(bubble,'path',{d:'M28 '+(h-1)+' l9 12 6 -12',fill:'#202e35',stroke:'#e9d39d','stroke-width':2});
   const text=el(bubble,'text',{fill:'#fff9e9','font-family':'Segoe UI, sans-serif','font-size':19,'font-weight':600});
   lines.forEach((l,i)=>{el(text,'tspan',{x:12,y:27+24*i}).textContent=l;});
   Object.assign(active,{root,boss,bubble,height:h});
  }
  const enter=ease((e-1150)/1200),exit=ease((e-6100)/1620),turn=ease((e-5650)/450);
  const x=1630-652*enter+652*exit,y=OFFICE_AISLE_FLOOR_Y,talk=e>=2420&&e<5900;
  active.boss.set({x,y,scale:.88*BACKGROUND_COLLEAGUE_SCALE,travel:x-1630,turn,point:talk?.55:0,reprimand:talk?.5+.25*Math.sin(e*.012):0,look:talk?-.6:0});
  active.bubble.setAttribute('visibility',talk?'visible':'hidden');active.bubble.setAttribute('transform','translate('+(x-36)+' '+(y-145*BACKGROUND_COLLEAGUE_SCALE-active.height)+')');
 }
 return {trigger,sample,clear,dispose:clear,snapshot:()=>active?{id:active.id,line:active.line,visible:!!active.root}:null};
}
