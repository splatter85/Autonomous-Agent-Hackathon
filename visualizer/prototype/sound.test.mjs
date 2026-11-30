import test from 'node:test';
import assert from 'node:assert/strict';
import {createWorkshopSound, SOUND_CUES, SOUND_GAINS, synthesizeCue} from './sound.js';
import {createIdlePerformance} from './c18-idle.mjs';
import {pixelContact} from './motion.js';

function rms(samples) { return Math.sqrt(samples.reduce((sum,x)=>sum+x*x,0)/samples.length); }
function mockAudio({initialState = 'running', resume} = {}) {
  let clock = 10, contexts = 0;
  const sources=[], panners=[], shapers=[];
  const parameter=()=>({value:1,setValueAtTime(value){this.value=value;},ramps:[],linearRampToValueAtTime(value,at){this.value=value;this.ramps.push({value,at});},cancelScheduledValues(){},setTargetAtTime(value){this.value=value;}});
  const node=()=>({connect(destination){this.connectedTo=destination;},disconnect(){}});
  const ctx={state:initialState,currentTime:1,destination:node(),createWaveShaper(){const n=node();shapers.push(n);return n;},
    createGain:()=>({...node(),gain:parameter()}),
    createStereoPanner(){const panner={...node(),pan:parameter()};panners.push(panner);return panner;},
    createDynamicsCompressor:()=>Object.fromEntries([...Object.entries(node()),...['threshold','knee','ratio','attack','release'].map(k=>[k,parameter()])]),
    createBuffer:(_,frames,rate)=>({duration:frames/rate,copyToChannel(){}}),
    createBufferSource(){const source={...node(),start(t){this.startTime=t;},stop(t){this.stopTime=t;}};sources.push(source);return source;},
    async resume(){if(resume)await resume();this.state='running';},
    createMediaStreamDestination:()=>({...node(),stream:{getTracks:()=>[]}})};
  const sound=createWorkshopSound({contextFactory:()=>{contexts++;return ctx;},clock:()=>clock});
  const event=(name,id,extra={})=>sound.cue(name,{epoch:0,id,...extra});
  return {sound,event,ctx,sources,panners,shapers,advance:ms=>clock+=ms,contexts:()=>contexts};
}

