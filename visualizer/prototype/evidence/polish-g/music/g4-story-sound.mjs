import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';

const host=await setup(),report={browser:host.browser.version(),speakerOutput:'muted at launch',cases:[]};
const names=['office-lighter','office-drag','office-boss','office-extinguish'];
function instrument(){
  const source=AudioBufferSourceNode.prototype,start=source.start,stop=source.stop;
  window.storyProbe={calls:[],voices:[]};const owned=new WeakMap();
  source.start=function(...args){
    const tag=window.currentStoryCue;
    if(tag){
      const row={...tag,duration:this.buffer.duration,start:this.context.currentTime,stops:[]};
      window.storyProbe.voices.push(row);owned.set(this,row);
      this.addEventListener('ended',()=>{row.endedAt=this.context.currentTime;},{once:true});
    }
    return Reflect.apply(start,this,args);
  };
  source.stop=function(...args){
    const row=owned.get(this);if(row)row.stops.push({now:this.context.currentTime,at:args[0]??this.context.currentTime});
    return Reflect.apply(stop,this,args);
  };
  window.watchStory=()=>{
    const sound=pixelPreview.sound,cue=sound.cue;
    sound.cue=function(name,opts){
      if(!name.startsWith('office-'))return Reflect.apply(cue,this,arguments);
      const tag={name,id:opts.id,actor:opts.robotId,x:opts.x};window.currentStoryCue=tag;
      try{
        const played=Reflect.apply(cue,this,arguments);
        queueMicrotask(()=>{
          const story=pixelPreview.getLife().story;
          const caption=document.querySelector('[data-office-story-part="caption"]');
          const fire=document.querySelector('[data-story-anchor="flame"]');
          window.storyProbe.calls.push({...tag,played,story,caption:caption?.getAttribute('display')!=='none'&&!!caption,
            flame:fire?.getAttribute('display')!=='none'&&!!fire});
        });
        return played;
      }finally{window.currentStoryCue=null;}
    };
  };
}
const scope={source:'g-sound-fixture',run:'isolated',worker:'test-worker',queue:'desk'};
function packet(working){
 const at=Date.now()-5;
 return {version:2,profile:'agent-visualizer.observation-publication.v1',provenance:'fixture',producer:'g4-sound-qa',scope,
  generatedAt:new Date(at).toISOString(),expiresAt:new Date(at+45000).toISOString(),recheckpoint:true,
  packets:[{kind:'snapshot',seq:working?2:1,facts:{received:working?['qa-task']:[],completed:[],reviews:[],dispatched:[],delivered:[],
   director:false,continuity:false,workerQueue:{queueId:'desk',pending:[]},activity:working?{phase:'working',item:'qa-task'}:{phase:'idle'}}}]};
}
try{
 {
  const {page,context}=await host.pageFor('current',{controlled:false});
  try{
   await page.addInitScript(instrument);
   await page.goto(new URL('index.html?studio=1',page.url()).href,{waitUntil:'networkidle'});
   await page.waitForFunction(()=>visualizerStudio.status().ready);
   await page.mouse.click(300,200);
   await page.evaluate(()=>{watchStory();return visualizerStudio.run('office.smoke-break',{character:'aureus',speed:2,sound:true});});
   await page.waitForFunction(()=>!visualizerStudio.status().running,null,{timeout:18000});
   const run=await page.evaluate(()=>({probe:storyProbe,story:pixelPreview.getLife().story,art:document.querySelectorAll('[data-office-story-part]').length,selected:visualizerStudio.status().activeId}));
   assert.deepEqual(run.probe.calls.map(c=>c.name),names);
   assert.deepEqual(run.probe.voices.map(v=>v.name),names);
   assert.equal(new Set(run.probe.voices.map(v=>v.id)).size,4);
   const [light,drag,bell,out]=run.probe.calls;
   assert.ok(light.played&&light.flame&&light.story.lit&&light.story.contacts.flameGap<3);
   assert.ok(drag.played&&drag.story.dragged&&drag.story.contacts.mouthGap<3);
   assert.ok(bell.played&&bell.caption&&bell.actor==='bell'&&bell.story.payoff);
   assert.ok(out.played&&out.story.extinguished&&out.story.contacts.trayGap<3);
   assert.equal(run.story,null);assert.equal(run.art,0);
   assert.ok(run.probe.voices.every(v=>v.endedAt!==undefined));
   report.cases.push({case:'continuous native Studio playback at 2x, four physical registrations',...run});
  }finally{await context.close();}
 }
 {
  const {page,context}=await host.pageFor('current',{controlled:true,seed:.99999});
  let working=false,hold=false,release,seen;const gate=new Promise(r=>{release=r;});const held=new Promise(r=>{seen=r;});
  try{
   await page.addInitScript(instrument);
   await page.route('**/observation-source.json',r=>r.fulfill({json:{version:2,enabled:true,producer:'g4-sound-qa',provenance:'fixture',scope,endpoint:'/g4-source.json'}}));
   await page.route('**/g4-source.json',async r=>{if(hold){seen();await gate;}await r.fulfill({json:packet(working)});});
   await page.goto(page.url(),{waitUntil:'networkidle'});
   await page.waitForFunction(()=>pixelPreview.getObservation()?.phase==='idle',null,{polling:45});
   await page.mouse.click(300,200);
   const start=await page.evaluate(async()=>{
     watchStory();
     for(const [id,val] of [['auto-rotate',false],['idle-motion',false],['atmosphere-enabled',false],['office-life',true]]){
       const e=document.getElementById(id);e.checked=val;e.dispatchEvent(new Event('change'));
     }
     for(let i=0;i<2600;i++){
       await __advance(240,60);const s=pixelPreview.getLife().story;
       if(s)return {story:s,source:pixelPreview.getObservation(),time:pixelPreview.getSensory().animationTime};
     }
     throw Error('No natural story '+JSON.stringify({director:pixelPreview.getEntertainment(),idle:pixelPreview.getIdle(),life:pixelPreview.getLife()}));
   });
   assert.equal(start.story.preview,false);assert.equal(start.source.phase,'idle');
   await page.evaluate(async()=>{while(pixelPreview.getLife().story.elapsedMs<6800)await __advance(60,60);});
   hold=true;
   let timer;try{await Promise.race([held,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Expected next observation poll')),3500);})]);}finally{clearTimeout(timer);}
   await page.evaluate(async()=>{
     if(!await pixelPreview.sound.setEnabled(true))throw Error('Could not enable effects');
     while(!storyProbe.calls.some(c=>c.name==='office-drag'))await __advance(32,16);
   });
   working=true;release();
   await page.waitForFunction(()=>pixelPreview.getObservation()?.phase==='working',null,{polling:8,timeout:3000});
   const atCut=await page.evaluate(()=>({s:pixelPreview.getLife().story,art:document.querySelectorAll('[data-office-story-part]').length,pose:pixelPreview.getPose().view,phase:pixelPreview.getObservation().phase}));
   assert.equal(atCut.phase,'working');assert.equal(atCut.s,null);assert.equal(atCut.art,0);
   await page.evaluate(()=>__advance(21000,60));await page.waitForTimeout(180);
   const result=await page.evaluate(()=>({probe:storyProbe,source:pixelPreview.getObservation(),scene:pixelPreview.getLife().story,
     held:pixelPreview.getMotion().held,active:pixelPreview.sound.snapshot().active}));
   assert.deepEqual(result.probe.calls.map(row=>[row.name,row.played]),[['office-lighter',false],['office-drag',true]]);
   assert.deepEqual(result.probe.voices.map(v=>v.name),['office-drag']);
   const [voice]=result.probe.voices;
   assert.ok(voice.stops.length>0&&voice.stops[0].at<voice.start+voice.duration);
   assert.ok(voice.stops[0].at-voice.stops[0].now<=.014);
   assert.ok(voice.endedAt!==undefined);assert.equal(result.scene,null);
   assert.equal(result.source.activeItem,'qa-task');assert.equal(result.source.director,false);assert.equal(result.source.continuity,false);
   report.cases.push({case:'controlled natural attached fixture, initial effects mute, current idle-to-working cut during native draw sound',start,atCut,result});
  }finally{release();await context.close();}
 }
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{report.errors=host.errors;report.served=host.sources.current;await writeFile(new URL('./g4-story-sound.json',import.meta.url),JSON.stringify(report,null,2)+'\n');await host.close();}
