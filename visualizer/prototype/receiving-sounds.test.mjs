import test from 'node:test';
import assert from 'node:assert/strict';
import {SOUND_CUES,synthesizeCue,createWorkshopSound} from './sound.js';

const steps=['bolt','reginald','tank','zip'].map(id=>'courier-'+id+'-step');
const feeds=['retro','industrial','smart'].map(id=>'feed-'+id);

function spectrum(name,variant){
  const {samples,sampleRate}=synthesizeCue(name,{variant});
  const mix=1-Math.exp(-2*Math.PI*170/sampleRate);
  let energy=0,lowEnergy=0,low=0,peak=0;
  for(const value of samples){
    low+=mix*(value-low);
    energy+=value*value;lowEnergy+=low*low;peak=Math.max(peak,Math.abs(value));
  }
  assert.ok(Number.isFinite(energy)&&energy>0);
  return {lowFraction:lowEnergy/energy,rms:Math.sqrt(energy/samples.length),peak};
}
test('four original footsteps retain contrasting mass and edge across four deterministic takes',()=>{
  for(let variant=0;variant<4;variant++){
    const [bolt,reginald,tank,zip]=steps.map(name=>spectrum(name,variant));
    assert.ok(tank.lowFraction>2*bolt.lowFraction);
    assert.ok(bolt.lowFraction>2*zip.lowFraction);
    assert.ok(reginald.rms<bolt.rms&&bolt.rms<tank.rms);
    assert.ok([bolt,reginald,tank,zip].every(take=>take.peak<.4));
  }
});
test('three intake feeds retain a rubber motor, pneumatic lock, and lighter confirmation tone',()=>{
  for(let variant=0;variant<4;variant++){
    const [retro,industrial,smart]=feeds.map(name=>spectrum(name,variant));
    assert.ok(retro.lowFraction>industrial.lowFraction&&industrial.lowFraction>smart.lowFraction);
    assert.ok(industrial.peak>smart.peak);
    assert.ok([retro,industrial,smart].every(take=>take.peak<.45&&take.rms>.015));
  }
});
test('every receiving cue uses its original mix bus, quiet admission and epoch/occurrence deduplication',()=>{
  const sound=createWorkshopSound({contextFactory(){throw Error('Muted cue should not create a graph');},clock:()=>10});
  for(const name of [...steps,...feeds]){
    assert.ok(SOUND_CUES.includes(name));
    const id='arrival-44/contact-1';
    assert.equal(sound.cue(name,{id,epoch:1}),false);
    assert.equal(sound.cue(name,{id,epoch:0,x:167}),false);
    const before=sound.trace().length;
    assert.equal(sound.cue(name,{id,epoch:0,x:167}),false);
    assert.equal(sound.trace().length,before);
    const event=sound.trace().at(-1);
    assert.deepEqual([event.name,event.category,event.decorative,event.disposition],[name,steps.includes(name)?'foley':'machinery',true,'muted']);
    assert.ok(event.pan<0);
  }
  sound.dispose();
});

test('canceling a receipt fades just its occurrences, including a nondecorative tube, and preserves unrelated voices',async()=>{
  const branch=()=>({connect(){},disconnect(){}});
  const param=()=>({value:1,setValueAtTime(){},linearRampToValueAtTime(){},cancelScheduledValues(){}});
  const sources=[];
  const ctx={
    state:'running',currentTime:1,destination:branch(),createWaveShaper:branch,
    createGain:()=>({...branch(),gain:param()}),createStereoPanner:()=>({...branch(),pan:param()}),
    createDynamicsCompressor:()=>({...branch(),threshold:param(),knee:param(),ratio:param(),attack:param(),release:param()}),
    createBuffer:(_channels,frames,rate)=>({duration:frames/rate,copyToChannel(){}}),
    createBufferSource(){const node={...branch(),start(){},stop(when){this.stopped=when;}};sources.push(node);return node;}
  };
  const sound=createWorkshopSound({contextFactory:()=>ctx,clock:()=>2500});
  await sound.setEnabled(true);
  assert.equal(sound.cue('intake',{id:'receiving-mail-40-tube',epoch:0}),true);
  assert.equal(sound.cue('printer',{id:'worker-18-print',epoch:0}),true);
  assert.equal(sound.cue('courier-zip-step',{id:'receiving-walk-41-step-1',epoch:0}),true);
  sound.cancelByPrefix('');sound.cancelByPrefix(null);
  assert.equal(sound.snapshot().active,3);
  sound.cancelByPrefix('receiving-');
  assert.equal(sound.snapshot().active,1);
  assert.ok(sources[0].stopped>ctx.currentTime&&sources[2].stopped>ctx.currentTime);
  assert.equal(sources[1].stopped,undefined);
  assert.equal(sound.cue('intake',{id:'receiving-mail-40-tube',epoch:0}),false);
  sound.cancelByPrefix('receiving-');
  assert.equal(sound.snapshot().active,1);
  sound.dispose();
});