test('every published recipe has repeatable finite PCM, edge fades, and distinct alternate takes',()=>{
  for(const name of SOUND_CUES){
    const {samples}=synthesizeCue(name), other=synthesizeCue(name,{variant:1}).samples;
    assert.deepEqual(samples,synthesizeCue(name).samples,name);
    assert.notDeepEqual(samples,other,name); assert.ok(rms(samples)>.012,name);
    assert.ok(samples.every(x=>Number.isFinite(x)&&Math.abs(x)<.81),name);
    assert.equal(Math.abs(samples[0]),0,name);assert.ok(Math.abs(samples.at(-1))<.003,name);
  }
});
test('robot movement is half its previous signal while voice recipes retain their levels',()=>{
  for(const [name,previous,factor] of [
    ['servo',.08556459384308182,.5], ['joint-check',.02567864734714782,.5],
    ['thought',.12086248928245569,1], ['hum',.09983009296161566,1]
  ]) assert.ok(Math.abs(rms(synthesizeCue(name).samples)-previous*factor)<1e-8,name);
});
test('the stronger report remains bounded across rooms and routes through the unchanged output ceiling',async()=>{
  const baselineBrightRms=.013220885118239881;
  for(const room of ['bright','study','observatory','conservatory'])for(let variant=0;variant<4;variant++){
    const report=synthesizeCue('desk-pop',{room,variant}).samples;
    const grit=synthesizeCue('desk-pop-impact',{room,variant}).samples;
    assert.ok(20*Math.log10(rms(report)/baselineBrightRms)>14.5,room);
    assert.ok(rms(report)>4*rms(grit),room);
    assert.ok(Math.max(...report.map(Math.abs))<.70,room);
  }
  const {sound,event,sources,ctx,shapers}=mockAudio();
  await sound.setEnabled(true);
  sound.setGain('master',1);sound.setGain('foley',1);
  assert.ok(event('desk-pop','report',{decorative:true}));
  const shaper=shapers[0];
  assert.ok(Math.max(...shaper.curve.map(Math.abs))<=.891);
  assert.equal(shaper.connectedTo,ctx.destination);
  let output=sources[0];
  while(output!==shaper&&output.connectedTo)output=output.connectedTo;
  assert.equal(output,shaper,'the louder report does not bypass the shared limiter/output');
  sound.setGain('foley',0);assert.equal(event('desk-pop','muted-report',{decorative:true}),false);
  assert.equal(sound.trace().at(-1).disposition,'muted');
});
test('the offscreen aftermath can overlap only its own active report in a fast rehearsal',async()=>{
  const {sound,event,advance,sources}=mockAudio();await sound.setEnabled(true);
  assert.equal(event('desk-pop','one-flash',{decorative:true}),true);advance(65);
  assert.equal(event('desk-pop-impact','wrong-trim',{follows:'other-flash'}),false);
  assert.equal(event('desk-pop-impact','one-trim',{follows:'one-flash',reduced:true}),false);
  assert.equal(event('desk-pop-impact','one-trim',{follows:'one-flash'}),false,'a suppressed contact is consumed');
  assert.equal(event('desk-pop-impact','one-painted-trim',{follows:'one-flash'}),true);
  assert.equal(event('popper','foreign',{follows:'one-flash'}),false);
  assert.equal(sound.snapshot().active,2);sound.cancelByPrefix('one-');
  assert.equal(sound.snapshot().active,0);assert.ok(sources.every(s=>s.stopTime>1));
  assert.equal(event('desk-pop-impact','after-cut',{follows:'one-flash'}),false);
});

