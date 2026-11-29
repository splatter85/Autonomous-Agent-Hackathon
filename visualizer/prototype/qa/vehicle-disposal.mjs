// Verify disposal while a work-preempted rear-aisle vehicle is still egressing.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const out=process.argv[2];
if(!out)throw Error('Usage: node qa/vehicle-disposal.mjs OUTPUT');
await mkdir(out,{recursive:true});
const h=await setup(),cases=[];
let completed=false;
const stages=[['delivery-cart',7100,'stop'],['cleaner',6200,'cleaning']];
try {
 for(const [kind,elapsed,stage] of stages){
  const {page,context}=await h.pageFor('current',{controlled:true,seed:.69});
  let result;
  try {
   result=await page.evaluate(async ({kind,elapsed})=>{
    const viewer=window.pixelPreview,selector='[data-office-vehicle]';
    const read=(root,workshop)=>({
     vehicleCount:root.querySelectorAll(selector).length,
     phase:root.querySelector(selector)?.getAttribute('data-vehicle-phase')??null,
     background:workshop.snapshot().background,
     retiring:workshop.snapshot().retiring
    });
    const readViewer=()=>({
     ...read(document.getElementById('workstation'),{snapshot:viewer.getLife}),
     busy:viewer.getMotion().busy
    });
    document.getElementById('life-kind').value=kind;
    document.getElementById('preview-life').click();
    await window.__advance(elapsed);
    const preview=readViewer();
    document.getElementById('play-cycle').click();
    const interrupted=readViewer();
    viewer.dispose();
    const disposed=readViewer();
    viewer.dispose();
    await window.__advance(2400);
    const settled=readViewer();

    // Also exercise the renderer contract directly. The detached test scene
    // keeps the viewer's own sound and lifetime cleanup out of this assertion.
    const {createLivingWorkshop}=await import(new URL('living-workshop.mjs',location.href));
    const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
    const scene=Object.fromEntries(['officeLayer','propsLayer','bodyLayer']
      .map(name=>[name,svg.appendChild(document.createElementNS(ns,'g'))]));
    let cancelCalls=0;
    const policy={enabled:true,handsFree:true,busy:false,automatic:false,
     pose:{},character:'pixel',room:'bright',scope:'fixture'};
    function startRenderer(){
     const workshop=createLivingWorkshop({scene,svg,onCancelCue:()=>{cancelCalls++;}});
     workshop.preview(kind);
     for(const time of [0,1000,elapsed])workshop.sample(time,policy);
     return workshop;
    }
    const renderer=startRenderer();
    renderer.cancel({retire:true});
    const rendererInterrupted={...read(svg,renderer),cancelCalls};
    renderer.dispose();
    renderer.dispose();
    const rendererDisposed={...read(svg,renderer),cancelCalls};
    const active=startRenderer();
    active.dispose();
    const rendererActiveDisposed={...read(svg,active),cancelCalls};
    return {kind,preview,interrupted,disposed,settled,rendererInterrupted,
     rendererDisposed,rendererActiveDisposed};
   },{kind,elapsed});
  }finally{await context.close();}
  cases.push(result);
  assert.deepEqual(result.preview,{
   vehicleCount:1,phase:stage,background:kind,retiring:false,busy:false
  },kind+' preview');
  assert.deepEqual(result.interrupted,{
   vehicleCount:1,phase:'interrupted-egress',background:null,retiring:true,busy:true
  },kind+' work preemption');
  for(const marker of ['disposed','settled','rendererDisposed','rendererActiveDisposed']){
   const {vehicleCount,phase,background,retiring}=result[marker];
   assert.deepEqual({vehicleCount,phase,background,retiring},{
    vehicleCount:0,phase:null,background:null,retiring:false
   },kind+' '+marker);
  }
  assert.deepEqual(result.rendererInterrupted,{
   vehicleCount:1,phase:'interrupted-egress',background:null,retiring:true,cancelCalls:1
  },kind+' direct renderer retirement');
  assert.equal(result.rendererDisposed.cancelCalls,1,kind+' idempotent audio cancellation');
  assert.equal(result.rendererActiveDisposed.cancelCalls,2,kind+' active cue cancellation');
  console.log(kind,'viewer and renderer disposal passed');
 }
 assert.deepEqual(h.errors,[]);
 completed=true;
}finally{
 try{
  const receipt={completed,browser:h.browser.version(),stepMs:32,sources:h.sources,
   errors:h.errors,cases};
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');
 }finally{await h.close();}
}
