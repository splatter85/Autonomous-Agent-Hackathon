import {acousticProfile,applyAcoustics,characterVoice,isCharacterVoice,motifSample,MOTIF_NAMES,MAX_ACOUSTIC_BUFFERS} from './character-audio-polish.mjs';
import {synthesizeWeatherBed} from './atmosphere.mjs';
import {travelTime} from './mechanical-polish.mjs';
import {takeVariation,fatiguePolicy,synthesizeAmbience} from './polish.mjs';
import {officeStorySamples} from './office-story-audio.mjs';
// Original Workshop Foley. Every sample is computed locally from these score recipes.
// Durations are seconds. Gains are linear. No sampled recordings or network assets.
export const SOUND_GAINS = Object.freeze({master:.72, machinery:.82, foley:.8, robot:.58, roles:.85, weather:.5});
const weatherCategories = ['machinery', 'foley'];
const weatherBus = category => 'weather-' + category;
// Movement shares the robot slider with voices, but has its own quieter mix.
const robotMovementGain = .5;
const definitions = {
  intake: ['machinery', 1.63, .50], outlet: ['machinery', 1.80, .48], impact: ['machinery', .19, .46],
  'counter-click':['machinery',.075,.25],
  'courier-bolt-step':['foley',.145,.28], 'courier-reginald-step':['foley',.19,.26],
  'courier-tank-step':['foley',.27,.32], 'courier-zip-step':['foley',.13,.25],
  'feed-retro':['machinery',.47,.34], 'feed-industrial':['machinery',.57,.34], 'feed-smart':['machinery',.53,.27],
  'weather-thunder':['machinery',1.8,.43], 'weather-birds':['foley',1.1,.29],
  'valve-hiss':['machinery',.53,.33], 'latch-click':['machinery',.13,.36], 'stamp-thunk':['foley',.23,.58],
  scanner: ['machinery', .19, .29], printer: ['machinery', .63, .50],
  paper: ['foley', .17, .48], roll: ['foley', .80, .50], nib: ['foley', .095, .39], pen: ['foley', .09, .38],
  servo: ['robot', .30, .34 * robotMovementGain], thought: ['robot', .65, .51], hum: ['robot', .79, .44],
  affirmation:['robot',.42,.32],surprise:['robot',.38,.27],
  'cleaner-motor':['machinery',3.5,.16], 'cleaner-dock':['foley',.19,.19], 'cart-roll':['foley',4.6,.18], 'cart-chime':['foley',.48,.21],
  'top-contact':['foley',.15,.28], 'keepsake-contact':['foley',.12,.27], 'joint-check':['robot',.14,.26 * robotMovementGain],
  'duck-squeak':['foley',.27,.18],
  'pen-tap':['foley',.105,.31], 'wake-soft':['robot',.34,.24],
  'wake-alarm':['machinery',.42,.25], 'wake-bird':['foley',.24,.26],
  'office-lighter':['foley',.25,.43], 'office-drag':['foley',.64,.33],
  'office-boss':['robot',.71,.39], 'office-extinguish':['foley',.31,.42],
  hat:['foley',.18,.26], fireworks:['foley',.82,.60], 'rocket-flight':['foley',.50,.25], 'rocket-report':['foley',.32,.68],
  'desk-pop':['foley',.34,.72], 'desk-pop-impact':['foley',.78,.22], 'desk-pop-casing':['foley',.24,.47],
  popper:['foley',.40,.23],blower:['foley',.52,.23],
  'motif-success':['foley',.94,.32], 'motif-wonder':['foley',.94,.26], 'motif-rhythm':['foley',.82,.40],
  director: ['roles', .35, .35], continuity: ['roles', .35, .12]
};
export const SOUND_CUES = Object.freeze(Object.keys(definitions));
// Producers own their episode flags and sequence cursors. This window also
// suppresses recent duplicate calls, including muted and interrupted occurrences.
const recentCueLimit = 2048;
// Minimum real-time spacing within each family. Essential desk and role
// cues bypass this decorative budget, including the independently gated nib.
const quietFamily = {
  'courier-bolt-step':['courier-foot',250], 'courier-reginald-step':['courier-foot',250],
  'courier-tank-step':['courier-foot',250], 'courier-zip-step':['courier-foot',250],
  'feed-retro':['receiving-feed',750], 'feed-industrial':['receiving-feed',750], 'feed-smart':['receiving-feed',750],
  'cleaner-motor':['cleaner',1300], 'cleaner-dock':['cleaner',1300], 'cart-roll':['cart',1300], 'cart-chime':['cart',1300],
  'weather-thunder':['weather',8000], 'weather-birds':['weather',8000],
  'motif-success':['motif',75000], 'motif-wonder':['motif',75000], 'motif-rhythm':['motif',75000],
  'top-contact':['desk-personality',750], 'keepsake-contact':['desk-personality',750], 'joint-check':['desk-personality',750],
  'duck-squeak':['desk-personality',750],
  thought:['thought',6000], hum:['thought',6000], 'pen-tap':['tap',60],
  'wake-soft':['wake',3500], 'wake-alarm':['wake',3500], 'wake-bird':['wake',3500],
  'office-lighter':['office-story',250], 'office-drag':['office-story',250],
  'office-boss':['office-story',250], 'office-extinguish':['office-story',250],
  hat:['celebration',2500], fireworks:['celebration',2500], 'rocket-flight':['celebration',2500], 'rocket-report':['rocket-report',2500], affirmation:['celebration',2500],
  surprise:['reaction',1200], 'desk-pop':['celebration',2500], 'desk-pop-impact':['ceiling-contact',900],
  'desk-pop-casing':['floor-contact',900], popper:['celebration',2500],
  blower:['celebration',2500]
};
const castFactors = {pixel:1, nexus:.84, atlas:.70, aureus:.60};
const floorTaps=[[0,1,1],[.078,.56,1.08],[.128,.25,.92]];
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const panAt = x => clamp((x - 768) / 768, -.92, .92);
function cueCast(name,category,character) {
  if (name==='office-boss') return 'bell';
  return (category==='robot'||name==='duck-squeak') && Object.hasOwn(castFactors,character)?character:'pixel';
}

