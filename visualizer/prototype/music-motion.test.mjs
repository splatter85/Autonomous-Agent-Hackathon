import test from 'node:test';
import assert from 'node:assert/strict';
import {createBassPulse,createMusicMeter} from './music-motion.mjs';

function observe(onsets,{level=.18,steady=0,offset=0}={}) {
  const pulse=createBassPulse(),peaks=[];
  let peak=0,when=0;
  for(let i=0;i<280;i++){
    const time=i/60,age=time-(onsets.findLast(t=>t<=time)??-4);
    const value=pulse.sample(time+offset, steady+level*Math.exp(-age*23));
    if(value>peak){peak=value;when=time;}
    if(peak&&value===0){peaks.push(when);peak=0;}
  }
  return peaks;
}
test('only repeated rising low-frequency attacks admit a nod on the audio clock',()=>{
  const hits=[.30,.80,1.43,1.84,2.52,3.06];
  const peaks=observe(hits);
  assert.equal(peaks.length,hits.length-1);
  for(let i=0;i<peaks.length;i++) assert.ok(peaks[i]-hits[i+1]>=.035&&peaks[i]-hits[i+1]<.09);
  assert.deepEqual(observe(hits,{offset:75}),peaks);
  assert.deepEqual(observe([],{steady:.31}),[]);
  assert.deepEqual(observe([.45]),[]);
  assert.deepEqual(observe(hits,{level:.001}),[]);
});
test('re-entry, invalid samples, interruption and rewind cannot replay a previous impulse',()=>{
  const pulse=createBassPulse();
  const tick=(time,energy)=>pulse.sample(time,energy);
  assert.equal(tick(1,0),0);tick(1.1,.15);tick(1.24,0);tick(1.38,0);tick(1.56,.15);
  assert.ok(tick(1.61,.1)>.9);
  assert.equal(tick(1.61,.1),tick(1.61,.1));
  assert.equal(pulse.reset(),0);assert.equal(tick(1.65,.12),0);
  assert.equal(tick(4,.15),0);assert.equal(tick(3.9,.15),0);
  assert.equal(tick(NaN,.25),0);assert.equal(tick(5,Infinity),0);
});
test('meter taps the music mix once, reads only bass bins, and releases the connection',()=>{
  let probe,connections=0,reads=0,low=-Infinity,high=-Infinity;
  const context={sampleRate:44100,currentTime:0,createAnalyser(){
    probe={frequencyBinCount:1024,getFloatFrequencyData(data){
      reads++;data.fill(-Infinity);data[3]=low;if(data.length>60)data[60]=high;
    },disconnect(){}};
    return probe;
  }};
  const source={connect(node){assert.equal(node,probe);connections++;},disconnect(node){assert.equal(node,probe);connections--;}};
  const meter=createMusicMeter(context,source);
  assert.equal(connections,0);
  const samples=[];
  for(let i=0;i<250;i++){
    context.currentTime=i/60;
    const beat=(i%30)<6;
    low=i>=120&&beat?-12:-Infinity;high=i<120&&beat?-12:-Infinity;
    samples.push(meter.sample());
  }
  assert.ok(samples.slice(0,120).every(x=>x===0));
  assert.ok(Math.max(...samples.slice(150))>.9);
  assert.equal(connections,1);assert.equal(reads,250);
  assert.equal(meter.reset(),0);meter.disconnect();assert.equal(connections,0);
  const missing=createMusicMeter({},source);
  assert.equal(missing.sample(),0);assert.equal(missing.sample(),0);missing.disconnect();
});

test('stable bass tempo keeps a longer phrase through soft beats but never after interruption or silence',()=>{
  const pulse=createBassPulse(), hits=[.25,.75,1.25,1.75,2.25], sample=[];
  for(let i=0;i<420;i++){
    const t=i/120;
    const age=t-(hits.findLast(h=>h<=t)??-5);
    const level=t>4.2?0:.008+.17*Math.exp(-age*25);
    if(i===414)pulse.reset();
    sample.push(pulse.sample(t,level));
  }
  assert.ok(Math.max(...sample.slice(330,387))>.85,'softer beats retain the established phrase');
  pulse.reset();
  assert.equal(pulse.sample(4,.015),0);
  assert.equal(pulse.sample(4.016,.015),0);
  const quiet=new Array(95).fill(0).map((_,n)=>pulse.sample(4.03+n/120,0));
  assert.ok(quiet.every(x=>x===0));
});
