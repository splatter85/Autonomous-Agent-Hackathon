// Local character motion and original, cached acoustic treatments.
// No scheduler, renderer, external files or audio graph is owned here.
const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
const tau=2*Math.PI;
const sin=Math.sin,exp=Math.exp;
const known=(table,id,fallback)=>Object.hasOwn(table,id)?id:fallback;
export const MOTION_STYLES=Object.freeze({pixel:'lively and curious',nexus:'fluid and considered',atlas:'precise mechanical pulses',aureus:'deliberate and restrained'});
// Remap the same already-eased path, never its spatial coordinates or endpoint.
export function characterProgress(character,t,{precision=false,reduced=false}={}){
 t=clamp(Number.isFinite(t)?t:0);
 if(precision||reduced||t===0||t===1)return t;
 switch(character){
  case 'pixel':return t+.12*sin(Math.PI*t);
  case 'nexus':return t+.038*sin(tau*t);
  case 'atlas':return t-.048*sin(2*tau*t);
  case 'aureus':return t-.13*sin(Math.PI*t);
  default:return t;
 }
}
const roles=new Set(['director','continuity']);
const deskCues=new Set(['paper','pen','pen-tap','nib','stamp-thunk','top-contact','keepsake-contact']);
const tubeCues=new Set(['intake','outlet','valve-hiss']);
const deskProfiles={
 original:{label:'walnut',cutoff:1450,body:1.06,edge:.87,delay:3.2,echo:.065},
 slate:{label:'slate',cutoff:2400,body:.76,edge:1.19,delay:1.8,echo:.16},
 maple:{label:'maple',cutoff:2100,body:.94,edge:1.08,delay:3.8,echo:.08}
};
const tubeProfiles={
 original:{label:'brass',cutoff:1650,body:1.02,edge:.94,delay:5.1,echo:.13},
 nickel:{label:'nickel',cutoff:2500,body:.86,edge:1.13,delay:3.4,echo:.19},
 copper:{label:'copper',cutoff:1100,body:1.15,edge:.82,delay:6.3,echo:.085}
};
const roomProfiles={
 bright:{label:'bright studio',cutoff:2500,taps:[[12,.10],[31,.055],[52,.028]]},
 study:{label:'teal study',cutoff:850,taps:[[9,.065],[23,.027]]},
 observatory:{label:'orbit observatory',cutoff:1850,taps:[[23,.13],[53,.075],[94,.047]]},
 conservatory:{label:'glasshouse atelier',cutoff:3700,taps:[[15,.16],[35,.10],[69,.055]]}
};
export const MAX_ACOUSTIC_BUFFERS=96;
export function acousticProfile(name,{room='bright',desk='original',tube='original'}={}){
 room=known(roomProfiles,room,'bright');desk=known(deskProfiles,desk,'original');tube=known(tubeProfiles,tube,'original');
 const surface=deskCues.has(name)?deskProfiles[desk]:tubeCues.has(name)?tubeProfiles[tube]:null;
 // Role level and identification are intentionally unchanged by appearances.
 if(roles.has(name))return {key:'role/dry',room:null,material:null,reflection:null,surface:null};
 return {key:room+'/'+(surface?.label??'neutral'),room,material:surface?.label??null,reflection:roomProfiles[room],surface};
}
function softenEdges(samples,rate){
 const fade=Math.max(1,Math.round(rate*.009));
 for(let k=0;k<Math.min(fade,samples.length);k++){
  const i=samples.length-1-k;
  samples[i]*=k/fade;
 }
 if(samples.length)samples[0]=samples[samples.length-1]=0;
 return samples;
}
export function applyAcoustics(samples,rate,profile){
 if(!profile.reflection&&!profile.surface)return samples;
 let dry=samples;
 if(profile.surface){
  const {cutoff,body,edge,delay,echo}=profile.surface;
  const alpha=1-exp(-tau*cutoff/rate),lag=Math.max(1,Math.round(rate*delay/1000));
  dry=new Float32Array(samples.length);
  let low=0;
  for(let i=0;i<samples.length;i++){
   const x=samples[i];low+=(x-low)*alpha;
   dry[i]=clamp(body*low+edge*(x-low)+echo*(i>=lag?samples[i-lag]:0),-.79,.79);
  }
 }
 // Short, damped first reflections baked into the cue. No real-time reverb
 // node, new voice, timer, or longer buffer: travel panning keeps its timing.
 const {cutoff,taps}=profile.reflection;
 const reflection=new Float32Array(dry.length);
 const alpha=1-exp(-tau*cutoff/rate);
 let low=0;
 for(let i=0;i<dry.length;i++){low+=(dry[i]-low)*alpha;reflection[i]=low;}
 const out=new Float32Array(dry.length);
 const delays=taps.map(([ms,gain])=>[Math.max(1,Math.round(rate*ms/1000)),gain]);
 const direct=1-.12*taps.reduce((sum,[,gain])=>sum+gain,0);
 for(let i=0;i<dry.length;i++){
  let value=dry[i]*direct;
  for(const [delay,gain] of delays)if(i>=delay)value+=reflection[i-delay]*gain;
  out[i]=clamp(value,-.79,.79);
 }
 return softenEdges(out,rate);
}
const voiceKinds=new Set(['thought','hum','affirmation','surprise','wake-soft']);
export function isCharacterVoice(name){return voiceKinds.has(name);}
function phrase(u,start,length){
 const v=(u-start)/length;
 return v>0&&v<1?sin(Math.PI*v)**1.25:0;
}
export function characterVoice(name,character,t,u,tune,low,mid){
 const think=name==='thought'||name==='hum',wake=name==='wake-soft',surprise=name==='surprise';
 const emotion=think?0:wake?.32:surprise?1:.72;
 const overall=sin(Math.PI*u)**.8;
 switch(character){
  case 'nexus':{
   // Smooth, rounded resonant vowels, gentle inflection; no human speech.
   const f=(think?162:199)+emotion*36;
   const p=tau*tune*(f*t+(18+25*emotion)*t*t+1.6*sin(Math.PI*u));
   const formant=.64*sin(p+.30*sin(2*p))+.25*sin(2*p)+.11*sin(3*p+.4);
   const syllable=name==='thought'?.72*phrase(u,0,.49)+phrase(u,.43,.57):overall;
   return syllable*(formant+.035*low);
  }
  case 'atlas':{
   // Short scanning pulses with a dry carrier and non-harmonic sidebands.
   const beat=u*(think?5:4),segment=Math.floor(beat),phase=beat-segment;
   const gate=sin(Math.PI*phase)**1.5;
   const f=(think?178:236)+emotion*38+(segment%3)*23;
   const p=tau*tune*(f*t+8*t*t);
   return overall*gate*(.44*sin(p+.78*sin(p*1.49))+.21*sin(p*2.7)+.14*sin(p*4.1)+.14*mid);
  }
  case 'aureus':{
   // Restrained single measured mechanical acknowledgment, no comic chirps.
   const f=(think?129:151)+emotion*8;
   const p=tau*tune*(f*t+9*t*t);
   return overall*(.50*sin(p)+.18*sin(2*p+.2)+.10*sin(4*p)+.055*low);
  }
  default:{
   // Pixel: two or three bright inquisitive glissandi, playful and airy.
   const spans=name==='hum'?2:3,beat=u*spans,part=Math.floor(beat),v=beat-part;
   const f=(think?330:460)+emotion*120+part*(think?64:90);
   const p=tau*tune*(f*t+(surprise?140:48)*t*t+1.1*sin(Math.PI*v));
   const gate=sin(Math.PI*v)**1.35;
   return overall*gate*(.61*sin(p)+.22*sin(2.04*p+.15)+.07*sin(3.01*p)+.055*mid);
  }
 }
}
export const MOTIF_NAMES=Object.freeze(['motif-success','motif-wonder','motif-rhythm']);
const successNotes=[440,554.365,659.255],wonderNotes=[523.251,783.991,659.255];
export function motifSample(name,t,u,tune,mid){
 // Original abstract bell notes and a key-neutral percussion alternative.
 // Rhythm mode is used over an owner-selected soundtrack of unknown key.
 if(name==='motif-rhythm'){
  const q=t<.28?t:t<.56?t-.28:t-.56;
  const hit=exp(-q*31)*Math.min(1,q/.004);
  return hit*(.55*mid+.17*sin(tau*tune*(94*q-9*q*q))+.11*sin(tau*tune*137*q));
 }
 const notes=name==='motif-success'?successNotes:wonderNotes;
 let value=0;
 for(let i=0;i<notes.length;i++){
  const q=t-i*.19;if(q<=0)continue;
  const e=Math.min(1,q/.016)*exp(-q*7.4),f=notes[i]*tune;
  value+=e*(.45*sin(tau*f*q)+.13*sin(tau*f*2.01*q)+.04*sin(tau*f*3.99*q));
 }
 return value;
}
// No pending queue: a blocked occurrence is consumed, never replayed.
export function createPunctuationPolicy({cooldownMs=75000}={}){
 const seen=new Set();let last=-Infinity;
 function consider({id,kind,now,eligible=true,music=false}={}){
  if(typeof id!=='string'||!id||!['milestone','wonder'].includes(kind)||!Number.isFinite(now)||seen.has(id))return null;
  seen.add(id);if(seen.size>128)seen.delete(seen.values().next().value);
  if(!eligible||now-last<cooldownMs)return null;
  last=now;return music?'motif-rhythm':kind==='milestone'?'motif-success':'motif-wonder';
 }
 return {consider};
}