function routePanStops(route) {
  if (!Array.isArray(route) || route.length < 2 || route.some(point =>
    !Array.isArray(point) || !Number.isFinite(point[0]) || !Number.isFinite(point[1]))) return null;
  const stops = [{distance:0, pan:panAt(route[0][0])}];
  let distance = 0;
  for (let i = 1; i < route.length; i++) {
    const [x, y] = route[i], [priorX, priorY] = route[i - 1];
    const segment = Math.hypot(x - priorX, y - priorY);
    if (!segment) continue;
    distance += segment;
    stops.push({distance, pan:panAt(x)});
  }
  return Number.isFinite(distance) && distance > 0 ? stops : null;
}

const sin = Math.sin, exp = Math.exp, tau = Math.PI * 2;
function hash(text) {
  let value = 2166136261;
  for (const ch of text) value = Math.imul(value ^ ch.charCodeAt(0), 16777619);
  return value >>> 0;
}
export function cueVariant(name, id, epoch) { return hash(epoch + '/' + id + '/' + name) % 4; }
function env(time, length, attack, release) {
  return clamp(time / attack, 0, 1) * clamp((length - time) / release, 0, 1);
}
function pulse(time, period, width) {
  const phase = time % period;
  return phase < width ? sin(Math.PI * phase / width) ** 2 : 0;
}

