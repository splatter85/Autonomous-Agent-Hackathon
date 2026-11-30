// A pulse has to recur in decoded sound. Folder names and declared BPM never enter this detector.
const hopSeconds = .01;
const windowFrames = 1200;
const halfWindow = windowFrames / 2;
const pulseTolerance = 3; // 30 ms at the analysis rate

function* onsetEnvelope(buffer) {
  const channels = Array.from({length:buffer.numberOfChannels ?? 1}, (_,i) => buffer.getChannelData(i));
  const hop = Math.max(1, Math.round(buffer.sampleRate * hopSeconds));
  const stride = Math.max(1, Math.floor(buffer.sampleRate / 6000));
  const lowPass = 1 - Math.exp(-2 * Math.PI * 170 * stride / buffer.sampleRate);
  const flux = new Float32Array(Math.floor(channels[0].length / hop));
  const bassFlux = new Float32Array(flux.length);
  for (const channel of channels) {
    let bass = 0, lastBass = 0, lastFull = 0;
    for (let frame = 0; frame < flux.length; frame++) {
      if (frame % 120 === 0) yield;
      const start = frame * hop;
      let lowEnergy = 0, fullEnergy = 0, count = 0;
      for (let i = start; i < start + hop; i += stride) {
        const sample = channel[i];
        bass += lowPass * (sample - bass);
        lowEnergy += bass * bass;
        fullEnergy += sample * sample;
        count++;
      }
      const low = Math.sqrt(lowEnergy / count);
      const full = Math.sqrt(fullEnergy / count);
      // Low-band transients carry more weight than bright subdivisions. Energies
      // are measured per channel so opposite stereo polarities cannot cancel.
      const attack = Math.max(0, low - lastBass) / channels.length;
      bassFlux[frame] += attack;
      flux[frame] += 2 * attack + Math.max(0, full - lastFull) / channels.length;
      lastBass = .55 * low + .45 * lastBass;
      lastFull = .55 * full + .45 * lastFull;
    }
  }
  return {flux,bassFlux,seconds:hop / buffer.sampleRate};
}

function regression(points) {
  const count = points.length;
  const beatMean = points.reduce((sum,p) => sum+p.beat,0)/count;
  const frameMean = points.reduce((sum,p) => sum+p.frame,0)/count;
  let covariance = 0, variance = 0;
  for (const p of points) {
    covariance += (p.beat - beatMean) * (p.frame - frameMean);
    variance += (p.beat - beatMean) ** 2;
  }
  const period = covariance / variance;
  return {period, origin:frameMean - beatMean * period};
}

function fitWindow(flux, bassFlux, start, end, seconds) {
  let peak = 0, total = 0;
  for (let i=start; i<end; i++) { peak=Math.max(peak,flux[i]); total+=flux[i]; }
  if (peak < .009) return null;
  const floor = Math.max(.004, total / (end - start) * 2.1, peak * .11);
  const onsets = [];
  for (let i=start; i<end; i++) {
    if (flux[i] < floor || flux[i] < (flux[i-1] ?? 0) || flux[i] <= (flux[i+1] ?? 0)) continue;
    const last = onsets.at(-1);
    if (last != null && i-last < 7) {
      if (flux[i] > flux[last]) onsets[onsets.length-1] = i;
    } else onsets.push(i);
  }
  if (onsets.length < 10) return null;

  // Vote for recurring time separations, then fit a fractional period to the
  // actual peak locations. A single loud attack or a steady tone cannot vote.
  const min = Math.round(60 / (180*seconds)), max = Math.round(60 / (55*seconds));
  const votes = new Float64Array(max+2);
  for (let i=0; i<onsets.length; i++) {
    for (let j=i+1; j<onsets.length; j++) {
      const lag=onsets[j]-onsets[i];
      if (lag>max) break;
      if (lag>=min) votes[lag]+=Math.sqrt(flux[onsets[i]]*flux[onsets[j]]);
    }
  }
  const candidates = [];
  for (let lag=min; lag<=max; lag++) {
    candidates.push({lag, vote:votes[lag]+.55*(votes[lag-1]+votes[lag+1])});
  }
  candidates.sort((a,b)=>b.vote-a.vote || a.lag-b.lag);
  const seeds=onsets.filter(i=>i<start+max*2).sort((a,b)=>flux[b]-flux[a]).slice(0,5);
  const lags=[];
  for (const entry of candidates) {
    if (entry.vote>0 && lags.every(lag=>Math.abs(lag-entry.lag)>2)) lags.push(entry.lag);
    if (lags.length===4) break;
  }
  let best=null;
  for (const lag of lags) for (const seed of seeds) {
    let model={origin:seed,period:lag}, points=[];
    for (let pass=0; pass<2; pass++) {
      points=[];
      for (const frame of onsets) {
        const beat=Math.round((frame-model.origin)/model.period);
        if (Math.abs(frame-model.origin-beat*model.period) <= (pass ? pulseTolerance : 5)) points.push({beat,frame});
      }
      if (points.length<8) break;
      model=regression(points);
    }
    if (points.length<8 || model.period<min-.5 || model.period>max+.5) continue;
    const span = points.at(-1).beat - points[0].beat + 1;
    const coverage = points.length / span;
    if (coverage < .84 || span * model.period < (end-start) * .68) continue;
    const matchedStrength=points.reduce((n,p)=>n+flux[p.frame],0);
    const allStrength=onsets.reduce((n,i)=>n+flux[i],0);
    const precision=matchedStrength/allStrength;
    const deviation=points.reduce((n,p)=>n+Math.abs(p.frame-model.origin-p.beat*model.period),0)/points.length;
    if (precision<.43 || deviation>1.75) continue;
    const score=.52*coverage + .30*precision + .18*(1-deviation/pulseTolerance);
    if (!best || score>best.score) best={...model,score,points};
  }
  if (!best || best.period*2 > max+.5) return best;
  // A loud hat exactly halfway between slow kicks can make *every* subdivision
  // predictable. Strong alternating bass accents distinguish the tactus from
  // those subdivisions. Compare across repeated cycles, away from one-off fills.
  const sides=[[],[]];
  for (const point of best.points) {
    const i=point.frame;
    const bass=Math.max(bassFlux[i-1]??0,bassFlux[i],bassFlux[i+1]??0);
    sides[Math.abs(point.beat)%2].push(bass);
  }
  if (sides.some(side=>side.length<5)) return best;
  const levels=sides.map(side=>side.sort((a,b)=>a-b)[Math.floor(side.length/2)]);
  const strong=levels[0]>=levels[1]?0:1;
  if (levels[strong]<.012 || levels[strong]<2.3*levels[1-strong]) return best;
  const points=best.points.filter(p=>Math.abs(p.beat)%2===strong)
    .map(p=>({beat:(p.beat-strong)/2,frame:p.frame}));
  return {...regression(points),score:best.score,points};
}

