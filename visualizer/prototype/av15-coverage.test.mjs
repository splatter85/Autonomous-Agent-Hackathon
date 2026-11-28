import assert from 'node:assert/strict';
import {readdirSync,readFileSync} from 'node:fs';
import test from 'node:test';
import {auditReceipts,cueCoverage,timingCoverage} from './qa/av15-coverage.js';

const directory=new URL('./evidence/av15/cases/',import.meta.url);
const receipts=readdirSync(directory).filter(name=>name.endsWith('.json')).sort().map(name=>({
  name,receipt:JSON.parse(readFileSync(new URL(name,directory),'utf8'))}));
const receipt=name=>structuredClone(receipts.find(row=>row.name===name+'.json').receipt);

test('all 64 committed short cycles contain the expected 408 comparisons',()=>{
  const result=auditReceipts(receipts);
  assert.equal(result.unique,64);assert.equal(result.synchronization.count,408);
  assert.deepEqual(result.failures,[]);assert.deepEqual(result.synchronization.outliers,[]);
});

test('one surviving pair cannot qualify an otherwise complete matrix',()=>{
  const altered=structuredClone(receipts);let retained=false;
  for(const {receipt:r} of altered)r.sync=r.sync.filter(()=>{if(retained)return false;retained=true;return true;});
  const result=auditReceipts(altered);
  assert.equal(result.synchronization.count,1);
  assert.equal(result.failures.length,32);
  assert.ok(result.failures.every(r=>r.check.some(s=>s.startsWith('Missing timing pair'))));
});

test('case identity comes from robot, room, outcome and motion preference, and matches its filename',()=>{
  const altered=structuredClone(receipts);
  altered[1].receipt=structuredClone(altered[0].receipt);
  const result=auditReceipts(altered);
  assert.equal(result.unique,63);assert.equal(result.missing.length,1);
  const errors=result.failures.flatMap(r=>r.check);
  assert.ok(errors.some(s=>s.startsWith('Duplicate case configuration')));
  assert.ok(errors.some(s=>s.startsWith('Receipt filename does not match')));
  assert.ok(errors.includes('Missing case configuration'));
});

test('a quiet reduced receipt still needs independent frame, outcome and trace evidence',()=>{
  const altered=structuredClone(receipts);
  const row=altered.find(r=>r.name==='pixel-bright-local-reduced.json');
  const {robot,room,outcome,reduced}=row.receipt;
  row.receipt={robot,room,outcome,reduced};
  const result=auditReceipts(altered);
  assert.equal(result.synchronization.count,408);
  assert.deepEqual(result.failures.map(r=>r.name),[row.name]);
  assert.deepEqual(result.failures[0].check,[
    'Missing receipt array failures','Missing receipt array cues','Missing receipt array sync',
    'Missing positive browser frame count','Missing or incorrect work outcome counts']);
});

test('every authored nib stroke needs its own played cue, measured frame and matching scheduler time',()=>{
  const r=receipt('atlas-bright-dispatch-normal');
  const nibs=r.sync.filter(row=>row.name==='nib');
  assert.equal(nibs.length,12);
  const missing=nibs[3].id;
  const without=r.cues.filter(row=>row.id!==missing);
  assert.ok(timingCoverage(r,without,r.sync).includes('Missing timed cue '+missing));
  const overwritten=structuredClone(r.sync),copy=overwritten.find(pair=>pair.id===missing);
  Object.assign(copy,nibs[2]);
  const damaged=timingCoverage(r,r.cues,overwritten);
  assert.ok(damaged.includes('Duplicate timing pair '+nibs[2].id));assert.ok(damaged.includes('Missing timing pair '+missing));
  const shifted=structuredClone(r.sync),bad=shifted.find(pair=>pair.id===missing);
  bad.scheduledMs+=100;bad.deltaMs=0;
  const times=timingCoverage(r,r.cues,shifted);
  assert.ok(times.includes('Timing pair does not match a scheduled cue '+missing));
  assert.ok(times.includes('Invalid timing measurement '+missing));
});

test('a newly captured nib pair must identify the independent ink stroke, and a reduced review needs a role signal',()=>{
  const r=receipt('atlas-bright-dispatch-normal');
  const pairs=r.sync.map(pair=>pair.name==='nib'?{...pair,visualStrokeId:pair.id}:pair);
  assert.deepEqual(timingCoverage({...r,timingVersion:2},r.cues,pairs),[]);
  const nib=pairs.find(pair=>pair.name==='nib');nib.visualStrokeId='another-stroke';
  assert.ok(timingCoverage({...r,timingVersion:2},r.cues,pairs).includes('Ink marker does not identify '+nib.id));
  const reduced=receipt('atlas-bright-review-reduced');
  assert.ok(cueCoverage(reduced,[]).includes('Missing scheduled director'));
  assert.deepEqual(cueCoverage(receipt('atlas-bright-local-reduced'),[]),[]);
});

test('a scheduling delay above 80 ms remains an outlier after completeness validation',()=>{
  const altered=structuredClone(receipts);
  const pair=altered.find(r=>r.receipt.sync.length).receipt.sync[0];
  pair.frameMs=pair.scheduledMs-81;pair.deltaMs=81;
  const result=auditReceipts(altered);
  assert.equal(result.synchronization.outlierCount,1);assert.equal(result.synchronization.outliers[0].id,pair.id);
});
