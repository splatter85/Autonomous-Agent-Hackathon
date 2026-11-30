import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';

const host=await setup(),{context,page}=await host.pageFor('current',{controlled:false,seed:.71});
const report={browser:host.browser.version(),speakerOutput:'muted at launch',phase:'settled normal demo, no live source'};
const wav=(hz,seconds)=>{
 const rate=16000,n=rate*seconds,b=Buffer.alloc(44+n*2);
 b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
 b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);
 b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(n*2,40);
 for(let i=0;i<n;i++)b.writeInt16LE(Math.round(4400*Math.sin(2*Math.PI*hz*i/rate)),44+2*i);
 return b;
};
const tracks=[{id:'plain',label:'Ordinary fixture',src:'music/plain.wav'},{id:'marked',label:'Marked fixture',src:'music/marked.wav'}];
const files={plain:wav(250,6),marked:wav(333,14)};let blocked=true;
await page.addInitScript(()=>{
 const start=AudioBufferSourceNode.prototype.start;window.nativeDecks=[];
 AudioBufferSourceNode.prototype.start=function(...args){
  if([6,14].includes(this.buffer?.duration))window.nativeDecks.push({duration:this.buffer.duration,at:this.context.currentTime,scheduled:args[0]??0});
  return Reflect.apply(start,this,args);
 };
});
await page.route('**/automatic-dj.config.json',r=>r.fulfill({json:{version:1,tracks:blocked?[tracks[1]]:tracks,
 groups:{calm:blocked?['marked']:['plain'],ramp:[],high:[]},country:{tracks:['marked'],during:['calm']}}}));
await page.route('**/music/*.wav',r=>r.fulfill({contentType:'audio/wav',body:files[new URL(r.request().url()).pathname.split('/').at(-1).split('.')[0]]}));
async function prepare(){
 await page.reload({waitUntil:'networkidle'});
 await page.waitForFunction(()=>window.pixelPreview?.getWardrobe());
 await page.evaluate(()=>{
  for(const [id,v] of [['auto-rotate',false],['idle-motion',false],['atmosphere-enabled',false],['office-life',true]]){
   const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change'));
  }
 });
}
const state=()=>({dj:pixelPreview.dj.getState().status,volume:pixelPreview.dj.getState().volume,
 selected:pixelPreview.dj.getState().trackId,audible:pixelPreview.dj.getAudibleTrack(),wardrobe:pixelPreview.getWardrobe(),
 hats:document.querySelectorAll('[data-cowboy-hat]').length,nativeDecks:window.nativeDecks});
try{
 const holder=await context.newPage();await holder.goto(new URL('music-setup.html',page.url()).href);
 await holder.evaluate(()=>{navigator.locks.request('operator-workshop.automatic-dj.v1',async()=>{window.holdsLock=true;await new Promise(r=>window.unlock=r);});});
 await holder.waitForFunction(()=>window.holdsLock);await prepare();
 const slider=page.locator('#music-volume');await slider.focus();await slider.press('Home');
 report.zero=await page.evaluate(state);
 await slider.press('End');await page.waitForFunction(()=>pixelPreview.dj.getState().status==='other');
 await page.waitForTimeout(450);report.blocked=await page.evaluate(state);
 for(const w of [report.zero,report.blocked])assert.ok(!w.audible&&w.wardrobe.state==='absent'&&w.hats===0&&w.nativeDecks.length===0);
 assert.ok(report.blocked.volume>0);
 await slider.press('Home');await holder.evaluate(()=>window.unlock());await holder.close();
 blocked=false;await prepare();await slider.focus();await slider.press('End');
 await page.waitForFunction(()=>pixelPreview.dj.getAudibleTrack()?.trackId==='plain');
 report.handoff=await page.evaluate(()=>new Promise((resolve,reject)=>{
  const transitions=[],start=performance.now();let previous='',preDominanceFrames=0,incorrectPremature=0,maxHatCount=0;
  function frame(){
   const selected=pixelPreview.dj.getState().trackId,audible=pixelPreview.dj.getAudibleTrack(),wardrobe=pixelPreview.getWardrobe(),hat=document.querySelector('[data-cowboy-hat]');
   maxHatCount=Math.max(maxHatCount,document.querySelectorAll('[data-cowboy-hat]').length);
   const entry={selected,audible:audible?.trackId??null,country:audible?.country??null,state:wardrobe.state,
     owner:wardrobe.owner,hat:!!hat,mounted:hat?.parentNode?.getAttribute('data-attachment-layer')??hat?.parentNode?.getAttribute('data-part')??null};
   if(selected==='marked'&&entry.audible==='plain'){preDominanceFrames++;if(wardrobe.state!=='absent'||hat)incorrectPremature++;}
   const key=JSON.stringify(entry);
   if(key!==previous){transitions.push({afterMs:Math.round(performance.now()-start),...entry});previous=key;}
   if(wardrobe.state==='worn'&&hat){resolve({transitions,preDominanceFrames,incorrectPremature,maxHatCount,nativeDecks:window.nativeDecks});return;}
   if(performance.now()-start>28000){reject(Error('No actual worn Country hat '+JSON.stringify(transitions)));return;}
   requestAnimationFrame(frame);
  }requestAnimationFrame(frame);
 }));
 const run=report.handoff;
 assert.ok(run.preDominanceFrames>1);assert.equal(run.incorrectPremature,0);assert.equal(run.maxHatCount,1);
 const onset=run.transitions.find(v=>v.state==='don');assert.ok(onset?.country&&onset.audible==='marked');
 assert.equal(run.transitions.at(-1).owner,'head');assert.ok(run.nativeDecks.some(v=>v.duration===14));
 await slider.press('Home');await page.waitForFunction(()=>pixelPreview.getWardrobe().state==='absent',null,{timeout:6000});
 report.afterMute=await page.evaluate(state);assert.equal(report.afterMute.hats,0);assert.equal(report.afterMute.audible,null);
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{
 report.sources=host.sources.current;report.errors=host.errors;
 await writeFile(new URL('./g3-audible-wardrobe.json',import.meta.url),JSON.stringify(report,null,2)+'\n');
 await context.close();await host.close();
}