test('voice recipes differentiate the cast and Continuity stays over 8 dB below Director',()=>{
  const spectra=new Set(['pixel','nexus','atlas','aureus'].map(character=>synthesizeCue('thought',{character}).samples[1677]));
  assert.equal(spectra.size,4);
  for(let variant=0;variant<4;variant++){
    const ratio=rms(synthesizeCue('continuity',{variant}).samples)/rms(synthesizeCue('director',{variant}).samples);
    assert.ok(20*Math.log10(ratio)<-8);
  }
});
test('the light floor clinks trail only their own decorative gag in a fast rehearsal',async()=>{
  const {sound,event,advance}=mockAudio();await sound.setEnabled(true);
  assert.equal(event('desk-pop-casing','no-floor',{follows:'no-flash',decorative:true}),false);
  assert.equal(event('desk-pop','cartoon-flash',{decorative:true}),true);
  advance(37);
  assert.equal(event('desk-pop-impact','cartoon-trim',{follows:'cartoon-flash',decorative:true}),true);
  advance(110);
  assert.equal(event('desk-pop-casing','cartoon-floor',{follows:'cartoon-flash',decorative:true}),true);
  assert.equal(event('desk-pop-casing','cartoon-floor',{follows:'cartoon-flash',decorative:true}),false);
  sound.cancelByPrefix('cartoon-');
  assert.equal(sound.snapshot().active,0);
  const {samples,sampleRate}=synthesizeCue('desk-pop-casing');
  const energy=(from,to)=>rms(samples.slice(Math.round(sampleRate*from),Math.round(sampleRate*to)));
  assert.ok(energy(0,.02)>energy(.078,.098)&&energy(.078,.098)>energy(.128,.148));
  assert.ok(energy(.078,.098)>3*energy(.06,.075));
});
test('silent on load and consumed muted/hidden/paused/old cues cannot replay',async()=>{
  const {sound,event,contexts,sources}=mockAudio();
  assert.equal(event('intake','a'),false);assert.equal(contexts(),0);assert.equal(sound.createCaptureStream(),null);
  await sound.setEnabled(true);assert.equal(event('intake','a'),false);assert.equal(event('intake','b'),true);
  sound.setPaused(true);assert.equal(sound.snapshot().active,0);assert.ok(sources[0].stopTime>1);
  assert.equal(event('impact','p'),false);sound.setPaused(false);assert.equal(event('impact','p'),false);
  sound.setHidden(true);assert.equal(event('pen','h'),false);sound.setHidden(false);assert.equal(event('pen','h'),false);
  sound.reset(1);assert.equal(event('intake','b'),false);assert.equal(event('intake','b',{epoch:1}),true);
  await sound.setEnabled(false);assert.equal(sound.snapshot().active,0);await sound.setEnabled(true);assert.equal(contexts(),1);
});
test('a visible idle gesture stays consumed after the recent-cue window advances',async()=>{
  const {sound,event}=mockAudio();
  const sent=[];
  const idle=createIdlePerformance({scene:{},onCue:cue=>{
    sent.push(cue);
    sound.cue(cue.cue,{...cue,epoch:0});
  }});
  const sample=time=>idle.sample({time,character:'pixel',scope:'one',eligible:true,quiet:true});
  sample(0);
  sample(22000);
  assert.equal(sent.length,1);
  assert.equal(sent[0].cue,'hum');
  assert.equal(sound.trace().at(-1).disposition,'muted');
  for(let i=0;i<2049;i++)event('paper','during-recline-'+i);
  assert.equal(sound.snapshot().rememberedCues,2048);
  await sound.setEnabled(true);
  sample(22010);
  sample(22100);
  sample(22240);
  assert.equal(sent.length,1,'per-episode producer flag survives audio-cache eviction');
  assert.equal(sound.snapshot().active,0);
  assert.equal(event('paper','during-recline-2048'),false,'recent suppressed cue remains consumed');
  assert.equal(event('hum',sent[0].id),true,'the old entry really left the consumer window');
  sound.reset(1);
  assert.equal(sound.snapshot().rememberedCues,0);
  assert.equal(event('hum',sent[0].id),false,'old epochs always lose even after eviction');
  sound.dispose();
  const trace=sound.trace();
  assert.equal(sound.cue('pen',{id:'late',epoch:1}),false);
  assert.deepEqual(sound.trace(),trace);
  assert.equal(sound.snapshot().rememberedCues,0);
});

test('role bursts coalesce separately, reduced playback drops decorative bursts and rate-limits both roles',async()=>{
  const {sound,event,advance}=mockAudio();await sound.setEnabled(true);
  assert.equal(event('director','a'),true);assert.equal(event('director','b'),false);assert.equal(event('continuity','a'),true);
  advance(1201);assert.equal(event('director','c'),true);
  assert.equal(event('printer','print',{reduced:true}),false);assert.equal(event('director','r',{reduced:true}),true);
  assert.equal(event('continuity','r',{reduced:true}),false);advance(851);assert.equal(event('continuity','s',{reduced:true}),true);
});
test('an in-flight gesture unlock cannot override mute; rejection returns a usable muted state',async()=>{
  let release;const wait=new Promise(resolve=>release=resolve);const a=mockAudio({initialState:'suspended',resume:()=>wait});
  const pending=a.sound.setEnabled(true);await a.sound.setEnabled(false);release();assert.equal(await pending,false);assert.equal(a.event('paper','i'),false);
  const b=mockAudio({initialState:'suspended',resume:()=>{throw new DOMException('Denied','NotAllowedError');}});
  assert.equal(await b.sound.setEnabled(true),false);assert.equal(b.sound.snapshot().failure,'NotAllowedError');assert.equal(b.sound.enabled,false);
});
test('scene panning clamps, gains are bounded, voices detach and repeat takes reuse buffers',async()=>{
  const {sound,event,sources}=mockAudio();await sound.setEnabled(true);
  assert.deepEqual(sound.snapshot().gains,SOUND_GAINS);sound.setGain('master',3);sound.setGain('roles',NaN);assert.equal(sound.snapshot().gains.master,1);
  event('outlet','route',{x:1300,endX:1700});const [row]=sound.trace();assert.ok(row.endPan>row.pan&&row.endPan<1);assert.equal(row.disposition,'played');
  sources[0].onended();assert.equal(sound.snapshot().active,0);const sink=sound.createCaptureStream();sink.release();sink.release();
  for(let i=0;i<20;i++){event('paper','p'+i);sources.at(-1).onended();}assert.ok(sound.snapshot().cached<=5);
});

