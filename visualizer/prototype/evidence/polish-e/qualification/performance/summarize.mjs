import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
const raw=JSON.parse(await readFile(new URL('./performance.json',import.meta.url)));
assert.ok(raw.complete);assert.equal(raw.samples.length,24);
const sum=xs=>xs.reduce((a,b)=>a+b,0);
const mean=xs=>sum(xs)/xs.length;
const pct=(sorted,q)=>sorted[Math.max(0,Math.ceil(sorted.length*q)-1)];
function group(rows){
  const frames=sum(rows.map(r=>r.frames)),elapsedMs=sum(rows.map(r=>r.elapsedMs));
  const gaps=rows.flatMap(r=>r.gapsMs??[]).sort((a,b)=>a-b);
  return {windows:rows.length,frames,elapsedMs,...(gaps.length?{fps:frames*1000/elapsedMs,p50:pct(gaps,.5),p95:pct(gaps,.95),p99:pct(gaps,.99),max:gaps.at(-1),over25:gaps.filter(x=>x>25).length,over50:gaps.filter(x=>x>50).length}:{}),
    perFrameMs:Object.fromEntries(Object.keys(rows[0].perFrameMs).map(k=>[k,sum(rows.map(r=>r.perFrameMs[k]*r.frames))/frames])),
    meanBeforeHeap:mean(rows.map(r=>r.beforeGC.bytes)),meanPostGcDelta:mean(rows.map(r=>r.afterGC.bytes-r.beforeGC.bytes)),
    postGcHeapDelta:rows.map(r=>r.afterGC.bytes-r.beforeGC.bytes),domDelta:rows.map(r=>r.endState.liveDom-r.beforeState.liveDom),
    afterGcListenerDelta:rows.map(r=>r.afterGC.dom.jsEventListeners-r.beforeGC.dom.jsEventListeners),
    afterGcNodeDelta:rows.map(r=>r.afterGC.dom.nodes-r.beforeGC.dom.nodes)};
}
const summary={baseline:raw.baseline,candidate:raw.candidate,started:raw.started,finished:raw.finished,browser:raw.browser,osRelease:raw.osRelease,sizes:raw.sizes,groups:{}};
for(const scenario of new Set(raw.samples.map(r=>r.scenario))){
  const a=group(raw.samples.filter(r=>r.scenario===scenario&&r.version==='base'));
  const b=group(raw.samples.filter(r=>r.scenario===scenario&&r.version==='current'));
  summary.groups[scenario]={base:a,current:b,changeMsPerFrame:Object.fromEntries(Object.keys(a.perFrameMs).map(k=>[k,b.perFrameMs[k]-a.perFrameMs[k]]))};
}
await writeFile(new URL('./summary.json',import.meta.url),JSON.stringify(summary,null,2)+'\n');
console.log(JSON.stringify(Object.fromEntries(Object.entries(summary.groups).map(([k,v])=>[k,{frames:v.current.frames+v.base.frames,p95:[v.base.p95,v.current.p95],max:[v.base.max,v.current.max],over25:[v.base.over25,v.current.over25],task:v.changeMsPerFrame.TaskDuration,heap:[v.base.postGcHeapDelta,v.current.postGcHeapDelta],dom:[v.base.domDelta,v.current.domDelta]}])),null,2));
