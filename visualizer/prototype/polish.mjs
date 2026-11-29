// Small, source-independent presentation enhancements. Never mutate work facts.
const svgNS='http://www.w3.org/2000/svg';
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
const ease=n=>{const x=clamp(n,0,1);return x*x*(3-2*x);};
const part=(parent,tag,attrs={})=>{
  const el=parent.ownerDocument.createElementNS(svgNS,tag);
  for(const [key,val] of Object.entries(attrs))el.setAttribute(key,String(val));
  parent.append(el);return el;
};
export function createCountTracker(){
  let scope=null,known={};
  return (identity,counts,quality,eligible)=>{
    if(scope!==identity){scope=identity;known={};}
    const increased=[];
    for(const [key,facet] of [['received','received'],['completed','completed'],['reviewCount','reviews']]){
      const next=counts[key];
      if(!eligible||!Number.isSafeInteger(next)||next<0||(quality&&quality[facet]!=='current')){delete known[key];continue;}
      if(Object.hasOwn(known,key)&&next>known[key])increased.push(key);
      known[key]=next;
    }
    return increased;
  };
}
export function createScenePolish(svg,scene,anchors,routePoint){
  const guide=part(scene.propsLayer,'g',{'data-polish':'tube-guide','pointer-events':'none',display:'none'});
  scene.propsLayer.prepend(guide);
  const lights=Array.from({length:4},(_,i)=>part(guide,'g',{opacity:1-i*.16}));
  for(const light of lights){
    part(light,'ellipse',{rx:11,ry:4,fill:'#9bf3dd',opacity:.14});
    part(light,'ellipse',{rx:5,ry:2.4,fill:'#c4ffe7',opacity:.8});
  }
  const display=part(svg.querySelector('[data-layer="machine-indicators"]'),'g',{'data-polish':'intake-display','pointer-events':'none',transform:'translate(284 522)',display:'none'});
  part(display,'rect',{x:-54,y:-10,width:108,height:20,rx:3,fill:'#192923',stroke:'#b18e58','stroke-width':1.3});
  const readout=part(display,'text',{'text-anchor':'middle',y:4,fill:'#c5f8cb','font-size':9.5,'letter-spacing':.9,'font-family':'monospace'});
  const motes=part(scene.officeLayer,'g',{'data-polish':'room-life','pointer-events':'none','aria-hidden':'true',display:'none'});
  scene.officeLayer.prepend(motes);
  const points=Array.from({length:9},(_,i)=>part(motes,'circle',{r:1.3+(i%3)*.45}));
  let scanUntil=0,printerUntil=0,traveling=false,lastRoom='',lastTime=-Infinity;
  function clearTravel(){traveling=false;guide.setAttribute('display','none');}
  function travel(kind,t,reduced){
    if(reduced||t>=1||!Number.isFinite(t)){clearTravel();return;}
    traveling=kind==='intake';
    const route=kind==='intake'?anchors.intakeRoute:anchors.outboundRoute;
    guide.setAttribute('display','inline');
    lights.forEach((light,i)=>{
      const ahead=t+.075+(i*.065);
      const point=routePoint(route,Math.min(1,ahead));
      if(!point||ahead>=1||point.y<0){light.setAttribute('display','none');return;}
      light.setAttribute('display','inline');
      light.setAttribute('transform','translate('+point.x+' '+point.y+') rotate('+point.rotation+')');
    });
  }
  function cue(name,time){
    if(name==='scanner')scanUntil=time+190;
    if(name==='printer')printerUntil=time+650;
  }
  function tick(time,room,{visible=true,reduced=false,environment=true}={}){
    if(!visible||reduced){clear();return;}
    const text=traveling?'RECEIVING':time<scanUntil?'SCANNING':time<printerUntil?'PRINTING':'';
    if(readout.textContent!==text)readout.textContent=text;
    display.setAttribute('display',text?'inline':'none');
    motes.setAttribute('display',environment?'inline':'none');
    if(!environment)return;
    if(room!==lastRoom||time-lastTime>=100){
      lastRoom=room;lastTime=time;
      const star=room==='observatory',glass=room==='conservatory';
      points.forEach((el,i)=>{
        const phase=time/(star?15000:7600)+i*1.9;
        const x=570+(i*47)%400+Math.sin(phase)*14;
        const y=130+(i*37)%220+(star?0:Math.cos(phase*.7)*19);
        el.setAttribute('cx',x);el.setAttribute('cy',y);
        el.setAttribute('fill',star?'#a1d9f8':glass?'#fff7c9':'#fff0cd');
        el.setAttribute('opacity',String((star?.10:.11)+.10*(1+Math.sin(phase*.64))));
      });
    }
  }
  function count(keys,reduced){
    if(reduced)return;
    for(const key of keys){
      const el=svg.querySelector('[data-polish-count="'+key+'"]');
      if(!el)continue;
      el.getAnimations?.().forEach(a=>a.cancel());
      el.animate?.([{opacity:.35,transform:'scaleY(.18)'},{opacity:1,transform:'scaleY(1.07)',offset:.65},{opacity:1,transform:'scaleY(1)'}],{duration:220,easing:'ease-out'});
    }
  }
  function clear(){clearTravel();scanUntil=printerUntil=0;display.setAttribute('display','none');motes.setAttribute('display','none');}
  function dispose(){clear();guide.remove();display.remove();motes.remove();}
  return {travel,clearTravel,cue,tick,count,clear,dispose};
}
export function createMicroActing(){
  let key='',start=0;
  return ({time,identity,character,eligible,waiting=false,quiet,beat,base={}})=>{
    const next=eligible&&quiet&&character!=='aureus'?identity+'/'+character+'/'+waiting:'';
    if(next!==key){key=next;start=time;}
    if(!next)return {};
    const elapsed=time-start,cycle=elapsed%(waiting?18000:76000);
    if(waiting&&cycle>11000&&cycle<13300){
      const w=ease((cycle-11000)/450)*ease((13300-cycle)/550);
      return {gazeX:-.52*w,gazeY:-.36*w,tilt:character==='atlas'?base.tilt??0:-1.4*w};
    }
    if(waiting)return {};
    if(cycle>56000&&cycle<58500){
      const local=cycle-56000;
      return {view:'front',gazeX:0,gazeY:0,expression:'neutral',blink:local>1050&&local<1180};
    }
    if(beat&&cycle>18000&&cycle<22400){
      const w=ease((cycle-18000)/350)*ease((22400-cycle)/350);
      const nod=(1-Math.cos(beat.phase*2*Math.PI))*.5*w;
      return character==='atlas'?{gazeY:(base.gazeY??0)+nod*.16}:{tilt:(base.tilt??0)+nod*2.1,gazeY:(base.gazeY??0)+nod*.10};
    }
    return {};
  };
}
const preferenceKey='operator-workshop.appearance.v1';
const allowed={character:['pixel','nexus','atlas','aureus'],room:['bright','study','observatory','conservatory'],desk:['original','slate','maple'],tube:['original','nickel','copper'],cinema:[true,false],autoRotate:[true,false],autoCinematics:[true,false],intakeStyle:['legacy','retro','industrial','smart'],inboundStyle:['legacy','classic','industrial','transit'],outletStyle:['legacy','classic','industrial','transit']};
export function validatedPreferences(value){
  const result={};
  for(const [key,choices] of Object.entries(allowed))if(choices.includes(value?.[key]))result[key]=value[key];
  return result;
}
export function createPreferences(storage){
  if(storage===undefined){try{storage=globalThis.localStorage;}catch{}}
  let current={};
  try{current=validatedPreferences(JSON.parse(storage?.getItem(preferenceKey)||'{}'));}catch{}
  return {get:()=>({...current}),save(value){
    current={...current,...validatedPreferences(value)};
    try{storage?.setItem(preferenceKey,JSON.stringify(current));}catch{}
  }};
}
export function createCinema({root,button,preferences,signal}){
  function set(value,{persist=true,focus=false}={}){
    root.classList.toggle('workshop-cinema',value);
    button.setAttribute('aria-pressed',String(value));
    button.textContent=value?'Exit cinema':'Cinema';
    if(persist)preferences.save({cinema:value});
    if(focus)button.focus();
  }
  set(preferences.get().cinema===true,{persist:false});
  button.addEventListener('click',()=>set(!root.classList.contains('workshop-cinema')),{signal});
  root.ownerDocument.addEventListener('keydown',event=>{
    if(event.key==='Escape'&&root.classList.contains('workshop-cinema'))set(false,{focus:true});
  },{signal});
  return {set};
}
export function takeVariation(name,id,epoch){
  if(!['paper','nib','pen','servo','roll'].includes(name))return {gain:1,cents:0};
  let hash=2166136261;for(const c of epoch+'/'+name+'/'+id)hash=Math.imul(hash^c.charCodeAt(0),16777619);
  const n=hash>>>0;
  return {gain:.94+(n%13)*.01,cents:((n>>>8)%41)-20};
}
export function fatiguePolicy(count,elapsed){
  const fraction=clamp(Math.max((count-30)/70,(elapsed-600000)/1200000),0,1);
  return {gain:1-.35*fraction,spacing:1+.65*fraction};
}
export function synthesizeAmbience(room,rate=12000){
  if(!['bright','study','observatory','conservatory'].includes(room))throw new RangeError('Unknown room');
  const output=new Float32Array(rate*8);let seed=1234567,low=0;
  for(let i=0;i<output.length;i++){
    seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;
    const t=i/rate,u=t/8,noise=(seed>>>0)/2147483648-1;
    low+=(room==='study'?.018:.037)*(noise-low);
    const hum=Math.sin(2*Math.PI*(room==='observatory'?83:58)*t);
    const wind=low*(.12+.05*Math.sin(2*Math.PI*.25*t));
    const birds=room==='conservatory'?Math.max(0,Math.sin(2*Math.PI*.45*t))**12*.022*Math.sin(2*Math.PI*(1250*t+19*t*t)):0;
    const electronic=room==='observatory'?.012*Math.sin(2*Math.PI*114*t):0;
    output[i]=(wind+hum*(room==='study'?.013:.021)+birds+electronic)*Math.min(1,t*5,(8-t)*5);
  }
  output[0]=0;output[output.length-1]=0;return output;
}
export function duckDuration(name,decorative=false){
  if(name==='director'||name==='continuity')return 850;
  if(['intake','outlet','printer'].includes(name))return name==='printer'?900:1900;
  if(decorative&&['fireworks','popper','blower','desk-pop'].includes(name))return 850;
  return 0;
}