test('weather gain starts at half its previous mix and trims beds and cues without affecting other sounds',async()=>{
  const {sound,event,sources,advance}=mockAudio();
  await sound.setEnabled(true);
  assert.equal(sound.snapshot().gains.weather,.5);
  assert.equal(sound.setWeather('rain',.8),true);
  const rain=sources.at(-1);
  const weatherMachinery=rain.connectedTo.connectedTo;
  assert.equal(weatherMachinery.gain.value,.5);
  assert.equal(weatherMachinery.connectedTo.gain.value,SOUND_GAINS.machinery);
  assert.equal(event('weather-thunder','storm'),true);
  assert.equal(sources.at(-1).connectedTo.connectedTo.connectedTo,weatherMachinery);
  sources.at(-1).onended();
  advance(8200);
  assert.equal(event('weather-birds','flock'),true);
  const weatherFoley=sources.at(-1).connectedTo.connectedTo.connectedTo;
  assert.equal(weatherFoley.gain.value,.5);
  assert.equal(weatherFoley.connectedTo.gain.value,SOUND_GAINS.foley);
  assert.equal(event('paper','page'),true);
  assert.equal(sources.at(-1).connectedTo.connectedTo.connectedTo,weatherFoley.connectedTo);
  sound.setGain('weather',0);
  assert.deepEqual([weatherMachinery.gain.value,weatherFoley.gain.value],[0,0]);
  assert.equal(event('weather-thunder','later-storm'),false);
  assert.equal(sound.trace().at(-1).disposition,'muted');
  assert.equal(event('printer','printed-page'),true);
  assert.equal(sources.at(-1).connectedTo.connectedTo.connectedTo,weatherMachinery.connectedTo);
  sound.setGain('weather',1);
  assert.deepEqual([weatherMachinery.gain.value,weatherFoley.gain.value],[1,1]);
  assert.equal(rain.stopTime,undefined,'volume changes keep the existing bed');
});

test('desk contacts share the quiet budget, retain surface acoustics and yield to work',async()=>{
 const {sound,event,advance,sources}=mockAudio();
 assert.equal(event('top-contact','before-enable'),false);
 await sound.setEnabled(true);
 const material={desk:'slate',room:'study',x:610,intensity:.45};
 assert.equal(event('top-contact','drop',material),true);
 let row=sound.trace().at(-1);
 assert.deepEqual([row.decorative,row.material,row.room,row.pan<0],[true,'slate','study',true]);
 assert.equal(event('top-contact','drop',material),false);
 sources.at(-1).onended();
 advance(400);
 assert.equal(event('keepsake-contact','too-early',material),false);
 assert.equal(sound.trace().at(-1).disposition,'coalesced');
 advance(400);
 assert.equal(event('keepsake-contact','stow',{...material,desk:'maple'}),true);
 assert.equal(sound.trace().at(-1).material,'maple');
 sources.at(-1).onended();
 advance(800);
 assert.equal(event('joint-check','flex',{...material,character:'atlas'}),true);
 row=sound.trace().at(-1);
 assert.deepEqual([row.decorative,row.robotId,row.material,row.room],[true,'atlas',null,'study']);
 const jointVoice=sources.at(-1);
 assert.equal(event('scanner','intake'),true);
 assert.ok(jointVoice.stopTime>0);
 advance(900);
 assert.equal(event('joint-check','motion-reduced',{reduced:true}),false);
 assert.equal(sound.trace().at(-1).disposition,'reduced');
});

