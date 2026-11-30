import test from 'node:test';
import assert from 'node:assert/strict';
import {DAY_LENGTH_MS,START_HOUR,lightAt,sunGeometry,weatherAt,weatherChoices,ROOM_EVENTS,skyTrafficGeometry,createAtmosphereDirector,synthesizeWeatherBed} from './atmosphere.mjs';
import {createWorkshopSound} from './sound.js';

test('daylight transitions continuously, warms at sunset and returns to night',()=>{
 const day=lightAt(13),dusk=lightAt(18.25),night=lightAt(23);
 assert.equal(day.label,'Afternoon');assert.equal(dusk.label,'Golden hour');assert.equal(night.label,'Night');
 assert.ok(dusk.rgb[0]>dusk.rgb[2]&&dusk.warmth>.8);
 assert.ok(night.rgb[0]<night.rgb[2]&&night.night>.8);
 assert.deepEqual(lightAt(0),lightAt(24));
 for(let h=0;h<24;h+=.01)assert.ok(lightAt(h).rgb.every(x=>Number.isFinite(x)&&x>0&&x<=1));
 for(const room of Object.keys(ROOM_EVENTS)){
  const morning=sunGeometry(lightAt(7,room),room),noon=sunGeometry(lightAt(12,room),room),evening=sunGeometry(lightAt(18.25,room),room);
  assert.ok(morning.x<noon.x&&noon.x<evening.x);
  assert.ok(noon.y<morning.y&&noon.y<evening.y);
  assert.ok(evening.visibility>0&&sunGeometry(lightAt(23,room),room).visibility===0);
 }
});
test('accelerated day and local-clock selection do not depend on task state',()=>{
 const d=createAtmosphereDirector({random:()=>.5});
 let f=d.step({room:'bright'});
 assert.equal(f.light.hour,START_HOUR);
 for(let i=0;i<18;i++)f=d.step({room:'bright',dt:60000});
 assert.equal(f.elapsed,DAY_LENGTH_MS);assert.ok(Math.abs(f.light.hour-START_HOUR)<1e-6);
 d.setPreview({time:'local'});assert.equal(d.step({room:'bright',localHour:17.5}).light.hour,17.5);
 d.setPreview({time:'dusk'});assert.equal(d.step({room:'bright'}).light.hour,18.25);
 assert.equal(d.step({room:'bright',dt:50000,enabled:false}),null);
 assert.equal(d.step({room:'bright'}).elapsed,DAY_LENGTH_MS);
});
test('weather presets are room scoped with bounded gradual episode strength',()=>{
 assert.deepEqual(weatherChoices('observatory'),['auto','clear','cloudy']);
 assert.equal(weatherAt(0,'observatory',{preview:'snow'}).kind,'clear');
 assert.equal(weatherAt(0,'bright',{preview:'rainbow',light:lightAt(23)}).rainbow,0);
 assert.equal(weatherAt(0,'bright',{preview:'rainbow'}).kind,'rainbow');
 assert.ok(weatherAt(0,'bright',{preview:'rain'}).strength>.5);
 for(let t=0;t<900000;t+=1000){const f=weatherAt(t,'bright');assert.ok(f.strength>=0&&f.strength<=1&&f.coverage>=0&&f.coverage<=1);}
});
test('storm emits one quiet thunder cue and no replay after suspend',()=>{
 const d=createAtmosphereDirector({random:()=>.5});d.step({room:'bright'});d.setPreview({weather:'storm'});
 let count=0,max=0;
 for(let i=0;i<300;i++){const f=d.step({room:'bright',dt:32});count+=f.cues.filter(c=>c.name==='weather-thunder').length;max=Math.max(max,f.weather.lightning);}
 assert.equal(count,1);assert.ok(max>0&&max<.85);
 d.suspend();assert.equal(d.step({room:'bright',dt:32}).cues.length,0);
});
test('eight room-exclusive events are scoped, interruptible, and do not mutate work state',()=>{
 for(const [room,events]of Object.entries(ROOM_EVENTS)){
  const d=createAtmosphereDirector({random:()=>.5});
  d.step({room,eventEligible:true});d.setPreview({weather:'clear'});
  assert.equal(d.requestEvent('bogus'),false);
  for(const event of events){
   assert.equal(d.requestEvent(event.id),true);
   let f=d.step({room,dt:60,eventEligible:true});
   assert.equal(f.event.id,event.id);assert.ok(f.event.progress>=0);
   assert.equal(d.step({room,eventEligible:false}).event,null);
  }
 }
 const d=createAtmosphereDirector({random:()=>0});d.step({room:'bright',eventEligible:true});d.setPreview({weather:'clear'});
 const f=d.step({room:'bright',eventEligible:true,dt:43000});assert.equal(f.event.id,'balloon');
 assert.equal(d.step({room:'study',eventEligible:true,dt:1}).event,null);
});
test('weather sound beds are deterministic bounded original PCM with continuous rain and faded wind/snow',()=>{
 const beds=['rain','snow','wind'].map(kind=>synthesizeWeatherBed(kind));
 for(const [index,samples] of beds.entries()){
  assert.equal(samples.length,144000);if(index!==0){assert.equal(samples[0],0);assert.equal(samples.at(-1),0);}
  assert.ok(samples.every(x=>Number.isFinite(x)&&Math.abs(x)<.55));
  assert.ok(samples.some(x=>Math.abs(x)>.01));
 }
 assert.notDeepEqual(beds[0],beds[1]);
 assert.deepEqual(beds[0],synthesizeWeatherBed('rain'));
});
test('weather bed honors sound opt-in, mute, pause, hidden and context disposal',async()=>{
 const sources=[],gains=[];
 const parameter=()=>({value:1,setTargetAtTime(v){this.value=v;}});
 const node=()=>({connect(){},disconnect(){}});
 const ctx={state:'running',currentTime:1,destination:node(),createWaveShaper:node,
  createGain(){const g={...node(),gain:parameter()};gains.push(g);return g;},
  createStereoPanner:node,
  createDynamicsCompressor:()=>Object.fromEntries([...Object.entries(node()),...['threshold','knee','ratio','attack','release'].map(k=>[k,parameter()])]),
  createBuffer:(_,frames,rate)=>({duration:frames/rate,copyToChannel(){}}),
  createBufferSource(){const s={...node(),start(){this.started=true;},stop(){this.stopped=true;}};sources.push(s);return s;},
  close(){this.state='closed';return Promise.resolve();}
 };
 const sound=createWorkshopSound({contextFactory:()=>ctx});
 assert.equal(sound.setWeather('rain',.8),false);assert.equal(sources.length,0);
 await sound.setEnabled(true);assert.equal(sound.setWeather('rain',.8),true);
 assert.equal(sound.weatherState().kind,'rain');assert.equal(sound.weatherState().level,.8*.18);assert.equal(sources.length,1);
 sound.reset(1,{preserveWeather:true});assert.equal(sound.weatherState().kind,'rain');assert.equal(sources.length,1);assert.equal(sources[0].stopped,undefined);
 sound.setWeather('rain',.6);assert.equal(sources.length,1);
 sound.setWeather('snow',.7);assert.equal(sources.length,2);assert.equal(sources[0].stopped,true);
 sound.setPaused(true);assert.equal(sound.weatherState(),null);assert.equal(sources[1].stopped,true);
 sound.setPaused(false);sound.setWeather('wind',.7);
 sound.setHidden(true);assert.equal(sound.weatherState(),null);assert.equal(sources[2].stopped,true);
 sound.setHidden(false);sound.setWeather('rain',.8);
 await sound.setEnabled(false);assert.equal(sound.weatherState(),null);assert.equal(sources[3].stopped,true);
 sound.dispose();assert.equal(sound.setWeather('rain',1),false);
});

