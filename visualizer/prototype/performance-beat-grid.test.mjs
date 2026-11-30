import test from 'node:test';
import assert from 'node:assert/strict';
import {analyzePerformanceGrid} from './performance-beat-grid.mjs';

function music({bpm=117, duration=45, offset=.173, mute=[0,0], quiet=false, random=false, silent=false}={}) {
  const sampleRate=6000, period=60/bpm;
  let state=12345;
  const noise=()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296)-.5;
  const hits=[];
  for (let t=offset; t<duration; t+=random ? .19+(.5+noise())*.69 : period) hits.push(t);
  let hit=-1;
  const left=new Float32Array(duration*sampleRate),right=new Float32Array(left.length);
  for (let i=0;i<left.length;i++) {
    const t=i/sampleRate;
    while(hit+1<hits.length && hits[hit+1]<=t) hit++;
    const age=hit<0 ? duration : t-hits[hit];
    const bass=.51*Math.exp(-age*28)*Math.sin(2*Math.PI*(61*age+.35*(1-Math.exp(-age*24))));
    const backbeat=(hit%2===1 ? .23 : .06)*Math.exp(-age*43)*noise();
    const offbeat=age>=period/2 ? .08*Math.exp(-(age-period/2)*58)*noise() : 0;
    const pad=.054*Math.sin(2*Math.PI*220*t)+.033*Math.sin(2*Math.PI*329.63*t);
    const sample = silent || (t>=mute[0] && t<mute[1]) ? 0 :
      (quiet ? .001 : 1)*(bass+backbeat+offbeat+pad);
    right[i]=sample;
    left[i]=-sample;
  }
  return {duration,sampleRate,numberOfChannels:2,getChannelData:i=>i===0?left:right};
}

test('measured stereo pulse follows a syncopated mix with a nonzero origin and no BPM metadata',()=>{
  for (const bpm of [83,117,149]) {
    const grid=analyzePerformanceGrid(music({bpm}));
    assert.ok(grid,'missing '+bpm);
    assert.ok(Math.abs(grid.bpm-bpm)<.4,JSON.stringify(grid));
    for(const t of [2,12,25,39]) {
      assert.ok(grid.ranges.some(r=>t>=r.start && t<r.end && r.confidence>=.72));
      const expected=.173+Math.round((t-.173)*bpm/60)*60/bpm;
      const measured=grid.origin+Math.round((t-grid.origin)*grid.bpm/60)*60/grid.bpm;
      assert.ok(Math.abs(measured-expected)<.033);
    }
  }
});

test('local silence, weak or irregular sound and short tracks cannot supply choreography time',()=>{
  for(const options of [{silent:true},{quiet:true},{random:true},{duration:6}]) {
    assert.equal(analyzePerformanceGrid(music(options)),null,JSON.stringify(options));
  }
  const grid=analyzePerformanceGrid(music({duration:55,mute:[13,28]}));
  for(const t of [6,34,46]) assert.ok(grid.ranges.some(r=>t>=r.start&&t<r.end));
  for(const t of [15,18,23,27]) assert.equal(grid.ranges.some(r=>t>=r.start&&t<r.end),false);
});

test('loud offbeat hats do not double a recurring slow kick pulse',()=>{
  for(const bpm of [72,82,88]) {
    const rate=6000, duration=45, origin=.173, period=60/bpm;
    let seed=725;
    const pcm=Float32Array.from({length:rate*duration},(_,i)=>{
      const t=i/rate, age=(t-origin)%period;
      seed=(Math.imul(seed,1664525)+1013904223)>>>0;
      const hatAge=(age+period/2)%period;
      return .03*Math.sin(2*Math.PI*220*t)+(t<origin?0:
        .5*Math.exp(-age*38)*Math.sin(2*Math.PI*70*t)+.65*Math.exp(-hatAge*52)*(seed/4294967296-.5));
    });
    const grid=analyzePerformanceGrid({duration,sampleRate:rate,numberOfChannels:1,getChannelData:()=>pcm});
    assert.ok(grid && Math.abs(grid.bpm-bpm)<.4,JSON.stringify({bpm,grid}));
    const nearest=grid.origin+Math.round((origin-grid.origin)*grid.bpm/60)*60/grid.bpm;
    assert.ok(Math.abs(nearest-origin)<.033);
  }
});