test('quiet squeeze has cast-specific PCM, one occurrence, room response and work cancellation',async()=>{
 const casts=['pixel','nexus','atlas','aureus'];
 const signatures=casts.map(character=>synthesizeCue('duck-squeak',{character}).samples);
 for(let i=1;i<signatures.length;i++)assert.notDeepEqual(signatures[0],signatures[i]);
 assert.notDeepEqual(synthesizeCue('duck-squeak',{room:'study'}).samples,synthesizeCue('duck-squeak',{room:'conservatory'}).samples);
 const {sound,event,sources,advance}=mockAudio();await sound.setEnabled(true);
 assert.equal(event('duck-squeak','squeeze-1',{character:'atlas',x:940,intensity:.45}),true);
 assert.equal(event('duck-squeak','squeeze-1',{character:'atlas'}),false);
 assert.equal(sound.trace().at(-1).robotId,'atlas');
 const voice=sources.at(-1);assert.equal(event('scanner','new-work'),true);assert.ok(voice.stopTime>0);
 advance(900);sound.setHidden(true);assert.equal(event('duck-squeak','hidden'),false);
 sound.setHidden(false);assert.equal(event('duck-squeak','hidden'),false);
 assert.equal(event('duck-squeak','reduced',{reduced:true}),false);
});

test('story contacts use effects gain, position and cancelable occurrence identity; Bell keeps its own voice',async()=>{
  const {sound,event,advance,sources}=mockAudio();
  const names=['office-lighter','office-drag','office-boss','office-extinguish'];
  const categories=['foley','foley','robot','foley'];
  for (const character of ['nexus','atlas','aureus']) {
    assert.deepEqual(synthesizeCue('office-boss',{character}).samples,synthesizeCue('office-boss',{character:'pixel'}).samples);
  }
  await sound.setEnabled(true);
  for (const [i,name] of names.entries()){
    advance(1600);
    const id='office-story-one-'+i;
    const x=i===2?1050:650;
    assert.equal(event(name,id,{x,character:'atlas'}),true);
    const row=sound.trace().at(-1);
    assert.deepEqual([row.category,row.robotId,row.decorative],[categories[i],i===2?'bell':'atlas',true]);
    assert.equal(row.pan,(x-768)/768);
    assert.equal(event(name,id),false);
    const voice=sources.at(-1);
    sound.cancelByPrefix('office-story-one-');
    assert.ok(voice.stopTime>0);
    assert.equal(sound.snapshot().active,0);
    voice.onended();
  }
  sound.setGain('robot',0);
  assert.equal(event('office-boss','quiet-boss'),false);
  assert.equal(sound.trace().at(-1).disposition,'muted');
  sound.setGain('robot',1);sound.setHidden(true);
  assert.equal(event('office-drag','hidden-draw'),false);sound.setHidden(false);
  assert.equal(event('office-drag','hidden-draw'),false);
  assert.equal(event('office-lighter','reduced-strike',{reduced:true}),false);
  assert.equal(sound.trace().at(-1).disposition,'reduced');
  advance(1800);
  assert.equal(event('office-drag','later-draw'),true);
  const interrupted=sources.at(-1);
  assert.equal(event('intake','new-work'),true);
  assert.ok(interrupted.stopTime>0);
});

