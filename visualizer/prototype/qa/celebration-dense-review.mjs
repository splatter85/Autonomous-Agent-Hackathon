// Dense rendered-frame audit of the actual puppet, not just its extension flag.
import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile,readdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
import path from 'node:path';
const out=process.argv[2];assert.ok(out,'output directory required');await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const host=await setup(),cases=[],failures=[];
const pairs=[['pixel','bright'],['nexus','study'],['atlas','observatory'],['aureus','conservatory']];
const gap=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
function audit(c){
 const frames=c.frames,initial=frames[0],metrics={};
 for(const side of ['left','right']){
  for(const [a,b] of [['Shoulder','Elbow'],['Elbow','Wrist']]){
   const key=side+a+'-'+b,dist=f=>gap(f.anchors[side+a],f.anchors[side+b]);
   const values=frames.map(dist),rest=dist(initial);
   const min=Math.min(...values),max=Math.max(...values);
   metrics[key]={rest,min,max,minRatio:min/rest,maxRatio:max/rest,minAt:frames[values.indexOf(min)].ms};
   // Aureus deliberately uses 15% longer projected links in his normal relaxed pose.
   if(!Number.isFinite(min)||min/rest<.82||max/rest>1.08)failures.push(c.character+' '+c.kind+' '+key+' length '+JSON.stringify(metrics[key]));
  }
  for(const joint of ['Shoulder','Elbow','Wrist','Grip']){
   const distances=frames.slice(1).map((f,i)=>gap(f.anchors[side+joint],frames[i].anchors[side+joint]));
   const max=Math.max(...distances);metrics[side+joint+'Step']={max,at:frames[distances.indexOf(max)+1].ms};
   if(!Number.isFinite(max)||max>32)failures.push(c.character+' '+c.kind+' '+side+joint+' jump '+max.toFixed(2));
  }
 }
 if(frames.at(-1).foreground!==null||frames.at(-1).props!==0)failures.push(c.character+' '+c.kind+' did not clean up');
 if(c.kind==='fireworks'){
  const held=frames.filter(f=>!f.rocket?.launched&&f.rocketOrigin),lighter=frames.filter(f=>f.lighterOrigin);
  const gripError=Math.max(0,...held.map(f=>gap(f.rocketOrigin,f.anchors.rightGrip)),...lighter.map(f=>gap(f.lighterOrigin,f.anchors.leftGrip)));
  metrics.maxPropGripError=gripError;if(!held.length||!lighter.length||gripError>.5)failures.push(c.character+' rocket/lighter lost hand contact '+gripError);
  const reports=frames.filter(f=>f.rocket?.reported);
  if(!reports.length)failures.push(c.character+' rocket did not report');
  const launch=frames.find(f=>f.rocket?.launched),report=reports[0];
  const cue=(name)=>c.cues.filter(f=>f.name===name);
  for(const [name,f] of [['rocket-flight',launch],['rocket-report',report]])if(cue(name).length!==1||!f||Math.abs(cue(name)[0].animationMs-f.animationMs)>16.01)failures.push(c.character+' '+name+' not synchronized');
  const lastRocket=frames.filter(f=>f.rocket?.launched&&f.rocketHead).at(-1);
  if(!lastRocket||!report?.burst||gap(lastRocket.rocketHead,report.burst)>18)failures.push(c.character+' rocket artwork discontinuity');
  metrics.report={launchMs:launch?.ms,reportMs:report?.ms,lastRocketToBurst:lastRocket&&report?.burst?gap(lastRocket.rocketHead,report.burst):null};
 }else {
  const visible=frames.filter(f=>f.wristOverlay);
  const maxError=Math.max(0,...visible.map(f=>gap(f.wristOverlay,f.anchors.rightWrist)));
  metrics.maxWristOverlayError=maxError;
  if(!visible.length||maxError>.5)failures.push(c.character+' underside hand disconnected '+maxError);
  if(!frames.some(f=>f.shot?.fired))failures.push(c.character+' desk pop missed');
 }
 return metrics;
}
try{
 for(const [character,room] of pairs){
  const {page,context}=await host.pageFor('current',{controlled:true,viewport:{width:1536,height:1100}});
  try{
   if(character!=='pixel'){
    await page.evaluate(c=>document.querySelector('[data-character="'+c+'"]').click(),character);
    await page.waitForFunction(c=>pixelPreview.getMotion().character===c,character,{timeout:15000,polling:45});
   }
   if(room!=='bright'){
    await page.evaluate(r=>document.querySelector('.room-picker button[data-room="'+r+'"]').click(),room);
    await page.waitForFunction(r=>pixelPreview.getMotion().room===r,room,{timeout:15000,polling:45});
   }
   await page.evaluate(async()=>{for(const id of ['idle-motion','atmosphere-enabled','auto-rotate','reduced-motion'])document.getElementById(id).checked=false;document.getElementById('office-life').checked=true;await window.__advance(96,16);});
   await page.evaluate(()=>{
    window.__celebrationMeasure=()=>{
     const w=document.querySelector('#workstation'),life=pixelPreview.getLife(),vis=n=>{if(!n)return false;for(let p=n;p;p=p.parentElement){const s=getComputedStyle(p);if(s.display==='none'||s.visibility==='hidden'||Number(s.opacity)<=.01)return false;if(p===w)break;}return true;};
     const point=(n,x=0,y=0)=>{if(!vis(n))return null;const m=w.getCTM().inverse().multiply(n.getCTM());const p=new DOMPoint(x,y).matrixTransform(m);return {x:p.x,y:p.y};};
     const prop=w.querySelector('[data-celebration="desk-pop"]'),hand=w.querySelector('[data-pistol-wrist-anchor]'),gripLayer=prop?.parentNode;
     return {animationMs:pixelPreview.getSensory().animationTime,foreground:life.foreground,rocket:life.rocket,shot:life.shot,anchors:pixelPreview.getAnchors(),
      props:w.querySelectorAll('[data-rocket],[data-rocket-lighter],[data-rocket-effects],[data-celebration="desk-pop"],[data-pistol-palm]').length,
      rocketOrigin:point(w.querySelector('[data-rocket]')),lighterOrigin:point(w.querySelector('[data-rocket-lighter]')),rocketHead:point(w.querySelector('[data-rocket]'),0,-54),burst:point(w.querySelector('[data-firework-burst="0"]')),
      wristOverlay:point(hand),gripOwner:gripLayer?.getAttribute('data-grip-layer')??null,
      cueCount:pixelPreview.trace().length};
    };
   });
   for(const kind of ['fireworks','desk-pop']){
    const startTrace=await page.evaluate(()=>pixelPreview.trace().length);
    await page.evaluate(async kind=>{document.getElementById('life-kind').value=kind;document.getElementById('preview-life').click();await window.__advance(16,16);},kind);
    const total=kind==='fireworks'?4896:4096,frames=[],screens=[];
    const samples=new Set([0,total,480,640,864,960,1360,1504,1600,1856,1904,1984,2128,2608,2816,3056,3328,3440,3712,4096]);
    for(let ms=0;ms<=total;ms+=16){
     const f=await page.evaluate(async step=>{if(step)await window.__advance(step,16,true);return window.__celebrationMeasure();},ms?16:0);
     frames.push({ms,...f});
     if(samples.has(ms)||(kind==='desk-pop'&&((ms>=240&&ms<=864)||(ms>=1824&&ms<=2160)||(ms>=2928&&ms<=3792))&&ms%96===0)||(kind==='fireworks'&&((ms>=1280&&ms<=1808)||(ms>=2752&&ms<=3520))&&ms%96===0)){
      const file=character+'-'+kind+'-'+String(ms).padStart(4,'0')+'.jpg';
      await page.locator('#workstation').screenshot({type:'jpeg',quality:90,path:path.join(out,file)});screens.push(file);
     }
    }
    const cues=await page.evaluate(i=>pixelPreview.trace().slice(i).filter(r=>r.kind==='cue'),startTrace);
    const c={character,room,kind,frames,screens,cues};c.metrics=audit(c);cases.push(c);
    console.log(character,kind,frames.length+' frame samples',screens.length+' screenshots',JSON.stringify(c.metrics));
    await page.evaluate(()=>window.__advance(1200,16));
   }
  }finally{await context.close();}
 }
}finally{await writeFile(path.join(out,'receipt.json'),JSON.stringify({cases,failures,browserErrors:host.errors},null,2));await host.close();}
assert.deepEqual(host.errors,[]);assert.deepEqual(failures,[]);
