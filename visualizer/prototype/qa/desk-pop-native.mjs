// Native-clock verification of the composed shot/ceiling cue and rendered effect.
import assert from 'node:assert/strict';
import {mkdir,writeFile,rename,readFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {CEILING_IMPACT_DELAY_MS} from '../ceiling-impact.mjs';
const out=process.argv[2];if(!out)throw Error('Usage: node qa/desk-pop-native.mjs OUTPUT');
await mkdir(out,{recursive:true});
const sourceCommit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const h=await setup(),cases=[],sha=bytes=>createHash('sha256').update(bytes).digest('hex');
let completed=false;
const casts=[['pixel','bright','original','original'],['nexus','study','slate','nickel'],['atlas','observatory','maple','copper'],['aureus','conservatory','original','nickel']];
try {
 for(const [character,room,desk,tube] of casts){
  const {page,context}=await h.pageFor('current',{controlled:false,seed:.69,viewport:{width:1536,height:1100},recordVideo:{dir:out,size:{width:1536,height:1100}}});
  const video=page.video();
  try {
   await page.evaluate(async([character,room,desk,tube])=>{
    for(const id of ['idle-motion','atmosphere-enabled','auto-rotate','reduced-motion']){
     const e=document.getElementById(id);e.checked=false;e.dispatchEvent(new Event('change',{bubbles:true}));
    }
    for(const [id,value] of [['desk-style',desk],['tube-style',tube]]){
     const e=document.getElementById(id);e.value=value;e.dispatchEvent(new Event('change',{bubbles:true}));
    }
    const office=document.getElementById('office-life');office.checked=true;office.dispatchEvent(new Event('change',{bubbles:true}));
    document.querySelector('.room-picker button[data-room="'+room+'"]').click();
    // Changing rotation invalidates pending cast loads, so select the cast last.
    if(character!=='pixel')document.querySelector('[data-character="'+character+'"]').click();
   },[character,room,desk,tube]);
   await page.waitForFunction(([character,room,desk,tube])=>{const s=document.getElementById('workstation');return pixelPreview.getMotion().character===character&&pixelPreview.getMotion().room===room&&!pixelPreview.getIdle().appearanceLoading&&s.dataset.desk===desk&&s.dataset.tube===tube;},[character,room,desk,tube],{timeout:15000});
   const appearance=await page.evaluate(()=>{const s=document.getElementById('workstation');return {desk:s.dataset.desk,tube:s.dataset.tube};});
   assert.deepEqual(appearance,{desk,tube},character+' applied material controls');
   await page.evaluate(()=>document.getElementById('sound-toggle').click());
   await page.waitForFunction(()=>pixelPreview.sound.enabled===true,null,{timeout:6000});
   const before=await page.evaluate(()=>({facts:pixelPreview.getState(),discoveries:pixelPreview.getDiscoveries(),count:pixelPreview.getLife().deskPops}));
   await page.evaluate(()=>{
    window.__ceilingNative={shot:null,impact:null,clear:null};
    const svg=document.getElementById('workstation'),result=window.__ceilingNative;
    const observer=new MutationObserver(()=>{
     const flash=svg.querySelector('[data-pop-puff]'),hit=svg.querySelector('[data-ceiling-impact]');
     if(!result.shot&&Number(flash?.getAttribute('opacity')??0)>0)result.shot={visualMs:performance.now(),animationMs:pixelPreview.getSensory().animationTime};
     if(!result.impact&&hit)result.impact={visualMs:performance.now(),animationMs:pixelPreview.getSensory().animationTime,transform:hit.getAttribute('transform')};
     if(result.impact&&!result.clear&&!hit)result.clear={visualMs:performance.now(),animationMs:pixelPreview.getSensory().animationTime};
    });
    observer.observe(svg,{subtree:true,childList:true,attributes:true,attributeFilter:['opacity']});
    window.__ceilingObserver=observer;
    document.getElementById('life-kind').value='desk-pop';
    document.getElementById('preview-life').click();
   });
   await page.waitForFunction(()=>pixelPreview.getLife().foreground==='desk-pop',null,{timeout:6000});
   await page.waitForFunction(()=>window.__ceilingNative.impact!==null,null,{timeout:6000});
   const impactImage=character+'-impact.jpg';
   const bytes=await page.locator('#workstation').screenshot({path:path.join(out,impactImage),type:'jpeg',quality:91});
   await page.waitForFunction(()=>pixelPreview.getLife().foreground===null,null,{timeout:7000});
   const result=await page.evaluate(()=>{
    window.__ceilingObserver.disconnect();
    return {visual:window.__ceilingNative,audio:pixelPreview.sound.trace().filter(e=>e.name==='desk-pop'),cues:pixelPreview.trace().filter(e=>e.kind==='cue'&&e.name==='desk-pop'),facts:pixelPreview.getState(),discoveries:pixelPreview.getDiscoveries(),count:pixelPreview.getLife().deskPops,remaining:document.querySelectorAll('[data-ceiling-impact],[data-celebration="desk-pop"]').length};
   });
   assert.equal(result.audio.length,1,character+' one composed sound');
   assert.equal(result.audio[0].disposition,'played',character+' native sound played');
   assert.equal(result.cues.length,1,character+' one visual cue');
   assert.ok(result.visual.shot&&result.visual.impact&&result.visual.clear,character+' complete visible lifecycle');
   assert.equal(result.remaining,0,character+' no residue');
   assert.deepEqual(result.facts,before.facts,character+' decorative work independence');
   assert.deepEqual(result.discoveries,before.discoveries,character+' preview discovery exclusion');
   assert.equal(result.count-before.count,1,character+' one desk pop');
   const audio=result.audio[0];
   assert.equal(audio.room,room,character+' acoustic room');
   assert.equal(audio.material,null,character+' ceiling sound is not a desk/tube material contact');
   assert.equal(audio.acousticKey,room+'/neutral',character+' registered room reflection');
   const schedulingLagMs=audio.scheduledMs-audio.visualMs;
   const impactOffsetMs=result.visual.impact.visualMs-(audio.scheduledMs+CEILING_IMPACT_DELAY_MS);
   const actualShotToImpactMs=result.visual.impact.visualMs-result.visual.shot.visualMs;
   assert.ok(schedulingLagMs>=0&&schedulingLagMs<=80,character+' cue scheduling '+schedulingLagMs);
   assert.ok(Math.abs(impactOffsetMs)<=80,character+' impact alignment '+impactOffsetMs);
   cases.push({character,room,desk,tube,schedulingLagMs,impactOffsetMs,actualShotToImpactMs,image:{file:impactImage,sha256:sha(bytes)},...result});
  } finally {await context.close();}
  const file=character+'-desk-pop-native.webm';await rename(await video.path(),path.join(out,file));
  cases.at(-1).video={file,sha256:sha(await readFile(path.join(out,file)))};
  console.log(character,'native shot, impact and cleanup verified');
 }
 assert.deepEqual(h.errors,[]);assert.equal(cases.length,4);completed=true;
} finally {
 try {
 await writeFile(path.join(out,'native-ceiling.json'),JSON.stringify({completed,sourceCommit,method:'native Chromium requestAnimationFrame and Web Audio scheduling; mutation-observed rendered shot/impact; host output muted; video does not establish encoded audio or human audition',impactDelayMs:CEILING_IMPACT_DELAY_MS,browser:h.browser.version(),cases,sources:h.sources.current,errors:h.errors},null,2)+'\n');
 } finally {await h.close();}
}