test('travel panning follows registered waypoints by cumulative distance',async()=>{
  const {sound,event,ctx,panners}=mockAudio();
  await sound.setEnabled(true);
  assert.equal(event('intake','route',{travelRoute:[[100,0],[100,30],[140,30],[140,60]]}),true);
  const ramps=panners.at(-1).pan.ramps;
  assert.deepEqual(ramps.map(({value})=>value),[100,140,140].map(x=>(x-768)/768));
  for (const [index,fraction] of [.3,.7,1].entries()) {
    assert.ok(Math.abs(ramps[index].at-(ctx.currentTime+1.63*fraction))<1e-9);
  }
});

test('failure midway through building the graph closes it and a second gesture builds a complete graph',async()=>{
  const first=mockAudio().ctx,second=mockAudio().ctx;
  let closed=0,created=0;
  first.createWaveShaper=()=>{throw new DOMException('Unavailable output','InvalidStateError');};
  first.close=async()=>{closed++;};
  const sound=createWorkshopSound({contextFactory:()=>++created===1?first:second,clock:()=>0});
  assert.equal(await sound.setEnabled(true),false);assert.equal(closed,1);assert.equal(sound.snapshot().context,'unopened');
  assert.equal(await sound.setEnabled(true),true);assert.equal(created,2);assert.equal(sound.snapshot().failure,'');
  assert.equal(sound.cue('pen',{id:'retry',epoch:0}),true);assert.ok(sound.createCaptureStream());
});

test('late playback failure publishes a retryable status, disposes the graph and consumes the failed event',async()=>{
  const first=mockAudio().ctx, next=mockAudio().ctx, statuses=[];
  let builds=0, closures=0, trackStops=0;
  first.close=async()=>{closures++;first.state='closed';};
  first.createMediaStreamDestination=()=>({stream:{getTracks:()=>[{stop(){trackStops++;}}]}});
  const sound=createWorkshopSound({contextFactory:()=>++builds===1?first:next});
  const unsubscribe=sound.subscribe(state=>statuses.push([state.enabled,state.context,state.failure]));
  assert.deepEqual(statuses,[[false,'unopened','']]);
  await sound.setEnabled(true);
  assert.equal(sound.cue('pen',{id:'before',epoch:0}),true);
  const recording=sound.createCaptureStream();
  first.createStereoPanner=()=>{throw new DOMException('Device unavailable','NotSupportedError');};
  assert.equal(sound.cue('paper',{id:'failed',epoch:0}),false);
  assert.deepEqual(statuses.at(-1),[false,'unopened','NotSupportedError']);
  assert.equal(closures,1);assert.equal(sound.snapshot().cached,0);assert.equal(sound.snapshot().active,0);
  assert.equal(trackStops,1);recording.release();assert.equal(trackStops,1);
  assert.equal(sound.trace().at(-1).disposition,'unavailable');
  assert.equal(await sound.setEnabled(true),true);assert.equal(builds,2);
  assert.deepEqual(statuses.at(-1),[true,'running','']);
  assert.equal(sound.cue('paper',{id:'failed',epoch:0}),false);
  assert.equal(sound.cue('paper',{id:'fresh',epoch:0}),true);
  unsubscribe();await sound.setEnabled(false);assert.deepEqual(statuses.at(-1),[true,'running','']);
});

test('temporary interruptions, restored output and terminal closure update subscribers without replay',async()=>{
  const output=mockAudio(),first=output.ctx,replacement=mockAudio().ctx,events=new EventTarget(),statuses=[];
  first.addEventListener=events.addEventListener.bind(events);
  first.removeEventListener=events.removeEventListener.bind(events);
  const transition=state=>{first.state=state;events.dispatchEvent(new Event('statechange'));};
  let builds=0;
  const sound=createWorkshopSound({contextFactory:()=>++builds===1?first:replacement});
  sound.subscribe(state=>statuses.push([state.enabled,state.context,state.failure]));
  await sound.setEnabled(true);
  assert.equal(sound.cue('pen',{id:'first',epoch:0}),true);
  sound.setPaused(true);assert.equal(typeof output.sources[0].onended,'function');
  transition('interrupted');
  assert.deepEqual(statuses.at(-1),[true,'interrupted','']);assert.equal(sound.snapshot().active,0);
  assert.equal(output.sources[0].onended,null);sound.setPaused(false);
  assert.equal(sound.cue('paper',{id:'during',epoch:0}),false);
  transition('running');assert.deepEqual(statuses.at(-1),[true,'running','']);
  assert.equal(sound.cue('paper',{id:'during',epoch:0}),false);
  transition('closed');assert.deepEqual(statuses.at(-1),[false,'unopened','InvalidStateError']);
  assert.equal(await sound.setEnabled(true),true);assert.equal(builds,2);
  transition('closed');assert.deepEqual(statuses.at(-1),[true,'running','']);
  assert.equal(sound.cue('paper',{id:'fresh',epoch:0}),true);
});

