export const timingLimitMs = 80;
export const currentTimingVersion = 2;
const expectedCases = new Set();
for (const robot of ['pixel','nexus','atlas','aureus'])
  for (const room of ['bright','study'])
    for (const outcome of ['dispatch','local','review','split'])
      for (const mode of ['normal','reduced']) expectedCases.add([robot,room,outcome,mode].join('-'));

const nibIds = Array.from({length:12}, (_,i) => `nib-0-${Math.floor(i/4)}-${i%4}`);
export const expectedCounts = {dispatch:[1,1,1,1,0],local:[1,1,0,0,0],review:[1,0,0,0,1],split:[1,1,1,1,1]};
const timedFamilies = new Set(['intake','printer','pen','nib','roll','outlet']);
const sends = outcome => outcome === 'dispatch' || outcome === 'split';
const requestsReview = outcome => outcome === 'review' || outcome === 'split';
const keyFor = row => row.name === 'nib' ? row.id : row.name;

function requiredTimings({outcome,reduced}) {
  if (reduced) return [];
  const keys = ['intake','printer'];
  if (outcome !== 'review') keys.push('pen',...nibIds);
  if (sends(outcome)) keys.push('roll','outlet');
  return keys;
}

export function cueCoverage({outcome,reduced},trace) {
  const played = trace.filter(row => row.disposition === 'played');
  const audible = new Set(played.map(row => row.name)), findings = [];
  if (reduced && !['intake','printer','servo'].every(name =>
      trace.some(row => row.name === name && row.disposition === 'reduced')))
    findings.push('Missing reduced-mode suppression trace');
  if (reduced && played.some(row => row.category !== 'roles')) findings.push('Reduced cycle played decorative audio');
  const needed = reduced ? [] : ['intake','impact','scanner','printer','paper','servo'];
  if (!reduced && outcome !== 'review') needed.push('pen','nib','thought');
  if (!reduced && sends(outcome)) needed.push('roll','outlet');
  if (requestsReview(outcome)) needed.push('director');
  for (const name of needed) if (!audible.has(name)) findings.push('Missing scheduled '+name);
  if (!sends(outcome) && (audible.has('outlet') || audible.has('roll'))) findings.push('Local/review outcome played dispatch audio');
  return findings;
}

export function timingCoverage(config,trace,pairs,{historical=false}={}) {
  const errors = [], required = new Set(requiredTimings(config));
  const cues = new Map(), matched = new Set(), inkFrames = new Set();
  if (historical ? config.timingVersion !== undefined : config.timingVersion !== currentTimingVersion)
    errors.push('Unexpected or missing timing evidence version');
  for (const cue of trace) {
    if (cue.disposition !== 'played' || !timedFamilies.has(cue.name)) continue;
    const key = keyFor(cue);
    if (!required.has(key)) errors.push('Unexpected timed cue '+key);
    if (cues.has(key)) errors.push('Duplicate timed cue '+key);
    if (typeof cue.id !== 'string' || !cue.id || !Number.isFinite(cue.scheduledMs)) errors.push('Invalid scheduled cue '+key);
    cues.set(key,cue);
  }
  for (const pair of pairs) {
    if (!timedFamilies.has(pair.name)) { errors.push('Unexpected timing family '+pair.name); continue; }
    const key = keyFor(pair), cue = cues.get(key);
    if (!cue || cue.name !== pair.name || cue.id !== pair.id || cue.scheduledMs !== pair.scheduledMs)
      errors.push('Timing pair does not match a scheduled cue '+key);
    if (matched.has(key)) errors.push('Duplicate timing pair '+key);
    matched.add(key);
    if (![pair.frameMs,pair.scheduledMs,pair.deltaMs].every(Number.isFinite) ||
        Number((pair.scheduledMs-pair.frameMs).toFixed(2)) !== pair.deltaMs) errors.push('Invalid timing measurement '+key);
    if (Math.abs(pair.scheduledMs-pair.frameMs) > timingLimitMs + 1e-9)
      errors.push('Timing exceeds '+timingLimitMs+' ms for '+key);
    if (pair.name === 'nib') {
      if (!historical && pair.visualStrokeId !== pair.id) errors.push('Ink marker does not identify '+key);
      if (inkFrames.has(pair.frameMs)) errors.push('Multiple strokes use the same ink frame '+key);
      inkFrames.add(pair.frameMs);
    }
  }
  for (const key of required) {
    if (!cues.has(key)) errors.push('Missing timed cue '+key);
    if (!matched.has(key)) errors.push('Missing timing pair '+key);
  }
  return errors;
}

