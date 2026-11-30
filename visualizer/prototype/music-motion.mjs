// Music motion follows a rise in the playing deck's measured low end, including tracks without a BPM grid.
// Time is the shared AudioContext clock in seconds. No samples arrive when playback or the visual pose is ineligible.
export function createBassPulse() {
  let previousTime = null, previousLevel = 0, reference = 0;
  let lastHit = -Infinity, nodAt = -Infinity, lastEnergy=-Infinity;
  let beatPeriod=0, observedIntervals=[], nextBeat=Infinity, carry=0;
  function reset() {
    previousTime = null;
    previousLevel = reference = 0;
    lastHit = nodAt = lastEnergy = -Infinity;
    beatPeriod=0;observedIntervals=[];nextBeat=Infinity;carry=0;
    return 0;
  }
  function sample(time, level) {
    if (!Number.isFinite(time) || !Number.isFinite(level)) return reset();
    // Re-entry observes one full frame before admitting an edge. Skipped foreground time cannot replay a hit.
    if (previousTime === null || time < previousTime || time - previousTime > .35) {
      reset();
      previousTime = time;
      reference = previousLevel = level;
      return 0;
    }
    const dt = time - previousTime;
    if (dt > 0) {
      const floor = Math.max(.006, reference * 1.48);
      if (level > floor && level - previousLevel > Math.max(.002, level * .12) && time - lastHit > .23) {
        // Require a second nearby attack, avoiding an isolated thud or the leading edge of a sustained note.
        const separation=time-lastHit;
        if(separation<=1.3 && time-nodAt>.23)nodAt=time;
        if(separation>=.32&&separation<=.9){
          observedIntervals.push(separation);
          if(observedIntervals.length>3)observedIntervals.shift();
          if(observedIntervals.length===3 && Math.max(...observedIntervals)-Math.min(...observedIntervals)<=.057){
            beatPeriod=observedIntervals.reduce((a,b)=>a+b,0)/3;
            carry=8;
          }
        }else observedIntervals=[];
        if(beatPeriod)nextBeat=time+beatPeriod;
        lastHit = time;
      }
      // Carry a well-established tempo through softer parts, but never through
      // silence or across a cleared pose, pause, seek, or clock discontinuity.
      if(level>=.006)lastEnergy=time;
      if(beatPeriod&&carry>0&&time>=nextBeat){
        if(time-lastEnergy<=Math.min(.6,beatPeriod)&&time-nodAt>.23)nodAt=time;
        else if(time-lastEnergy>Math.min(.6,beatPeriod))carry=0;
        nextBeat+=beatPeriod;carry=Math.max(0,carry-1);
      }
      reference = Math.max(level, reference * Math.exp(-dt / .21));
      previousLevel = level;
      previousTime = time;
    }
    const age = time - nodAt;
    if (age >= .225) return 0;
    if (age < .05) return 1 - (1 - age / .05) ** 2;
    return (1 - (age - .05) / .175) ** 2;
  }
  return { sample, reset };
}

export function createMusicMeter(context, source) {
  const pulse = createBassPulse();
  let analyser, spectrum;
  let unavailable = false, connected = false, firstBin, lastBin;
  function sample() {
    if (unavailable) return 0;
    if (!analyser) {
      try {
        analyser = context.createAnalyser();
        analyser.fftSize = 2048;
        analyser.smoothingTimeConstant = 0;
        firstBin = Math.max(1, Math.ceil(36 * analyser.fftSize / context.sampleRate));
        lastBin = Math.min(analyser.frequencyBinCount - 1, Math.floor(155 * analyser.fftSize / context.sampleRate));
        spectrum = new Float32Array(lastBin + 1);
        source.connect(analyser);
        connected = true;
      } catch {
        unavailable = true;
        return 0;
      }
    }
    analyser.getFloatFrequencyData(spectrum);
    let maximum = -Infinity;
    for (let bin = firstBin; bin <= lastBin; bin++) maximum = Math.max(maximum, spectrum[bin]);
    return pulse.sample(context.currentTime, 10 ** (maximum / 20));
  }
  function disconnect() {
    if (analyser) {
      if (connected) source.disconnect(analyser);
      connected = false;
      analyser.disconnect();
      analyser = null;
    }
    pulse.reset();
  }
  return { sample, reset: pulse.reset, disconnect };
}
