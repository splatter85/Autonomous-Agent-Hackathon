import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import path from 'node:path';
const dir=process.argv[2];assert.ok(dir,'output directory required');await mkdir(dir,{recursive:true});
const h=await setup(),results=[];
try{
 for(const character of ['pixel','nexus','atlas','aureus']){
  const {page,context}=await h.pageFor('current',{controlled:true,viewport:{width:1536,height:1100}});
  try{
   if(character!=='pixel'){
    await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);
    await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{timeout:15000,polling:45});
   }
   const room={pixel:'bright',nexus:'study',atlas:'observatory',aureus:'conservatory'}[character];
   if(room!=='bright'){
    await page.evaluate(r=>document.querySelector('.room-picker button[data-room="'+r+'"]').click(),room);
    await page.waitForFunction(r=>pixelPreview.getMotion().room===r,room,{timeout:15000,polling:45});
   }
   await page.evaluate(async()=>{for(const id of ['idle-motion','atmosphere-enabled','auto-rotate','reduced-motion'])document.getElementById(id).checked=false;document.getElementById('office-life').checked=true;await window.__advance(96,16);});
   for(const kind of ['fireworks','desk-pop']){
    await page.evaluate(async kind=>{document.getElementById('life-kind').value=kind;document.getElementById('preview-life').click();await window.__advance(16,16);},kind);
    const times=kind==='fireworks'?[0,640,960,1360,1600,2000,2600,2816,3056,3328,3440,3600,4304,4896]:[0,480,864,1504,1856,1904,1984,2128,2800,3424,4096];
    let prev=0;const frames=[];
    for(const ms of times){
     if(ms>prev)await page.evaluate(ms=>window.__advance(ms,16,true),ms-prev);prev=ms;
     const file=character+'-'+kind+'-'+ms+'.jpg';
     await page.locator('#workstation').screenshot({path:path.join(dir,file),type:'jpeg',quality:92});
     const state=await page.evaluate(()=>{const life=pixelPreview.getLife(),w=document.querySelector('#workstation');return {foreground:life.foreground,rocket:life.rocket,shot:life.shot,shotError:life.shotError,pose:pixelPreview.getMotion(),anchors:pixelPreview.getAnchors(),attachments:pixelPreview.getAttachments(),grips:[...w.querySelectorAll('[data-grip-mode],[data-grip]')].map(n=>({grip:n.getAttribute('data-grip-mode')??n.getAttribute('data-grip'),stretch:n.getAttribute('data-link-extension')})),props:[...w.querySelectorAll('[data-rocket],[data-rocket-lighter],[data-firework-burst],[data-celebration="desk-pop"]')].map(n=>({tag:n.getAttribute('data-celebration')??n.tagName,display:getComputedStyle(n).display,opacity:getComputedStyle(n).opacity,transform:n.getAttribute('transform')}))};});
     frames.push({ms,file,...state});
    }
    results.push({character,kind,frames});console.log(character,kind,'active',frames.filter(f=>f.foreground===kind).length,'shot',frames.some(f=>f.shot?.fired),'report',frames.some(f=>f.rocket?.reported));
    await page.evaluate(()=>window.__advance(1200,16));
   }
  }finally{await context.close();}
 }
}finally{await writeFile(path.join(dir,'receipt.json'),JSON.stringify({results,errors:h.errors},null,2));await h.close();}

assert.equal(results.length,8);
assert.deepEqual(h.errors,[]);
for(const {character,kind,frames} of results){
 assert.ok(frames.some(f=>kind==='fireworks'?f.rocket?.reported:f.shot?.fired),character+' '+kind+' did not complete its effect');
 assert.equal(frames.at(-1).foreground,null,character+' did not return to rest');
 assert.equal(frames.at(-1).props.length,0,character+' left props on screen');
 for(const frame of frames){
  for(const side of ['left','right'])for(const part of ['Shoulder','Elbow','Wrist','Grip']){
   const point=frame.anchors[side+part];assert.ok(Number.isFinite(point?.x)&&Number.isFinite(point?.y),character+' invalid '+side+part);
  }
  for(const g of frame.grips)if(g.stretch)assert.ok(Number(g.stretch)<1.06,character+' stretched link '+g.stretch);
 }
}