test('quick pen contacts play as one quiet phrase and stop for other activity',async()=>{
  const {sound,event,advance,sources}=mockAudio();await sound.setEnabled(true);
  for(let i=0;i<15;i++) {
    assert.equal(event('pen-tap','burst-'+i),true,`contact ${i}`);
    advance(130);
    sources.at(-1).onended();
  }
  assert.equal(event('hum','other-decoration'),false);
  assert.equal(event('intake','work'),true);
  assert.equal(sound.snapshot().active,1);
  sound.setPaused(true);
  assert.equal(event('pen-tap','paused'),false);
  sound.setPaused(false);
  assert.equal(event('pen-tap','reduced',{reduced:true}),false);
  assert.equal(sound.trace().filter(row=>row.name==='pen-tap'&&row.disposition==='played').length,15);
});

test('sampled pen contacts remain audible on slow irregular frames',async()=>{
  for(const increments of [[1000/30],[40],[50],[60],[40,60,45,55],[60,41,59,44,56]]) {
    const {sound,advance,sources}=mockAudio();await sound.setEnabled(true);
    const started=new Map();
    const scene={deskPropsLayer:{},placeProp(){}};
    const idle=createIdlePerformance({scene,restingPen:{x:816,y:634,rotation:131},putPen(){},
      onCue:cue=>sound.cue(cue.cue,{...cue,epoch:0})});
    let time=0,i=0;
    while(time<=39000) {
      const sample=idle.sample({time,character:'pixel',scope:'test',eligible:true,quiet:true});
      if(sample) idle.updateContact(pixelContact(sample.pose,'right'),{});
      for(const source of sources) if(!started.has(source)) started.set(source,time);
      const step=increments[i++%increments.length];time+=step;advance(step);
      for(const [source,at] of started) if(source.onended && time-at>=source.buffer.duration*1000) source.onended();
    }
    const taps=sound.trace().filter(row=>row.name==='pen-tap');
    assert.equal(taps.length,15,`${increments}`);
    assert.ok(taps.every(row=>row.disposition==='played'),`${increments}: ${taps.map(row=>row.disposition)}`);
  }
});

test('interrupted sampled pen phrase yields to work and keeps unrelated foley quiet',async()=>{
  const {sound,event,advance,sources}=mockAudio();await sound.setEnabled(true);
  const started=new Map(),scene={deskPropsLayer:{},placeProp(){}};
  const idle=createIdlePerformance({scene,restingPen:{x:816,y:634,rotation:131},putPen(){},
    onCue:cue=>sound.cue(cue.cue,{...cue,epoch:0})});
  let time=0,i=0;const increments=[40,60,45,55];
  while(time<35000) {
    const sample=idle.sample({time,character:'pixel',scope:'test',eligible:true,quiet:true});
    if(sample) idle.updateContact(pixelContact(sample.pose,'right'),{});
    for(const source of sources) if(!started.has(source)) started.set(source,time);
    const step=increments[i++%increments.length];time+=step;advance(step);
    for(const [source,at] of started) if(source.onended && time-at>=source.buffer.duration*1000) source.onended();
  }
  const before=sound.trace().filter(row=>row.name==='pen-tap').length;
  assert.ok(before>0 && before<15);
  assert.equal(event('hum','unrelated'),false);
  idle.sample({time,character:'pixel',scope:'test',eligible:false,quiet:false});
  sound.cancelDecorative();
  assert.equal(event('intake','work'),true);
  for(let n=0;n<60;n++) {
    time+=50;advance(50);
    const sample=idle.sample({time,character:'pixel',scope:'test',eligible:false,quiet:false});
    if(sample) idle.updateContact(pixelContact(sample.pose,'right'),{});
  }
  assert.equal(sound.trace().filter(row=>row.name==='pen-tap').length,before);
  assert.equal(idle.ownsPen,false);
});