// The same mono, 24 kHz PCM goes to the real-time Web Audio graph and the WAV exporter.
// Four repeatable takes change motor tuning, paper grain and the formant-rich cast voices.
export function synthesizeCue(name, {variant = 0, character = 'pixel', sampleRate = 24000, room='bright', desk='original', tube='original'} = {}) {
  if (!Object.hasOwn(definitions, name)) throw new RangeError('Unknown Workshop sound ' + name);
  if (!Number.isInteger(sampleRate) || sampleRate < 8000 || sampleRate > 96000) throw new RangeError('Unsupported sample rate');
  const [category, length, level] = definitions[name];
  const take = (variant >>> 0) % 4;
  const cast = cueCast(name,category,character);
  const storySample = officeStorySamples[name];
  let seed = hash(name + '/' + cast + '/' + take) || 1;
  const tune = [1, .975, 1.036, .95][take], voice = (castFactors[cast] ?? 1) * tune;
  const samples = new Float32Array(Math.ceil(sampleRate * length));
  const lowMix = 1 - exp(-tau * 400 / sampleRate), highMix = 1 - exp(-tau * 3100 / sampleRate);
  let low = 0, high = 0;
  for (let i = 0; i < samples.length; i++) {
    seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5;
    const noise = (seed >>> 0) / 2147483648 - 1;
    low += lowMix * (noise - low);
    high += highMix * (noise - high);
    const mid = high - low, hiss = noise - high, t = i / sampleRate, u = t / length;
    let y;
    if(storySample)y=storySample(t,tune,low,mid,hiss);
    else if(isCharacterVoice(name))y=characterVoice(name,cast,t,u,tune,low,mid);
    else if(MOTIF_NAMES.includes(name))y=motifSample(name,t,u,tune,mid);
    else switch (name) {
      case 'intake': case 'outlet': {
        // A valve opens rapidly; pressure swells and the metal resonance slides as the carrier travels.
        const inward = name === 'intake';
        const pitchPhase = tune * (inward ? 145*t + 48*t*t : 214*t - 40*t*t);
        const bell = sin(Math.PI * u) ** .72;
        y = bell * ((.79 + .08*sin(tau*20*t))*mid + .33*low + .14*hiss + .14*sin(tau*pitchPhase))
          + .29*exp(-t*32)*hiss + .10*bell*sin(tau*2.76*pitchPhase);
        break;
      }
      case 'impact':
        y = .70*exp(-t*36)*sin(tau*tune*(112*t-72*t*t)) + .36*exp(-t*50)*mid + .22*exp(-t*27)*sin(tau*465*t*tune);
        break;
      case 'scanner': {
        const gate = env(t, .079, .011, .026) + .72*env(t-.087, .092, .012, .033);
        y = gate * (.72*sin(tau*1120*t*tune) + .12*sin(tau*2240*t*tune));
        break;
      }
      case 'printer': {
        const tooth = pulse(t, .044/tune, .029);
        y = (.24+.76*tooth)*(.56*mid + .25*sin(tau*(196*t+10*t*t)*tune)) + .21*low + .21*tooth*sin(tau*389*t*tune);
        break;
      }
      case 'paper':
        y = (.2+.8*env(t, .09, .019, .04)+.78*env(t-.085,.075,.017,.036))*(.65*hiss+.48*mid);
        break;
      case 'roll':
        y = (.2 + .64*sin(Math.PI*u) + .28*pulse(t, .096/tune, .039)) * (.49*mid + .37*hiss + .19*low);
        break;
      case 'nib':
        y = (.36+.56*sin(Math.PI*u))*(.66*hiss+.43*mid)*(.70+.30*pulse(t,.014/tune,.010));
        break;
      case 'pen':
        y = exp(-t*81)*(.78*sin(tau*1380*t*tune)+.48*hiss) + .30*exp(-t*40)*sin(tau*322*t*tune);
        break;
      case 'valve-hiss': {
        const gate=Math.sin(Math.PI*u)**.85;
        y=gate*(.74*hiss+.42*mid+.10*sin(tau*(390*t-90*t*t)*tune))+.12*exp(-t*43)*low;
        break;
      }
      case 'latch-click':
        y=.68*exp(-t*71)*sin(tau*710*t*tune)+.34*exp(-t*43)*mid+.14*exp(-t*35)*sin(tau*205*t);
        break;
      case 'stamp-thunk': {
        const rebound=Math.max(0,t-.042);
        y=.76*exp(-t*28)*sin(tau*tune*(98*t-14*t*t))+.35*exp(-t*51)*mid+
          (t>.042?.15*exp(-rebound*48)*sin(tau*280*rebound*tune):0);
        break;
      }
      case 'weather-thunder': {
        const swell=Math.sin(Math.PI*u)**1.65;
        y=swell*(.48*low+.21*mid+.31*sin(tau*tune*(34*t+11*t*t))+.12*sin(tau*57*t))*(.75+.25*sin(tau*2.7*t));
        break;
      }
      case 'weather-birds': {
        const q=t%(.34/tune), chirp=q<.19?sin(Math.PI*q/.19)**1.2:0;
        y=chirp*(.58*sin(tau*tune*(1660*q+1690*q*q))+.16*sin(tau*2*tune*(1660*q+1690*q*q)));
        break;
      }
      // Original heel/toe, spring and pneumatic scores. The visual landing
      // owns the onset. Each short score occupies one existing graph voice.
      case 'courier-bolt-step': {
        const sole=exp(-t*32)*(.61*sin(tau*238*t*tune)+.34*mid);
        const spring=env(t-.023,.10,.002,.028)*exp(-Math.max(0,t-.023)*47);
        y=sole+spring*.38*sin(tau*740*(t-.023)*tune);
        break;
      }
      case 'courier-reginald-step': {
        const heel=exp(-t*55)*(.48*sin(tau*448*t*tune)+.20*mid);
        const toe=Math.max(0,t-.046);
        y=heel+env(t-.046,.12,.006,.045)*exp(-toe*23)*(.40*sin(tau*213*toe*tune)+.12*low);
        break;
      }
      case 'courier-tank-step': {
        const pad=exp(-t*17)*sin(tau*tune*(94*t-51*t*t));
        const plate=exp(-t*32)*(.24*sin(tau*178*t*tune)+.28*low+.16*mid);
        y=.73*pad+plate;
        break;
      }
      case 'courier-zip-step': {
        const toe=exp(-t*48)*(.48*sin(tau*517*t*tune)+.25*mid);
        const lift=env(t-.022,.068,.005,.030);
        y=toe+lift*(.24*sin(tau*tune*(770*t+840*t*t))+.10*hiss);
        break;
      }
      case 'feed-retro': {
        const roller=env(t-.035,.35,.035,.064);
        const stop=Math.max(0,t-.365);
        y=.53*exp(-t*38)*sin(tau*147*t*tune)+roller*(.31*sin(tau*115*t*tune)+(.21+.34*pulse(t,.058,.026))*mid)
          +env(t-.365,.09,.003,.035)*exp(-stop*36)*(.37*sin(tau*255*stop*tune)+.24*mid);
        break;
      }
      case 'feed-industrial': {
        const valve=env(t,.29,.012,.095), motor=env(t-.08,.32,.045,.081);
        const lock=Math.max(0,t-.386);
        y=valve*(.51*hiss+.31*mid)+motor*(.26*sin(tau*93*t*tune)+.15*pulse(t,.039,.024)*mid)
          +env(t-.386,.14,.003,.062)*exp(-lock*29)*(.59*sin(tau*182*lock*tune)+.35*mid+.18*sin(tau*720*lock*tune));
        break;
      }
      case 'feed-smart': {
        const move=env(t,.30,.044,.09);
        const note=Math.max(0,t-.302);
        y=move*(.27*sin(tau*tune*(191*t+128*t*t))+.12*mid)+env(t-.302,.2,.018,.092)
          *(.42*sin(tau*705*note*tune)+.12*sin(tau*1057.5*note*tune));
        break;
      }
      case 'counter-click':
        y=.53*exp(-t*95)*sin(tau*740*t*tune)+.42*exp(-t*110)*mid;
        break;
      case 'pen-tap':
        // A hard nib against wood gives a short bright onset and a lower knock.
        y=.55*exp(-t*90)*sin(tau*890*t*tune)+.36*exp(-t*46)*sin(tau*282*t*tune)+.32*exp(-t*122)*mid;
        break;
      case 'cleaner-motor': {
        const power=sin(Math.PI*u)**.42, phase=tau*tune*(142*t+18*t*t/length);
        y=power*(.40*sin(phase+.38*sin(phase*2))+.16*sin(phase*2.7)+.45*mid+.15*hiss);
        break;
      }
      case 'cleaner-dock':
        y=exp(-t*22)*(.45*sin(tau*320*t*tune)+.35*mid+.25*sin(tau*660*t*tune));
        break;
      case 'cart-roll': {
        const power=sin(Math.PI*u)**.46, grain=.72+.28*sin(tau*7*t*tune);
        y=power*(.48*low+.44*mid*grain+.19*sin(tau*91*t*tune)+.07*hiss);
        break;
      }
      case 'cart-chime': {
        const bell=q=>q<0?0:exp(-q*12)*(.48*sin(tau*740*q*tune)+.18*sin(tau*1110*q*tune));
        y=bell(t)+.65*bell(t-.13);
        break;
      }
      case 'top-contact':
        // A tiny rigid spindle meets the surface, with a quickly dying overtone.
        y=.55*exp(-t*55)*sin(tau*620*t*tune)+.32*exp(-t*32)*sin(tau*345*t*tune)+.18*exp(-t*100)*mid;
        break;
      case 'keepsake-contact':
        // Soft rubber damps the bright contact noise almost immediately.
        y=.64*exp(-t*45)*sin(tau*tune*(161*t-80*t*t))+.29*exp(-t*66)*low+.13*exp(-t*100)*mid;
        break;
      case 'duck-squeak': {
        // Original rubber reed: each character's squeeze changes the contour,
        // while the fixed contact and the renderer own occurrence/timing.
        const profile={pixel:[790,240,.72],nexus:[700,130,1.0],atlas:[630,80,1.25],aureus:[740,60,1.6]}[cast];
        const reed=tau*tune*(profile[0]*t+profile[1]*t*t/length);
        const squeeze=sin(Math.PI*u)**profile[2];
        y=squeeze*(.67*sin(reed+.35*sin(reed*2))+.12*sin(reed*3)+.08*mid);
        break;
      }
      case 'joint-check':
        // One short ratchet settling. It follows the wrist and never rings the desk.
        y=exp(-t*37)*(.47*sin(tau*voice*405*t)+.33*mid)+.22*exp(-t*63)*sin(tau*voice*870*t);
        break;
      case 'wake-alarm': {
        const bell=s=>s<0?0:exp(-s*22)*(.6*sin(tau*665*s*tune)+.23*sin(tau*998*s*tune));
        y=bell(t)+.6*bell(t-.17);
        break;
      }
      case 'wake-bird': {
        const wing=pulse(t,.065,.041);
        y=.67*exp(-t*34)*sin(tau*382*t*tune)+.30*wing*mid*exp(-t*5)+.17*exp(-t*49)*hiss;
        break;
      }
      case 'hat':
        y=(.42+.5*pulse(t,.095,.07))*sin(Math.PI*u)*(.55*hiss+.65*mid);
        break;
      case 'rocket-flight':
        y=(.65*sin(tau*(1100*t+1950*t*t)*tune)+.14*hiss)*Math.min(1,t/.035,(length-t)/.035);
        break;
      case 'rocket-report':
        y=Math.min(1,t/.001)*Math.exp(-t*27)*(1.25*hiss+.95*mid+.52*low+.22*sin(tau*147*t));
        break;
      case 'fireworks': {
        const flight=.50, q=t-flight;
        const whistle=t<flight?(.32*sin(tau*(1100*t+1950*t*t))+.07*hiss)*Math.min(1,t/.035,(flight-t)/.035):0;
        const report=q>=0?Math.min(1,q/.001)*Math.exp(-q*29)*(1.25*hiss+.95*mid+.52*low+.18*sin(tau*147*q)):0;
        y=whistle+report;
        break;
      }
      case 'servo': {
        const rotor = tau*voice*(184*t + 170*t*t - 360*t*t*t);
        y = sin(Math.PI*u)*(.43*sin(rotor + .8*sin(rotor*2)) + .26*mid + .18*sin(rotor*4.07));
        break;
      }
      case 'director': case 'continuity': {
        const director = name === 'director', first = (director?554:659)*tune, second = (director?740:554)*tune;
        y = .70*env(t,.16,.016,.071)*sin(tau*first*t) + .74*env(t-.133,.206,.022,.11)*sin(tau*second*(t-.133));
        break;
      }
      case 'desk-pop': {
        // The standalone cartoon report: a fast crack and a short low body.
        // Keep the synth softly bounded; the same Foley/master controls and
        // compressed output path apply as for the rest of the Workshop.
        const crack=exp(-t*83)*(1.60*hiss+1.35*mid);
        const body=exp(-t*28)*(.62*low+.56*sin(tau*tune*(133*t-148*t*t)));
        y=Math.tanh(crack+body);
        break;
      }
      case 'desk-pop-impact': {
        // The timed offscreen thud and soft grit are separate from the report.
        const crack=clamp(t/.003,0,1)*.44*exp(-t*42)*(.62*mid+.20*hiss+.12*sin(tau*tune*(920*t+175*t*t)));
        const grit=env(t,length,.012,.14)*exp(-t*1.3)*(.36*mid+.18*hiss)*(.56+.44*pulse(t,.068/tune,.019));
        y=crack+grit;
        break;
      }
      case 'desk-pop-casing': {
        // Three short metallic floor taps with a soft final skitter. This is
        // synthesized prop Foley, independent of the louder report and grit.
        y=0;
        for(const [at,gain,pitch] of floorTaps){
          const dt=t-at;
          if(dt<0)continue;
          const ring=.51*sin(tau*2130*tune*pitch*dt)+.30*sin(tau*3590*tune*pitch*dt)+.19*sin(tau*4810*tune*pitch*dt);
          y+=gain*(ring*exp(-dt*72)+.25*hiss*exp(-dt*182));
        }
        y+=.08*hiss*env(t-.14,.071,.005,.036);
        break;
      }
      case 'popper':
        y=1.4*exp(-t*31)*(.52*mid+.23*low+.12*sin(tau*130*t))+.12*sin(Math.PI*u)*hiss;
        break;
      case 'blower':
        y=Math.sin(Math.PI*u)**1.4*(.52*sin(tau*voice*(260*t+140*t*t))+.12*mid+.09*sin(tau*530*t));
        break;
    }
    samples[i] = clamp(y, -1, 1) * level * env(t,length, name==='desk-pop'||name==='desk-pop-casing'?.0012:name==='pen'||name==='pen-tap'?.0015:.005, .018);
  }
  return {samples:applyAcoustics(samples,sampleRate,acousticProfile(name,{room,desk,tube})),sampleRate};
}

