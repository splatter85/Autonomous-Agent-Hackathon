import test from 'node:test';
import assert from 'node:assert/strict';
import {measurePulseGrid, prepareLocalTrack} from './c18-dj-prepare.mjs';
import {validateDjConfig, planHandoff} from './automatic-dj-core.mjs';

function signal(period, {duration=36, silent=false, drift=false} = {}) {
  const sampleRate = 6000;
  const samples = Float32Array.from({length:duration*sampleRate}, (_, i) => {
    const time = i/sampleRate;
    const phase = time % (drift && time>duration/2 ? period*1.18 : period);
    return silent ? 0 : .4*Math.sin(2*Math.PI*110*time)*Math.exp(-phase*75);
  });
  return {sampleRate,duration,getChannelData:()=>samples};
}
const config = (calm, ramp) => ({version:1,groups:{calm:['a'],ramp:['b'],high:[]},
  tracks:[{id:'a',src:'music/a.wav',label:'A',timing:calm},{id:'b',src:'music/b.wav',label:'B',timing:ramp}]});

test('owner setup estimates a pulse without fabricating phrase boundaries or echo eligibility', () => {
  const a = signal(.5);
  const b = signal(60/122);
  const first = measurePulseGrid(a);
  const second = measurePulseGrid(b);
  assert.ok(Math.abs(first.bpm-120)<.15);
  assert.ok(Math.abs(second.bpm-122)<.15);
  assert.equal(first.phraseBeats,1);
  const parsed = validateDjConfig(config(first,second));
  const from = {track:parsed.groups.calm[0],group:'calm',startAt:0,endAt:36,rateSettledAt:0,
    positionAt:x=>x,buffer:a};
  const to = {track:parsed.groups.ramp[0],group:'ramp',in:0,out:36,buffer:b};
  assert.equal(planHandoff(from,to,12.14,true).technique,'beat-eq');
  const invalid = validateDjConfig(config({...first,echoExit:true},second));
  assert.equal(invalid.groups.calm[0].timing,null);
});

test('silence, insufficient sample duration and changing tempo leave the ordinary fade available', () => {
  for (const choices of [{silent:true},{duration:8},{drift:true}]) {
    assert.equal(measurePulseGrid(signal(.5,choices)),null);
  }
});

test('owner setup accepts bounded encoder padding and rejects longer metadata or decoded audio', async () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'document');
  let metadata = 360.25;
  Object.defineProperty(globalThis, 'document', {configurable:true, value:{
    createElement: () => ({
      get duration() { return metadata; },
      set src(_) { queueMicrotask(() => this.onloadedmetadata()); },
      removeAttribute() {},
      load() {}
    })
  }});
  try {
    const file = new File(['placeholder bytes'], 'six-minutes.mp3', {type:'audio/mpeg'});
    let decoded = 360.25;
    let decodes = 0;
    const context = {async decodeAudioData() {
      decodes++;
      return {duration:decoded, numberOfChannels:2, sampleRate:44100, getChannelData:() => new Float32Array()};
    }};
    assert.equal((await prepareLocalTrack(file,context)).blob.size, file.size);
    metadata = 360.251;
    await assert.rejects(prepareLocalTrack(file,context), /6 minutes/);
    assert.equal(decodes, 1);
    metadata = 360;
    decoded = 360.251;
    await assert.rejects(prepareLocalTrack(file,context), /readable duration/);
    assert.equal(decodes, 2);
  } finally {
    if (previous) Object.defineProperty(globalThis, 'document', previous);
    else delete globalThis.document;
  }
});

test('denied optional browser storage falls back to the served configuration, corrupt local data fails closed', async () => {
  const {createAutomaticDj} = await import('./automatic-dj.mjs');
  for (const [readLocalManifest,expected] of [
    [async()=>{throw new DOMException('Storage unavailable','SecurityError');},'unavailable'],
    [async()=>({version:7}),'invalid']
  ]) {
    const requests = [];
    let settled;
    const result = new Promise(resolve=>{settled=resolve;});
    const dj = createAutomaticDj({readLocalManifest,storage:null,
      fetchFile:async url=>{
        requests.push(url.pathname.split('/').at(-1));
        return new Response(JSON.stringify({version:1,groups:{calm:[],ramp:[],high:[]},tracks:[]}));
      },
      onStatus:state=>{if(state.status!=='loading')settled(state.status);}
    });
    try {
      dj.start();
      assert.equal(await result,expected);
      assert.deepEqual(requests,['automatic-dj.config.json']);
    } finally { dj.dispose(); }
  }
});