test('a replacement graph with the same panner failure stays unavailable on the retry gesture',async()=>{
  const first=mockAudio().ctx, second=mockAudio().ctx;
  const failPanner=()=>{throw new DOMException('Stereo output unavailable','NotSupportedError');};
  let builds=0;
  const sound=createWorkshopSound({contextFactory:()=>++builds===1?first:second});
  await sound.setEnabled(true);first.createStereoPanner=failPanner;second.createStereoPanner=failPanner;
  assert.equal(sound.cue('pen',{id:'fail',epoch:0}),false);
  assert.equal(await sound.setEnabled(true),false);
  assert.equal(builds,2);assert.equal(sound.enabled,false);assert.equal(sound.snapshot().failure,'NotSupportedError');
});

test('decorative contact cues use actual source position, occurrence identity and a shared quiet budget', async()=>{
  const {sound,event,advance,sources}=mockAudio();
  await sound.setEnabled(true);
  assert.equal(event('pen-tap','beat-1',{position:{x:832},at:2800,intensity:.46,robotId:'nexus'}),true);
  const row=sound.trace().at(-1);
  assert.ok(row.pan>0);assert.equal(row.intensity,.46);assert.equal(row.robotId,'nexus');
  assert.equal(row.sourceAt,2800);assert.equal(row.decorative,true);
  assert.equal(event('pen-tap','beat-1'),false);
  assert.equal(event('hum','overlap'),false);
  advance(290);
  assert.equal(event('pen-tap','beat-2'),true);
  assert.equal(event('nib','stroke'),true);
  sound.cancelDecorative();
  assert.equal(sound.snapshot().active,1);
  assert.equal(sources.at(-1).stopTime,undefined);
  advance(350);
  assert.equal(event('wake-alarm','wake-1',{reduced:true}),false);
  assert.equal(event('wake-alarm','wake-1'),false);
  assert.equal(event('fireworks','spark'),true);
  assert.equal(event('director','signal'),true);
  assert.equal(sources.at(-2).stopTime,1.013);
});


test('rocket report may replace only its own played whistle, and cannot revive a cancelled episode',async()=>{
  const {sound,event,advance,sources}=mockAudio();await sound.setEnabled(true);
  assert.ok(event('rocket-flight','r-flight',{decorative:true}));advance(140);
  assert.equal(event('rocket-report','foreign-report',{decorative:true,follows:'r-flight'}),false);
  assert.ok(event('rocket-report','r-report',{decorative:true,follows:'r-flight'}));
  assert.ok(sources[0].stopTime>1);assert.equal(sound.snapshot().active,1);
  sound.cancelByPrefix('r-');advance(3100);
  assert.ok(event('rocket-flight','cut-flight',{decorative:true}));advance(140);sound.cancelByPrefix('cut-');
  assert.equal(event('rocket-report','cut-report',{decorative:true,follows:'cut-flight'}),false);
  advance(3100);assert.ok(event('rocket-flight','slow-flight',{decorative:true}));advance(1000);
  assert.ok(event('rocket-report','slow-report',{decorative:true,follows:'slow-flight'}));
});