function* measureGrid(buffer) {
  if (!buffer || buffer.duration < 10 || !buffer.sampleRate) return null;
  const {flux,bassFlux,seconds}=yield* onsetEnvelope(buffer);
  const windows=[];
  for (let start=0; start+950<=flux.length; start+=halfWindow) {
    const end=Math.min(start+windowFrames,flux.length);
    yield;
    const fit=fitWindow(flux,bassFlux,start,end,seconds);
    if (fit && fit.score>=.72) windows.push(fit);
  }
  if (!windows.length) return null;
  // Use the most commonly evidenced local tempo, then refine the phase across
  // agreeing windows. Sections without matching acoustic support have no clock.
  const fits=windows.map(w=>({fit:w,support:windows.reduce((n,k)=>
    n + (Math.abs(k.period/w.period-1)<.012 ? k.score : 0),0)}));
  fits.sort((a,b)=>b.support-a.support || b.fit.score-a.fit.score);
  let {origin,period}=fits[0].fit;
  const compatible=windows.filter(w=>Math.abs(w.period/period-1)<.012);
  for (let pass=0; pass<2; pass++) {
    const matched=new Map();
    for (const w of compatible) for (const p of w.points) {
      const beat=Math.round((p.frame-origin)/period);
      if (Math.abs(p.frame-origin-beat*period)<(pass ? 3.5 : 6)) matched.set(beat,{frame:p.frame,beat});
    }
    if (matched.size<8) return null;
    ({origin,period}=regression([...matched.values()]));
  }
  const originFrame=((origin%period)+period)%period;
  const evidence=new Map();
  for (const w of compatible) for (const p of w.points) {
    const beat=Math.round((p.frame-originFrame)/period);
    if (Math.abs(p.frame-originFrame-beat*period)<=pulseTolerance)
      evidence.set(beat, Math.max(evidence.get(beat)??0,w.score));
  }
  const beats=[...evidence.keys()].sort((a,b)=>a-b), ranges=[];
  for (let first=0; first<beats.length;) {
    let last=first;
    while(last+1<beats.length && beats[last+1]-beats[last]<=2) last++;
    const count=last-first+1, length=beats[last]-beats[first]+1;
    if (count>=8 && count/length>=.83) {
      const confidence=beats.slice(first,last+1).reduce((n,b)=>n+evidence.get(b),0)/count;
      ranges.push({start:Math.max(0,(originFrame+beats[first]*period)*seconds),
        end:Math.min(buffer.duration,(originFrame+(beats[last]+.75)*period)*seconds), confidence});
    }
    first=last+1;
  }
  return ranges.length ? {bpm:60/(period*seconds),origin:originFrame*seconds,ranges} : null;
}

export function analyzePerformanceGrid(buffer) {
  const scan=measureGrid(buffer);
  let result=scan.next();
  while (!result.done) result=scan.next();
  return result.value;
}

// Playback can start as soon as decode completes. Keep longer scans off the
// animation's critical path and abandon work when the graph no longer owns it.
export async function preparePerformanceGrid(buffer, signal) {
  const scan=measureGrid(buffer);
  let result;
  while (!signal.aborted) {
    const until=performance.now()+3;
    do {
      result=scan.next();
      if (result.done) return result.value;
    } while (performance.now()<until);
    await new Promise(resolve=>setTimeout(resolve,0));
  }
  return null;
}