test('rain maintains energy across loop seam and storm-to-rain boundary',()=>{
 const samples=synthesizeWeatherBed('rain'),rms=a=>Math.sqrt(a.reduce((s,v)=>s+v*v,0)/a.length);
 const steady=rms(samples.subarray(12000,16000));
 for(const slice of [samples.subarray(0,1200),samples.subarray(samples.length-1200)])assert.ok(rms(slice)>.75*steady);
 let prior=null,found=false;
 for(let t=0;t<1000000;t+=20){
  const f=weatherAt(t,'bright');
  if(prior?.kind==='storm'&&f.kind==='rain'){
   assert.ok(prior.soundStrength>.95&&f.soundStrength>.95);
   assert.equal(prior.strength,prior.soundStrength);
   assert.equal(f.strength,f.soundStrength);
   found=true;break;
  }
  prior=f;
 }
 assert.ok(found);
});

test('unrelated weather breaks still fade precipitation to and from dry weather',()=>{
 const at=time=>weatherAt(time,'bright');
 for(const time of [80000,245000,480000,491000,756000]){
  assert.equal(at(time).strength,0,at(time).kind);
 }
 assert.ok(at(80000).coverage>.5);
 assert.equal(at(491000).coverage,0);
 assert.equal(at(375000).kind,'snow');
 assert.equal(at(375000).strength,0);
 assert.ok(at(390000).strength>.6);
 assert.ok(at(479900).strength<.01);
 assert.ok(at(755900).strength<.01);
});

test('sky routes lead the flock in the travel direction and aircraft show depth',()=>{
 const extent=[585,0,951,333];
 for(let variant=0;variant<6;variant++){
  const a=skyTrafficGeometry('birds',variant,.3,extent),b=skyTrafficGeometry('birds',variant,.7,extent);
  const angle=Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI;
  assert.ok(Math.abs(Math.sin((angle-a.angle)*Math.PI/180))<1e-9 && Math.cos((angle-a.angle)*Math.PI/180)>.999);
  assert.equal(b.x>a.x,variant%2===0);
 }
 for(const variant of [4,5]){
  const a=skyTrafficGeometry('airplane',variant,.2,extent),b=skyTrafficGeometry('airplane',variant,.8,extent);
  assert.ok(a.headOn&&b.headOn);assert.equal(b.scale>a.scale,variant===4);
 }
 assert.ok(!ROOM_EVENTS.observatory.some(e=>['birds','solo-bird','airplane'].includes(e.id)));
});
