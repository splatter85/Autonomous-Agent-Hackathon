import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';
const host=await setup(),report={browser:host.browser.version(),speakerOutput:'muted at launch',runs:[]};
function instrument(){
 window.audit={calls:[],voices:[]};
 const proto=AudioBufferSourceNode.prototype,start=proto.start,stop=proto.stop,known=new WeakMap();
 proto.start=function(...args){
  if(window.visualCue){
   const item={name:visualCue.name,id:visualCue.id,at:this.context.currentTime,duration:this.buffer.duration,stops:[]};
   audit.voices.push(item);known.set(this,item);this.addEventListener('ended',()=>item.ended=this.context.currentTime,{once:true});
  }
  return Reflect.apply(start,this,args);
 };
 proto.stop=function(...args){
  const row=known.get(this);if(row)row.stops.push({now:this.context.currentTime,scheduled:args[0]??this.context.currentTime});
  return Reflect.apply(stop,this,args);
 };
 window.watch=()=>{
  const sound=pixelPreview.sound,original=sound.cue;
  sound.cue=function(name,opts){
   if(!name.startsWith('desk-pop'))return Reflect.apply(original,this,arguments);
   window.visualCue={name,id:opts.id};
   try{
    const played=Reflect.apply(original,this,arguments),time=performance.now();
    queueMicrotask(()=>{
     const life=pixelPreview.getLife(),frame=life.shot;
     audit.calls.push({name,id:opts.id,time,played,count:life.deskPops,sidebar:document.getElementById('desk-pop-count').textContent,
       boardTime:life.scoreboard.started,shotTime:frame?.shotTime,age:frame?.shotAge,impact:frame?.impact,flash:frame?.flashOpacity,
       visibleTrim:!!document.querySelector('[data-ceiling-impact]')});
    });return played;
   }finally{window.visualCue=null;}
  };
 };
}
try{
 for(const speed of [.5,2]){
  const {page:p,context:c}=await host.pageFor('current',{controlled:false});
  try{
   await p.addInitScript(instrument);await p.goto(new URL('index.html?studio=1',p.url()).href,{waitUntil:'networkidle'});
   await p.waitForFunction(()=>window.visualizerStudio?.status().ready);await p.mouse.click(300,180);
   await p.evaluate(speed=>{watch();return visualizerStudio.run('office.desk-pop',{character:'nexus',room:'study',sound:true,speed});},speed);
   await p.waitForFunction(()=>audit.calls.length>=2);
   await p.evaluate(()=>visualizerStudio.command('stop'));
   await p.waitForTimeout(90);
   const row=await p.evaluate(()=>({audit,board:pixelPreview.getLife().scoreboard,art:document.querySelectorAll('[data-desk-pop-effects],[data-desk-pop-board]').length}));
   report.runs.push({speed,...row});
   assert.deepEqual(row.audit.calls.map(k=>[k.name,k.played]),[['desk-pop',true],['desk-pop-impact',true]]);
   assert.deepEqual(row.audit.voices.map(k=>k.name),['desk-pop','desk-pop-impact']);
   const [shot,trim]=row.audit.calls,[first,next]=row.audit.voices;
   assert.ok(shot.age===0&&shot.flash===1&&!shot.visibleTrim);
   assert.ok(trim.age>=128&&trim.age<180&&trim.impact&&trim.visibleTrim);
   assert.ok(shot.boardTime===shot.shotTime&&shot.count===1&&trim.count===1);
   assert.equal(shot.sidebar,'Desk pops 1','accessible readout updates on the witnessed frame');
   assert.ok(Math.abs((next.at-first.at)*1000-trim.age/speed)<70,'native audio versus witnessed scaled contact');
   assert.equal(row.art,0);assert.ok(next.stops.length&&next.ended<next.at+next.duration);
  }finally{await c.close();}
 }
 {
  const {page:p,context:c}=await host.pageFor('current',{controlled:true});
  try{
   await p.addInitScript(instrument);await p.reload({waitUntil:'networkidle'});await p.waitForFunction(()=>!!window.pixelPreview,null,{polling:30});await p.mouse.click(300,180);
   await p.evaluate(async()=>{
    watch();for(const [id,v]of [['idle-motion',false],['auto-rotate',false],['atmosphere-enabled',false],['office-life',true]]){
     const e=document.getElementById(id);e.checked=v;e.dispatchEvent(new Event('change'));
    }
    await __advance(128,16);await pixelPreview.sound.setEnabled(true);
    document.getElementById('life-kind').value='desk-pop';document.getElementById('preview-life').click();
    while(!pixelPreview.getLife().shot?.fired)await __advance(16,16);
    document.getElementById('stop-cycle').click();await __advance(18000,60);
   });
   await p.waitForTimeout(100);
   const row=await p.evaluate(()=>({audit,board:pixelPreview.getLife().scoreboard,count:pixelPreview.getLife().deskPops,
     art:document.querySelectorAll('[data-celebration="desk-pop"],[data-desk-pop-effects],[data-desk-pop-board]').length}));
   report.runs.push({scenario:'Normal viewer Stop between witnessed report and trim contact',...row});
   assert.deepEqual(row.audit.calls.map(k=>[k.name,k.played]),[['desk-pop',true]]);
   assert.deepEqual(row.audit.voices.map(k=>k.name),['desk-pop']);
   assert.ok(row.audit.voices[0].stops.length&&row.audit.voices[0].ended<row.audit.voices[0].at+row.audit.voices[0].duration);
   assert.equal(row.count,1);assert.equal(row.art,0);
  }finally{await c.close();}
 }
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{report.served=host.sources.current;report.errors=host.errors;
 await writeFile(new URL('./g6-desk-pop-sound.json',import.meta.url),JSON.stringify(report,null,2)+'\n');await host.close();}