export function createWorkshopSound({contextFactory = () => new (globalThis.AudioContext || globalThis.webkitAudioContext)(),
  clock = () => performance.now()} = {}) {
  const gains = {...SOUND_GAINS}, buses = new Map(), buffers = new Map(), active = new Set(), seen = new Set(), last = new Map();
  const releasing = new Set(), captures = new Set(), listeners = new Set();
  const log = [];
  let ctx, master, output, epoch = 0, wanted = false, paused = false, hidden = false, revision = 0, failure = '';
  let lastStatus, stateListener,disposed=false;
  let ambientRoom=null,ambientVoice=null,optionalCount=0,audibleSince=null;
  let weatherVoice=null,lastRocketFlight=null;const weatherBuffers=new Map();
  function stopWeather(){
    const voice=weatherVoice;weatherVoice=null;
    if(!voice)return;
    try{voice.source.stop();}catch{}
    try{voice.source.disconnect();voice.gain.disconnect();}catch{}
  }
  function setWeather(kind,strength=0){
    if(!kind||!['rain','snow','wind'].includes(kind)||!Number.isFinite(strength)||strength<=.004||
       !wanted||paused||hidden||ctx?.state!=='running'||disposed){stopWeather();return false;}
    const level=clamp(strength,0,1)*(kind==='rain'?.18:kind==='snow'?.38:.34);
    if(weatherVoice?.kind!==kind)stopWeather();
    if(!weatherVoice){
      let source,gain;
      try{
        let buffer=weatherBuffers.get(kind);
        if(!buffer){const data=synthesizeWeatherBed(kind);buffer=ctx.createBuffer(1,data.length,12000);buffer.copyToChannel(data,0);weatherBuffers.set(kind,buffer);}
        source=ctx.createBufferSource();source.buffer=buffer;source.loop=true;gain=ctx.createGain();gain.gain.value=0;
        source.connect(gain);gain.connect(buses.get(weatherBus('machinery')));source.start(ctx.currentTime);
        weatherVoice={kind,source,gain,level:-1};
      }catch{try{source?.disconnect();gain?.disconnect();}catch{}return false;}
    }
    if(Math.abs(weatherVoice.level-level)>.008){
      weatherVoice.level=level;const param=weatherVoice.gain.gain;
      if(param.setTargetAtTime)param.setTargetAtTime(level,ctx.currentTime,.30);else param.value=level;
    }
    return true;
  }
  function stopAmbient(){
    const voice=ambientVoice;ambientVoice=null;
    if(!voice)return;
    try{voice.source.stop();}catch{}
    try{voice.source.disconnect();voice.gain.disconnect();}catch{}
  }
  function setAmbientRoom(room){
    if(room!==ambientRoom){stopAmbient();ambientRoom=room;}
    if(!room||!wanted||paused||hidden||ctx?.state!=='running'||disposed){stopAmbient();return false;}
    if(ambientVoice)return true;
    let source,gain;
    try{
      const samples=synthesizeAmbience(room),buffer=ctx.createBuffer(1,samples.length,12000);
      buffer.copyToChannel(samples,0);source=ctx.createBufferSource();gain=ctx.createGain();
      source.buffer=buffer;source.loop=true;gain.gain.value=.12;source.connect(gain);gain.connect(buses.get('machinery'));
      source.start(ctx.currentTime);ambientVoice={source,gain};return true;
    }catch{try{source?.disconnect();gain?.disconnect();}catch{}return false;}
  }
  function snapshot() {
    return {epoch,enabled:wanted,paused,hidden,context:ctx?.state??'unopened',failure,
      gains:{...gains},active:active.size,cached:buffers.size,rememberedCues:seen.size};
  }
  function notify() {
    const state = snapshot();
    if (lastStatus && ['enabled','context','failure','paused','hidden'].every(key => lastStatus[key] === state[key])) return;
    lastStatus = state;
    for (const listener of listeners) {
      try { listener(snapshot()); }
      catch (error) { globalThis.reportError?.(error); }
    }
  }
  function subscribe(listener) {
    if(disposed)return ()=>{};
    listeners.add(listener);
    listener(snapshot());
    return () => listeners.delete(listener);
  }
  function addTrace(row) { if (log.length === 512) log.shift(); log.push(row); }
  function closeContext(context) {
    if (context?.state !== 'closed') context?.close?.().catch(()=>{});
  }
  function discardGraph() {
    const context = ctx;
    if (!context) return;
    stopAmbient();stopWeather();weatherBuffers.clear();
    ctx = null;
    context.removeEventListener?.('statechange', stateListener);
    stateListener = null;
    for (const voice of [...active,...releasing]) {
      try { voice.source.stop(); } catch { /* The disconnected device may have stopped it already. */ }
      voice.cleanup();
    }
    for (const capture of captures) capture.release();
    for (const bus of buses.values()) bus.disconnect();
    master.disconnect(); output.disconnect();
    buses.clear(); buffers.clear(); master = null; output = null;
    closeContext(context);
  }
  function fail(error) {
    ++revision;
    wanted = false;
    failure = error.name || 'AudioError';
    discardGraph();
    notify();
  }
  function onStateChange(candidate) {
    if (candidate !== ctx) return;
    if (ctx.state === 'closed') {
      if (wanted) { fail(new DOMException('Audio context closed','InvalidStateError')); return; }
      discardGraph();
    } else if (ctx.state !== 'running') cancel();
    notify();
  }
  function build() {
    const candidate = contextFactory();
    // Publish only a fully connected graph. A device can fail while allocating a node.
    try {
      // Every voice requires stereo panning. Validate it on the enabling gesture as well as at playback.
      candidate.createStereoPanner().disconnect();
      const mix = candidate.createGain(); mix.gain.value = gains.master;
      const limiter = candidate.createDynamicsCompressor();
      limiter.threshold.value = -8; limiter.knee.value = 3; limiter.ratio.value = 12; limiter.attack.value = .003; limiter.release.value = .12;
      // A bounded output transfer also limits the first samples of coincident mechanical transients.
      const bounded = candidate.createWaveShaper();
      bounded.curve = Float32Array.from({length:1025}, (_,i) => clamp(2*i/1024-1, -.89, .89));
      mix.connect(limiter); limiter.connect(bounded); bounded.connect(candidate.destination);
      const connected = new Map();
      for (const key of Object.keys(gains).filter(key => key !== 'master' && key !== 'weather')) {
        const bus = candidate.createGain(); bus.gain.value = gains[key]; bus.connect(mix); connected.set(key,bus);
      }
      // Keep the original category mix and let one control trim all weather.
      for (const category of weatherCategories) {
        const bus = candidate.createGain();
        bus.gain.value = gains.weather;
        bus.connect(connected.get(category));
        connected.set(weatherBus(category), bus);
      }
      const listener = () => onStateChange(candidate);
      candidate.addEventListener?.('statechange', listener);
      stateListener = listener;
      ctx = candidate; master = mix; output = bounded;
      for (const [key, bus] of connected) buses.set(key,bus);
    } catch (error) {
      closeContext(candidate);
      throw error;
    }
  }
  function cancelVoices(decorativeOnly, idPrefix = '', preserveRocketPair=false) {
    if(!preserveRocketPair&&lastRocketFlight&&lastRocketFlight.id.startsWith(idPrefix))lastRocketFlight=null;
    // A suspension can freeze the audio clock inside a previous cancellation's fade.
    const voices = ctx?.state === 'running' ? [...active] : [...active,...releasing];
    for (const voice of voices) {
      if ((decorativeOnly && !voice.decorative) || !voice.id.startsWith(idPrefix)) continue;
      active.delete(voice);
      const now = ctx.currentTime;
      voice.gate.gain.cancelScheduledValues(now);
      if (ctx.state === 'running') {
        releasing.add(voice);
        voice.gate.gain.setValueAtTime(voice.level, now);
        voice.gate.gain.linearRampToValueAtTime(0, now+.012);
        voice.source.stop(now+.013);
      } else {
        voice.gate.gain.value = 0;
        voice.source.stop(now);
        voice.cleanup();
      }
    }
  }
  function cancel() { cancelVoices(false); stopAmbient();stopWeather(); }
  function cancelDecorative() { cancelVoices(true); }
  // Clear only voices belonging to a presentation that lost its source or mount.
  // Keep occurrence IDs consumed so a reconnect cannot replay canceled sounds.
  function cancelByPrefix(prefix) {
    if (typeof prefix === 'string' && prefix.length) cancelVoices(false,prefix);
  }
  async function setEnabled(value) {
    if(disposed)return false;
    const request = ++revision;
    wanted = !!value;
    if (!wanted) { failure = ''; cancel(); optionalCount=0;audibleSince=null;notify(); return false; }
    try {
      if (ctx?.state === 'closed') discardGraph();
      if (!ctx) build();
      const context = ctx;
      failure = '';
      notify();
      if (context.state !== 'running') await context.resume();
      if (revision === request && context.state !== 'running') throw Error('Audio output is unavailable');
      if (revision === request) {audibleSince??=clock();notify();}
    } catch (error) {
      if (revision === request) fail(error);
    }
    return wanted && ctx?.state === 'running';
  }
  function setGain(key, value) {
    if (!Object.hasOwn(gains,key) || !Number.isFinite(value)) return;
    gains[key] = clamp(value,0,1);
    if (!ctx) return;
    const nodes = key === 'weather' ? weatherCategories.map(category=>buses.get(weatherBus(category))) :
      [key === 'master' ? master : buses.get(key)];
    try { for (const node of nodes) node.gain.setTargetAtTime(gains[key], ctx.currentTime, .012); }
    catch (error) { fail(error); }
  }
  function reset(nextEpoch,{preserveWeather=false}={}) { if(preserveWeather){cancelVoices(false);stopAmbient();}else cancel(); epoch = nextEpoch; seen.clear(); last.clear(); paused = false; notify(); }
  function cue(name, {id, epoch: token, position, x = position?.x ?? 768, endX = x, travelRoute, easedTravel=false,
    robotId, character = robotId ?? 'pixel', at, follows, intensity=1, decorative=false, reduced=false, visualMs=clock(),room='bright',desk='original',tube='original'} = {}) {
    if (disposed || !Object.hasOwn(definitions,name) || token !== epoch || typeof id !== 'string' || !id.length) return false;
    const key = name+'|'+id;
    if (seen.has(key)) return false;
    if (seen.size === recentCueLimit) seen.delete(seen.values().next().value);
    seen.add(key);
    const [category] = definitions[name], variant = cueVariant(name,id,token);
    const routeStops = routePanStops(travelRoute);
    const acoustics=acousticProfile(name,{room,desk,tube});
    const budget=quietFamily[name];
    const optional=!!(decorative||budget) && category!=='roles';
    const level=Number.isFinite(intensity)?clamp(intensity,0,1):1;
    const row = {epoch,id,name,category,visualMs,variant,decorative:optional,intensity:level,
      robotId:name==='office-boss'?'bell':character,acousticKey:acoustics.key,room:acoustics.room,material:acoustics.material,...(Number.isFinite(at)?{sourceAt:at}:{}),
      pan:routeStops?.[0].pan ?? panAt(Number.isFinite(x)?x:768),
      endPan:routeStops?.at(-1).pan ?? panAt(Number.isFinite(endX)?endX:768)};
    const note = disposition => { addTrace({...row, disposition}); return false; };
    if (wanted && ctx?.state === 'closed') onStateChange(ctx);
    if (!wanted || !ctx || ctx.state!=='running') return note('muted');
    if (paused || hidden) return note(paused?'paused':'hidden');
    if (reduced && category !== 'roles') return note('reduced');
    const now = clock();
    const cohort = budget?'quiet-'+budget[0]:reduced?'reduced-role':name;
    const fatigue=optional&&(['desk-personality','courier-foot','receiving-feed','office-story'].includes(budget?.[0])||['thought','hum','surprise'].includes(name))?fatiguePolicy(optionalCount,now-(audibleSince??now)):{gain:1,spacing:1};
    const spacing = budget?budget[1]*fatigue.spacing:category==='roles'?(reduced?850:1200):name==='servo'?450:0;
    const weather = budget?.[0] === 'weather';
    if (level===0 || gains.master===0 || gains[category]===0 || (weather && gains.weather===0)) return note('muted');
    if (now-(last.get(cohort)??-Infinity)<spacing || active.size>=12) return note('coalesced');
    if (optional) {
      const live=[...active].filter(voice=>voice.decorative&&voice.until>now);
      // A quick rehearsal can reach the trim while this occurrence's first
      // voice is still sounding. Both contacts belong to one quiet effect.
      const pairedTrim=name==='desk-pop-impact'&&live.length===1&&live[0].name==='desk-pop'&&live[0].id===follows;
      const pairedRocket=name==='rocket-report'&&typeof follows==='string'&&follows.endsWith('-flight')&&id===follows.slice(0,-7)+'-report'&&lastRocketFlight?.id===follows&&now-lastRocketFlight.at<=3000&&live.every(v=>v.name==='rocket-flight'&&v.id===follows);
      const pairedFloor=name==='desk-pop-casing'&&typeof follows==='string'&&follows.endsWith('-flash')&&
        id===follows.slice(0,-6)+'-floor'&&seen.has('desk-pop|'+follows)&&
        live.every(v=>(v.name==='desk-pop'&&v.id===follows)||(v.name==='desk-pop-impact'&&v.id===follows.slice(0,-6)+'-trim'));
      if(name==='desk-pop-casing'&&follows&&!pairedFloor)return note('coalesced');
      const paired=pairedTrim||pairedRocket||pairedFloor;
      // Consecutive pen contacts form one bounded visual phrase; they may
      // follow each other quickly, but cannot interrupt another decoration.
      const penPhrase=name==='pen-tap' && last.get('decoration')===last.get('pen-decoration') &&
        now-(last.get('pen-decoration')??-Infinity)<200 && live.every(voice=>voice.name==='pen-tap');
      if(name==='rocket-report'&&follows&&!pairedRocket)return note('coalesced');
      if(pairedRocket){lastRocketFlight=null;if(live.length)cancelVoices(true,follows,true);}
      if (!paired&&!penPhrase&&(live.length||now-(last.get('decoration')??-Infinity)<230)) return note('coalesced');
    }
    if (name==='intake'||name==='scanner'||category==='roles') cancelDecorative();
    const cast = cueCast(name,category,character);
    const bufferKey = name+'/'+cast+'/'+variant+'/'+acoustics.key;
    let source, pan, gate;
    try {
      let buffer = buffers.get(bufferKey);
      if (!buffer) {
        const {samples,sampleRate} = synthesizeCue(name,{variant,character:cast,room,desk,tube});
        buffer = ctx.createBuffer(1,samples.length,sampleRate); buffer.copyToChannel(samples,0);
        if(buffers.size>=MAX_ACOUSTIC_BUFFERS)buffers.delete(buffers.keys().next().value);
      }else buffers.delete(bufferKey);
      buffers.set(bufferKey,buffer);
      source = ctx.createBufferSource(); pan = ctx.createStereoPanner(); gate = ctx.createGain();
      const variation=takeVariation(name,id,token);
      const appliedLevel=Math.min(1,level*variation.gain*fatigue.gain);
      const start = ctx.currentTime; source.buffer = buffer; gate.gain.value=appliedLevel;
      if(source.detune&&variation.cents)source.detune.value=variation.cents;
      pan.pan.setValueAtTime(row.pan,start);
      if (routeStops) {
        const total=routeStops.at(-1).distance;
        if(easedTravel){
          // Sample the same distance profile as the painted carrier, including vertices.
          const fractions=new Set(routeStops.map(point=>point.distance/total));
          for(let i=1;i<32;i++)fractions.add(i/32);
          let index=1;
          for(const fraction of [...fractions].sort((a,b)=>a-b)){
            if(!fraction)continue;
            while(index<routeStops.length-1&&fraction*total>routeStops[index].distance)index++;
            const a=routeStops[index-1],b=routeStops[index];
            const u=Math.min(1,Math.max(0,(fraction*total-a.distance)/(b.distance-a.distance)));
            pan.pan.linearRampToValueAtTime(a.pan+(b.pan-a.pan)*u,start+buffer.duration*travelTime(fraction));
          }
        }else for (const {distance,pan:waypoint} of routeStops.slice(1)) {
          pan.pan.linearRampToValueAtTime(waypoint,start + distance/total*buffer.duration);
        }
      } else {
        pan.pan.linearRampToValueAtTime(row.endPan,start+buffer.duration);
      }
      source.connect(pan); pan.connect(gate); gate.connect(buses.get(weather ? weatherBus(category) : category));
      const voice = {id,name,source,gate,level:appliedLevel,decorative:optional,until:now+buffer.duration*1000,cleanup() {
        active.delete(voice); releasing.delete(voice); source.onended = null;
        source.disconnect(); pan.disconnect(); gate.disconnect();
      }};
      source.onended = voice.cleanup;
      source.start(start); active.add(voice); last.set(cohort,now);
      if(name==='rocket-flight')lastRocketFlight={id,at:now};
      if(optional){last.set('decoration',now);if(name==='pen-tap')last.set('pen-decoration',now);optionalCount++;}
      addTrace({...row, appliedIntensity:appliedLevel,pitchCents:variation.cents,scheduledMs:clock(), audioTime:start, disposition:'played'});
      return true;
    } catch (error) {
      if (source) source.onended = null;
      source?.disconnect(); pan?.disconnect(); gate?.disconnect();
      fail(error);
      return note('unavailable');
    }
  }
  function createCaptureStream() {
    if (!ctx || !wanted || ctx.state !== 'running') return null;
    const sink = ctx.createMediaStreamDestination(), mixOutput = output;
    mixOutput.connect(sink);
    const capture = {stream:sink.stream, release() {
      if (!captures.delete(capture)) return;
      mixOutput.disconnect(sink);
      for (const track of sink.stream.getTracks()) track.stop();
    }};
    captures.add(capture);
    return capture;
  }
  return {get enabled(){return wanted;}, setEnabled, setGain, cue, cancel, cancelDecorative, cancelByPrefix, reset, createCaptureStream, subscribe, snapshot,setAmbientRoom,setWeather,
    dispose(){if(disposed)return;disposed=true;++revision;wanted=false;discardGraph();notify();listeners.clear();seen.clear();last.clear();},
    setPaused(value){paused=!!value;if(paused)cancel();notify();}, setHidden(value){hidden=!!value;if(hidden)cancel();notify();},
    weatherState:()=>weatherVoice?{kind:weatherVoice.kind,level:weatherVoice.level}:null,
    trace:()=>log.map(row=>({...row}))};
}