const gitId = /^[a-f0-9]{40}$/;
const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
export function validRun(run) {
  return run?.schemaVersion === 1 && run.timingVersion === currentTimingVersion &&
    uuid.test(run.id) && gitId.test(run.sourceCommit) && gitId.test(run.sourceTree) &&
    typeof run.browser === 'string' && run.browser.length > 0;
}

export function sameRun(actual, expected) {
  return validRun(actual) && validRun(expected) &&
    ['id','sourceCommit','sourceTree','browser'].every(key => actual[key] === expected[key]);
}

export function auditReceipts(receipts,{historical=false,run}={}) {
  const seen = new Set(), failures = [], pairs = [];
  for (const {name,receipt:r} of receipts) {
    const config = [r.robot,r.room,r.outcome,r.reduced===true?'reduced':r.reduced===false?'normal':'invalid'].join('-');
    const check = Array.isArray(r.failures) ? [...r.failures] : [];
    const cues = Array.isArray(r.cues) ? r.cues : [], sync = Array.isArray(r.sync) ? r.sync : [];
    for (const field of ['failures','cues','sync']) if (!Array.isArray(r[field])) check.push('Missing receipt array '+field);
    if (!Number.isInteger(r.frames) || r.frames <= 0) check.push('Missing positive browser frame count');
    if (!historical && (!Number.isFinite(r.maxRenderedGripErrorPx) || r.maxRenderedGripErrorPx > .35))
      check.push('Missing or excessive rendered hand contact error');
    const counts = Object.hasOwn(expectedCounts,r.outcome) ? expectedCounts[r.outcome] : null;
    if (!Array.isArray(r.counts) || !counts || r.counts.length !== counts.length || !counts.every((n,i)=>n===r.counts[i]))
      check.push('Missing or incorrect work outcome counts');
    if (!expectedCases.has(config)) check.push('Unknown case configuration '+config);
    if (name !== config+'.json') check.push('Receipt filename does not match '+config);
    if (seen.has(config)) check.push('Duplicate case configuration '+config);
    seen.add(config);
    if (historical ? r.run !== undefined : !sameRun(r.run,run)) check.push('Receipt does not belong to the selected evidence run');
    check.push(...cueCoverage(r,cues),...timingCoverage(r,cues,sync,{historical}));
    if (r.robot === 'atlas' && !r.reduced) {
      const pos = r.distinctAtlasLensPositions || {};
      const axes = ['inbound'];
      if (sends(r.outcome)) axes.push('outbound');
      if (r.outcome !== 'review') axes.push('writing');
      if (axes.some(axis => !Number.isFinite(pos[axis]) || pos[axis] < 2)) check.push('Atlas tracked optic did not vary');
    }
    if (check.length) failures.push({name,check:[...new Set(check)]});
    for (const pair of sync) pairs.push({case:name,...pair});
  }
  const missing = [...expectedCases].filter(config => !seen.has(config));
  for (const config of missing) failures.push({name:config+'.json',check:['Missing case configuration']});
  const outliers = pairs.filter(p => Math.abs(p.scheduledMs-p.frameMs) > timingLimitMs + 1e-9);
  return {unique:seen.size,expected:expectedCases.size,missing,failures,
    method:'Compared each expected cue with its observed frame. Delta is the audio scheduler timestamp minus the visible frame timestamp in milliseconds. The target is within 80 ms. Physical speaker latency is outside this measurement.',
    synchronization:{count:pairs.length,maxAbsMs:pairs.length?Math.max(...pairs.map(p=>Math.abs(p.deltaMs))):null,
      outlierCount:outliers.length,outliers}};
}
