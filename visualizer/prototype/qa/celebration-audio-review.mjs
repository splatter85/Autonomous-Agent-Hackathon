// Real Web Audio/Studio transport qualification, independently triggered sound events.
import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import path from 'node:path';
const out=process.argv[2];assert.ok(out);await mkdir(out,{recursive:true});
const host=await setup(),cases=[];
try{
 for(const speed of [1,2,.5]){
  const {page,context}=await host.pageFor('current',{controlled:false,entry:'index.html?studio=1',viewport:{width:1280,height:900}});
  try{
   await page.waitForFunction(()=>window.visualizerStudio?.status().ready);
   // A trusted click enables audio output in the browser.
   await page.locator('#sound-toggle').evaluate(n=>{n.style.display='block';});
   await page.locator('#sound-toggle').click({force:true}).catch(()=>{});
   const result=await page.evaluate(async speed=>{
    const s=pixelPreview.sound,studio=visualizerStudio,stage=document.querySelector('#workstation');
    await s.setEnabled(true);
    const cap=s.createCaptureStream();if(!cap)throw Error('Capture stream unavailable');
    const recorder=new MediaRecorder(cap.stream,{mimeType:'audio/webm;codecs=opus'}),chunks=[];
    recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
    const stopped=new Promise(resolve=>recorder.onstop=resolve);recorder.start();
    const traceStart=s.trace().length,visualStart=pixelPreview.trace().length;
    const observed={flight:null,report:null};let seen=false;
    try{
     await studio.run('office.fireworks',{character:'pixel',room:'bright',sound:true,speed});
     for(let i=0;i<1600;i++){
      await new Promise(r=>requestAnimationFrame(r));
      const life=pixelPreview.getLife(),clock=pixelPreview.getSensory().animationTime;
      if(life.foreground==='fireworks')seen=true;
      const visible=n=>n&&Number(n.getAttribute('opacity'))>0;
      if(!observed.flight&&visible(stage.querySelector('[data-rocket-effects] path')))observed.flight={clock,wall:performance.now()};
      if(!observed.report&&visible(stage.querySelector('[data-firework-burst]')))observed.report={clock,wall:performance.now()};
      if(seen&&!studio.status().running)break;
     }
    }finally{recorder.stop();await stopped;cap.release();}
    const cues=s.trace().slice(traceStart).filter(r=>['rocket-flight','rocket-report'].includes(r.name));
    const visual=pixelPreview.trace().slice(visualStart).filter(r=>r.kind==='cue'&&['rocket-flight','rocket-report'].includes(r.name));
    const bytes=new Uint8Array(await new Blob(chunks).arrayBuffer());
    let binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
    return {speed,cues,visual,observed,seen,error:studio.status().error,bytes:bytes.length,audio:btoa(binary)};
   },speed);
   const {audio,...receipt}=result;await writeFile(path.join(out,'rocket-'+speed+'x.webm'),Buffer.from(audio,'base64'));cases.push(receipt);
   assert.equal(receipt.error,null);assert.ok(receipt.seen&&receipt.bytes>1000);
   for(const [name,mark] of [['rocket-flight','flight'],['rocket-report','report']]){
    const rows=receipt.cues.filter(r=>r.name===name),visual=receipt.visual.filter(r=>r.name===name);
    assert.equal(rows.length,1,JSON.stringify(receipt));assert.equal(rows[0].disposition,'played',JSON.stringify(receipt));assert.equal(visual.length,1);
    assert.ok(receipt.observed[mark]&&Math.abs(receipt.observed[mark].clock-visual[0].animationMs)<=50,JSON.stringify(receipt));
   }
   console.log('audio',speed+'x',receipt.cues.map(c=>c.name+':'+c.disposition).join(', '),receipt.bytes+' bytes');
  }finally{await context.close();}
 }
}finally{await writeFile(path.join(out,'receipt.json'),JSON.stringify({cases,errors:host.errors},null,2));await host.close();}
assert.deepEqual(host.errors,[]);
